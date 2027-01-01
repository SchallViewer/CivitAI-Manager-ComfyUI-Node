"""Test the real ComfyUI route, including admission, target selection and reconnect."""

import json
import os

import pytest


def test_sync_reconnect_and_duplicate_targets(graph_page):
    from websockets.sync.client import connect

    page = graph_page
    page.evaluate("""() => {
        window.other = LiteGraph.createNode("CivitAIManagerLoraStacker");
        app.graph.add(other);
    }""")
    url = os.environ["COMFYUI_TEST_URL"].rstrip("/").replace("http", "ws", 1)
    route = url + "/civitai-manager/sync?role=manager"

    def receive(client):
        return json.loads(client.recv(timeout=5))

    def initial_state(client):
        while True:
            message = receive(client)
            if message["type"] == "state":
                return message
            assert message["type"] == "status"

    with connect(route) as manager:
        ambiguous = initial_state(manager)
        assert ambiguous["loras"] is None and "Choose" in ambiguous["message"]
        with connect(route) as extra:
            assert "already connected" in receive(extra)["message"]
        page.evaluate("stacker.managerStatus.callback()")
        current = receive(manager)
        assert current["loras"] == []
        manager.send(json.dumps(dict(v=1, type="set", id="missing", base=current["rev"],
                                    loras=[dict(name="not-a-model.test", model=1, clip=1, enabled=True)])))
        assert "missing" in receive(manager)["message"]
        assert receive(manager)["loras"] == []
        assert page.evaluate("other.widgets[0].value") == "[]"
    page.wait_for_function("stacker.managerStatus.label.includes('Waiting')")
    with connect(route) as manager:
        restored = initial_state(manager)
        assert restored["rev"] != current["rev"]
        assert restored["loras"] == []
        page.evaluate("app.graph.clear()")
        assert receive(manager)["connected"] is False


@pytest.mark.skipif(not os.getenv("COMFYUI_TEST_URL"), reason="Requires a ComfyUI test server")
def test_foreign_origins_cannot_join_either_role():
    from websockets.exceptions import InvalidStatus
    from websockets.sync.client import connect

    url = os.environ["COMFYUI_TEST_URL"].rstrip("/").replace("http", "ws", 1)
    for role in ("manager", "browser"):
        with pytest.raises(InvalidStatus) as exc:
            connect(url + "/civitai-manager/sync?role=" + role, origin="http://example.invalid")
        assert exc.value.response.status_code == 403
