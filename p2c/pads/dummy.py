"""Backend that does nothing but remember what it was told. Used by the tests."""

from __future__ import annotations

from ..protocol import PadState
from .base import Pad


class DummyPad(Pad):
    instances: list["DummyPad"] = []

    def __init__(self, index: int):
        super().__init__(index)
        self.history: list[PadState] = []
        self.closed = False
        DummyPad.instances.append(self)

    def update(self, state: PadState) -> None:
        self.history.append(state)

    def close(self) -> None:
        self.closed = True
