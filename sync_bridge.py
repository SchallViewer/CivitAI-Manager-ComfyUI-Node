"""Same-machine WebSocket relay. Workflow state belongs to the ComfyUI tab."""

import json

from aiohttp import WSMsgType, web


ROUTE = "/civitai-manager/sync"
ALLOWED_TYPES = {"browser": ("state", "error"), "manager": ("set",)}
LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1"}


def _local_request(request, role):
    if request.remote not in LOCAL_HOSTS or request.url.host not in LOCAL_HOSTS:
        return False
    origin = request.headers.get("Origin")
    if role == "manager":
        return not origin
    return origin == f"{request.scheme}://{request.host}"


async def _send(socket, kind, **fields):
    if not socket.closed:
        await socket.send_json({"v": 1, "type": kind, **fields})


class SyncBridge:
    """Pair exactly one Manager with one browser to avoid editing other tabs."""

    def __init__(self):
        self.clients = {}

    async def _status(self):
        connected = len(self.clients) == 2
        for role, client in list(self.clients.items()):
            waiting = "ComfyUI workflow" if role == "manager" else "Manager"
            await _send(client, "status", connected=connected,
                        message="Connected" if connected else f"Waiting for {waiting}")

    async def handle(self, request):
        role = request.query.get("role")
        if role not in ALLOWED_TYPES or not _local_request(request, role):
            raise web.HTTPForbidden(text="Local ComfyUI and Manager clients only.")
        socket = web.WebSocketResponse(heartbeat=20, max_msg_size=1024 * 1024)
        await socket.prepare(request)
        if role in self.clients:
            await _send(socket, "error", message=f"Another {role} is already connected.")
            await socket.close(code=1008)
            return socket

        self.clients[role] = socket
        try:
            await self._status()
            async for frame in socket:
                if frame.type != WSMsgType.TEXT:
                    break
                try:
                    data = json.loads(frame.data)
                except (ValueError, RecursionError):
                    data = None
                if (not isinstance(data, dict) or data.get("v") != 1
                        or data.get("type") not in ALLOWED_TYPES[role]):
                    await _send(socket, "error", message="Invalid sync message. Expected protocol v1.")
                    continue
                peer = self.clients.get("browser" if role == "manager" else "manager")
                if peer and not peer.closed:
                    await peer.send_str(frame.data)
                else:
                    await self._status()
        finally:
            del self.clients[role]
            await self._status()
        return socket
