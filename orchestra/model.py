"""Shared musical clock and concert-pitch performance data. One beat = one quarter."""

import math
from dataclasses import dataclass, field
from typing import NamedTuple

import numpy as np


class Event(NamedTuple):
    name: str
    beat: float
    key: int
    dur: float
    vol: float
    style: str = "leg"
    shape: str = "arc"
    role: str = "accomp"
    lag: float = 0


@dataclass(frozen=True)
class Timeline:
    markers: dict[int, str]
    meters: dict[int, tuple[int, int]]
    keys: dict[int, str]
    starts: tuple[float, ...]
    grid: np.ndarray
    seconds: np.ndarray
    tempi: np.ndarray
    duration: float
    lead_in: float = 0.24

    @property
    def bars(self):
        return len(self.starts) - 1

    def bar_beat(self, bar, offset=0):
        i = math.floor(bar)
        if not 1 <= i <= self.bars + 1:
            raise ValueError(f"bar outside score: {bar}")
        a = self.starts[i - 1]
        size = (self.starts[i] - a) if i <= self.bars else a - self.starts[-2]
        return a + (bar - i) * size + offset

    def beat_time(self, beat):
        return np.interp(beat, self.grid, self.seconds)

    def bar_time(self, bar, offset=0):
        return self.beat_time(self.bar_beat(bar, offset))

    def bar_at(self, beat):
        return int(np.clip(np.searchsorted(self.starts, beat, side="right"), 1, self.bars))

    def span(self, section):
        starts = {v: k for k, v in self.markers.items()}
        if section not in starts:
            raise ValueError(f"unknown section {section}, expected {list(starts)}")
        first = starts[section]
        last = next((m for m in self.markers if m > first), self.bars + 1)
        return first, last


@dataclass
class Score:
    title: str
    basename: str
    tags: dict
    clock: Timeline
    events: list[Event]
    seed: int = 409
    performance: dict = field(default_factory=dict)
    mix: dict = field(default_factory=dict)
    curves: dict = field(default_factory=dict)
    credit: str = ""
    legacy: bool = False
    cover: bytes = field(default=b"", repr=False)
    recording: dict = field(default_factory=dict)
    harmony: tuple = field(default=(), repr=False)

    @property
    def frames(self):
        from .paths import SR

        return round(SR * self.clock.duration)
