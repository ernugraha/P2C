"""Windows backend: a virtual Xbox 360 controller through ViGEmBus (via vgamepad).

Games and emulators (Dolphin, Steam, ...) see it as a normal XInput pad.
"""

from __future__ import annotations

import vgamepad as vg

from ..protocol import PadState
from .base import Pad, PadError

_X = vg.XUSB_BUTTON
_BUTTONS = {
    "a": _X.XUSB_GAMEPAD_A,
    "b": _X.XUSB_GAMEPAD_B,
    "x": _X.XUSB_GAMEPAD_X,
    "y": _X.XUSB_GAMEPAD_Y,
    "lb": _X.XUSB_GAMEPAD_LEFT_SHOULDER,
    "rb": _X.XUSB_GAMEPAD_RIGHT_SHOULDER,
    "back": _X.XUSB_GAMEPAD_BACK,
    "start": _X.XUSB_GAMEPAD_START,
    "guide": _X.XUSB_GAMEPAD_GUIDE,
    "ls": _X.XUSB_GAMEPAD_LEFT_THUMB,
    "rs": _X.XUSB_GAMEPAD_RIGHT_THUMB,
    "up": _X.XUSB_GAMEPAD_DPAD_UP,
    "down": _X.XUSB_GAMEPAD_DPAD_DOWN,
    "left": _X.XUSB_GAMEPAD_DPAD_LEFT,
    "right": _X.XUSB_GAMEPAD_DPAD_RIGHT,
}


class WindowsPad(Pad):
    def __init__(self, index: int):
        super().__init__(index)
        try:
            self._pad = vg.VX360Gamepad()
        except Exception as exc:  # vgamepad raises its own error types
            raise PadError(
                "Could not create a virtual Xbox 360 controller. Is the ViGEmBus driver "
                "installed? Get it from https://github.com/nefarius/ViGEmBus/releases "
                f"({exc})"
            ) from exc
        self._down: set[str] = set()
        self._rumble_ref = None  # keep the ctypes callback alive

    def update(self, s: PadState) -> None:
        pad = self._pad
        for name, flag in _BUTTONS.items():
            want = s.pressed(name)
            have = name in self._down
            if want and not have:
                pad.press_button(button=flag)
                self._down.add(name)
            elif have and not want:
                pad.release_button(button=flag)
                self._down.discard(name)
        pad.left_joystick_float(x_value_float=s.lx, y_value_float=s.ly)
        pad.right_joystick_float(x_value_float=s.rx, y_value_float=s.ry)
        pad.left_trigger_float(value_float=s.lt)
        pad.right_trigger_float(value_float=s.rt)
        pad.update()

    def set_rumble_callback(self, callback) -> None:
        def _on_rumble(client, target, large_motor, small_motor, led_number, user_data):
            try:
                callback(int(large_motor), int(small_motor))
            except Exception:
                pass

        self._rumble_ref = _on_rumble
        self._pad.register_notification(callback_function=_on_rumble)

    def close(self) -> None:
        pad, self._pad = self._pad, None
        if pad is None:
            return
        try:
            pad.unregister_notification()
        except Exception:
            pass
        try:
            pad.reset()
            pad.update()
        except Exception:
            pass
        del pad  # vgamepad unplugs the virtual controller when it is garbage collected
