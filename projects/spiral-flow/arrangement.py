"""Spiral, concert overture. One vocal timeline, with the overture inside the first verse."""

from math import pi, sin

from orchestra.continuity import shape_winds
from orchestra.instruments import FIXED, group
from orchestra.model import Event
from orchestra.techniques import nearest, place, voice

# A pickup belongs to the incoming soloist, even when it crosses a section marker.
# Bar, beat (zero-based), player, octave relative to the untransposed vocal score.
# fmt: off
ENTRIES = (
    (4, 1.5, "violin1", 1), (6, 1.5, "clarinet", 1), (8, 1.5, "oboe", 1),
    (11, 3.5, "cellosolo", 1), (13, 0, "solo", 1), (17, 0, "firsts", 1),
    (21, 1.5, "violin1", 0), (29, 1.5, "horn", 0), (32, 0, "firsts", 0),
    (38, 3, "flute", 0), (39, 1.5, "solo", 0), (41, 1.5, "oboe", 0),
    (43, 1.5, "clarinet", 0), (46, 3.5, "oboe", 0), (47, 3.5, "cellosolo", 0),
    (52, 0, "firsts", 0), (56, 1.5, "firsts", 1), (64, 1.5, "trumpet", 1),
    (67, 0, "violin1", 1), (73, 1, "cellosolo", 0), (76, 1.5, "solo", 0),
    (80, 2, "celli", 0), (81, 2, "oboe", 0), (82, 2, "horn", 0),
    (83, 2, "firsts", 0), (84, 1.5, "celli", 0), (85, 1.5, "violin1", 0),
    (86, 2, "firsts", 1), (88, 1.5, "piano", 1), (91, 0, "flute", 1),
    (93, 0, "solo", 1), (96, 0, "violin1", 1), (105, 0, "horn", 0),
    (109, 0, "firsts", 0), (113, 0, "violin1", 0),
)
# fmt: on
BREAKS = {20: 3.5, 29: 1.5, 37: 1.5, 55: 3.5, 64: 1.5, 72: 2, 87: 3.5, 104: 1.5}
LIGHT = (30, 31, 65, 66, 105, 106)


