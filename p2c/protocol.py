"""Wire protocol shared by the server and the web client (web/index.html).

The phone sends the *full* pad state every time something changes:

    {"t": "s", "b": <button bitmask>, "lx": -1..1, "ly": -1..1,
     "rx": -1..1, "ry": -1..1, "lt": 0..1, "rt": 0..1}

Stick Y axes are "up is positive" (the web client already flips screen Y).
Button names/bit positions follow the Xbox 360 layout, because that is the
controller we emulate; the web client labels them PlayStation-style by default.
"""

from __future__ import annotations

from dataclasses import dataclass

# Bit i of "b" == BUTTONS[i]. Keep in sync with BTN in web/index.html.
BUTTONS = (
    "a", "b", "x", "y",
    "lb", "rb",
    "back", "start", "guide",
    "ls", "rs",
    "up", "down", "left", "right",
)
BIT = {name: 1 << i for i, name in enumerate(BUTTONS)}
_MASK = (1 << len(BUTTONS)) - 1


@dataclass
class PadState:
    buttons: int = 0
    lx: float = 0.0
    ly: float = 0.0
    rx: float = 0.0
    ry: float = 0.0
    lt: float = 0.0
    rt: float = 0.0

    def pressed(self, name: str) -> bool:
        return bool(self.buttons & BIT[name])


def _num(value, lo: float, hi: float) -> float:
    try:
        f = float(value)
    except (TypeError, ValueError):
        return 0.0
    if f != f:  # NaN
        return 0.0
    return max(lo, min(hi, f))


def parse_state(data: dict) -> PadState:
    """Build a PadState from an untrusted message, clamping everything."""
    try:
        buttons = int(data.get("b", 0)) & _MASK
    except (TypeError, ValueError):
        buttons = 0
    return PadState(
        buttons=buttons,
        lx=_num(data.get("lx"), -1.0, 1.0),
        ly=_num(data.get("ly"), -1.0, 1.0),
        rx=_num(data.get("rx"), -1.0, 1.0),
        ry=_num(data.get("ry"), -1.0, 1.0),
        lt=_num(data.get("lt"), 0.0, 1.0),
        rt=_num(data.get("rt"), 0.0, 1.0),
    )
