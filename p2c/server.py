"""aiohttp server: serves the web controller and turns WebSocket messages into virtual pads."""

from __future__ import annotations

import asyncio
import json
import logging
import secrets
import socket
import threading
from pathlib import Path

from aiohttp import WSMsgType, web

from .pads import Pad, PadError, load_pad_class
from .protocol import parse_state

log = logging.getLogger("p2c")
WEB_DIR = Path(__file__).parent / "web"


async def _safe_send(ws: web.WebSocketResponse, payload: dict) -> None:
    try:
        await ws.send_json(payload)
    except Exception:
        pass  # client already gone


class P2CServer:
    """Every phone that connects to /ws gets its own virtual gamepad (player 1..max_pads)."""

    def __init__(self, port: int = 8080, host: str = "0.0.0.0", backend: str = "auto",
                 token: str | None = None, max_pads: int = 4):
        self.port = port
        self.host = host
        self.token = token
        self.max_pads = max_pads
        self._pad_cls = load_pad_class(backend)  # raises PadError
        self.pads: dict[int, Pad] = {}
        self._sockets: set[web.WebSocketResponse] = set()
        self._runner: web.AppRunner | None = None

    @property
    def player_count(self) -> int:
        return len(self.pads)

    def probe(self) -> None:
        """Create and drop one pad so driver/permission problems show up at Start."""
        self._pad_cls(0).close()

    # -- lifecycle ----------------------------------------------------------------

    async def start(self) -> None:
        app = web.Application()
        app.router.add_get("/", self._index)
        app.router.add_get("/ws", self._ws)
        self._runner = web.AppRunner(app)
        await self._runner.setup()
        await web.TCPSite(self._runner, self.host, self.port).start()
        self.port = self._runner.addresses[0][1]  # resolves port 0
        log.info("listening on %s:%s", self.host, self.port)

    async def stop(self) -> None:
        for ws in list(self._sockets):
            await ws.close(code=1001, message=b"server stopping")
        if self._runner is not None:
            await self._runner.cleanup()
            self._runner = None

    # -- handlers -----------------------------------------------------------------

    async def _index(self, request: web.Request) -> web.StreamResponse:
        return web.FileResponse(WEB_DIR / "index.html", headers={"Cache-Control": "no-store"})

    def _token_ok(self, given: str) -> bool:
        if not self.token:
            return True
        return secrets.compare_digest(given.encode(), self.token.encode())

    async def _ws(self, request: web.Request) -> web.StreamResponse:
        ws = web.WebSocketResponse(heartbeat=5, max_msg_size=4096)
        await ws.prepare(request)

        sock = request.transport.get_extra_info("socket") if request.transport else None
        if sock is not None:
            try:
                sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            except OSError:
                pass

        # Errors are sent as messages (not HTTP codes) so the phone can show them.
        if not self._token_ok(request.query.get("token", "")):
            await ws.send_json({"t": "error", "msg": "Wrong or missing token. Scan the QR code on the PC again."})
            await ws.close()
            return ws

        slot = next((i for i in range(self.max_pads) if i not in self.pads), None)
        if slot is None:
            await ws.send_json({"t": "error", "msg": f"All {self.max_pads} player slots are in use."})
            await ws.close()
            return ws

        try:
            pad = self._pad_cls(slot)
        except PadError as exc:
            log.error("cannot create pad: %s", exc)
            await ws.send_json({"t": "error", "msg": str(exc)})
            await ws.close()
            return ws

        loop = asyncio.get_running_loop()

        def on_rumble(large: int, small: int) -> None:  # called from a driver thread
            loop.call_soon_threadsafe(
                lambda: asyncio.ensure_future(_safe_send(ws, {"t": "rumble", "l": large, "s": small}))
            )

        try:
            pad.set_rumble_callback(on_rumble)
        except Exception as exc:
            log.debug("rumble not available: %s", exc)

        self.pads[slot] = pad
        self._sockets.add(ws)
        log.info("player %d connected from %s", slot + 1, request.remote)
        await ws.send_json({"t": "hello", "player": slot + 1})

        try:
            async for msg in ws:
                if msg.type != WSMsgType.TEXT:
                    continue
                try:
                    data = json.loads(msg.data)
                except ValueError:
                    continue
                if not isinstance(data, dict):
                    continue
                kind = data.get("t")
                if kind == "s":
                    pad.update(parse_state(data))
                elif kind == "ping":
                    await ws.send_json({"t": "pong", "ts": data.get("ts")})
        except Exception:
            log.exception("player %d: error while handling input", slot + 1)
        finally:
            self.pads.pop(slot, None)
            self._sockets.discard(ws)
            try:
                pad.close()
            except Exception:
                log.exception("closing pad %d failed", slot + 1)
            log.info("player %d disconnected", slot + 1)
        return ws


class ServerRunner:
    """Runs a P2CServer on a background thread so the GUI can keep the main thread."""

    def __init__(self, **kwargs):
        self.server = P2CServer(**kwargs)
        self._loop: asyncio.AbstractEventLoop | None = None
        self._thread: threading.Thread | None = None

    def start(self, timeout: float = 10.0) -> None:
        self.server.probe()  # fail fast with a readable PadError

        ready = threading.Event()
        errors: list[BaseException] = []

        def run() -> None:
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            self._loop = loop
            try:
                loop.run_until_complete(self.server.start())
            except BaseException as exc:  # noqa: BLE001 - reported to the caller
                errors.append(exc)
                ready.set()
                loop.close()
                return
            ready.set()
            loop.run_forever()
            loop.run_until_complete(self.server.stop())
            loop.close()

        self._thread = threading.Thread(target=run, name="p2c-server", daemon=True)
        self._thread.start()
        if not ready.wait(timeout):
            raise RuntimeError("server did not start in time")
        if errors:
            raise errors[0]

    def stop(self) -> None:
        if self._loop is not None and self._thread is not None:
            self._loop.call_soon_threadsafe(self._loop.stop)
            self._thread.join(timeout=5)
        self._loop = self._thread = None