class Concert:
    def __init__(self, song, events, choices):
        self.song = song
        self.events = events
        self.beat = song.clock.bar_beat
        self.h = {h.bar: h for h in reversed(song.harmony)}
        self.end = {h.bar: h for h in song.harmony}
        self.power = {
            m: row["intensity"]
            for s, row in zip(song.sections, choices, strict=True)
            for m in range(s.first, s.end)
        }

    def put(self, name, m, t, k, d, g, style="leg", shape="arc", role="accomp", lag=0):
        self.events.append(Event(name, self.beat(m, t), k, d, g, style, shape, role, lag))

    def hit(self, name, m, t, v, d=1.32):
        self.put(name, m, t, FIXED[name], d, v, "hit", "plain", "percussion")

    def roll(self, m, t, d, v):
        k = nearest(self.h[m].bass, 45)
        self.put("timproll", m, t, k, d, v, "roll", "rise", "percussion")
        self.hit("swell", m, t, v * 0.51, d)

    def accent(self, m, t, v, *, crash=False):
        h = self.h[m] if t < 2 else self.end[m]
        bass = nearest(h.bass, 36)
        for desk, key, g in [
            ("celloshort", bass + 12, 0.66),
            ("violashort", voice(h.pcs, 57), 0.47),
            ("vlnshort", voice(h.pcs, 70), 0.51),
            ("horns", voice(h.pcs, 62), 0.47),
            ("trumpet", voice(h.pcs, 67), 0.38),
            ("trombone", bass + 12, 0.41),
        ]:
            style = "spic" if desk.endswith("short") else "marc"
            if m == 67 and desk == "trumpet":
                # The solo trumpet is still holding the previous pickup.
                desk, style = "trumpets", "leg"
            self.put(desk, m, t, key, 0.33, g * v, style, "fall")
        if crash:
            self.hit("cymbal", m, t, 0.39 * v, 2.87)
            self.hit("bassdrum", m, t, 1.05 * v, 1.49)
            self.put("timpani", m, t, bass + 12, 1.31, 0.79 * v, "hit", "fall", "percussion")
            self.put("tuba", m, t, bass, 0.82, 0.48 * v, "marc", "fall")

    def sweep(self, m, t, d, g, low=46, high=91, down=False):
        # On the flattened seventh chord use Db and Gb in the sweep.
        scale = (0, 1, 3, 5, 6, 8, 10) if m in (21, 56) else (0, 2, 3, 5, 7, 8, 10)
        keys = [k for k in range(low, high + 1) if k % 12 in scale]
        if down:
            keys.reverse()
        for i, k in enumerate(keys):
            f = i / len(keys)
            self.put(
                "harp" if i % 2 == 0 else "harp2",
                m,
                t + d * f**0.93,
                k,
                1.09,
                g * (0.78 + 0.47 * f),
                "pluck",
            )

    def run(self, m, t, keys, desk, v, twin=None, step=0.25):
        for j, k in enumerate(keys):
            g = v * (0.82 + 0.28 * sin(pi * j / len(keys)))
            a = t + step * j
            self.put(desk, m, a, k, step * 1.01, g, "leg", "fall", "counter", -0.008)
            if twin == "keys":
                self.put(
                    "celeste",
                    m,
                    a,
                    place(k + 12, 67, 96),
                    0.65,
                    0.69 * g,
                    "pluck",
                    "fall",
                    "counter",
                )
            elif twin == "bow":
                self.put("vlnshort", m, a, k, 0.84 * step, 0.95 * g, "spic", "fall", "counter")
            elif twin == "piccolo":
                self.put(
                    "piccolo", m, a, k + 12, 0.97 * step, 0.54 * g, "leg", "arc", "counter", 0.008
                )

    def stage(self):
        # Keep the stage orchestration between written cadenzas. Free up the
        # solo desks, and write the bass attacks and backbeat against the record.
        background = []
        for e in self.events:
            m = self.song.clock.bar_at(e.beat)
            t = e.beat - self.beat(m)
            if (
                e.role in ("theme", "double")
                or m <= 4
                or m in (21, 38, 39, 56)
                or 88 <= m <= 96
                or m >= 112
            ):
                continue
            if m in BREAKS:
                if t >= BREAKS[m] - 0.02:
                    continue
                e = e._replace(dur=min(e.dur, BREAKS[m] - t))
            if e.name in (
                "bassdrum",
                "timproll",
                "timpani",
                "swell",
                "snare",
                "tambourine",
                "cymbal",
                "susp",
                "belltree",
            ):
                continue
            bus = group(e)
            if m in (30, 31) and bus in ("strings", "cello", "short", "wind", "harp"):
                e = e._replace(vol=e.vol * 0.788)
            if m in LIGHT and bus in ("brass", "heavy", "bells", "lowwind"):
                continue
            if e.name == "horn" and m in (29, 82, 83, 107, 108, 109):
                continue
            if e.name == "trumpet" and (m == 64 or (m == 67 and t < 1.5)):
                continue
            if 40 <= m <= 47 or 5 <= m <= 12:
                if e.name in (
                    "oboe",
                    "flute",
                    "clarinet",
                    "harp",
                    "harp2",
                    "celeste",
                    "vibraphone",
                    "marimba",
                ):
                    continue
            if e.role == "counter" and e.name in ("piccolo", "flute", "clarinet", "oboe"):
                continue
            if m in (73, 74, 77, 78, 81, 82, 83, 84, 105, 106) and bus in (
                "strings",
                "brass",
                "mallets",
            ):
                continue
            if 105 <= m < 109 and bus == "harp":
                continue
            if m in LIGHT and e.name == "vlnshort" and t % 1 not in (0, 0.5):
                continue
            if e.role == "counter" and bus == "wind":
                e = e._replace(vol=e.vol * 0.78)
            background.append(e)
        self.events[:] = background

    def melody(self):
        entries = [(self.beat(m, t), desk, 12 * octave) for m, t, desk, octave in ENTRIES]
        weight = {
            "piano": 0.795,
            "oboe": 0.91,
            "horn": 1.12,
            "trumpet": 0.91,
            "solo": 1.04,
            "flute": 1.01,
            "cellosolo": 1.08,
        }
        pickup = {1.5: 0.86, 2: 1.067, 2.5: 0.978, 3: 1.04, 3.5: 0.958}
        previous = None
        for b, k, d in self.song.melody:
            m = self.song.clock.bar_at(b)
            t = b - self.beat(m)
            if b < entries[0][0]:
                # Concert piano carries the original alternating bass and high string.
                i = round(2 * t)
                vol = (0.796, 0.554, 0.544, 0.717, 0.623, 0.538, 0.516, 0.489)[i]
                self.put(
                    "piano",
                    m,
                    t,
                    k,
                    d,
                    vol * (1.23 if m == 1 and i == 0 else 0.917),
                    "key",
                    "arc",
                    "theme",
                )
                if i in (0, 3, 4):
                    self.put(
                        "celeste",
                        m,
                        t,
                        k + 24 if k < 53 else k + 12,
                        0.761,
                        0.194 if i == 3 else 0.112,
                        "pluck",
                        "fall",
                        lag=0.008,
                    )
                self.put("harp", m, t, k, 1.08, vol * 0.948, "pluck", "arc", "double", -0.009)
                if i % 2 or i == 0:
                    self.put("harp2", m, t, k, 1.27, vol * 0.692, "pluck", "arc", "double", 0.013)
                else:
                    self.put("celloshort", m, t, k, 0.37, 0.278, "pizz", "fall")
                continue
            desk, shift = next((p, a) for x, p, a in reversed(entries) if x <= b)
            note = k + shift
            repeated = previous == (note, b, desk)
            previous = note, b + d, desk
            g = 0.951 * self.power[m] ** 0.54 * weight.get(desk, 1)
            g *= 0.899 if repeated else 1.03 if t % 1 == 0 else 0.988
            if m in (4, 6, 8, 39, 41, 43):
                g *= pickup.get(t, 1)
            if desk == "flute" and m >= 91:
                g *= 0.79
            if d < 0.34:
                g *= 0.925
            shape = "fall" if repeated or t >= 3.5 else "arc"
            self.put(desk, m, t, note, d, g, "sing", shape, "theme", -0.007 if repeated else 0)

            def double(name, pitch, gain, art="sing", delay=0.008):
                self.put(name, m, t, pitch, 0.962 * d, gain, art, shape, "double", delay)

            if m == 4:
                double("piano", note, 0.35, "key", -0.008)
                double("celli", k, 0.48, "sing", -0.003)
            if m in (5, 7, 9, 10) and (t % 1 == 0 or repeated):
                double("piano", note - 12, 0.226, "key", -0.011)
            if repeated and d <= 1 and desk != "piano":
                self.put(
                    "celloshort" if note < 55 else "vlnshort",
                    m,
                    t,
                    note,
                    min(0.22, d * 0.56),
                    0.217,
                    "spic",
                    "fall",
                    "double",
                    -0.013,
                )
            if desk in ("violin1", "firsts") and (
                m <= 6 or 21 <= m <= 37 or 56 <= m <= 72 or m >= 96
            ):
                twin = "firsts" if desk == "violin1" else "violin1"
                # Retain the octave crown above the horn's register in the first refrain
                # and the recap; the lower melody can pass to brass without an octave cut.
                upper = k + 12 if 21 <= m <= 37 or m >= 109 else note
                double(twin, upper, 0.82 if upper != note else 0.50 if m < 96 else 0.57)
                double("section", k, 0.453 if m < 96 else 0.512, delay=0.013)
                if note >= 60 and m in (
                    4,
                    5,
                    6,
                    21,
                    22,
                    24,
                    27,
                    34,
                    56,
                    57,
                    58,
                    61,
                    67,
                    70,
                    96,
                    97,
                    99,
                    101,
                    103,
                    109,
                    111,
                    113,
                ):
                    double("flutes", upper, 0.312, delay=-0.009)
                if (d >= 1 or t == 0 or repeated) and m < 113:
                    double("horn2", k, 0.341)
                if m in (26, 28, 34, 61, 63, 68, 71, 97, 98, 101, 103, 109, 111) and (
                    d > 0.51 or t % 1 == 0
                ):
                    double("piccolo", upper + 12, 0.145, "air")
                if m in (
                    5,
                    6,
                    22,
                    23,
                    27,
                    32,
                    57,
                    59,
                    62,
                    67,
                    69,
                    97,
                    99,
                    100,
                    102,
                    104,
                    109,
                    110,
                ) and (repeated or d > 1 or t % 1 == 0):
                    double("piano", k, 0.295, "key", -0.012)
                if 96 <= m <= 112 and (d >= 1 or t % 1 == 0):
                    double("trumpets", k, 0.351)
            elif desk in ("horn", "trumpet"):
                double("violin2", k, 0.49)
                double("flutes" if desk == "horn" else "firsts", k + 12, 0.25 if m < 96 else 0.36)
                if m in (29, 30, 31):
                    double("piano", k, 0.36, "key", -0.013)
                    double("clarinets", k, 0.42)
                if m >= 105:
                    double("celli", k - 12, 0.39)
            elif 6 <= m <= 12:
                if desk == "oboe":
                    double("altos", note, 0.32)
                if repeated:
                    double("piano", note, 0.195, "key", -0.014)
            elif 13 <= m <= 20 or 48 <= m <= 55:
                double("violin2", note, 0.443)
                if m in (17, 18, 19, 20, 52, 53, 54, 55):
                    double("celli" if m < 21 else "violin1", k if m < 21 else k + 12, 0.472)
            elif 39 <= m <= 47 and desk != "cellosolo":
                double("seconds", k, 0.265 if desk != "flute" else 0.392)
            elif 73 <= m <= 87:
                double("altos" if k < 61 else "seconds", k, 0.315 if m < 81 else 0.441)
                if m >= 85 and k >= 63:
                    double("violin2", k + 12, 0.433)
            elif 93 <= m < 96:
                double("violin2", k, 0.314)

    def strings(self, m, t, keys, d, v, shape="swell"):
        for i, (name, pitch) in enumerate(
            zip(("basses", "celli", "altos", "seconds", "violin2"), keys, strict=True)
        ):
            self.put(
                name,
                m,
                t,
                pitch,
                d,
                v * (1.16 if i == 0 else 0.93 if i == 4 else 1),
                "leg",
                shape,
                lag=0.004 * i - 0.006,
            )

    def overture(self):
        # The suspended fourth in the original phrase becomes a two-note answer.
        # Move the resolution from piano to oboe as the bass falls under the two harps.
        for m, root in enumerate((51, 50, 48, 44), 1):
            dur = 3.73 if m < 4 else 1.36
            self.put("basses", m, 0, root - 12, dur, 0.296 if m < 3 else 0.387, "leg", "swell")
            self.put("horn2", m, 0, 58, dur, 0.183 if m < 3 else 0.231, "air", "arc")
            if m > 1:
                self.put("celli", m, 0, root, dur, 0.24 if m < 3 else 0.30, "leg", "rise")
                self.put("altos", m, 0.5, 63, dur - 0.31, 0.212, "leg", "swell")
        for m, t, n, d, g in [
            (1, 1.49, 68, 1.51, 0.322),
            (1, 3, 67, 2.34, 0.376),
            (2, 1.5, 63, 1.85, 0.314),
        ]:
            self.put("piano", m, t, n, d, g, "key", "arc", "counter", 0.009)
            self.put("harp2", m, t, n, 1.41, 0.61 * g, "pluck", "fall", "counter")
        self.run(2, 2.5, [70, 72, 75, 77, 79, 77], "flute", 0.285, "keys")
        for t, k, d in [(0, 68, 1.5), (1.5, 67, 1.5), (3, 70, 1.93)]:
            self.put("oboe", 3, t, k, d, 0.481, "sing", "arc", "counter")
        self.hit("triangle", 3, 0, 0.145)
        self.put("violin2", 3, 0, 70, 3.92, 0.32, "trem", "rise")
        self.run(3, 2, [63, 65, 67, 68, 70, 72, 75, 77], "clarinet", 0.318, "bow")
        self.roll(4, 0, 3.95, 0.795)
        self.sweep(4, 1.23, 2.69, 0.273, 44, 92)
        self.hit("chimes", 4, 1.42, 0.194, 2.08)
        for i, v in enumerate((0.127, 0.172, 0.22, 0.264)):
            self.hit("snare", 4, 3 + i / 4, v, 0.32)
        self.put("basses", 4, 1.5, 32, 2.29, 0.42, "leg", "rise")
        # The first forte carries the verse itself. A woodwind answer clears the tutti.
        self.accent(5, 0, 0.953, crash=True)
        self.hit("gong", 5, 0, 0.16, 3.52)
        self.put("tubular", 5, 0, 63, 2.29, 0.235, "pluck")
        self.strings(5, 0, (39, 51, 58, 63, 70), 3.59, 0.344, "fall")
        for name, k, g in [
            ("horn4", 51, 0.395),
            ("horns", 58, 0.415),
            ("trumpets", 63, 0.303),
            ("trombones", 46, 0.328),
        ]:
            self.put(name, 5, 0, k, 1.34, g, "leg", "fall")
        self.run(5, 0.37, [75, 77, 79, 82, 79, 77], "flute", 0.332, "keys")
        self.run(5, 2.5, [58, 63, 65, 67, 70, 75], "clarinet", 0.336, "bow")
        for i, k in enumerate((63, 67, 70, 75, 70, 67, 63, 58)):
            self.put(
                "harp2" if i % 2 else "harp",
                5,
                i * 0.5,
                k,
                1.05,
                0.338 if i % 2 == 0 else 0.269,
                "pluck",
            )
        for t in (1.5, 2.5, 3):
            self.put("trombone", 5, t, 51, 0.36, 0.355, "marc", "fall")
            self.put("horns", 5, t, 58, 0.31, 0.386, "marc", "fall")
            self.put("celloshort", 5, t, 39, 0.32, 0.47, "spic", "fall")
        self.accent(6, 0, 0.774)
        self.run(6, 0.04, [82, 79, 77, 75, 74, 70], "flute", 0.363, "keys")
        self.put("harp", 6, 0, 50, 1.38, 0.49, "pluck")
        self.put("celli", 6, 0, 50, 1.26, 0.39, "leg", "fall")
        self.put("violin2", 6, 0, 65, 1.29, 0.375, "leg", "fall")

    def verses(self):
        # Keep the circular piano figure as a separate voice under the woodwinds.
        for m in range(6, 13):
            h = self.h[m]
            root = nearest(h.bass, 48)
            for i in range(3 if m == 6 else 0, 8):
                k = root if i % 2 == 0 else voice(h.pcs, 63 if i == 3 else 58)
                self.put(
                    "harp" if i % 2 == 0 else "harp2",
                    m,
                    i * 0.5,
                    k,
                    0.91,
                    0.397 if i % 2 == 0 else 0.334,
                    "pluck",
                )
                if m < 10 or i in (0, 3, 6):
                    self.put("piano", m, i * 0.5, k, 0.62, 0.285 if i % 2 == 0 else 0.218, "key")
            if m >= 7:
                self.put("celli", m, 0, root, 1.48, 0.34, "leg", "fall")
                self.put("viola", m, 1.49, voice(h.pcs, 59), 2.13, 0.246, "air", "swell")
            if m >= 9:
                self.put("seconds", m, 0.47, voice(h.pcs, 70), 2.88, 0.239, "air", "swell")
                for i, t in enumerate((0.75, 1.5) if m == 12 else (0.75, 1.5, 2.75, 3.25)):
                    k = voice(h.pcs, (67, 70, 72, 75)[i])
                    self.put("piano", m, t, k, 0.51, 0.233 if i % 2 else 0.19, "key")
                    if i % 2:
                        self.put("clarinets", m, t, k, 0.274, 0.205, "leg", "fall")
        for m in range(40, 48):
            h = self.h[m]
            root = nearest(h.bass, 36)
            self.put("celli", m, 0, root + 12, 1.32 if m < 44 else 2.94, 0.335, "leg", "swell")
            self.put("harp", m, 0, root + 12, 1.21, 0.496, "pluck")
            self.hit("bassdrum", m, 0, 0.523, 1.08)
            if m >= 44:
                self.put("altos", m, 0.51, voice(h.pcs, 59), 3.16, 0.255, "leg", "swell")
            for j, t in enumerate(
                (0.5, 1.25, 1.5, 2.5, 3.25, 3.5) if m % 2 == 0 else (0.75, 1.5, 2.25, 2.75, 3, 3.5)
            ):
                k = voice(h.pcs, (60, 67, 72, 65, 62, 70)[j])
                self.put(
                    "piano" if j % 3 else "harp2",
                    m,
                    t,
                    k,
                    0.566,
                    0.255 if j % 2 == 0 else 0.229,
                    "key" if j % 3 else "pluck",
                    "fall",
                )
                if j in (1, 3, 4):
                    self.put(
                        "xylo" if m < 44 else "marimba",
                        m,
                        t,
                        k + 12,
                        0.23,
                        0.172 if j == 3 else 0.14,
                        "pluck",
                        "fall",
                    )
                if j in (1, 5):
                    self.put("celloshort", m, t, root + 12, 0.37, 0.377, "pizz", "fall")
                    self.put("bassoon", m, t, voice(h.pcs, 52), 0.36, 0.297, "leg", "fall")
            if m % 2:
                self.hit("sleigh", m, 3, 0.116, 0.63)
                self.hit("triangle", m, 1, 0.095, 0.73)
        for m, t, keys, desk, v, twin in [
            (8, 0.07, [75, 72, 70, 68, 67], "flute", 0.354, "keys"),
            (9, 0.52, [67, 70, 75, 77, 75, 70], "clarinet", 0.317, None),
            (11, 0.62, [63, 67, 70, 72, 75, 77, 79, 82], "flute", 0.349, "bow"),
            (41, 0.08, [70, 74, 72, 70, 65], "clarinet", 0.315, "bow"),
            (43, 0.15, [70, 67, 63, 62, 60], "clarinet", 0.38, "keys"),
            (44, 0.41, [70, 67, 63, 62, 63, 67], "oboe", 0.341, None),
            (46, 1.31, [63, 67, 70, 72, 75, 72, 70, 67], "flute", 0.315, "bow"),
        ]:
            self.run(m, t, keys, desk, v, twin, step=0.266 if m == 43 else 0.25)
        # The cello yields to a single clarinet, not a second rising run.
        for beat, key, dur, gain in (
            (47.5, 65, 0.48, 0.37),
            (48, 63, 0.48, 0.39),
            (48.5, 60, 0.47, 0.313),
            (49, 58, 0.21, 0.206),
        ):
            self.put("clarinet", 12, beat - 44, key, dur, gain, "leg", "fall", "counter")
        self.put("piano", 13, 2.5, 67, 0.49, 0.39, "key", "fall", "counter")
        for m in (12, 47):
            self.roll(m, 2, 1.96, 0.44 if m == 12 else 0.712)
            if m == 47:
                self.sweep(m, 2.78, 1.2, 0.245, 51, 82)
            for i, v in enumerate((0.11, 0.153, 0.24, 0.31)):
                self.hit("snare", m, 3 + i * 0.25, v, 0.31)

    def drive(self):
        # Bass and snare accents reflect the changing pulse of the band arrangement.
        big = {17, 22, 26, 32, 34, 48, 52, 57, 61, 67, 69, 81, 85, 97, 101, 109, 111}
        tails = (29, 37, 64, 72, 104)
        for m in range(13, 112):
            if m in (21, 56) or 38 <= m <= 47 or 88 <= m <= 96:
                continue
            build = m <= 20 or 48 <= m <= 55
            first_half = m <= 16 or 48 <= m <= 51 or 73 <= m <= 80
            g = 0.80 if first_half or m in LIGHT else 0.954 if build or m < 57 else 1.034
            if m in big:
                self.accent(m, 0, (1.10 if m in (22, 57, 97, 109) else 0.854), crash=True)
            else:
                self.hit("bassdrum", m, 0, 0.71 * g, 1.05)
            if m in tails:
                continue
            if m in (20, 55, 87):
                pulse = (1, 2, 3)
            elif (build and m <= 19) or 73 <= m <= 80:
                pulse = (0.5, 2, 2.5)
            elif build:
                pulse = (1, 2, 3) if m % 2 == 0 else (0.5, 1, 2, 2.5, 3)
            else:
                pulse = (0.5, 2.5) if m not in (97, 99, 101, 103) else (0.5, 2, 3.5)
            for t in pulse:
                h = self.h[m] if t < 2 else self.end[m]
                root = nearest(h.bass, 36)
                self.hit("bassdrum", m, t, (0.587 if t % 1 else 0.631) * g, 0.72)
                self.put("celloshort", m, t, root + 12, 0.31, 0.445 * g, "spic", "fall")
                if t in (1, 2.5, 3.5):
                    self.put("bass", m, t, root, 0.433, 0.469 * g, "leg", "fall")
                    self.put("bassoons", m, t, root + 12, 0.363, 0.281 * g, "leg", "fall")
            for t in (1, 3):
                self.hit("snare", m, t, (0.282 if t == 1 else 0.318) * g, 0.39)
                h = self.h[m] if t < 2 else self.end[m]
                # The band backbeat is articulated by the violas and a short
                # woodwind chord, leaving the offbeat to the cellos.
                self.put(
                    "violashort",
                    m,
                    t,
                    voice(h.pcs, 57 if t == 1 else 63),
                    0.23,
                    0.304 * g,
                    "spic",
                    "fall",
                )
                if m % 4 in (0, 3) or m >= 97:
                    self.put("clarinets", m, t, voice(h.pcs, 66), 0.26, 0.286 * g, "leg", "fall")
                if m in (
                    17,
                    19,
                    23,
                    25,
                    28,
                    33,
                    36,
                    50,
                    53,
                    55,
                    57,
                    58,
                    60,
                    63,
                    67,
                    68,
                    70,
                    77,
                    79,
                    83,
                    85,
                    87,
                    97,
                    99,
                    101,
                    103,
                    109,
                    111,
                ):
                    self.hit("tambourine", m, t, 0.148 * g if t == 1 else 0.172 * g, 0.39)
                if m in (
                    15,
                    19,
                    24,
                    27,
                    34,
                    36,
                    50,
                    54,
                    59,
                    62,
                    67,
                    70,
                    78,
                    82,
                    86,
                    98,
                    102,
                    107,
                    110,
                ):
                    self.hit("tambourine", m, t, 0.169 * g, 0.44)
            if m in (16, 19, 25, 28, 33, 36, 51, 54, 60, 63, 68, 71, 80, 86, 100, 103, 108, 111):
                self.roll(m, 2, 1.93, 0.691 * g)
            if m in (16, 25, 33, 51, 60, 68, 80, 100, 108):
                for j, v in enumerate((0.118, 0.175, 0.236), 1):
                    self.hit("snare", m, 3 + j * 0.25, v, 0.29)
        for m in (21, 56):
            self.roll(m - 1, 1, 2.97, 0.84)
            self.sweep(m - 1, 2.25, 1.72, 0.274, 45, 86)
            # Three chords, then the five-note upbeat in the clear.
            for j, v in enumerate((0.963, 0.748, 0.863)):
                self.accent(m, j * 0.5, v, crash=j == 0)
            self.put("basses", m, 0, 37, 1.42 if m == 21 else 3.7, 0.49, "leg", "fall")
            if m == 56:
                self.run(m, 1.61, [56, 58, 61, 65, 68, 70, 73, 77], "clarinet", 0.287, step=0.233)
            self.roll(m, 2.54, 1.428, 0.79)
            self.sweep(m, 2.74, 1.229, 0.339, 55, 92)
            for j, v in enumerate((0.14, 0.165, 0.214, 0.256, 0.289, 0.34)):
                self.hit("snare", m, 3 + j / 6, v, 0.27)
        for m in tails:
            self.roll(m, 0.33, 3.63, 0.767)
            self.sweep(m, 2.48, 1.48, 0.291 if m != 104 else 0.34, 46, 90, down=m in (37, 72))
            if m in (29, 64):
                self.accent(m, 1, 0.853)
            else:
                self.accent(m, 2.5, 0.876)
                self.accent(m, 3.25, 0.748)
            if m == 72:
                self.put("basses", m, 2, 35, 1.94, 0.527, "leg", "rise")
                self.put("horn2", m, 2, 62, 1.845, 0.355, "leg", "arc")
            for j, v in enumerate((0.143, 0.114, 0.183, 0.169, 0.23, 0.292)):
                self.hit("snare", m, 3 + j / 6, v, 0.31)
        for m in (22, 57, 97, 109):
            self.hit("sleigh", m, 0, 0.211, 1.24)
            self.hit("susp", m, 0.03, 0.31, 2.77)
        for m in (26, 34, 52, 61, 69, 85, 101, 109):
            self.hit("triangle", m, 0, 0.141, 1.73)

    def refrains(self):
        # The active line above the held syllables alternates with the rising bass.
        for m, t, notes, name, g, partner in [
            (14, 0.06, [58, 62, 65], "clarinet", 0.285, None),
            (16, 0.1, [74, 70, 67, 65, 62], "clarinet", 0.339, None),
            (18, 0.15, [77, 72, 69, 67, 65], "oboe", 0.329, None),
            (20, 0.13, [70, 72, 74, 77, 80, 82], "flute", 0.357, "bow"),
            (22, 0.08, [75, 77, 79, 82, 84], "flute", 0.409, "piccolo"),
            (24, 0.035, [70, 72, 75, 77, 79], "clarinet", 0.387, "keys"),
            (27, 0.06, [67, 70, 75, 77, 79, 82], "flute", 0.423, "bow"),
            (30, 0.12, [75, 72, 70, 67, 65], "oboe", 0.397, "keys"),
            (31, 2, [77, 75, 74, 72, 70, 68, 67, 65], "flute", 0.338, "bow"),
            (32, 0.21, [67, 70, 72, 75, 79], "flute", 0.36, None),
            (35, 0.04, [82, 79, 77, 75, 70, 67, 65], "flute", 0.423, "keys"),
            (48, 0.05, [72, 70, 67, 63], "flute", 0.34, "keys"),
            (50, 2.02, [75, 77, 80, 82, 80, 77, 75], "flute", 0.366, "bow"),
            (52, 0.1, [60, 63, 67, 70], "clarinet", 0.354, None),
            (54, 0.03, [68, 70, 72, 75, 80, 82], "oboe", 0.385, "keys"),
            (55, 0.04, [65, 68, 70, 74, 77, 82], "flute", 0.37, "bow"),
            (57, 0.04, [70, 75, 77, 79, 82, 87], "flute", 0.394, "piccolo"),
            (59, 0.01, [84, 82, 79, 77, 75, 72], "flute", 0.42, "keys"),
            (62, 0.07, [63, 67, 70, 75, 79, 82], "clarinet", 0.412, "bow"),
            (65, 0.06, [58, 63, 67, 70, 67, 63], "clarinet", 0.402, "keys"),
            (66, 0.46, [62, 65, 67, 70], "oboe", 0.379, None),
            (67, 0.06, [72, 75, 79, 82, 84], "flute", 0.375, "bow"),
            (70, 0.05, [58, 63, 65, 67], "clarinet", 0.41, "keys"),
            (97, 0.09, [67, 70, 75, 77, 79, 82], "flute", 0.398, "keys"),
            (99, 0.015, [84, 82, 79, 77, 75, 72], "flute", 0.428, "piccolo"),
            (100, 0.08, [58, 62, 65, 67, 70, 74], "clarinet", 0.423, "bow"),
            (102, 0.12, [87, 82, 79, 77, 75], "flute", 0.479, "keys"),
        ]:
            self.run(m, t, notes, name, g, partner)

        # The second statement inverts the downward vocal turn. Successive
        # answers are passed from piano to bassoons, then horns and woodwinds.
        for m, keys in (
            (57, (51, 55, 58, 63)),
            (59, (48, 51, 55, 58)),
            (62, (51, 55, 58, 63)),
            (70, (58, 55, 51, 46)),
        ):
            for j, k in enumerate(keys):
                t = (0, 0.5, 0.75, 1)[j]
                self.put("piano", m, t, k, 0.6, 0.413 if j != 1 else 0.32, "key", "fall", "counter")
                self.put("bassoons", m, t, k, 0.335, 0.313, "leg", "fall", "counter")
                self.put("horns", m, t, k, 0.38, 0.362, "marc", "fall", "counter")
        for m, t, keys in [
            (49, 1.13, (70, 74, 77)),
            (51, 2.63, (77, 74, 70)),
            (53, 2.1, (69, 72, 75)),
            (61, 2.53, (72, 75, 80)),
            (69, 2.42, (80, 75, 72)),
        ]:
            for j, k in enumerate(keys):
                self.put("harp2", m, t + j * 0.25, k, 0.76, 0.424, "pluck", "arc", "counter")
                self.put(
                    "celeste", m, t + j * 0.25, k + 12, 0.57, 0.241, "pluck", "fall", "counter"
                )
        # A lower answer shaped like the descending refrain. Make room in the
        # high register when a new family takes over the second half.
        for start in (22, 57, 97):
            for off, notes in [(0, [55, 53, 51]), (2, [58, 55, 51]), (5, [55, 53, 51])]:
                if start == 97 and not off:
                    continue
                for j, (key, dur) in enumerate(zip(notes, (0.43, 0.43, 0.84))):
                    t = 0.04 + 0.5 * j
                    self.put(
                        "celli",
                        start + off,
                        t,
                        key,
                        dur,
                        0.43 if start == 22 else 0.481,
                        "sing",
                        "arc",
                        "counter",
                    )
                    if start > 22:
                        self.put(
                            "trombones",
                            start + off,
                            t,
                            key,
                            dur * 0.91,
                            0.317,
                            "leg",
                            "fall",
                            "counter",
                        )
        for m in (30, 31, 32, 33, 65, 66, 67, 68):
            ns = self.h[m].tones(56, 83)
            pattern = (0, 2, 3, 4, 2, 5, 4, 3) if m % 2 else (4, 3, 2, 0, 5, 4, 3, 1)
            for j, t in enumerate((0, 0.5, 0.75, 1.5, 2, 2.75, 3, 3.5)):
                k = ns[min(len(ns) - 1, pattern[j])]
                self.put("piano", m, t, k, 0.47, 0.361 if j in (0, 3, 5) else 0.288, "key", "fall")
                if j % 2:
                    self.put(
                        "marimba" if m < 34 else "celeste",
                        m,
                        t,
                        k + 12 if k < 78 else k,
                        0.509,
                        0.267,
                        "pluck",
                    )
            if m in LIGHT:
                self.put("celli", m, 1.5, nearest(self.h[m].bass, 48), 1.69, 0.442, "leg", "swell")
        # Two bars of the original turnaround, with the opening gesture folded into it.
        self.accent(38, 0, 0.971, crash=True)
        self.strings(38, 0, (39, 51, 58, 67, 70), 2.73, 0.395, "fall")
        self.put("horn", 38, 0, 58, 2.56, 0.376, "leg", "fall")
        self.run(38, 0.14, [58, 63, 67, 70, 75, 79, 82, 87], "clarinet", 0.403, "bow")
        for i, k in enumerate((51, 58, 51, 63, 51, 58)):
            self.put("piano", 38, 0.5 * i, k, 0.66, 0.425, "key")
            self.put("harp2", 38, 0.5 * i, k, 1.07, 0.382, "pluck")
        for i, k in enumerate((39, 41, 43, 46, 48, 50)):
            self.put("celloshort", 38, 2.5 + i * 0.25, k, 0.31, 0.361 + i * 0.034, "spic")
        self.accent(39, 0, 0.59)
        for i, k in enumerate((77, 75, 74, 70, 65, 62)):
            self.put("harp2" if i % 2 else "harp", 39, i * 0.242, k, 0.87, 0.437, "pluck")
            self.put("celeste", 39, i * 0.242, k + 12, 0.786, 0.232, "pluck")
        for i, k in enumerate((46, 47, 48, 41, 41, 41, 41, 41)):
            self.put("celli", 39, i * 0.5, k, 0.442, 0.49 if i < 4 else 0.348, "leg", "fall")

    def bridge(self):
        # Keep the two singers' registers apart. Woodwinds answer in the space
        # left by each phrase, and the pulse passes up from bass to viola.
        for m in range(73, 88):
            h = self.h[m]
            root = nearest(h.bass, 36)
            if m in (73, 77):
                self.hit("susp", m, 0, 0.243, 1.81)
                self.put("timpani", m, 0, root + 12, 1.39, 0.52, "hit", "fall", "percussion")
            if m < 85:
                self.put("viola", m, 0.34, voice(h.pcs, 58), 3.23, 0.26, "leg", "swell")
                self.put(
                    "seconds",
                    m,
                    0.46,
                    voice(h.pcs, 69),
                    2.89,
                    0.23 if m < 81 else 0.313,
                    "air",
                    "swell",
                )
            if m in (73, 74, 77, 78, 81, 82, 83, 84):
                self.put("horn2", m, 0.49, voice(h.pcs, 57), 2.87, 0.34, "air", "arc")
            if m < 81:
                for j, t in enumerate((0.5, 1.25, 2.5, 3.25) if m % 2 else (0.75, 1.5, 2.25, 2.75)):
                    k = voice(h.pcs, (58, 66, 63, 70)[j])
                    self.put("piano", m, t, k, 0.53, 0.286 if j % 2 == 0 else 0.251, "key", "fall")
                    if j % 2:
                        self.put("vibraphone", m, t, k + 12, 0.62, 0.152, "pluck")
            else:
                for i, t in enumerate((0, 0.5, 1.5, 2.5, 3.5)):
                    k = voice(h.pcs, 57 if i % 2 else 62)
                    self.put(
                        "violashort",
                        m,
                        t,
                        k,
                        0.324,
                        0.384 if t in (0, 2.5) else 0.302,
                        "spic",
                        "fall",
                    )
                    if t in (1.5, 2.5) and m < 86:
                        self.put("horns", m, t, k, 0.43, 0.361, "marc", "fall")
        for m, t, notes, desk, g, twin in [
            (74, 2.32, [63, 65, 68, 70, 72, 75], "clarinet", 0.348, "keys"),
            (76, 0.01, [70, 74, 77, 75, 74, 70], "flute", 0.341, "bow"),
            (78, 0.69, [80, 79, 77, 75, 72, 70, 68, 67], "flute", 0.362, "keys"),
            (80, 0.13, [65, 68, 70, 74, 77], "clarinet", 0.387, "bow"),
            (83, 0.17, [58, 63, 67, 70, 75], "clarinet", 0.339, None),
            (86, 0.54, [72, 75, 77, 80, 82, 84], "flute", 0.357, "bow"),
            (87, 0.04, [58, 63, 65, 68, 70, 75, 77, 80], "clarinet", 0.382, "keys"),
        ]:
            self.run(m, t, notes, desk, g, twin)
        self.roll(87, 1.19, 2.77, 0.827)
        self.accent(88, 0, 0.91, crash=True)
        self.strings(88, 0, (34, 46, 53, 62, 65), 1.18, 0.408, "fall")
        for i, k in enumerate((70, 65, 62, 58, 53)):
            self.put("harp", 88, 0.02 + 0.24 * i, k, 0.677, 0.437 - i * 0.021, "pluck")

    def recap(self):
        # The quiet statement keeps the three clipped responses of the band.
        for m in range(89, 96):
            h = self.h[m]
            root = nearest(h.bass, 48)
            for j, t in enumerate((0, 1.5, 3) if m != 95 else (0, 1.5)):
                v = (0.446, 0.332, 0.369)[j]
                for i, (desk, n) in enumerate(
                    [
                        ("celloshort", root),
                        ("violashort", voice(h.pcs, 58)),
                        ("vlnshort", voice(h.pcs, 67)),
                    ]
                ):
                    self.put(
                        desk, m, t, n, 0.377, v * (1 - 0.127 * i), "pizz", "fall", lag=0.009 * i
                    )
                self.put("harp", m, t, root, 0.91, v * 0.78, "pluck")
                if m >= 91:
                    self.put("piano", m, t, voice(h.pcs, 56), 0.544, v * 0.67, "key")
            if 91 <= m <= 94:
                self.put(
                    "viola", m, 0, voice(h.pcs, 55), 3.25, 0.186 + 0.028 * (m - 91), "air", "swell"
                )
                self.put("harp2", m, 0.49, voice(h.pcs, 69), 1.11, 0.283, "pluck")
            if m in (93, 94):
                self.put("basses", m, 0, root - 12, 3.53, 0.239, "leg", "swell")
                self.put("horn4", m, 0, voice(h.pcs, 56), 3.43, 0.204, "air", "rise")
        self.put("harp2", 89, 1, 70, 1.19, 0.326, "pluck")
        self.put("harp2", 89, 2.49, 67, 1.21, 0.287, "pluck")
        self.put("cellosolo", 90, 0.51, 50, 2.154, 0.244, "air", "swell", "counter")
        self.run(90, 2.92, [65, 67, 70, 74], "clarinet", 0.262, step=0.24)
        self.put("clarinet", 91, 0.62, 67, 1.74, 0.205, "air", "fall", "counter")
        self.run(94, 0.11, [58, 63, 67, 70, 75, 79], "clarinet", 0.317, "bow")
        # Silence under the last two offbeats, then the whole orchestra on bar 96.
        self.accent(96, 0, 1.221, crash=True)
        self.strings(96, 0, (34, 46, 53, 62, 65), 3.65, 0.594, "arc")
        for desk, k in [
            ("tuba", 34),
            ("trombones", 53),
            ("horn2", 58),
            ("horns", 65),
            ("trumpets", 70),
        ]:
            self.put(desk, 96, 0, k, 1.42, 0.475, "leg", "fall")
        for i in range(8):
            self.put(
                "celloshort", 96, 0.5 * i, 46, 0.34, 0.583 if i % 2 == 0 else 0.41, "spic", "fall"
            )
            self.put("violashort", 96, 0.5 * i, 53 if i % 2 else 58, 0.31, 0.396, "spic", "fall")
            if i % 2 == 0:
                self.hit("bassdrum", 96, 0.5 * i, 0.734, 0.81)
        self.roll(96, 1.39, 2.58, 0.964)
        self.sweep(96, 2.26, 1.71, 0.342, 41, 94)
        self.hit("chimes", 96, 2.28, 0.194, 1.81)
        for i, v in enumerate((0.14, 0.164, 0.198, 0.247, 0.308, 0.358)):
            self.hit("snare", 96, 2.5 + i * 0.25, v, 0.335)
        # Compact fanfare on the gaps between the violin phrases.
        for m, keys in (
            (97, (63, 67, 70)),
            (99, (63, 67, 72)),
            (100, (62, 65, 70)),
            (102, (70, 67, 63)),
        ):
            for j, k in enumerate(keys):
                t = (0, 0.49, 0.746)[j]
                d = (0.385, 0.24, 0.57)[j]
                self.put("trumpets", m, t, k, d, 0.386 + 0.041 * j, "sing", "arc", "counter")
                self.put("horns", m, t, k - 12, d, 0.46, "marc", "fall", "counter")
                self.put("trombone", m, t, k - 12, d, 0.349, "marc", "fall", "counter")

    def coda(self):
        # Reprise inside the existing long note. No extra verse or encore.
        self.hit("susp", 105, 0, 0.29, 2.29)
        self.put("tubular", 105, 0, 63, 2.15, 0.244, "pluck")
        for m, root in enumerate((51, 50, 48, 46), 105):
            for i in range(8):
                key = root if i % 2 == 0 else (63 if i == 3 and m != 108 else 58)
                self.put(
                    "harp" if i % 2 == 0 else "harp2",
                    m,
                    i * 0.5,
                    key,
                    1.01,
                    0.432 if i % 2 else 0.515,
                    "pluck",
                )
                self.put("piano", m, i * 0.5, key, 0.711, 0.416 if i % 2 else 0.483, "key")
                if m in (105, 106) and i % 2:
                    self.put("celeste", m, i * 0.5, key + 24, 0.911, 0.241, "pluck")
            self.put("basses", m, 0, root - 12, 3.58, 0.528, "leg", "arc")
        for m, t, k, d in [(105, 0, 68, 1.5), (105, 1.5, 67, 3.86), (106, 1.5, 63, 1.87)]:
            self.put("oboe", m, t, k, d, 0.603, "sing", "arc", "counter")
            self.put("violin2", m, t, k + 12, d * 0.941, 0.324, "leg", "arc", "counter")
        self.run(105, 0.31, [82, 79, 77, 75, 70, 67], "flute", 0.425, "keys")
        self.run(106, 2.5, [70, 72, 75, 77, 79, 77], "flute", 0.382, "bow")
        self.run(108, 0.05, [65, 68, 70, 72, 75, 77, 80, 82], "clarinet", 0.404, "bow")
        self.sweep(108, 2.48, 1.49, 0.355, 44, 93)
        self.run(110, 0.09, [55, 58, 63, 65, 67, 70, 75, 79], "clarinet", 0.444, "bow")
        self.run(111, 0.23, [87, 84, 82, 80, 79, 77, 75, 72], "flute", 0.46, "piccolo")
        self.strings(112, 0, (34, 46, 53, 63, 68), 1.87, 0.453, "arc")
        self.strings(112, 2, (34, 46, 53, 62, 65), 1.89, 0.534, "rise")
        self.roll(112, 0, 3.97, 1.026)
        self.run(112, 2, [58, 62, 65, 68, 70, 74, 77, 82], "violin2", 0.47, "bow")
        self.sweep(112, 2.59, 1.376, 0.37, 44, 94)
        for i in range(4):
            self.accent(112, i, 0.656 + 0.102 * i)
            self.hit("bassdrum", 112, i, 0.69 + 0.084 * i, 0.93)
        for i in range(8):
            self.hit("snare", 112, 2 + i * 0.25, 0.151 + 0.035 * i, 0.317)
        self.accent(113, 0, 1.194, crash=True)
        self.hit("gong", 113, 0, 0.257, 3.94)
        self.hit("susp", 113, 0.01, 0.346, 3.53)
        self.strings(113, 0, (39, 51, 58, 67, 70), 7.62, 0.598, "dissolve")
        for desk, k, d, v in [
            ("tuba", 39, 2.82, 0.427),
            ("trombones", 51, 3.39, 0.478),
            ("horns", 58, 4.18, 0.49),
            ("horn2", 63, 5.32, 0.361),
            ("trumpets", 67, 2.91, 0.38),
            ("flute", 82, 3.76, 0.342),
            ("bass", 39, 6.95, 0.543),
            ("oboes", 70, 4.31, 0.312),
        ]:
            self.put(desk, 113, 0, k, d, v, "leg", "dissolve")
        for i, k in enumerate([39, 46, 51, 55, 58, 63, 67, 70, 75, 82]):
            self.put("harp2" if i % 2 else "harp", 113, i * 0.029, k, 4.63, 0.413, "pluck")
            if i % 2 == 0:
                self.put("piano", 113, i * 0.008, k, 3.78, 0.342, "key")
        self.put("tubular", 113, 0, 63, 4, 0.316, "pluck")
        # Release the sections one by one over the last two bars.
        for desk, k, t, d, g in [
            ("bass", 39, 2.8, 9.05, 0.274),
            ("cello", 51, 3.38, 9.51, 0.334),
            ("viola", 58, 3.22, 9.26, 0.35),
            ("violin2", 67, 3.04, 9.08, 0.256),
            ("firsts", 75, 3.62, 9.87, 0.321),
            ("horn2", 63, 3.75, 7.14, 0.224),
            ("celli", 51, 7.31, 6.39, 0.264),
            ("seconds", 70, 7.11, 6.62, 0.219),
            ("altos", 63, 6.89, 6.71, 0.304),
            ("violin1", 75, 7.23, 6.54, 0.207),
        ]:
            self.put(desk, 113, t, k, d, g, "air", "swell")


