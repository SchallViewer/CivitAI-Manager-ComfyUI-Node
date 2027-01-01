"""Checkpoint combo callbacks must publish edits even without a graphChanged event."""

import json
import os


def test_checkpoint_sync_and_stale_write(graph_page):
    from websockets.sync.client import connect

    page = graph_page
    names = page.evaluate("""() => {
        window.loader = LiteGraph.createNode("CivitAIManagerCheckpointLoader");
        loader.pos = [90, 200];
        app.graph.add(loader);
        loader.connect(0, stacker, 0);
        loader.connect(1, stacker, 1);
        window.combo = loader.widgets.find(w => w.name === "ckpt_name");
        return combo.options.values.slice(0, 2);
    }""")
    assert len(names) == 2, "Provide two test checkpoint filenames on the disposable server"
    url = os.environ["COMFYUI_TEST_URL"].rstrip("/").replace("http", "ws", 1)
    with connect(url + "/civitai-manager/sync?role=manager") as manager:
        def receive(kind):
            while True:
                event = json.loads(manager.recv(timeout=5))
                if event["type"] == kind:
                    return event
                assert event["type"] == "status", event

        original = receive("state")
        assert original["checkpoint"] == names[0]
        page.evaluate("name => {combo.value = name; combo.callback(name)}", names[1])
        updated = receive("state")
        assert updated["checkpoint"] == names[1]
        request = dict(v=1, type="set", base=original["rev"], id="stale", checkpoint=names[0])
        manager.send(json.dumps(request))
        assert receive("error")["ack"] == "stale"
        current = receive("state")
        assert current["checkpoint"] == names[1]
        request.update(base=current["rev"], id="ok", checkpoint="D:/models/" + names[0])
        manager.send(json.dumps(request))
        result = receive("state")
        assert result["ack"] == "ok"
        assert page.evaluate("combo.value") == names[0]
