"""Two hands at a concert grand. Harmonic pedalling and register follow the phrase."""

from bisect import bisect_left, bisect_right
from collections import Counter
from dataclasses import dataclass, field
from itertools import groupby
from math import ceil, pi, sin

from .concerto import Strings
from .data import fields, number
from .model import Event
from .techniques import nearest, voice


@dataclass
class Keyboard:
    line: list
    out: list = field(default_factory=list)

    def __post_init__(self):
        self.times = [e.beat for e in self.line]

    def span(self, h, pulse, gain):
        self.h = h
        self.p = pulse
        self.gain = gain
        self.n = h.length / pulse
        self.end = h.start + h.length
        self.notes = self.line[bisect_left(self.times, h.start) : bisect_left(self.times, self.end)]
        self.floor = min((e.key for e in self.notes), default=76)

    def play(self, t, k, d, v, lag=0, role="accomp"):
        """Release at the chord change and keep the top line clear of adjacent keys."""
        at = self.h.start + self.p * t
        if t < 0 or t >= self.n - 1e-6 or d <= 0 or not 21 <= k <= 108:
            return
        stop = min(self.end, at + d * self.p)
        prev = max(0, bisect_right(self.times, at) - 1)
        for lead in self.line[prev : bisect_left(self.times, stop)]:
            if lead.beat + lead.dur <= at + 1e-6:
                continue
            if abs(lead.key - k) < 2 or (k > lead.key and role != "counter"):
                if lead.beat - at <= 0.14 * self.p:
                    return
                stop = lead.beat
        if stop - at > 1e-5:
            self.out.append(
                Event("piano", at, k, stop - at, v * self.gain, "key", "fall", role, lag)
            )

    def replies(self, intro, before_lift):
        """Three softly detached replies beneath the exposed upper line."""
        n = self.n
        root = nearest(self.h.bass, 43)
        if self.floor <= root + 3:
            root = max(21, root - 12)
        inner = voice(self.h.pcs, 55 if self.floor >= 64 else 49)
        upper = voice(self.h.pcs, inner + 5)
        fifth = voice(self.h.pcs, root + 7)
        if intro and self.floor < 55:
            self.play(0, root, 2.65, 0.28, -0.009)
            if len(self.notes) < 5 and n >= 3:
                self.play(n * 0.75, inner, 0.53, 0.18, 0.013)
            return
        for j, t in enumerate((0, 1.5, 3) if n >= 3.5 else (0, n * 0.56)):
            if j == 2 and before_lift:
                continue
            self.play(
                t,
                root if j == 0 else fifth,
                0.82 if j == 0 else 0.49,
                (0.425, 0.301, 0.336)[j],
                -0.009,
            )
            self.play(t, inner, 0.48, (0.268, 0.224, 0.258)[j], 0.007)
            if self.floor > 62 and (not intro or j == 1):
                self.play(t, upper, 0.42, 0.167, 0.015)

    def cantabile(self, pattern, moving):
        """A single bass line opens into broken tenths and contrary motion."""
        h, n = self.h, self.n
        root = nearest(h.bass, 41)
        fifth = voice(h.pcs, root + 7)
        inner = voice(h.pcs, 53)
        upper = voice(h.pcs, 60)
        self.play(0, root, min(n, 2.15), 0.47, -0.013)
        if n < 1.34:
            self.play(0.035, fifth, n * 0.78, 0.28)
            return
        if moving:
            self.play(0, root + 12, 1.26, 0.304)
        figures = (
            ((0.5, fifth), (1.5, inner), (1.5, upper), (3, fifth), (3, inner)),
            ((0.5, fifth), (1, inner), (1.5, upper), (2.5, inner), (3, fifth), (3.5, inner)),
            ((1, inner), (1, upper), (2, fifth), (3, upper), (3, inner)),
        )
        for t, k in figures[pattern]:
            self.play(
                t,
                k,
                0.89 if t % 1 else 0.67,
                0.286 if k == inner else 0.248,
                0.01 if k == upper else 0,
            )
        if moving and n > 2:
            self.play(2, root + 12, 1.3, 0.35, -0.008)
            self.play(2.5, inner, 0.84, 0.29)
        if n > 2 and (not self.notes or self.notes[-1].beat + 1.45 * self.p < self.end) and pattern:
            for j, k in enumerate(h.tones(60, 77)[-3:][::-1]):
                self.play(n - 1.5 + j * 0.5, k, 0.48, 0.26, 0.01, "counter")

    def treble(self, weight, pos):
        """Octaves sing on accents. A moving third or sixth links the inner chords."""
        h = self.h
        # Include a held pickup. Its next downbeat is supported without re-striking it.
        lead = self.notes
        i = bisect_left(self.times, h.start)
        if i and self.line[i - 1].beat + self.line[i - 1].dur > h.start + 0.3 * self.p:
            lead = [self.line[i - 1], *lead]
        last = None
        for j, e in enumerate(lead):
            t = max(0, (e.beat - h.start) / self.p)
            k = e.key
            d = (e.beat + e.dur - h.start) / self.p - t
            down = abs(t - round(t)) < 0.01
            accent = t == 0 or d >= 0.93 or (down and (int(t) % 2 == 0 or weight > 0.7))
            if k < 54 or d < 0.29 or (not accent and weight < 0.48):
                continue
            if not accent and (j + pos) % 2:
                continue
            # Both the octave and the two inner chord tones fit under a single hand.
            if accent or (weight > 0.87 and d >= 0.42):
                self.play(
                    t,
                    k - 12,
                    min(1.32, d + 0.12),
                    (0.372 + 0.178 * weight) if accent else 0.38,
                    -0.006,
                    "double",
                )
            choices = h.tones(k - 9, k - 3)
            if not choices:
                continue
            target = (
                k - 5 if last is None else max(k - 9, min(k - 3, last + (-2 if pos % 2 else 2)))
            )
            inner = min(choices, key=lambda key: abs(key - target))
            self.play(
                t,
                inner,
                min(1.22, d + 0.17),
                (0.238 + 0.114 * weight) * (1 if accent else 0.81),
                -0.003,
                "counter",
            )
            last = inner
            if weight > 0.67 and (t == 0 or d > 1.25):
                third = next((x for x in choices if abs(x - inner) >= 3), None)
                if third is not None:
                    self.play(t, third, min(1.34, d + 0.18), 0.258, -0.009)

    def bass(self, weight, pattern, pos, fast):
        """Octave landings alternate with low-to-high waves and syncopated chords."""
        h, n = self.h, self.n
        root = nearest(h.bass, 34 if weight < 0.7 else 31)
        fifth = voice(h.pcs, root + 7)
        third = voice(h.pcs, root + 16)
        tenth = voice(h.pcs, root + 19)
        top = voice(h.pcs, root + 24)
        power = 0.48 + 0.17 * weight
        self.play(0, root, min(n, 2.23), power, -0.018)
        self.play(0, root + 12, min(n, 1.53), 0.83 * power, -0.009)
        if n < 1.3:
            if n > 0.87 and not fast:
                self.play(n * 0.53, third, 0.67, 0.335)
            return
        # Compound time splits the dotted beat into threes. Fast meters keep
        # wider jumps on eighths, saving the sixteenths for a short flourish.
        compound = self.p == 1.5
        run = not fast and (pattern == 1 or (weight > 0.78 and pos % 4 != 2))
        div = (6 if run else 3) if compound else (4 if run else 2)
        course = (
            (root, fifth, third, tenth, root + 12, third, top, tenth),
            (root, fifth, root + 12, third, tenth, top, tenth, third),
            (root, third, tenth, third, root + 12, fifth, root + 12, third),
        )[pattern]
        for j in range(1, ceil(n * div - 1e-7)):
            t = j / div
            if j == 1 and div >= 4:
                continue
            if j == 2 * div and n >= 3.5:
                k = root + 12 if (pos + pattern) % 2 else root
                self.play(t, k, 1.51, power * 0.89, -0.014)
                self.play(
                    t,
                    k + 12 if k == root else k + 7 if (k + 7) % 12 in h.pcs else third,
                    0.97,
                    0.389,
                    -0.005,
                )
                continue
            i = j % len(course)
            if i == 0:
                i = 4
            if div >= 4 and j > 2 * div:
                # Turn back down through an inversion in the second half.
                key = (root + 12, third, tenth, top, tenth, third, root + 12, fifth)[i]
            else:
                key = course[i]
            if div <= 3 and i in (3, 6):
                self.play(t, voice(h.pcs, key + 5), 0.59, 0.269, 0.004)
            if weight < 0.5 and j % 4 == 1 and pos % 2:
                continue
            self.play(
                t,
                key,
                min(1.1, 2.48 / div),
                (0.263 + 0.133 * weight) * (0.86 if j % div else 1.06),
                0.002,
            )

    def flourish(self, weight, fast, up):
        """Let the right hand answer in the space after a sustained melody note."""
        n, h = self.n, self.h
        if n < 1.39:
            return
        starts = [(e.beat - h.start) / self.p for e in self.notes]
        gaps = list(zip([0, *starts], [*starts, n]))
        a, b = max(gaps, key=lambda pair: pair[1] - pair[0])
        a += 0.48 if a in starts else 0.09
        if b - a < 0.88:
            return
        count = min(7, int((b - a) * (3 if fast else 4)))
        if count < 3:
            return
        keys = h.tones(61, 98 if weight > 0.92 else 94 if weight > 0.72 else 89)
        count = min(count, len(keys))
        run = keys[-count:] if up else keys[-count:][::-1]
        step = min(0.34, (b - a) / count)
        for j, k in enumerate(run):
            self.play(
                b - step * (count - j),
                k,
                0.65,
                (0.252 + 0.138 * weight) * (0.85 + 0.28 * sin(pi * j / count)),
                0.003,
                "counter",
            )

    def tutti(self, weight, pattern, pos, fast):
        self.bass(weight, pattern, pos, fast)
        self.treble(weight, pos)
        if (pos % 4 in (1, 3) and weight < 0.94) or (weight >= 0.94 and pos % 4 != 2):
            self.flourish(weight, fast, (pos // 2 + pattern) % 2 == 0)

    def link(self):
        """Keep the pulse through a change of texture. Guide the inner voice toward the entry."""
        h = self.h
        root = nearest(h.bass, 44)
        steps = 3 if self.p == 1.5 else 2
        keys = h.tones(root + 4, root + 17)
        self.play(0, root, 1.55, 0.49, -0.01)
        if not keys:
            return
        start = bisect_left(self.times, h.start)
        last = self.line[start - 1] if start else None
        inner = min(67, last.key) if last else root + 16
        for j in range(1, ceil(self.n * steps - 1e-7)):
            t = j / steps
            at = h.start + self.p * t
            i = bisect_right(self.times, at)
            prev = self.line[i - 1] if i else None
            nxt = self.line[i] if i < len(self.line) else None
            # Fold back by one chord tone, not a leap from the top back to the root.
            size = len(keys) - 1
            index = size - abs((j - 1) % (size * 2) - size) if size else 0
            self.play(t, keys[index], 1.55 / steps, 0.31 if j % steps else 0.37)
            if not prev or not nxt or nxt.beat - at < 0.36 * self.p:
                continue
            gap = nxt.beat - prev.beat - prev.dur
            if 0.72 * self.p <= gap <= 2.5 * self.p and at >= prev.beat + prev.dur - 1e-7:
                target = min(69, nxt.key - 2)
                options = h.tones(max(keys[index] + 2, inner - 5), min(inner + 5, 71))
                if options:
                    inner = min(options, key=lambda k: (abs(k - target), abs(k - inner)))
                    self.play(t, inner, min(1 / steps, (nxt.beat - at) / self.p), 0.375)
            elif abs(nxt.key - prev.key) >= 7 and abs(nxt.beat - at - self.p / steps) < 1e-6:
                low, high = sorted((prev.key, nxt.key))
                tones = h.tones(low + 2, high - 2)
                if tones:
                    mid = min(tones, key=lambda k: abs(2 * k - low - high))
                    self.play(t, mid, 1 / steps, 0.41, role="counter")

    def running(self, fast, descend=False):
        """Turn the arpeggio back against the singer, never through it."""
        bottom = nearest(self.h.bass, 39)
        tones = self.h.tones(bottom + 4, bottom + 24)
        steps = (3 if fast else 6) if self.p == 1.5 else (2 if fast else 4)
        self.play(0, bottom, 1.61, 0.49, -0.013)
        for j in range(1, ceil(self.n * steps - 1e-7)):
            i = (j - 1) % (2 * len(tones) - 2)
            if i >= len(tones):
                i = 2 * len(tones) - 2 - i
            self.play(
                j / steps,
                tones[-i - 1] if descend else tones[i],
                2.45 / steps,
                (0.284 if j % steps else 0.363) * (1 - 0.11 * j / (self.n * steps)),
            )

    def breath(self):
        """The suspended chord resolves inward, leaving time for the next upbeat."""
        root = nearest(self.h.bass, 43)
        for i, k in enumerate((root, voice(self.h.pcs, 54), voice(self.h.pcs, 63))):
            self.play(0, k, self.n * 0.74, 0.33 - 0.05 * i, 0.009 * i)
        if self.n >= 3:
            self.play(self.n / 2, voice(self.h.pcs, 58), 0.57, 0.186)

    def anacrusis(self, bar_start, bar_length, fast):
        """An open octave, a rising left hand and two separated answering chords."""
        root = nearest(self.h.bass, 36)
        start = (self.h.start - bar_start) / self.p
        length = bar_length / self.p
        self.play(0, root, min(1.31, self.n), 0.593, -0.017)
        self.play(0, root + 12, 0.83, 0.47, -0.005)
        if start < 1e-6 and length >= 3 and not fast:
            for j, k in enumerate(self.h.tones(root + 18, root + 33)[:4]):
                self.play(0.5 + 0.25 * j, k, 0.89, 0.282 + 0.036 * j)
        if start + self.n > length / 2:
            middle = max(0, length / 2 - start)
            if middle > 0:
                self.play(middle, root, 0.75, 0.617, -0.014)
                self.play(middle, root + 12, 0.64, 0.451)
            self.treble(0.61, 1)
            if self.n - middle > 1.45:
                self.play(self.n - 1, root + 12, 0.6, 0.54, -0.018)
                self.play(self.n - 1, root + 24, 0.48, 0.38, -0.006)

    def echo(self, motif, duration):
        """Revoice the opening bass ostinato under the long notes of the coda."""
        root = nearest(self.h.bass, 37)
        for j, e in enumerate(motif):
            t = e.beat / duration * self.n
            key = root + 12 if e.key == motif[0].key else voice(self.h.pcs, e.key - 2)
            self.play(t, key, 0.73, 0.361 if j % 2 else 0.402, 0.007)
            if j in (0, len(motif) // 2):
                self.play(t, root, 1.35, 0.518, -0.012)
        self.treble(0.64, 0)


def recital(song, choices, line, pulse, entries, with_strings):
    """Stage the first statement, its answer and the reprise as distinct gestures."""
    keys = Keyboard(line)
    strings = Strings(line) if with_strings else None
    clock = song.clock
    chords = {h.bar: [] for h in song.harmony}
    for h in song.harmony:
        chords[h.bar].append(h)
    motif = [e for e in line if e.beat < clock.starts[1]]
    recall = (
        song.sections[0].kind == "intro"
        and len(motif) >= 4
        and motif[0].key < 55
        and motif[0].key == motif[2].key
    )
    turns = Counter()
    for ix, (s, row) in enumerate(zip(song.sections, choices)):
        kind = s.kind
        prior = song.sections[ix - 1].kind if ix else None
        repeat = turns[kind]
        if kind != "chorus" or prior != "chorus":
            turns[kind] += 1
        answer = kind == "chorus" and prior == "chorus"
        reprise = kind == "chorus" and turns[kind] > 1
        upcoming = song.sections[ix + 1].kind if ix + 1 < len(song.sections) else None
        boundary = entries[ix + 1] if upcoming else clock.starts[-1]
        for bar in range(s.first, s.end):
            pos, left = bar - s.first, s.end - bar
            progress = pos / max(1, s.end - s.first - 1)
            p = pulse(clock, bar)
            origin = clock.bar_beat(bar)
            length = clock.bar_beat(bar + 1) - origin
            fast = clock.tempi[round(origin * 4)] / p > 149
            pattern = (repeat + pos // 2 + row["variant"]) % 3
            opening = kind == "verse" and not repeat and prior == "intro" and pos < 4
            level = row["intensity"]
            gain = level * (0.96 + 0.107 * sin((pos % 4) * pi / 3) - 0.057 * (pos % 2))
            weight = None
            if kind == "build":
                gain *= 0.827 + 0.255 * progress
                if progress >= 0.43:
                    weight = 0.29 + 0.23 * progress
            elif kind == "chorus":
                # Four-bar arcs. First and third beats bear the weight. Thin
                # alternate bars so that the next call can still bloom.
                accent = (1.21, 1.043, 1.119, 0.992, 1.112, 1.0, 1.173, 1.009)[pos % 8]
                gain = level * accent * (1.078 if reprise else 1) * (0.965 if answer else 1)
                pattern = ((2, 1, 0, 1, 2, 0, 1, 0) if reprise else (1, 0, 1, 2, 1, 0, 1, 2))[
                    pos % 8
                ]
                if answer:
                    pattern = (pattern + 1 + row["variant"] % 2) % 3
                weight = (0.76 if pos % 4 == 3 else 0.887) + (0.044 if reprise else 0)
            elif kind == "finale":
                weight = 1
                gain *= 1.139 + 0.091 * progress
            elif kind == "coda":
                weight = 0.77 if pos < 4 and not repeat else 0.54
                gain *= 1.016 - 0.189 * progress
            elif kind == "bridge" and repeat:
                weight = 0.53 if progress > 0.43 else None
            for h in chords[bar]:
                keys.span(h, p, gain)
                n = keys.n
                last = abs(keys.end - clock.starts[-1]) < 1e-6
                if strings and not last:
                    strings.accompany(
                        h, p, s, level, prior == kind, turns[kind] > 1, upcoming, boundary
                    )
                if last:
                    root = nearest(h.bass, 36)
                    for i, k in enumerate(
                        sorted(
                            {root, root + 12, voice(h.pcs, 54), voice(h.pcs, 62), voice(h.pcs, 69)}
                        )
                    ):
                        keys.play(0.035 * i, k, n, 0.44 if i == 0 else 0.296)
                elif upcoming == "quiet" and left == 1:
                    if h.start < boundary:
                        keys.breath()
                elif kind == "build" and upcoming in ("chorus", "finale") and left <= 2:
                    if left == 2:
                        keys.breath()
                    else:
                        keys.anacrusis(origin, length, fast)
                elif kind in ("intro", "quiet") or keys.floor < 54:
                    keys.replies(kind == "intro", left == 1)
                    if kind == "intro" and upcoming == "verse" and not repeat and left == 1:
                        for e in keys.notes:
                            if e.beat >= boundary and e.key >= 60:
                                keys.play(
                                    (e.beat - h.start) / p,
                                    e.key - 12,
                                    0.44,
                                    0.449,
                                    -0.008,
                                    "double",
                                )
                elif opening:
                    keys.cantabile(pattern, True)
                    keys.treble(0.568, pos)
                elif kind == "build" and pos < 4 and left > 3:
                    keys.link()
                elif kind == "build" and (pos % 4 in (0, 2) or left == 3):
                    keys.running(fast, left == 3)
                elif kind == "coda" and recall and not repeat and pos < 4 and h.length == length:
                    keys.echo(motif, clock.starts[1])
                elif weight is None:
                    keys.cantabile(pattern, kind in ("bridge", "build"))
                elif kind == "chorus":
                    keys.bass(weight, pattern, pos, fast)
                    # The solo violin has the upper answer. Keep the bass in
                    # motion, but leave that register to the bow for a phrase.
                    if with_strings and (answer or (left == 1 and upcoming == "chorus")):
                        keys.treble(0.57 if pos % 4 != 3 else 0.812, pos)
                        if n >= 3.5:
                            keys.play(1.5, voice(h.pcs, 55), 0.64, 0.281, 0.008, "counter")
                        continue
                    keys.treble(weight, pos)
                    if pos % 8 in ((1, 3, 4, 6) if answer else (0, 2, 5)):
                        upward = (pos % 4 != 2) != answer
                        keys.flourish(weight, fast, upward != reprise)
                    elif pos % 2 and n >= 3.5:
                        for t in (1.5, 3.5):
                            keys.play(t, voice(h.pcs, 56), 0.53, 0.302, 0.006, "counter")
                else:
                    keys.tutti(weight, pattern, pos, fast)
                if (
                    upcoming in ("chorus", "finale")
                    and left == 1
                    and n >= 2
                    and kind in ("quiet", "bridge")
                    and h == chords[bar][-1]
                ):
                    # A sweep under the pickup, released just before the arrival.
                    run = h.tones(34, 65)
                    size = min(len(run), 6 if fast else 8)
                    for j, k in enumerate(run[:size]):
                        keys.play(n - 1.5 + 1.5 * j / size, k, 0.67, 0.26 + 0.22 * j / size, 0.003)
    if strings:
        keys.out.extend(strings.out)
    return keys.out


def release_keys(events):
    """Keep each simultaneous hand position within an octave and release before a restrike."""
    result = []
    down = {}
    for at, chord in groupby(events, key=lambda e: round(e.beat, 7)):
        notes = sorted(chord, key=lambda e: e.key)
        # With one bass octave and one treble octave, drop a distant filler
        # rather than assigning a third hand or displacing the melody.
        while len(notes) > 2 and not any(
            notes[j - 1].key - notes[0].key <= 12 and notes[-1].key - notes[j].key <= 12
            for j in range(1, len(notes))
        ):
            notes.remove(min((e for e in notes if e.role != "theme"), key=lambda e: e.vol))
        for e in notes:
            if e.key in down:
                j = down[e.key]
                prev = result[j]
                if prev.beat + prev.dur > e.beat + 1e-7 and prev.role != "theme":
                    length = e.beat - prev.beat
                    result[j] = prev._replace(dur=max(0.6 * length, length - 0.055))
            down[e.key] = len(result)
            result.append(e)
    return result


def validate_phrases(spec, project):
    """Keyboard edits belong to one score, never to a reusable style or an older base."""
    fields(spec, "base passages", "touch", "piano_phrases")
    base = spec["base"]
    if not isinstance(base, str) or len(base) != 16 or set(base) - set("0123456789abcdef"):
        raise ValueError("piano_phrases: invalid base")
    if not isinstance(spec["passages"], list) or not isinstance(spec.get("touch", []), list):
        raise ValueError("piano_phrases: expected lists")
    if base != project.base_id:
        return
    total = project.song.clock.starts[-1]
    onsets = {t for t, _, _ in project.song.melody}
    for row in spec.get("touch", []):
        if not isinstance(row, list) or len(row) != 2:
            raise ValueError("piano_phrases.touch: expected [beat, strength]")
        t = number(row[0], 0, total, "beat")
        if t not in onsets:
            raise ValueError(f"piano_phrases.touch: missing or duplicate melody attack at {t}")
        onsets.remove(t)
        number(row[1], 0.01, 2.6, "strength")
    last = 0
    for passage in spec["passages"]:
        fields(passage, "start end notes", where="piano_phrases")
        start = number(passage["start"], last, total, "start")
        last = number(passage["end"], start, total, "end")
        if start >= last or not isinstance(passage["notes"], list):
            raise ValueError("piano_phrases: expected positive span and list of notes")
        for row in passage["notes"]:
            if not isinstance(row, list) or len(row) not in (4, 5):
                raise ValueError("piano_phrases: expected [beat, key, duration, strength, lag?]")
            t = number(row[0], start, last, "beat")
            if type(row[1]) is not int or not 21 <= row[1] <= 108:
                raise ValueError("piano_phrases: invalid piano key")
            number(row[2], 0.00001, last - t + 1e-8, "duration")
            number(row[3], 0.01, 2.6, "strength")
            if len(row) == 5:
                number(row[4], -0.08, 0.08, "lag")


def apply_phrases(project, events):
    """Replace only the automatic accompaniment. Reject impossible fingerings."""
    spec = project.settings["piano_phrases"]
    if spec["base"] != project.base_id:
        return
    touch = dict(spec.get("touch", []))
    out = []
    for e in events:
        if e.name == "piano":
            if e.role == "theme":
                e = e._replace(vol=touch.get(e.beat, e.vol))
            elif any(p["start"] <= e.beat < p["end"] for p in spec["passages"]):
                continue
        out.append(e)
    for p in spec["passages"]:
        for t, k, d, v, *lag in p["notes"]:
            out.append(Event("piano", t, k, d, v, "key", "fall", "accomp", lag[0] if lag else 0))
    validate_keyboard(out)
    events[:] = out


def validate_keyboard(events):
    """Check authored voicings without silently shortening or dropping a note."""
    keys = sorted((e for e in events if e.name == "piano"), key=lambda e: e.beat)
    down = {}
    for e in keys:
        if down.get(e.key, 0) > e.beat + 1e-7:
            raise ValueError(f"piano_phrases: key {e.key} already held at beat {e.beat}")
        down[e.key] = e.beat + e.dur
    if len(release_keys(keys)) != len(keys):
        raise ValueError("piano_phrases: chord exceeds two hands")