def recital(clock, events):
    """The solo piano supplies the answer played by solo strings in the concerto."""
    from orchestra.recital import validate_keyboard

    # Redistribute the chord tones into a line instead of stacking extra attacks.
    for bar in (11, 46):
        start = 4 * (bar - 1)
        if clock.bar_beat(bar) != start or clock.bar_beat(bar + 1) != start + 4:
            raise ValueError(f"bar {bar}: recheck the solo answer against the new meter")
        events[:] = [
            e
            for e in events
            if e.role == "theme"
            or not ((e.beat == start + 1.5 and e.key == 60) or e.beat == start + 3)
        ]
        for beat, key, length, level in (
            (2, 55, 0.69, 0.24),
            (2.5, 58, 0.74, 0.29),
            (3, 60, 0.46, 0.373),
        ):
            events.append(
                Event(
                    "piano",
                    start + beat,
                    key,
                    length,
                    level,
                    "key",
                    "fall",
                    "accomp",
                    0.002,
                )
            )
    validate_keyboard(events)


# Concert-pitch pickups. The lead-in and the new desk share the dynamic arc.
# Keys are quarter notes on the preserved source timeline.
SOLO_LEVELS = {
    19: -0.55,
    21.5: 0.64,
    27: -1.4,
    29.5: 1.35,
    30: 0.45,
    39.5: 0.92,
    43.5: -1.95,
    44: -0.6,
    112: -1.25,
    113.5: 1.4,
    114: 0.58,
    124: 1.42,
    159.5: -1.65,
    161.5: 1.42,
    162: 0.35,
    167: -0.45,
    169.5: -0.86,
    170: -0.8,
    183.5: -1.15,
    186.5: 0.70,
    187.5: -1.1,
    252: -1.0,
    253.5: 1.24,
    254: 0.48,
    263.5: 2.1,
    359: 0.3,
    359.5: 1.05,
    360: -1.6,
    366.5: 1.02,
    367.5: 2.14,
}


