"""Infrared command carrying one frame as raw timings."""
from __future__ import annotations

from infrared_protocols.commands import Command


class IrCommand(Command):
    """One frame: signed microseconds, pulse > 0, space < 0."""

    def __init__(self, timings: list[int], modulation: int = 38000) -> None:
        super().__init__(modulation=modulation, repeat_count=0)
        self._timings = timings

    def get_raw_timings(self) -> list[int]:
        return self._timings
