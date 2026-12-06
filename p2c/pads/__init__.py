"""Virtual gamepad backends: vgamepad/ViGEmBus on Windows, uinput on Linux."""

from __future__ import annotations

import sys

from .base import Pad, PadError

__all__ = ["Pad", "PadError", "default_backend", "load_pad_class"]


def default_backend() -> str:
    if sys.platform == "win32":
        return "windows"
    if sys.platform.startswith("linux"):
        return "linux"
    return "dummy"


def load_pad_class(name: str = "auto") -> type[Pad]:
    if name == "auto":
        name = default_backend()

    try:
        if name == "windows":
            from .windows import WindowsPad as cls
        elif name == "linux":
            from .linux import LinuxPad as cls
        elif name == "dummy":
            from .dummy import DummyPad as cls
        else:
            raise PadError(f"Unknown backend '{name}'")
    except (ImportError, OSError) as exc:
        hint = {
            "windows": "Install it with:  pip install vgamepad   (and install the ViGEmBus driver)",
            "linux": "Install it with:  pip install evdev   (needs Python headers to build)",
        }.get(name, "")
        raise PadError(f"The '{name}' backend could not be loaded ({exc}). {hint}".strip()) from exc

    if name == "dummy" and default_backend() == "dummy":
        # macOS & friends: no real backend, so say it loudly instead of failing silently.
        print("[p2c] No gamepad backend for this OS yet - inputs will be ignored.")
    return cls
