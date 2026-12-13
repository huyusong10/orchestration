"""Interpret a frozen part in performance space, without changing score events."""

from collections import Counter, defaultdict
from dataclasses import dataclass

import numpy as np
from scipy import signal

from . import continuity, grand, voicing
from .paths import SR


@dataclass
class Stroke:
    voice: voicing.Voice
    velocity: int
    ordinal: int
    again: float
    gain: float
    connected: bool = False
    repeated: bool = False
    arriving: bool = False

    @property
    def pressure(self):
        return self.velocity / 127

    def breath(self, y, slur, duration):
        """Small phrasing envelopes for held voices. The recording supplies vibrato."""
        family = self.voice.family
        if duration < 0.13 or family not in ("wind", "brass", "choir", "bowed"):
            return
        air = family in ("wind", "choir")
        bow = family == "bowed"
        start = (
            (0.95 if slur else 0.87 if air else 0.92)
            if not bow
            else (0.96 if self.ordinal % 2 else 0.92)
        )
        crest = 0.26 if family == "brass" else 0.42 if air else 0.56
        finish = 0.86 if air else 0.94
        n = len(y)
        env = np.interp(np.arange(n), [0, crest * n, 0.79 * n, n], [start, 1.035, 1.0, finish])
        y *= env[:, None]

    def shade(self, y, style):
        """Preserve breath and bow detail. Soft entries change the slope, not the bandwidth."""
        pressure = self.pressure
        # The piano and zithers already vary in timbre at the source.
        amount = 0.65 if self.voice.family in ("piano", "zither") else 2.75
        level = self.voice.edge_db - amount * (1 - pressure) ** 1.25
        if style == "air":
            level -= 1.15
        elif style in ("spic", "pizz", "marc"):
            level += 0.55 * pressure
        g = 10 ** (level / 40)
        w = 2 * np.pi * self.voice.edge_hz / SR
        c = np.cos(w)
        b = np.sqrt(2 * g) * np.sin(w)
        top = g + 1 + (g - 1) * c
        bottom = g + 1 - (g - 1) * c
        num = [g * (top + b), -2 * g * (g - 1 + (g + 1) * c), g * (top - b)]
        den = [bottom + b, 2 * (g - 1 - (g + 1) * c), bottom - b]
        y[:] = signal.lfilter(num, den, y, axis=0)


def wind_links(score):
    """Find neighbors across buses on the shared clock. Never close a written rest."""
    line = [e for e in score.events if e.role == "theme"]
    outgoing, repeats, arriving = set(), set(), set()
    for a, b in zip(line, line[1:]):
        if a.style not in ("sing", "leg") or b.style not in ("sing", "leg"):
            continue
        if not (continuity.wind(a.name) or continuity.wind(b.name)):
            continue
        if abs(a.beat + a.dur - b.beat) > 1e-6:
            continue
        outgoing.add(a)
        if a.name == b.name and a.key == b.key:
            repeats.add(a)
        if a.name != b.name:
            arriving.add(b)
    return outgoing, repeats, arriving


def strokes(score, events):
    """Restrikes depend on the next onset of the same key, not the next orchestral event."""
    if not score.recording:
        return [None] * len(events)
    links, repeats_at, entries = (
        wind_links(score) if any(e.role == "theme" for e in events) else ((), (), ())
    )
    durations = []
    following = {}
    for e in reversed(events):
        key = e.name, e.key
        t = score.clock.beat_time(e.beat)
        durations.append(max(0.0, following.get(key, float("inf")) - t))
        following[key] = t
    repeats = Counter()
    result = []
    for e, again in zip(events, reversed(durations)):
        key = e.name, e.key
        count = repeats[key]
        repeats[key] += 1
        cfg = score.recording
        gain = cfg["players"].get(e.name, {}).get("gain_db", 0.0)
        result.append(
            Stroke(
                voicing.player(e.name, cfg),
                voicing.velocity(e, cfg, count),
                count,
                again,
                10 ** (gain / 20),
                e in links,
                e in repeats_at,
                e in entries,
            )
        )
    return result


