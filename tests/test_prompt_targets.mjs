import test from "node:test";
import assert from "node:assert/strict";
import { promptTargets } from "../web/prompt_targets.js";

function fixture() {
    const nodes = new Map();
    const links = new Map();
    const graph = { links, getNodeById: id => nodes.get(id) };
    function node(type, fields = []) {
        const item = {
            id: nodes.size + 1, type, inputs: [], outputs: [],
            widgets: fields.map(name => ({ name, value: "" })),
        };
        nodes.set(item.id, item);
        return item;
    }
    function connect(from, to, type, name, outputName = type) {
        const id = links.size;
        let output = from.outputs.find(out => out.name === outputName);
        if (!output) {
            output = { type, name: outputName, links: [] };
            from.outputs.push(output);
        }
        output.links.push(id);
        links.set(id, { target_id: to.id, target_slot: to.inputs.length });
        to.inputs.push({ type, name, link: id });
    }
    function encode(source) {
        const encoder = node("CLIPTextEncode", ["text"]);
        connect(source, encoder, "CLIP", "clip");
        return encoder;
    }
    return { graph, node, connect, encode };
}

test("uses actual terminal inputs, preserving paired conditioning paths", () => {
    const { graph, node, connect, encode } = fixture();
    const source = node("CivitAIManagerLoraStacker");
    const negative = encode(source);
    const positive = encode(source);
    negative.title = "Positive prompt";
    const control = node("ControlNetApplyAdvanced");
    const combine = node("ConditioningCombine");
    const sampler = node("KSampler");
    connect(negative, control, "CONDITIONING", "negative");
    connect(positive, combine, "CONDITIONING", "conditioning_1");
    connect(combine, control, "CONDITIONING", "positive");
    connect(control, sampler, "CONDITIONING", "positive", "positive");
    connect(control, sampler, "CONDITIONING", "negative", "negative");
    const targets = promptTargets(graph, source);
    assert.deepEqual(targets.map(t => t.polarity), ["negative", "positive"]);
    assert.equal(targets[1].widget, positive.widgets[0]);
});

test("traverses only downstream CLIP links, including reroutes, and handles cycles", () => {
    const { graph, node, connect, encode } = fixture();
    const source = node("CivitAIManagerCheckpointLoader");
    const loader = node("LoraLoader");
    const reroute = node("Reroute");
    connect(source, loader, "CLIP", "clip");
    connect(loader, reroute, "CLIP", "input");
    reroute.inputs[0].type = "*";
    const encoder = encode(reroute);
    reroute.outputs[0].type = "*";
    connect(loader, loader, "CLIP", "loop");
    connect(encoder, node("BasicGuider"), "CONDITIONING", "conditioning");
    connect(source, node("CLIPTextEncode", ["text"]), "MODEL", "model");
    encode(node("OtherCheckpoint"));
    const targets = promptTargets(graph, source);
    assert.equal(targets.length, 1);
    assert.equal(targets[0].node, encoder);
    assert.equal(targets[0].polarity, "positive");
    assert.deepEqual(promptTargets(graph, null), []);
});

test("reports shared, disconnected and muted branches without guessing", () => {
    const { graph, node, connect, encode } = fixture();
    const source = node("CivitAIManagerLoraStacker");
    const shared = encode(source);
    const sampler = node("CFGGuider");
    connect(shared, sampler, "CONDITIONING", "positive");
    connect(shared, sampler, "CONDITIONING", "negative");
    const other = encode(source);
    other.title = "Positive prompt";
    const muted = node("KSampler");
    muted.mode = 2;
    connect(other, muted, "CONDITIONING", "positive");
    encode(source).mode = 4;
    assert.deepEqual(promptTargets(graph, source).map(t => t.polarity), ["mixed", "unknown"]);
});

test("an unfinished negative path cannot be offered as an unknown or positive prompt", () => {
    const { graph, node, connect, encode } = fixture();
    const source = node("CivitAIManagerLoraStacker");
    const negative = encode(source);
    const control = node("ControlNetApplyAdvanced");
    connect(negative, control, "CONDITIONING", "negative");
    control.outputs.push({ name: "negative", type: "CONDITIONING", links: null });
    assert.equal(promptTargets(graph, source)[0].polarity, "negative");
    connect(negative, node("KSampler"), "CONDITIONING", "positive");
    assert.equal(promptTargets(graph, source)[0].polarity, "mixed");
});

test("linked text, disabled widgets and presets are not writable prompts", () => {
    const { graph, node, connect, encode } = fixture();
    const source = node("CivitAIManagerLoraStacker");
    const linked = encode(source);
    linked.inputs.push({ name: "text", link: 0 });
    encode(source).widgets[0].disabled = true;
    const variant = node("CLIPTextEncodeSDXL", ["text_g", "text_l", "preset"]);
    connect(source, variant, "CLIP", "clip");
    const targets = promptTargets(graph, source);
    assert.deepEqual(targets.map(t => t.id), [variant.id + ":text_g", variant.id + ":text_l"]);
    assert.notEqual(targets[0].title, targets[1].title);
});
