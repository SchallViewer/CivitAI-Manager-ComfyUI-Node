import { promptTargets } from "./prompt_targets.js";

export const checkpointType = "CivitAIManagerCheckpointLoader";
export const stackType = "CivitAIManagerLoraStacker";

function fileName(value, files) {
    if (typeof value !== "string" || !value) throw new Error("No model file selected.");
    if (files.includes(value)) return value;
    const normalize = path => path.replaceAll("\\", "/").toLowerCase();
    const path = normalize(value);
    const base = path.split("/").pop();
    const candidates = files.filter(file => normalize(file).split("/").pop() === base);
    if (candidates.length === 1) return candidates[0];
    if (candidates.length > 1) {
        // A folder-qualified match takes priority over a file at the root.
        const matches = candidates.filter(file => path === normalize(file) || path.endsWith("/" + normalize(file)));
        const longest = Math.max(...matches.map(file => file.length));
        const best = matches.filter(file => file.length === longest);
        if (best.length === 1 && (normalize(best[0]) === path || normalize(best[0]).includes("/"))) return best[0];
        throw new Error("Ambiguous filename: " + base);
    }
    throw new Error("File missing in ComfyUI: " + base);
}

function validateRows(rows, files, current) {
    if (!Array.isArray(rows)) throw new Error("Expected a LoRA stack.");
    return rows.map(row => {
        if (typeof row?.enabled !== "boolean" ||
            ![row.model, row.clip].every(Number.isFinite)) {
            throw new Error("Invalid LoRA strengths or bypass state.");
        }
        // An old missing file can still be bypassed or removed from Manager.
        const known = !row.enabled && current.some(item => item.name === row.name);
        const name = known ? row.name : fileName(row.name, files);
        return { name, enabled: row.enabled, model: row.model, clip: row.clip };
    });
}

function single(nodes, selected) {
    return nodes.includes(selected) ? selected : nodes.length === 1 ? nodes[0] : null;
}

export class ManagerSync {
    constructor(app, api) {
        this.app = app;
        this.api = api;
        this.loras = [];
        this.selected = new Map();
        this.promptIds = new WeakMap();
        this.status = "Waiting";
        this.retry = 1000;
    }

    updateLoras(names) {
        if (!Array.isArray(names)) return;
        this.loras.length = 0;
        for (const name of names) this.loras.push(name);
    }

    select(node) {
        this.selected.set(node.comfyClass, node);
        this.changed();
    }

    changed() {
        clearTimeout(this.timer);
        this.timer = setTimeout(() => this.refresh(), 90);
    }

    targets() {
        const graph = this.app.graph;
        const stacks = graph?.findNodesByType(stackType) ?? [];
        const checkpoints = graph?.findNodesByType(checkpointType) ?? [];
        const stack = single(stacks, this.selected.get(stackType));
        let checkpoint = single(checkpoints, this.selected.get(checkpointType));
        if (!checkpoints.length && stack) {
            const source = stack.getInputNode(0);
            if (source?.type === "CheckpointLoaderSimple") checkpoint = source;
        }
        const widget = checkpoint?.widgets?.find(w => w.name === "ckpt_name");
        const stackWidget = stack?.widgets?.find(w => w.name === "stack");
        // Never expose negative prompts or encoders shared by both branches.
        // Per-widget keys prevent an old manual choice crossing workflow tabs.
        const prompts = this.connected ? promptTargets(graph, stacks.length ? stack : checkpoint)
            .filter(p => p.polarity === "positive" || p.polarity === "unknown") : [];
        for (const prompt of prompts) {
            if (!this.promptIds.has(prompt.widget)) this.promptIds.set(prompt.widget, crypto.randomUUID());
            prompt.id = this.promptIds.get(prompt.widget);
        }
        const messages = [];
        if (stacks.length > 1 && !stack) messages.push("Choose a stacker in ComfyUI");
        if (checkpoints.length > 1 && !checkpoint) messages.push("Choose a checkpoint in ComfyUI");
        if (checkpoint && !widget?.value) messages.push("Select a checkpoint in ComfyUI");
        if (!stacks.length) messages.push("Checkpoint only · Add a LoRA Stacker to sync LoRAs");
        if (!checkpoints.length && !checkpoint && stack) messages.push("LoRAs only · No checkpoint loader linked");
        const state = {
            manualStrengths: true,
            checkpoint: widget?.value || null,
            loras: stackWidget ? JSON.parse(stackWidget.value) : null,
            prompts: prompts.map(({ id, title, polarity, widget }) => ({ id, title, polarity, text: widget.value })),
            message: messages.join(". "),
        };
        return { graph, stack, checkpoint, widget, state, prompts, nodes: [...stacks, ...checkpoints] };
    }

    show(targets) {
        for (const node of targets.nodes) {
            if (!node.managerStatus) continue;
            const active = node === targets.stack || node === targets.checkpoint;
            const label = active ? "Manager · " + this.status : "Use this node in Manager";
            if (node.managerStatus.label !== label) {
                node.managerStatus.label = label;
                node.setDirtyCanvas(true);
            }
        }
    }

