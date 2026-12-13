"""Bowed answers to a piano solo. One melodic line per desk, in sounding pitch."""

from bisect import bisect_left
from dataclasses import dataclass, field
from math import pi, sin

from .instruments import RANGES
from .model import Event
from .techniques import nearest, place


@dataclass
class Strings:
    line: list
    out: list = field(default_factory=list)

    def __post_init__(self):
        self.times = [e.beat for e in self.line]
        self.last = {}

    def span(self, h, pulse, level, end):
        self.h = h
        self.p = pulse
        self.gain = level
        self.n = (min(h.start + h.length, end) - h.start) / pulse
        a = max(0, bisect_left(self.times, h.start) - 1)
        self.melody = self.line[a : bisect_left(self.times, h.start + h.length)]

    def play(self, desk, t, target, length, vol, *, shape="swell", singing=False):
        """Follow the closest chord inversion, keeping the piano's long notes exposed."""
        d = min(length, self.n - t) * self.p
        if d < 0.24:
            return
        beat = self.h.start + t * self.p
        index = self.last.get(desk)
        prev = self.out[index] if index is not None else None
        if desk == "basses":
            key = place(nearest(self.h.bass, 33), *RANGES[desk])
        else:
            exposed = [
                e.key
                for e in self.melody
                if e.beat < beat + d and e.beat + e.dur > beat and e.dur >= 0.75 * self.p
            ]

            def cost(k):
                jump = abs(k - prev.key) if prev and beat - prev.beat - prev.dur <= 0.6 else 0
                clash = max(
                    (3 if abs(k - v) == 1 else 1.7 if k == v else 0 for v in exposed), default=0
                )
                # Avoid planting the second violins under an identical sustained first.
                unison = 0
                if desk == "firsts" and "seconds" in self.last:
                    second = self.out[self.last["seconds"]]
                    if (
                        second.key == k
                        and second.beat < beat + d
                        and second.beat + second.dur > beat
                    ):
                        unison = 3.9
                return abs(k - target) + 0.16 * jump + 0.41 * max(0, jump - 7) + clash + unison

            key = min(self.h.tones(*RANGES[desk]), key=cost)
        # Hold an inner common tone over the bar line; breathe between phrases.
        if (
            prev
            and key == prev.key
            and abs(prev.beat + prev.dur - beat) < 0.065
            and prev.dur + d <= 5.75
            and prev.shape == shape
            and not singing
        ):
            e = prev._replace(dur=beat + d - prev.beat, vol=max(prev.vol, vol * self.gain))
            self.out[index] = e
        else:
            e = Event(
                desk,
                beat,
                key,
                d,
                vol * self.gain,
                "sing" if singing else "air",
                shape,
                "counter" if singing else "accomp",
                0.009 if singing else 0.016,
            )
            self.last[desk] = len(self.out)
            self.out.append(e)

    def answer(self, desk, targets, vol, start=0, soft=False):
        """Two or three strokes in the broad beat, leaning into the middle note."""
        n = self.n - start
        count = min(len(targets), max(1, int(n * self.p / 0.78)))
        offsets = (0,) if count == 1 else (0, 0.5) if count == 2 else (0, 0.375, 0.75)
        if count == 2 and len(targets) == 3:
            targets = (targets[0], targets[-1])
        for i, (a, b, k) in enumerate(zip(offsets, (*offsets[1:], 1), targets)):
            end = i == count - 1
            shape = "fall" if end and soft else "arc"
            self.play(
                desk,
                start + a * n,
                k,
                (b - a) * n - (0.16 if end and soft else 0.032),
                vol * (0.88 if not i else 0.83 if end else 1),
                shape=shape,
                singing=True,
            )

    def verse(self, pos, repeat, bars):
        """The cellist enters after the piano's first complete phrase."""
        start = min(4, bars // 2)
        if pos < start:
            if pos == start - 1 and bars >= 6 and not repeat:
                self.play(
                    "cellosolo",
                    self.n * 0.625,
                    48,
                    self.n * 0.36,
                    0.298,
                    shape="rise",
                    singing=True,
                )
            return
        j = (pos - start) % 4
        if repeat:
            if j in (0, 2):
                self.answer(
                    "solo", (74, 70, 67) if j == 0 else (67, 72, 75), 0.286, self.n * 0.27, True
                )
            elif j == 3:
                self.play("altos", 0, 57, self.n, 0.219, shape="rise")
        else:
            arch = ((51, 55, 58), (57, 53), (48, 51, 55), (56, 51, 48))[j]
            self.answer("cellosolo", arch, 0.397 if j != 3 else 0.331, soft=j == 3)

    def climb(self, pos, left, progress, pickup):
        if left == 1:
            if pickup < self.n:
                self.play(
                    "cellosolo", pickup, 49, self.n - pickup, 0.321, shape="rise", singing=True
                )
                self.play("altos", pickup, 56, self.n - pickup, 0.211, shape="rise")
                self.play("firsts", max(pickup, self.n * 0.5), 68, self.n, 0.234, shape="rise")
        elif left == 2:
            if self.h.bass == self.h.pcs[0]:
                self.play("cellosolo", 0, 50, self.n * 0.66, 0.178, shape="dissolve", singing=True)
        else:
            arc = sin(pi * progress)
            self.play(
                "altos",
                0,
                52 + 9 * arc,
                self.n,
                0.16 + 0.048 * arc,
                shape="rise" if pos < 3 else "swell",
            )
            if pos:
                self.play("seconds", 0, 61 + 9 * progress, self.n * 0.95, 0.175 + 0.054 * arc)
            if left > 3 and progress >= 0.38:
                self.play(
                    "firsts",
                    self.n * 0.29,
                    66 + 12 * progress,
                    self.n,
                    0.19 + 0.07 * arc,
                    shape="rise",
                )
            if not pos % 2 or left <= 4:
                arch = ((48, 55), (53, 51, 48), (44, 48, 51), (50, 53))[pos % 4]
                self.answer("cellosolo", arch, 0.361 if left > 3 else 0.276, soft=left == 3)

    def refrain(self, pos, response, reprise, finale, pickup):
        """A low cantilena and high answering line frame the keyboard, then converge."""
        n = self.n
        j = pos % 8
        bass = nearest(self.h.bass, 43)
        if finale or j in (0, 2, 4, 6) or (reprise and j == 7):
            self.play(
                "basses",
                0,
                0,
                n * (0.86 if finale else 0.55),
                0.298 if finale else 0.218,
                shape="fall",
            )
        if finale or reprise or j not in (3, 5):
            self.play(
                "celli",
                0,
                bass,
                n * (0.96 if reprise or finale else 0.79),
                0.283 if finale else 0.227,
            )
        if finale and n > 3:
            self.answer("cellosolo", (52, 58, 61) if j % 2 == 0 else (60, 55, 51), 0.433)
        elif not response and not finale:
            line = (
                (51, 58, 60),
                (58, 53, 50),
                (48, 51, 55),
                (55, 53, 50),
                (44, 48, 53),
                (55, 58, 55),
                (56, 57),
                (58, 53),
            )[j]
            self.answer("cellosolo", line, 0.453 if not reprise else 0.395, soft=j % 4 == 3)
        self.play(
            "altos", 0, (58, 62, 63, 58, 60, 58, 62, 60)[j], n, 0.217 if not finale else 0.262
        )
        if response or reprise or finale or j >= 3:
            delay = 0 if finale or j % 2 == 0 else 0.31 * n
            self.play(
                "seconds",
                delay,
                (63, 65, 67, 65, 63, 67, 68, 65)[j],
                n - delay,
                0.216 if not finale else 0.284,
                shape="rise" if j in (3, 7) else "swell",
            )
        # The second violin section can sustain while the first changes bow.
        ceiling = 9 if finale else 5 if reprise else 0
        high = (67, 65, 67, 70, 75, 70, 68, 70)[j] + ceiling
        if j % 4 in (2, 3) or finale:
            self.answer(
                "firsts", (high, high + (4 if j % 4 == 2 else -3)), 0.315 if finale else 0.274
            )
        else:
            self.play("firsts", 0, high, n - 0.035, 0.285 if not response else 0.236)
        # A pickup takes the soloist's place even when a shortened refrain
        # would otherwise put two independent lines on the same instrument.
        if pickup is not None:
            self.answer("solo", (70, 74, 77), 0.477, pickup)
        elif response or finale or (reprise and j in (0, 4)):
            rise = (
                (79, 82, 87),
                (86, 82, 77),
                (75, 79, 84),
                (82, 79, 77),
                (80, 77, 75),
                (74, 70, 67),
                (68, 72, 77),
                (77, 74, 70),
            )[j]
            if finale:
                rise = tuple(min(89, k + 5) for k in rise)
            if j % 4 != 3 or finale:
                self.answer(
                    "solo",
                    rise,
                    0.548 if response else 0.431 if not finale else 0.365,
                    0.33 * n if j % 2 == 0 else 0,
                    soft=j % 4 == 2,
                )

    def bridge(self, pos, following):
        """A low keyboard phrase invites the violin; the high phrase invites the cello."""
        split = 2 if following and self.n >= 3 else 1
        span = self.n / split
        for i in range(split):
            start = self.h.start + i * span * self.p
            notes = [
                e.key
                for e in self.melody
                if e.beat < start + span * self.p and e.beat + e.dur > start
            ]
            violin = sum(notes) / len(notes) < 62 if notes else pos % 2
            target = (71, 76) if violin else (55, 49)
            if pos % 2:
                target = target[::-1]
            offset = span * (0.12 if following else 0.35)
            self.play(
                "solo" if violin else "cellosolo",
                i * span + offset,
                target[0],
                span * 0.68 - offset,
                0.416 if violin else 0.462,
                shape="arc",
                singing=True,
            )
            self.play(
                "solo" if violin else "cellosolo",
                i * span + span * 0.68,
                target[1],
                span * 0.301,
                0.368 if violin else 0.413,
                shape="fall",
                singing=True,
            )
        if following:
            self.play("altos", 0, 57 + pos % 4, self.n * 0.94, 0.189)
            if pos >= 4:
                self.play("seconds", 0, 65 + pos % 3, self.n, 0.19, shape="rise")

    def close(self, pos, progress):
        desk = "cellosolo" if pos % 4 < 2 else "solo"
        theme = ((51, 58), (58, 53), (67, 72, 75), (72, 70, 67))[pos % 4]
        self.answer(desk, theme, 0.393 - 0.142 * progress, soft=pos % 2)
        if progress < 0.78:
            self.play("firsts", 0, 72 - pos % 4, self.n, 0.226, shape="fall")
            self.play("altos", 0, 60, self.n, 0.194)
        if progress < 0.5:
            self.play("celli", 0, nearest(self.h.bass, 41), self.n * 0.9, 0.237, shape="dissolve")

    def accompany(self, h, p, section, level, previous, repeat, upcoming, entry):
        """Use the same harmony, phrase boundary and large pulse as the keyboard."""
        kind = section.kind
        if kind in ("intro", "quiet"):
            return
        end = h.start + h.length
        if upcoming in ("quiet", "verse", "intro", "bridge", "coda"):
            end = min(end, entry - 0.27)
        if h.start >= end:
            return
        pos = h.bar - section.first
        size = section.end - section.first
        progress = pos / max(1, size - 1)
        gain = level * (0.95 + 0.076 * sin(pi * (pos % 4) / 3))
        if kind == "chorus":
            gain *= 1.14 if repeat else 1.04
        self.span(h, p, gain, end)
        if self.n < 0.31:
            return
        if kind == "verse":
            self.verse(pos, repeat, size)
        elif kind == "build":
            self.climb(pos, section.end - h.bar, progress, max(0, (entry - h.start) / p))
        elif kind in ("chorus", "finale"):
            pickup = None
            if kind == upcoming == "chorus" and not previous and h.start <= entry < end:
                pickup = (entry - h.start) / p
            self.refrain(pos, previous, repeat, kind == "finale", pickup)
        elif kind == "bridge":
            self.bridge(pos, previous)
        elif kind == "coda":
            self.close(pos, progress)
