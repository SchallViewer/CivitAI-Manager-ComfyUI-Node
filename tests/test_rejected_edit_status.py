"""A rejected change is a selection conflict, not a socket failure."""

import json
import os


def test_rejected_write_keeps_connection_status(graph_page):
    from websockets.sync.client import connect

    url = os.environ["COMFYUI_TEST_URL"].rstrip("/").replace("http", "ws", 1)
    with connect(url + "/civitai-manager/sync?role=manager") as client:
        state = json.loads(client.recv(timeout=5))
        while state["type"] == "status":
            state = json.loads(client.recv(timeout=5))
        assert state["type"] == "state"
        client.send(json.dumps(dict(v=1, type="set", id="invalid", base=state["rev"],
                                    loras=[dict(name="test", model="invalid", clip=1, enabled=True)])))
        error = json.loads(client.recv(timeout=5))
        assert error["type"] == "error" and "strengths" in error["message"]
        assert json.loads(client.recv(timeout=5))["loras"] == []
        assert graph_page.evaluate("stacker.managerStatus.label") == "Manager · Connected"
