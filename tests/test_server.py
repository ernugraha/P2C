import asyncio
import unittest

import aiohttp

from p2c.pads.dummy import DummyPad
from p2c.protocol import BIT, parse_state
from p2c.server import P2CServer


async def wait_for(cond, timeout=2.0):
    loop = asyncio.get_running_loop()
    end = loop.time() + timeout
    while not cond():
        if loop.time() > end:
            raise AssertionError("timed out waiting for condition")
        await asyncio.sleep(0.01)


class ProtocolTests(unittest.TestCase):
    def test_clamps_and_ignores_garbage(self):
        s = parse_state({"b": 5, "lx": 2, "ly": -9, "rx": "nope", "ry": float("nan"), "lt": 3, "rt": -1})
        self.assertEqual(s.buttons, BIT["a"] | BIT["x"])
        self.assertEqual((s.lx, s.ly, s.rx, s.ry, s.lt, s.rt), (1.0, -1.0, 0.0, 0.0, 1.0, 0.0))

    def test_unknown_button_bits_are_dropped(self):
        self.assertEqual(parse_state({"b": 1 << 30}).buttons, 0)
        self.assertEqual(parse_state({"b": "x"}).buttons, 0)


class ServerTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        DummyPad.instances.clear()
        self.server = P2CServer(port=0, host="127.0.0.1", backend="dummy", token="secret", max_pads=2)
        await self.server.start()
        self.http = aiohttp.ClientSession()
        self.base = f"http://127.0.0.1:{self.server.port}"
        self._clients = []

    async def asyncTearDown(self):
        for ws in self._clients:
            await ws.close()
        await self.http.close()
        await self.server.stop()

    async def connect(self, token="secret"):
        ws = await self.http.ws_connect(f"{self.base}/ws?token={token}")
        self._clients.append(ws)
        return ws

    async def test_serves_the_controller_page(self):
        async with self.http.get(self.base + "/") as resp:
            self.assertEqual(resp.status, 200)
            self.assertIn("P2C Controller", await resp.text())

    async def test_state_reaches_the_pad_and_pad_closes_on_disconnect(self):
        ws = await self.connect()
        hello = await ws.receive_json()
        self.assertEqual(hello, {"t": "hello", "player": 1})

        await ws.send_json({"t": "s", "b": BIT["a"] | BIT["up"], "lx": 0.5, "ly": -1, "rx": 0, "ry": 0, "lt": 1, "rt": 0})
        pad = DummyPad.instances[-1]
        await wait_for(lambda: pad.history)
        s = pad.history[-1]
        self.assertTrue(s.pressed("a") and s.pressed("up") and not s.pressed("b"))
        self.assertEqual((s.lx, s.ly, s.lt), (0.5, -1.0, 1.0))

        await ws.send_json({"t": "ping", "ts": 123})
        self.assertEqual(await ws.receive_json(), {"t": "pong", "ts": 123})

        await ws.close()
        await wait_for(lambda: pad.closed)
        self.assertEqual(self.server.player_count, 0)

    async def test_wrong_token_is_refused_with_a_message(self):
        ws = await self.connect(token="nope")
        msg = await ws.receive_json()
        self.assertEqual(msg["t"], "error")
        self.assertEqual(DummyPad.instances, [])

    async def test_player_slots(self):
        a, b = await self.connect(), await self.connect()
        self.assertEqual((await a.receive_json())["player"], 1)
        self.assertEqual((await b.receive_json())["player"], 2)

        c = await self.connect()  # server is full (max_pads=2)
        self.assertEqual((await c.receive_json())["t"], "error")

        await a.close()
        await wait_for(lambda: self.server.player_count == 1)
        d = await self.connect()
        self.assertEqual((await d.receive_json())["player"], 1)  # freed slot is reused

    async def test_bad_input_does_not_kill_the_connection(self):
        ws = await self.connect()
        await ws.receive_json()
        await ws.send_str("not json")
        await ws.send_str("[1, 2, 3]")
        await ws.send_json({"t": "s", "b": "zzz", "lx": "??"})
        await ws.send_json({"t": "ping", "ts": 1})
        self.assertEqual((await ws.receive_json())["t"], "pong")


if __name__ == "__main__":
    unittest.main()
