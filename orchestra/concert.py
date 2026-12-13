"""Phrase-level orchestration for a light, large concert orchestra."""

from dataclasses import dataclass
from math import ceil, pi, sin

from .instruments import FIXED, RANGES
from .model import Event
from .song import Harmony, pitch
from .techniques import nearest, place, voice


def scale_at(clock, bar):
    key = next(k for i, k in reversed(clock.keys.items()) if i <= bar)
    minor = key.endswith("m")
    pc = pitch(key.removesuffix("m") + "3") % 12
    return {(pc + k) % 12 for k in ([0, 2, 3, 5, 7, 8, 10] if minor else [0, 2, 4, 5, 7, 9, 11])}


@dataclass
class Phrase:
    h: Harmony
    next_bass: int
    scale: set
    kind: str
    pos: int
    progress: float
    ending: bool
    downbeat: bool
    pulse: float
    variant: int
    intensity: float
    spec: dict
    melody: list
    events: list
    lead: str

    @property
    def beats(self):
        return self.h.length / self.pulse

    @property
    def bass(self):
        return nearest(self.h.bass, 36)

    @property
    def force(self):
        base = {
            "intro": 0.48 + 0.39 * self.progress,
            "verse": 0.29 + 0.16 * self.progress,
            "build": 0.5 + 0.43 * self.progress,
            "bridge": 0.37 + 0.35 * self.progress,
            "chorus": 0.88,
            "finale": 1.0,
            "quiet": 0.12 + 0.23 * self.progress,
            "coda": 0.75 + 0.18 * self.progress,
        }[self.kind]
        return base * (1 - self.spec["intimacy"] * 0.27 * (1 - base))

    def put(self, name, t, key, d, g, style="leg", shape="arc", role="accomp", lag=0):
        """Local time in beats of the meter, including compound meters."""
        if g <= 0.001 or t < 0 or t >= self.beats - 1e-7 or d <= 0:
            return
        lo, hi = RANGES[name]
        if name in FIXED:
            key = FIXED[name]
        else:
            key = place(key, lo, hi)
        self.events.append(
            Event(
                name,
                self.h.start + t * self.pulse,
                key,
                d * self.pulse,
                g * self.intensity,
                style,
                shape,
                role,
                lag,
            )
        )

    def hit(self, name, t, g, d=1.28):
        self.put(name, t, 0, d, g, "hit", "plain", "percussion")

    def towards(self, center):
        return voice(self.h.pcs, center)

    def foundation(self):
        """Bowed floor with independent cello upbeats and a walking low reed."""
        n, x, b = self.beats, self.force, self.bass
        strong = self.pos in (0, 4, 6) and self.downbeat
        w = self.spec["warmth"]
        big = self.spec["grandeur"]
        drive = self.spec["drive"]
        soft = x < 0.48
        if self.kind != "quiet" or self.pos >= 2:
            self.put(
                "basses" if not soft else "bass",
                0,
                b,
                n * (0.75 if strong else 0.61),
                0.17 + 0.18 * w + 0.19 * x,
                "leg",
                "fall" if not strong else "arc",
            )
        if x > 0.56:
            self.put(
                "celli",
                0,
                b + 12,
                n * (0.49 if self.pos % 2 else 0.83),
                0.15 + 0.17 * w,
                "leg",
                "swell",
            )
            if strong:
                self.put("bass", 0, b, 0.78, 0.35 * big, "leg", "fall", lag=-0.009)
            if big * x > 0.62 and (strong or self.pos == 2):
                self.put("tuba", 0, b, n * 0.63, 0.40 * big, "leg", "arc")
                self.put("basstrombone", 0, b + 12, n * 0.45, 0.31 * big, "leg", "fall")
                if self.pos in (0, 6):
                    self.put("contrabassoon", 0, b, n * 0.78, 0.21 * w, "leg", "swell")
        if self.kind == "quiet":
            return
        # Low attacks alternate with the viola. Lift the last half beat every fourth bar.
        pattern = [(0, 0.54), (0.75, 0.34), (1.5, 0.45), (2, 0.35), (2.5, 0.31), (3.5, 0.41)]
        if self.pos % 2:
            pattern = [(0, 0.49), (0.5, 0.29), (1.5, 0.48), (2.5, 0.34), (3, 0.44), (3.5, 0.31)]
        if self.pulse == 1.5:
            pattern = [(0, 0.55), (2 / 3, 0.33), (1, 0.46), (5 / 3, 0.34)]
        if soft:
            pattern = (
                [(0, 0.50), (1.5, 0.35), (2, 0.41), (3.5, 0.38)]
                if self.pulse != 1.5
                else [(0, 0.5), (1, 0.35), (5 / 3, 0.25)]
            )
        for j, (t, v) in enumerate(pattern):
            if j % 2 and drive < 0.45 or (self.ending and t >= n - 0.5):
                continue
            key = place(b, 36, 47) if t in (0, 2) else self.towards(50 if j % 2 else 44)
            self.put(
                "celloshort",
                t,
                key,
                0.37 if soft else 0.31,
                v * (0.66 + 0.43 * drive),
                "pizz" if soft else "spic",
                "fall",
            )
        if self.pos % 4 in (1, 2) or self.kind == "verse":
            self.put(
                "bassoon" if self.pos % 2 else "bassclarinet", 0, b + 12, 0.7, 0.25, "leg", "fall"
            )
            if n > 1.75:
                self.put(
                    "bassoons" if x > 0.55 else "bassoon",
                    n - 1,
                    self.towards(50),
                    0.44,
                    0.27,
                    "leg",
                    "arc",
                    "counter",
                )
                walk = nearest(self.next_bass, b + 12)
                approach = walk + (1 if (walk + 1) % 12 in self.scale else 2)
                self.put("bassclarinet", n - 0.5, approach, 0.43, 0.265, "leg", "rise", "counter")

    def bows(self):
        """Offbeat viola chords and rising or falling broken figures on divided violins."""
        n, x = self.beats, self.force
        a = self.spec["agility"]
        layers = self.spec["polyphony"]
        drive = self.spec["drive"]
        soft = x < 0.48
        if self.kind == "quiet":
            return
        figure = [0, 2, 3, 1, 4, 2, 3, 1, 2, 3, 1, 0, 3, 2, 1, 2]
        tones = self.h.tones(57, 81)
        if (self.pos // 2 + self.variant) % 2:
            tones = tones[::-1]
        steps = 3 if self.pulse == 1.5 else (4 if a > 0.48 and not soft else 2)
        for i in range(ceil(n * steps - 1e-7)):
            t = i / steps
            pulse = i % steps
            if (self.ending and t >= n - 0.52) or (self.pos % 4 == 3 and t >= n - 0.26):
                continue
            up = i % steps == (2 if steps > 2 else 1)
            if up or (not soft and i % (2 * steps) == 0):
                key = self.towards(57 if (i // steps) % 2 else 62)
                self.put(
                    "violashort",
                    t,
                    key,
                    0.36 if soft else 0.26,
                    (0.31 if up else 0.225) * (0.62 + 0.48 * drive),
                    "pizz" if soft else "spic",
                    "fall",
                )
            if soft:
                if up and (self.pos + i // steps) % 4 != 1:
                    self.put(
                        "vlnshort",
                        t,
                        self.towards(70 + 2 * (i // steps % 2)),
                        0.26,
                        0.255,
                        "pizz",
                        "fall",
                    )
                continue
            if (i + 2 * self.pos + self.variant) % 8 in (1, 4) or (
                i % 2 and x < 0.71 and self.pos % 2 == 0
            ):
                continue
            if self.pos % 4 == 2 and t < 1:
                continue
            k = tones[figure[(i + self.pos % 2 * 4) % 16] % len(tones)]
            g = (0.267 + 0.14 * a) * (0.84 if pulse else 1) * (0.85 + 0.18 * sin(pi * t / n))
            self.put("vlnshort", t, k, 0.84 / steps, g, "spic", "fall")
            if up and layers > 0.65 and self.pos in (0, 3, 4, 6):
                self.put("viola", t, self.towards(53), 0.28, 0.26, "spic", "fall")
        if not soft and layers > 0.35:
            # Sustain over the bow changes. The two moving parts take opposite directions.
            self.put("altos", 0, self.towards(58), n * 0.92, 0.13 + 0.145 * x, "air", "arc")
            if self.lead != "seconds":
                self.put(
                    "seconds",
                    0,
                    self.towards([70, 69, 66, 67, 72, 71, 69, 65][self.pos]),
                    n * 0.68,
                    0.21 + 0.12 * x,
                    "leg",
                    "swell",
                )
            if layers > 0.64:
                for j, center in enumerate(
                    ([46, 51, 55], [56, 52, 47], [51, 55, 58], [55, 49, 47])[self.pos % 4]
                ):
                    t = (0, 0.39, 0.72)[j] * n
                    self.put(
                        "cello",
                        t,
                        self.towards(center),
                        n * (0.375, 0.32, 0.26)[j],
                        (0.34 if not j else 0.30) * layers,
                        "sing",
                        "arc",
                        "counter",
                    )
        if x > 0.79 and self.pos in (2, 6) and self.spec["drama"] > 0.55:
            self.put("violin2", n * 0.4, self.towards(73), n * 0.56, 0.22, "trem", "rise")

    def winds(self):
        """A long reed line passes to a shorter one in a gap in the theme."""
        n, x = self.beats, self.force
        palette = self.spec["color"]
        poly = self.spec["polyphony"]
        if self.kind == "quiet" and (self.pos < 3 or self.pos % 2):
            return
        if self.pos % 4 in (0, 2) and poly > 0.42:
            name = (
                ("coranglais", "clarinets", "oboes", "bassclarinet")[self.pos // 2]
                if palette > 0.4
                else "clarinet"
            )
            center = (65, 61, 69, 58)[self.pos // 2]
            self.put(
                name,
                0,
                self.towards(center),
                n * 0.74,
                0.125 + 0.105 * x,
                "air",
                "swell",
                "counter",
            )
        if self.pos % 2 == 1 or x > 0.78 or (self.pos % 4 == 2 and palette > 0.55):
            count = 6 if self.spec["agility"] > 0.73 else 4
            length = min(n, 1.5 if self.pulse != 1.5 else 1.0)
            attacks = [(t - self.h.start) / self.pulse for t, _, _ in self.melody]
            # Prefer the tail of a long note over playing across a new pick-up.
            choices = [n - length, (n - length) * 0.55, 0]
            start = min(
                choices, key=lambda s: sum(s - 0.01 <= t < s + length - 0.04 for t in attacks)
            )
            if (
                sum(start - 0.01 <= t < start + length - 0.04 for t in attacks) > 2
                and self.pos % 2 == 0
            ):
                return
            high = (self.pos + self.variant) % 4 in (1, 2)
            name = "flute" if high else ("clarinet" if self.lead != "clarinet" else "oboe")
            goal = self.towards(81 if high else 71)
            steps = sorted(
                k for k in range(goal - 14, goal + 11) if k % 12 in self.scale or k == goal
            )
            i = steps.index(goal)
            contour = [-5, -3, -2, -1, 0, -2] if high else [3, 2, 0, -1, -2, 0]
            for j, interval in enumerate(contour[-count:]):
                k = steps[max(0, min(i + interval, len(steps) - 1))]
                t = start + j * length / count
                v = (0.235 + 0.10 * x) * (0.82 + 0.23 * sin(j * pi / count))
                self.put(name, t, k, length / count * 0.97, v, "leg", "fall", "counter")
                if high and x > 0.68 and self.spec["brilliance"] > 0.65 and j >= count - 3:
                    self.put(
                        "piccolo",
                        t,
                        k + 12,
                        length / count * 0.9,
                        v * 0.46,
                        "leg",
                        "arc",
                        "counter",
                    )
        if x > 0.57 and poly > 0.57 and self.pos in (1, 3, 5, 7):
            for j, center in enumerate([67, 63, 60]):
                self.put(
                    "coranglais" if self.pos % 4 == 1 else "clarinets",
                    n * (0.05, 0.39, 0.64)[j],
                    self.towards(center),
                    n * (0.33, 0.24, 0.28)[j],
                    0.245 * poly,
                    "sing",
                    "fall",
                    "counter",
                )

    def brass(self):
        """Four horn lines open out around the melody, then give way to a fanfare."""
        n, x = self.beats, self.force
        big = self.spec["grandeur"]
        if x < 0.4 or big < 0.05:
            return
        gain = (0.57 + 0.56 * big) * (0.54 + 0.54 * x)
        lift = self.pos in (0, 4, 6)
        third = nearest(self.h.pcs[1], 60)
        fifth = nearest(self.h.pcs[2], 56)
        root = nearest(self.h.pcs[0], 53)
        self.put("horn2", 0, third, n * (0.75 if lift else 0.62), 0.31 * gain, "leg", "swell")
        if x < 0.56:
            return
        self.put("horn4", 0, root, n * 0.85, 0.25 * gain, "leg", "arc")
        if (x * big > 0.58 or lift) and self.pos % 4 != 3:
            self.put("horn", 0, fifth, n * 0.88, 0.29 * gain, "leg", "fall")
            self.put(
                "horns",
                n * 0.42,
                self.towards(65),
                n * 0.52,
                0.315 * gain,
                "sing",
                "swell",
                "counter",
                0.012,
            )
        if x < 0.68:
            return
        beats = [0, 1.5, 3] if lift else [0.5, 1.75, 2.5]
        if self.pulse == 1.5:
            beats = [0, 4 / 3] if lift else [2 / 3, 5 / 3]
        for j, t in enumerate(beats):
            if t >= n or self.ending and t > n - 0.66:
                continue
            if j == 1 and self.pos == 2:
                continue
            self.put("trombone", t, self.towards(49), 0.41, 0.357 * gain, "marc", "fall")
            if big > 0.6:
                self.put(
                    "trumpet",
                    t,
                    self.towards(65 if j != 1 else 70),
                    0.34,
                    0.316 * gain,
                    "marc",
                    "fall",
                    "counter",
                )
                if j == 0 or self.pos % 2:
                    self.put("horns", t, self.towards(60), 0.45, 0.365 * gain, "marc", "fall")
        if big > 0.68 and self.pos in (1, 3, 5, 6) and n >= 1.45:
            for j, target in enumerate(([62, 67, 70], [72, 68, 65])[self.pos // 4]):
                t = n - 1.5 + (0.0, 0.5, 0.75)[j]
                self.put(
                    "trumpets",
                    t,
                    self.towards(target),
                    (0.37, 0.22, 0.66)[j],
                    gain * (0.225, 0.189, 0.295)[j],
                    "leg",
                    "arc",
                    "counter",
                )
        if self.pos in (0, 2, 4, 6) and big > 0.55:
            self.put(
                "trombones", 0, nearest(self.h.pcs[2], 48), n * 0.55, 0.22 * gain, "leg", "arc"
            )
            if x > 0.9:
                self.put(
                    "trumpets",
                    0,
                    nearest(self.h.pcs[0], 70),
                    n * 0.57,
                    0.235 * gain,
                    "leg",
                    "swell",
                )

    def colors(self):
        """Opposite-side harps and keyboard glints, with tuned metal only at the crest."""
        n, x = self.beats, self.force
        silver = self.spec["brilliance"]
        palette = self.spec["color"]
        row = self.h.tones(48, 84)
        steps = 3 if self.pulse == 1.5 else 2
        for i in range(ceil(n * steps - 1e-7)):
            t = i / steps
            if (i % 4 == 3 and self.pos % 2) or (x > 0.65 and i % 8 in (1, 4)):
                continue
            if self.kind == "quiet" and self.pos < 3 and i % 2:
                continue
            k = row[min(len(row) - 1, [0, 2, 4, 6, 5, 4, 3, 5][i % 8])]
            alt = (i // 2 + self.pos) % 2 and palette > 0.48
            self.put("harp2" if alt else "harp", t, k, 1.03, 0.293 if i == 0 else 0.23, "pluck")
            if i % 4 == 2 and silver > 0.45:
                self.put("celeste", t, k + 12, 0.75, 0.185 * silver, "pluck")
        if self.kind in ("bridge", "verse", "intro"):
            name = "marimba" if self.pos % 4 in (0, 2) else "vibraphone"
            if palette > 0.52:
                for t in [0.5, 1.5, 3] if self.pulse != 1.5 else [1 / 3, 4 / 3]:
                    self.put(name, t, self.towards(65 if t < 1 else 71), 0.59, 0.194, "pluck")
        if x > 0.68 and self.downbeat and self.pos in (0, 4, 6):
            self.put("bells", 0, self.towards(88), 1.4, 0.233 * silver, "pluck")
            if x > 0.87 and self.pos == 0:
                self.put("tubular", 0, nearest(self.h.pcs[0], 68), 2.55, 0.24 * silver, "pluck")
        if (self.pos % 4 == 3 or self.ending) and x > 0.42 and n > 0.85:
            notes = self.h.tones(45, 91)
            duration = min(n, 1.32)
            for i, k in enumerate(notes):
                f = i / len(notes)
                self.put(
                    "harp" if i % 2 == 0 else "harp2",
                    n - duration + duration * f**0.92,
                    k,
                    0.95,
                    (0.245 + 0.124 * f) * silver,
                    "pluck",
                )
            if self.ending:
                self.hit("belltree", n - duration, 0.159 * silver, 2.25)

    def percussion(self):
        """Roll into the arrival. Keep the following beat open for the lead."""
        n, x = self.beats, self.force
        drive = self.spec["drive"]
        drama = self.spec["drama"]
        if self.kind == "quiet":
            return
        if self.downbeat and x > 0.35 and self.pos % 2 == 0:
            self.hit("triangle", 0, 0.146, 1.63)
        if self.downbeat and self.pos % 4 in (0, 2) and x > 0.61:
            self.hit("bassdrum", 0, (0.69 if self.pos % 4 else 1.03) * drama, 1.8)
            if self.pos == 0:
                self.hit("cymbal" if x > 0.9 else "susp", 0, 0.443 * drama, 3.52)
            self.put(
                "timpani",
                0,
                nearest(self.h.pcs[0], 46),
                1.36,
                0.83 * drama,
                "hit",
                "plain",
                "percussion",
            )
        if x > 0.38:
            for t in [1, 2, 3, 3.5] if self.pulse != 1.5 else [1, 5 / 3]:
                if self.pos % 2 and t == 2 or not self.pos % 2 and t == 3.5:
                    continue
                if t == 2 and x > 0.66:
                    self.put(
                        "timpani",
                        t,
                        nearest(self.h.pcs[2], 46),
                        0.83,
                        0.51 * drive,
                        "hit",
                        "plain",
                        "percussion",
                    )
                else:
                    if self.pos in (0, 2, 5, 7):
                        self.hit("tambourine", t, (0.182 if t % 1 == 0 else 0.105) * drive, 0.64)
                    if x > 0.60 and (self.pos in (1, 3, 4, 6) or x > 0.94):
                        self.hit("snare", t, (0.252 if t % 1 == 0 else 0.135) * drive, 0.3)
        if (self.ending or self.pos == 3 and self.downbeat) and x > 0.48:
            dt = min(3.1, n)
            self.put(
                "timproll",
                n - dt,
                nearest(self.h.pcs[0], 45),
                dt,
                0.71 * drama,
                "roll",
                "rise",
                "percussion",
            )
            self.hit("swell", n - dt, 0.42 * drama, dt)
            if x > 0.7 and drive > 0.62:
                for i, v in enumerate([0.12, 0.14, 0.17, 0.25]):
                    self.hit("snare", n - 1 + i * 0.25, v * drive, 0.33)

    def choir(self):
        """A separately switchable vowel chord, with rests between breaths."""
        amount = self.spec["choir"]
        if not amount or self.kind not in ("chorus", "finale", "coda") or self.beats < 1.45:
            return
        if self.pos in (1, 3, 7) and self.kind != "finale":
            return
        for name, pc, target, gain in [
            ("choirlow", self.h.bass, 48, 0.36),
            ("choirlow", self.h.pcs[2], 57, 0.32),
            ("choirhigh", self.h.pcs[1], 69, 0.32),
            ("choirhigh", self.h.pcs[0], 75, 0.32),
        ]:
            self.put(
                name,
                0,
                nearest(pc, target),
                self.beats * 0.91,
                gain * amount,
                "air",
                "arc" if self.pos % 2 else "swell",
            )

    def tune(self):
        """Double a phrase with a contrasting family. Leave breaths between statements."""
        if self.force < 0.62:
            return
        lead = self.lead
        for at, key, dur in self.melody:
            t = (at - self.h.start) / self.pulse
            d = dur / self.pulse
            if lead not in ("firsts", "violin1", "seconds", "violin2"):
                continue
            # Keep the line forward when it overlaps the moving string desks.
            twin = "firsts" if lead != "firsts" else "violin1"
            self.put(
                twin,
                t,
                key,
                d * 0.97,
                0.45 * self.spec["polyphony"],
                "sing",
                "arc",
                "double",
                0.006,
            )
            if self.pos in (0, 1, 4, 5, 6) and self.spec["color"] > 0.6:
                if key >= 60:
                    self.put(
                        "flutes",
                        t,
                        key,
                        d * 0.93,
                        0.303 * self.spec["brilliance"],
                        "sing",
                        "arc",
                        "double",
                        -0.008,
                    )
            if self.pos in (0, 2, 4, 6) and 60 <= key <= 87 and self.spec["grandeur"] > 0.6:
                self.put("viola", t, key - 12, d * 0.92, 0.37, "sing", "arc", "double", 0.011)

    def play(self):
        self.tune()
        self.foundation()
        self.bows()
        self.winds()
        self.brass()
        self.colors()
        self.percussion()
        self.choir()


def play(song, section, choice, spec, events):
    """Compose a section in groups of 2, 4 and 8 bars. Each harmonic change keeps its bar position."""
    clock = song.clock
    start = section.first
    size = section.end - start
    for ix, h in enumerate(song.harmony):
        if not start <= h.bar < section.end:
            continue
        meter, unit = next(v for b, v in reversed(clock.meters.items()) if b <= h.bar)
        pulse = 12 / unit if unit == 8 and meter > 3 and meter % 3 == 0 else 4 / unit
        i = h.bar - start
        pos = i % 8
        last = h.start + h.length
        down = abs(h.start - clock.bar_beat(h.bar)) < 1e-7
        ending = abs(last - clock.bar_beat(section.end)) < 1e-7
        future = song.harmony[min(ix + 1, len(song.harmony) - 1)]
        notes = [m for m in song.melody if h.start <= m[0] < last]
        # Shape phrase accents across bars, independent of how often the chord changes.
        swell = [1.06, 0.895, 1.01, 0.83, 1.075, 0.95, 1.09, 0.86][pos]
        gain = choice["intensity"] * (1 + (swell - 1) * spec["contrast"])
        f = Phrase(
            h,
            future.bass,
            scale_at(clock, h.bar),
            section.kind,
            pos,
            i / max(1, size - 1),
            ending,
            down,
            pulse,
            choice["variant"],
            gain,
            spec,
            notes,
            events,
            choice["lead"],
        )
        if abs(last - clock.starts[-1]) < 1e-7:
            # Resolve on the final chord instead of signalling another entry.
            f.tune()
            f.put("basses", 0, f.bass, f.beats * 0.91, 0.57, "leg", "fall")
            for name, key, v in [
                ("celli", f.bass + 12, 0.37),
                ("altos", f.towards(57), 0.26),
                ("seconds", f.towards(69), 0.27),
                ("horn2", f.towards(61), 0.28),
            ]:
                f.put(name, 0, key, f.beats * 0.93, v, "leg", "fall")
            f.put("harp", 0, f.towards(65), f.beats * 0.68, 0.34, "pluck")
            if f.force > 0.5:
                f.hit("susp", 0, 0.32, 2.5)
                f.hit("bassdrum", 0, 0.77, 1.35)
                f.choir()
        else:
            f.play()
