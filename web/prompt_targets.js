// Native CLIP text encoders can expose multiple prompts and non-prompt strings
// (for example Lumina's system prompt preset). Only offer editable text fields.
const promptFields = new Set([
    "text", "text_l", "text_g", "clip_l", "clip_g", "t5xxl", "llama",
    "user_prompt", "qwen25_7b", "bert", "mt5xl",
]);

function nodeType(node) {
    return node.comfyClass || node.type || "";
}

function* downstream(graph, source, type) {
    const pending = (source.outputs ?? []).filter(output => output.type === type);
    const seen = new Set();
    for (const output of pending) {
        for (const id of output.links ?? []) {
            if (seen.has(id)) continue;
            seen.add(id);
            const link = graph.getLink?.(id) ?? graph.links?.get?.(id) ?? graph.links?.[id];
            if (!link) continue;
            const node = graph.getNodeById(link.target_id);
            const input = node?.inputs?.[link.target_slot];
            if (!input || node.mode === 2) continue; // Muted nodes do not run.
            const reroute = nodeType(node) === "Reroute";
            if (!reroute && input.type !== type) continue;
            const outputs = (node.outputs ?? []).filter(out => reroute || out.type === type);
            yield { node, input, terminal: !outputs.length };
            // Preserve separate positive/negative paths through ControlNet, LTXV, etc.
            const paired = outputs.filter(out => out.name === input.name);
            pending.push(...(paired.length ? paired : outputs));
        }
    }
}

function polarity(graph, encoder) {
    const roles = new Set();
    for (const { node, input, terminal } of downstream(graph, encoder, "CONDITIONING")) {
        // An unfinished negative branch still excludes this prompt from editing.
        // Only a confirmed terminal can qualify an encoder for automatic use.
        if (input.name === "negative") roles.add("negative");
        if (!terminal || node.mode === 4) continue;
        if (input.name === "positive") roles.add("positive");
        if (nodeType(node) === "BasicGuider" && input.name === "conditioning") roles.add("positive");
    }
    if (roles.size > 1) return "mixed";
    return roles.values().next().value ?? "unknown";
}

export function promptTargets(graph, source) {
    if (!graph || !source) return [];
    const targets = new Map();
    for (const { node } of downstream(graph, source, "CLIP")) {
        const type = nodeType(node);
        if (node.mode === 4 || !(type.startsWith("CLIPTextEncode") || type === "CivitAIManagerEmbeddingPrompt")) continue;
        const fields = (node.widgets ?? []).filter(widget => promptFields.has(widget.name));
        const role = polarity(graph, node);
        for (const widget of fields) {
            if (typeof widget.value !== "string" || widget.disabled || widget.options?.readOnly) continue;
            if (node.inputs.some(input => input.link != null &&
                (input.name === widget.name || input.widget?.name === widget.name))) continue;
            const id = String(node.id) + ":" + widget.name;
            const suffix = fields.length > 1 ? " · " + widget.name : "";
            const title = (node.title || type) + " #" + node.id + suffix;
            targets.set(id, { id, title, polarity: role, node, widget });
        }
    }
    return [...targets.values()];
}
