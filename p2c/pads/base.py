from __future__ import annotations

from ..protocol import PadState


class PadError(RuntimeError):
    """The pad backend cannot be used (missing driver, no permission, ...)."""


class Pad:
    """One virtual gamepad. Created when a phone connects, closed when it leaves."""

    def __init__(self, index: int):
        self.index = index

    def update(self, state: PadState) -> None:
        raise NotImplementedError

    def set_rumble_callback(self, callback) -> None:
        """Optional. callback(large_motor, small_motor), both 0-255."""

    def close(self) -> None:
        """Remove the virtual device (also releases every button)."""