    refresh(force = false, ack) {
        const target = this.targets();
        if (!target.nodes.length) {
            this.socket?.close();
            this.selected.clear();
            return;
        }
        this.show(target);
        if (!this.socket && !this.retryTimer) this.connect();
        if (!this.connected || this.socket?.readyState !== WebSocket.OPEN) return;
        const key = JSON.stringify(target.state);
        const changed = key !== this.lastKey || target.stack !== this.stack ||
            target.checkpoint !== this.checkpoint || target.graph !== this.graph;
        if (!changed && !force) return;
        this.lastKey = key;
        this.stack = target.stack;
        this.checkpoint = target.checkpoint;
        this.graph = target.graph;
        this.rev = crypto.randomUUID();
        this.send({ type: "state", rev: this.rev, ...target.state, ack });
    }

    send(data) {
        this.socket.send(JSON.stringify({ v: 1, ...data }));
    }

    connect() {
        const url = new URL(this.api.apiURL("/civitai-manager/sync?role=browser"), location.href);
        if (!["localhost", "127.0.0.1", "[::1]"].includes(url.hostname)) {
            this.status = "Local connection only";
            this.show(this.targets());
            return;
        }
        url.protocol = url.protocol === "https:" ? "wss:" : "ws:";
        const socket = this.socket = new WebSocket(url);
        socket.onmessage = event => {
            const msg = JSON.parse(event.data);
            if (msg.type === "status") {
                this.retry = 1000;
                this.connected = msg.connected;
                this.status = msg.connected ? "Connected" : "Waiting for connection";
                this.refresh(true);
            } else if (msg.type === "error") {
                this.status = msg.message;
                this.show(this.targets());
            } else if (msg.type === "set" && this.connected) {
                this.apply(msg, socket);
            }
        };
        socket.onclose = event => {
            this.socket = null;
            this.connected = false;
            if (event.code !== 1008) this.status = "Disconnected · Retrying";
            this.show(this.targets());
            this.retryTimer = setTimeout(() => {
                this.retryTimer = null;
                this.refresh();
            }, this.retry);
            this.retry = Math.min(this.retry * 2, 15000);
        };
    }

    async apply(msg, socket) {
        try {
            const target = this.targets();
            let checkpoint, rows;
            if ("checkpoint" in msg) {
                if (!target.widget) throw new Error("Choose a checkpoint loader in ComfyUI.");
                const response = await this.api.fetchApi("/models/checkpoints");
                if (!response.ok) throw new Error("Couldn't refresh ComfyUI checkpoints.");
                checkpoint = fileName(msg.checkpoint, await response.json());
            }
            if ("loras" in msg) {
                if (!target.stack) throw new Error("Choose a LoRA stacker in ComfyUI.");
                if (Array.isArray(msg.loras) && msg.loras.some(row =>
                    !target.state.loras.some(old => old.name === row?.name))) {
                    const response = await this.api.fetchApi("/models/loras");
                    if (!response.ok) throw new Error("Couldn't refresh ComfyUI LoRAs.");
                    this.updateLoras(await response.json());
                }
                rows = validateRows(msg.loras, this.loras, target.state.loras);
            }
            if (socket !== this.socket || !this.connected) return;
            const now = this.targets();
            if (!msg.base || msg.base !== this.rev || now.stack !== this.stack ||
                now.checkpoint !== this.checkpoint || now.graph !== this.graph ||
                JSON.stringify(now.state) !== this.lastKey) {
                throw new Error("Workflow changed. Review the current selection and retry.");
            }
            let encoder;
            if ("prompt" in msg) {
                encoder = now.prompts.find(p => p.id === msg.prompt?.id);
                if (!encoder || typeof msg.prompt.text !== "string" || checkpoint !== undefined || rows) {
                    throw new Error("Choose a connected, editable CLIP Text Encode in Manager.");
                }
            }
            now.graph.beforeChange();
            try {
                if (encoder) {
                    const { widget, node } = encoder;
                    widget.value = msg.prompt.text;
                    widget.callback?.(widget.value, this.app.canvas, node);
                }
                if (checkpoint !== undefined) {
                    now.widget.value = checkpoint;
                    now.widget.callback?.(checkpoint);
                }
                if (rows) now.stack.setManagerStack(rows);
            } finally {
                now.graph.afterChange();
                now.graph.setDirtyCanvas(true, true);
            }
            this.status = "Connected";
            this.refresh(true, msg.id);
        } catch (error) {
            if (socket !== this.socket || socket.readyState !== WebSocket.OPEN) return;
            // A rejected edit doesn't disconnect the two apps. Manager keeps
            // the conflict visible until the user chooses which version to use.
            this.send({ type: "error", message: error.message, ack: msg.id });
            this.refresh(true);
            this.app.extensionManager?.toast?.add({
                severity: "warn", summary: "Manager edit rejected", detail: error.message, life: 6000,
            });
        }
    }
}
