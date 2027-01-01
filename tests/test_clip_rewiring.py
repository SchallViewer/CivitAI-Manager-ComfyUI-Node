"""Retarget a running Manager session when users wire up encoders later."""

import json
import os


def test_rewire_updates_positive_candidates_without_reconnecting(graph_page):
    from websockets.sync.client import connect

    route = os.environ["COMFYUI_TEST_URL"].rstrip("/").replace("http", "ws", 1)
    with connect(route + "/civitai-manager/sync?role=manager") as client:
        def prompts():
            packet = json.loads(client.recv(timeout=5))
            while packet["type"] == "status":
                packet = json.loads(client.recv(timeout=5))
            return packet["prompts"]

        assert prompts() == []
        graph_page.evaluate("""() => {
            window.encoder = LiteGraph.createNode("CLIPTextEncode");
            window.sampler = LiteGraph.createNode("KSampler");
            app.graph.add(encoder);
            app.graph.add(sampler);
            stacker.connect(1, encoder, encoder.inputs.findIndex(i => i.name === "clip"));
            encoder.connect(0, sampler, sampler.inputs.findIndex(i => i.name === "positive"));
        }""")
        candidate, = prompts()
        assert candidate["polarity"] == "positive"
        graph_page.evaluate("encoder.disconnectOutput(0)")
        unassigned, = prompts()
        assert unassigned["polarity"] == "unknown" and unassigned["id"] == candidate["id"]
        graph_page.evaluate("""() => {
            encoder.connect(0, sampler, sampler.inputs.findIndex(i => i.name === "negative"));
        }""")
        assert prompts() == []
