"""Linux backend: a virtual Xbox 360-style gamepad through /dev/uinput (via evdev).

It reports the Xbox 360 USB ids (045e:028e), so SDL/Steam/Dolphin pick the
standard mapping automatically.
"""

from __future__ import annotations

from evdev import AbsInfo, UInput
from evdev import ecodes as e
from evdev.uinput import UInputError

from ..protocol import PadState
from .base import Pad, PadError

_KEYS = {
    "a": e.BTN_A,
    "b": e.BTN_B,
    "x": e.BTN_X,
    "y": e.BTN_Y,
    "lb": e.BTN_TL,
    "rb": e.BTN_TR,
    "back": e.BTN_SELECT,
    "start": e.BTN_START,
    "guide": e.BTN_MODE,
    "ls": e.BTN_THUMBL,
    "rs": e.BTN_THUMBR,
}

_STICK = AbsInfo(value=0, min=-32768, max=32767, fuzz=16, flat=128, resolution=0)
_TRIGGER = AbsInfo(value=0, min=0, max=255, fuzz=0, flat=0, resolution=0)
_HAT = AbsInfo(value=0, min=-1, max=1, fuzz=0, flat=0, resolution=0)

_CAPS = {
    e.EV_KEY: list(_KEYS.values()),
    e.EV_ABS: [
        (e.ABS_X, _STICK),
        (e.ABS_Y, _STICK),
        (e.ABS_Z, _TRIGGER),
        (e.ABS_RX, _STICK),
        (e.ABS_RY, _STICK),
        (e.ABS_RZ, _TRIGGER),
        (e.ABS_HAT0X, _HAT),
        (e.ABS_HAT0Y, _HAT),
    ],
}


def _stick(v: float) -> int:
    return int(round(max(-1.0, min(1.0, v)) * 32767))


class LinuxPad(Pad):
    def __init__(self, index: int):
        super().__init__(index)
        try:
            self._ui = UInput(
                _CAPS,
                name=f"P2C Virtual Gamepad {index + 1}",
                vendor=0x045E,
                product=0x028E,
                version=0x0110,
                bustype=e.BUS_USB,
            )
        except (UInputError, OSError) as exc:  # missing module, or no permission
            raise PadError(
                "Cannot open /dev/uinput. Run 'sudo modprobe uinput' and give your user "
                "access (see 'Linux setup' in the README, or run with sudo to test). "
                f"({exc})"
            ) from exc
        self._last: dict[tuple[int, int], int] = {}

    def _put(self, etype: int, code: int, value: int) -> None:
        if self._last.get((etype, code)) != value:
            self._last[(etype, code)] = value
            self._ui.write(etype, code, value)

    def update(self, s: PadState) -> None:
        for name, code in _KEYS.items():
            self._put(e.EV_KEY, code, int(s.pressed(name)))
        self._put(e.EV_ABS, e.ABS_HAT0X, int(s.pressed("right")) - int(s.pressed("left")))
        self._put(e.EV_ABS, e.ABS_HAT0Y, int(s.pressed("down")) - int(s.pressed("up")))
        self._put(e.EV_ABS, e.ABS_X, _stick(s.lx))
        self._put(e.EV_ABS, e.ABS_Y, _stick(-s.ly))  # evdev: down is positive
        self._put(e.EV_ABS, e.ABS_RX, _stick(s.rx))
        self._put(e.EV_ABS, e.ABS_RY, _stick(-s.ry))
        self._put(e.EV_ABS, e.ABS_Z, int(round(s.lt * 255)))
        self._put(e.EV_ABS, e.ABS_RZ, int(round(s.rt * 255)))
        self._ui.syn()

    def close(self) -> None:
        ui, self._ui = self._ui, None
        if ui is not None:
            try:
                ui.close()
            except Exception:
                pass