class Audit:
    def __init__(self):
        self.players = defaultdict(
            lambda: dict(
                events=0,
                sources=set(),
                velocities=set(),
                layers=Counter(),
                lead_layers=Counter(),
                repeated=0,
                same_take=0,
                max_shift=0,
                wide_shifts=0,
                short_sources=0,
                examples=[],
            )
        )
        self.last = {}

    def observe(self, score, e, stroke, spec, duration, seconds):
        path, root, kind = spec
        row = self.players[e.name]
        ident = (path.name, root)
        row["sources"].add(ident)
        row["events"] += 1
        row["velocities"].add(stroke.velocity)
        if kind == "piano":
            layer = (
                grand.layer(stroke.velocity)
                if path.suffix == ".flac"
                else (2 if "_mf_" in path.name else 1)
            )
            row["layers"][layer] += 1
            if e.role == "theme":
                row["lead_layers"][layer] += 1
        key = (e.name, e.role, e.key)
        if key in self.last and e.beat - self.last[key][0] <= 2:
            row["repeated"] += 1
            row["same_take"] += int(ident == self.last[key][1])
        self.last[key] = e.beat, ident
        shift = abs(e.key - round(root))
        row["max_shift"] = max(row["max_shift"], shift)
        short = seconds + 0.05 < duration and e.style not in (
            "spic",
            "pizz",
            "marc",
            "mute",
            "hit",
            "roll",
            "trem",
        )
        row["short_sources"] += int(short)
        row["wide_shifts"] += int(shift >= 6)
        if (shift >= 6 or short) and len(row["examples"]) < 5:
            row["examples"].append(
                dict(
                    at=round(float(score.clock.beat_time(e.beat)), 3),
                    pitch=e.key,
                    from_key=round(root),
                    short=bool(short),
                )
            )

    def report(self):
        return {
            k: {
                **v,
                "sources": len(v["sources"]),
                "velocities": [min(v["velocities"]), max(v["velocities"])],
            }
            for k, v in self.players.items()
        }


def keyboard(take, envelope, x, at, pre, d, ratio, score, e, stroke, sec):
    """Damp harmony with the pedal. Let exposed high keys ring until the next attack."""
    hold = grand.sustain(score, e, sec, d, stroke.again)
    release = score.performance.get("release", 0.71) / 0.71 * stroke.voice.release
    length = (0.265 + 0.11 * max(0, (e.key - 76) / 24)) * release
    length = max(0.050, min(length, max(0.05, stroke.again - hold + 0.058)))
    rel = min(length * 1.33, d * 0.48 + 0.09)
    y = take(x, at, hold + length + pre, ratio, acoustic=True)
    envelope(y, 0.0014, rel, "plain", False)
    if score.recording["quality"] == "studio":
        y = grand.finish(y, e, stroke.velocity, score, pre, d, hold)
    return y


def sustain(y, seconds, key):
    """Extend a short bowed or blown sample by crossfading whole cycles of its own steady tone."""
    from .paths import SR

    missing = round(seconds * SR) - len(y)
    if missing < 2 or len(y) < SR * 0.21:
        return y
    period = SR / (440 * 2 ** ((key - 69) / 12))
    step = int(round(max(1, round(min(len(y) * 0.34, SR * 0.38) / period)) * period))
    overlap = min(round(SR * 0.067), step // 2)
    if step < 4 or step + overlap > len(y) * 0.85:
        return y
    mid = int(len(y) * 0.72)
    ramp = 0.5 - 0.5 * np.cos(np.linspace(0, np.pi, overlap, dtype="f")[:, None])
    result = np.empty((len(y) + missing, 2), dtype="f")
    result[:mid] = y[:mid]
    end = mid
    while end < mid + missing:
        n = min(step, mid + missing - end)
        result[end - overlap : end] += ramp * (
            y[mid - step - overlap : mid - step] - result[end - overlap : end]
        )
        result[end : end + n] = y[mid - step : mid - step + n]
        end += n
    result[end - overlap : end] += ramp * (y[mid - overlap : mid] - result[end - overlap : end])
    result[end:] = y[mid:]
    return result
