"""Only the connected positive encoder should accept a Manager edit."""

import json
import os


def test_positive_prompt_round_trip_and_stale_text(graph_page):
    from websockets.sync.client import connect

    page = graph_page
    page.evaluate("""() => {
        const add = (type, x, y) => {
            const n = LiteGraph.createNode(type);
            n.pos = [x, y];
            app.graph.add(n);
            return n;
        };
        window.pos = add("CLIPTextEncode", 50, 100);
        window.neg = add("CLIPTextEncode", 50, 390);
        const sampler = add("KSampler", 870, 170);
        for (const [encoder, role] of [[neg, "negative"], [pos, "positive"]]) {
            stacker.connect(1, encoder, encoder.inputs.findIndex(i => i.name === "clip"));
            encoder.connect(0, sampler, sampler.inputs.findIndex(i => i.name === role));
            encoder.widgets[0].value = role;
        }
        app.canvas.setDirty(true, true);
    }""")
    url = os.environ["COMFYUI_TEST_URL"].rstrip("/").replace("http", "ws", 1)
    with connect(url + "/civitai-manager/sync?role=manager") as client:
        def receive():
            return json.loads(client.recv(timeout=5))

        def write(state, text):
            client.send(json.dumps(dict(v=1, type="set", id="trigger", base=state["rev"],
                                        prompt=dict(id=state["prompts"][0]["id"], text=text))))

        state = receive()
        while state["type"] == "status":
            state = receive()
        assert [p["text"] for p in state["prompts"]] == ["positive"]
        assert state["prompts"][0]["polarity"] == "positive"
        write(state, "positive, sunset")
        ack = receive()
        assert ack["ack"] == "trigger"
        assert ack["prompts"][0]["text"] == "positive, sunset"
        assert page.evaluate("neg.widgets[0].value") == "negative"
        page.wait_for_function("pos.widgets[0].inputEl?.value === 'positive, sunset'", timeout=3000)
        page.evaluate("""() => {
            const field = pos.widgets[0].inputEl;
            field.value = "new positive";
            field.dispatchEvent(new Event("input", { bubbles: true }));
        }""")
        edited = receive()
        assert edited["prompts"][0]["text"] == "new positive"
        write(ack, "old prompt")
        assert receive()["type"] == "error"
        assert receive()["prompts"] == edited["prompts"]
        assert page.evaluate("pos.widgets[0].value") == "new positive"


