import { app } from "../../scripts/app.js";
import { api } from "../../scripts/api.js";
import { ComfyWidgets } from "../../scripts/widgets.js";
import { ManagerSync, checkpointType, stackType } from "./sync.js";

const sync = new ManagerSync(app, api);

// Only the original stack JSON is part of workflows and prompts. The native
// controls are views of that value, including in workflows saved before sync.
function control(widget) {
    widget.serialize = false;
    widget.options.serialize = false;
    return widget;
}

function strengthField(node, name, initial, save) {
    const { widget } = ComfyWidgets.FLOAT(node, name, ["FLOAT", {
        default: initial, min: -Number.MAX_VALUE, max: Number.MAX_VALUE, step: 0.01,
    }], app);
    // Native drags and arrows change the number synchronously. The native
    // text prompt commits later, after the click handler has returned.
    let stepping = false;
    for (const method of ["onDrag", "onClick", "incrementValue", "decrementValue"]) {
        const handle = widget[method];
        if (!handle) continue;
        widget[method] = function (...args) {
            stepping = true;
            try { return handle.apply(this, args); }
            finally { stepping = false; }
        };
    }
    const update = widget.callback;
    widget.callback = function (value, ...args) {
        if (stepping) {
            update.call(this, Math.max(-2, Math.min(2, value)), ...args);
        } else {
            this.value = value;
        }
        if (Number.isFinite(this.value)) save(this.value);
    };
    return widget;
}

function createStack(node, inputName) {
    const widget = node.addWidget("text", inputName, "[]", () => rebuild());
    widget.hidden = true;
    const controls = [];
    let rows = [];

    function save() {
        widget.value = JSON.stringify(rows);
        sync.changed();
    }

    function edit(action) {
        node.graph?.beforeChange(node);
        action();
        save();
        rebuild();
        node.graph?.afterChange(node);
    }

    function add(type, name, value, callback, options = {}) {
        const item = control(node.addWidget(type, name, value, callback, options));
        controls.push(item);
        return item;
    }

    function rebuild() {
        rows = JSON.parse(widget.value || "[]");
        for (const item of controls) node.removeWidget(item);
        controls.length = 0;
        rows.forEach((row, index) => {
            const number = index + 1;
            const file = add("combo", "lora_" + number, row.name, name => {
                row.name = name;
                save();
            }, { values: sync.loras });
            file.label = row.enabled ? "LoRA " + number : number + " · Bypassed";
            for (const key of ["model", "clip"]) {
                const strength = strengthField(node, key + "_" + number, row[key], value => {
                    row[key] = value;
                    save();
                });
                strength.label = "strength_" + key;
                strength.disabled = !row.enabled;
                controls.push(control(strength));
            }
            const actions = ["Remove"];
            if (index > 0) actions.push("Move up");
            if (number < rows.length) actions.push("Move down");
            add("combo", "actions_" + number, "Choose action…", action => {
                if (!actions.includes(action)) return;
                edit(() => {
                    rows.splice(index, 1);
                    if (action !== "Remove") rows.splice(index + (action === "Move up" ? -1 : 1), 0, row);
                });
            }, { values: actions }).label = "LoRA " + number;
        });
        add("combo", "add_lora", "Select LoRA…", name => {
            if (sync.loras.includes(name)) edit(() => rows.push({ name, enabled: true, model: 1, clip: 1 }));
        }, { values: sync.loras }).label = "Add LoRA";
        const [width, height] = node.computeSize();
        node.setSize([Math.max(320, node.size[0], width), height]);
        node.setDirtyCanvas(true, true);
    }

    node.setManagerStack = value => {
        widget.value = JSON.stringify(value);
        // Slider drags from Manager need only value updates, not new widgets.
        if (rows.length !== value.length || rows.some((row, i) =>
            row.name !== value[i].name || row.enabled !== value[i].enabled)) {
            rebuild();
            return;
        }
        const byName = new Map(controls.map(item => [item.name, item]));
        rows.forEach((row, i) => {
            Object.assign(row, value[i]);
            byName.get("model_" + (i + 1)).value = row.model;
            byName.get("clip_" + (i + 1)).value = row.clip;
        });
    };
    const configure = node.onConfigure;
    node.onConfigure = function (...args) {
        configure?.apply(this, args);
        rebuild();
    };
    rebuild();
    return { widget, minWidth: 320 };
}

app.registerExtension({
    name: "CivitAIManager.LoraStacker",
    getCustomWidgets() {
        return { CIVITAI_LORA_STACK: createStack };
    },
    beforeRegisterNodeDef(_type, data) {
        if (data.name === "CivitAIManagerLoraLoader") {
            const spec = data.input.required.lora_name;
            sync.updateLoras(Array.isArray(spec[0]) ? spec[0] : spec[1]?.options);
        }
    },
    nodeCreated(node) {
        // Wiring can change without a graphChanged event (especially when
        // another extension connects nodes programmatically).
        const slots = [...(node.inputs ?? []), ...(node.outputs ?? [])];
        if (slots.some(slot => slot.type === "CLIP" || slot.type === "CONDITIONING")) {
            const changed = node.onConnectionsChange;
            node.onConnectionsChange = function (...args) {
                const result = changed?.apply(this, args);
                sync.changed();
                return result;
            };
        }
        if (node.comfyClass?.startsWith("CLIPTextEncode") || node.comfyClass === "CivitAIManagerEmbeddingPrompt") {
            for (const widget of node.widgets ?? []) {
                widget.inputEl?.addEventListener("input", () => sync.changed());
            }
        }
        if ([checkpointType, "CheckpointLoaderSimple"].includes(node.comfyClass)) {
            const file = node.widgets?.find(w => w.name === "ckpt_name");
            if (file) {
                const update = file.callback;
                file.callback = function (...args) {
                    update?.apply(this, args);
                    sync.changed();
                };
            }
        }
        if (![stackType, checkpointType].includes(node.comfyClass)) return;
        const status = control(node.addWidget("button", "manager_status", null, () => sync.select(node)));
        status.label = "Manager · Waiting";
        node.managerStatus = status;
        const removed = node.onRemoved;
        node.onRemoved = function (...args) {
            removed?.apply(this, args);
            sync.changed();
        };
        sync.changed();
    },
    setup() {
        for (const event of ["graphChanged", "graphCleared", "reconnected"]) {
            api.addEventListener(event, () => sync.changed());
        }
        sync.changed();
    },
    afterConfigureGraph() {
        sync.changed();
    },
});