def level(event):
    beat = event.beat
    if event.role == "theme" and beat in SOLO_LEVELS:
        return SOLO_LEVELS[beat]
    if beat == 124:
        if event.role == "double":
            return -0.7
        return -4.8 if event.role == "percussion" or event.dur < 0.7 else -1.65
    if 168 <= beat < 169.5 and event.role == "counter":
        return -9 if event.name == "celeste" else -0.8
    if beat == 187.5 and event.role != "theme":
        return -1.4
    if beat == 360:
        return -3.3
    if 265.5 <= beat < 267:
        # Three repeated E-flats grow out of the trumpet's sustained E-flat.
        ramp = (-3.05, -1.85, -0.83)
        db = ramp[int((beat - 265.5) * 2)]
        return db if event.role in {"theme", "double"} else db * 0.72
    if 368 <= beat < 370:
        # Do not bring up the bass, short bows and violin all at once.
        db = (-3.65, -2.57, -1.52, -0.63)[int((beat - 368) * 2)]
        if event.dur > 1.65:
            return db * 0.68
        return db if event.role in {"theme", "double"} else db * 1.13
    return 0


def arrange(song, events, choices):
    if all(e.name == "piano" for e in events):
        recital(song.clock, events)
        return None
    score = Concert(song, events, choices)
    score.stage()
    score.melody()
    score.overture()
    score.verses()
    score.drive()
    score.refrains()
    score.bridge()
    score.recap()
    score.coda()
    score.put("horn", 105, 1.5, 63, 3.92, 0.47, "air", "rise", "double")
    # A written accent supersedes a background unison. The theme always wins.
    desks = {}
    for e in events:
        key = (e.name, round(e.beat, 6), e.key)
        prev = desks.get(key)
        if prev is None or e.role == "theme" or (prev.role != "theme" and e.vol > prev.vol):
            desks[key] = e
    line = sorted((e for e in desks.values() if e.role == "theme"), key=lambda e: e.beat)
    backing = [e for e in desks.values() if e.role != "theme"]
    shape_winds(song.clock, line, backing)
    events[:] = [e._replace(vol=e.vol * 10 ** (level(e) / 20)) for e in backing + line]
    # Bar positions and relative gain in dB. Fractional bars follow the pickups.
    # fmt: off
    return {
        "master": [
            (1, -2.63), (2.95, -1.98), (4.12, -1.35), (4.65, 0.34), (5, 0.55), (6.3, 0.34),
            (7, 1.01), (9, 0.65), (12, 0.53), (13, 0.21), (17, 0.48), (21, 0.16),
            (22, 0.57), (26, 0.19), (30, 1.04), (32, 0.35), (37, 0.3), (38, 1.51),
            (39, 0.91), (40, 0.65), (44, 0.95), (48, 0.25), (52, 0.44), (57, 0.66),
            (62, 0.49), (65, 0.96), (67, 0.6), (72, 0.28), (73, 1.67), (77, 1.65),
            (81, 1.03), (86, 0.88), (88, -0.34), (88.36, 0.31), (89, 1.58), (91, 1.39),
            (94, 1.46), (95, 0.48), (96, 0.83), (97, 0.99), (101, 0.74), (105, 0.49),
            (109, 0.81), (111, 0.77), (113, -0.65), (114, 0.03), (115, -2.03),
        ],
        "reed": [
            (1, 0), (6, 0.15), (7, 0.78), (10, 0.8), (13, 0), (41, 0),
            (44, 0.46), (47, 0.38), (52, 0), (81, 0.39), (87, 0), (92, 0.63),
        ],
        "piano": [
            (1, 0.38), (4, 0.17), (5, 0.21), (29, 0.6), (30, 1.13), (34, 0.31),
            (88, 0), (91, 0.12), (94, 0.25), (104, 0.38), (105, 1.31), (109, 0.39),
        ],
        "fanfare": [
            (1, 0.17), (29, 0.85), (31, 0.86), (34, 0.02), (65, 0.18), (67, 0),
            (83, 0.44), (105, 0.79), (108, 0.92), (109, 0.23),
        ],
        "melody": [
            (1, 0.16), (5, 0.68), (6, 0.24), (13, 0.1), (17, 0.32), (22, 0.53),
            (30, 0.43), (40, -0.18), (48, 0.3), (57, 0.58), (72, 0.49), (73, 0.28),
            (81, 0.58), (88, 0.24), (93, 0.42), (97, 0.79), (112, 0.74), (113, -1.03),
            (115, -11),
        ],
        "harp": [
            (1, 0.77), (4, 0.42), (5, 0.16), (38, 0.68), (55, 0), (73, 0.48),
            (89, 0.41), (96, 0), (104, 0.15), (105, 1.33), (109, 0.59), (113, 0.16),
        ],
    }
    # fmt: on
