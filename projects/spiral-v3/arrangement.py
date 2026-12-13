"""Stage-light edition. All timings and pitches of the principal tune come from song.json."""

from math import pi, sin

from orchestra.instruments import FIXED
from orchestra.model import Event
from orchestra.techniques import nearest, place, voice


def arrange(song, events, choices):
    clock = song.clock
    beat = clock.bar_beat

    def put(name, m, t, k, d, v, style="leg", shape="arc", role="accomp", lag=0):
        events.append(Event(name, beat(m, t), k, d, v, style, shape, role, lag))

    def hit(name, m, t, v, d=1.27):
        put(name, m, t, FIXED[name], d, v, "hit", "plain", "percussion")

    def timp(m, t, k, v, d=1.23):
        put("timpani", m, t, k, d, v, "hit", "plain", "percussion")

    def bell(m, t, k, v, d=1.51):
        put("bells", m, t, place(k, 76, 108), d, v, "pluck")

    def glide(m, t, d, lo, hi, v):
        pitches = [k for k in range(lo, hi + 1) if k % 12 in (0, 2, 3, 5, 7, 8, 10)]
        for j, k in enumerate(pitches):
            pos = j / len(pitches)
            put("harp", m, t + d * pos**0.92, k, 1.19, v * (0.8 + 0.37 * pos), "pluck")

    def flourish(m, t, ns, v, step=0.125, name="flute", twin=True):
        for j, k in enumerate(ns):
            g = v * (0.72 + 0.39 * sin(pi * j / len(ns)))
            put(name, m, t + j * step, k, step * 0.98, g, "leg", "arc", "counter")
            if twin and k >= 70:
                put("vlnshort", m, t + j * step, k, step * 0.8, g * 0.83, "spic", "fall", "counter")
                if k >= 79 and not j % 2:
                    put(
                        "piccolo",
                        m,
                        t + j * step,
                        k + 12,
                        step * 1.2,
                        g * 0.52,
                        "leg",
                        "fall",
                        "counter",
                    )

    def lead(m, t, k, d, inst, g, octave=0, shape="arc"):
        put(inst, m, t, k + octave, d, g, "sing", shape, "theme")

    def double(m, t, k, d, inst, g, octave=0):
        put(inst, m, t, k + octave, d, g, "sing", "arc", "double", 0.008)

    def roll(m, t, d, k, v):
        put("timproll", m, t, k, d, v, "roll", "rise", "percussion")

    def snap(m, t, v):
        for name, pitch, g in [
            ("celloshort", 46, 0.49),
            ("violashort", 58, 0.28),
            ("vlnshort", 65, 0.32),
            ("horns", 58, 0.35),
            ("trombone", 46, 0.27),
        ]:
            put(
                name, m, t, pitch, 0.27, v * g, "spic" if name.endswith("short") else "marc", "fall"
            )
        timp(m, t, 46, 0.58 * v, 0.56)

    # Breaks, breaths and cadences take precedence over repeating accompaniment patterns.
    def retain(e):
        b = e.beat
        m = clock.bar_at(b)
        if e.role == "theme":
            return False
        if m in (8, 25, 43, 60, 92, 100, 116):
            return False
        if m in (16, 51, 99) and b >= beat(m, 2.5):
            return False
        if m == 101 and b < beat(101, 0.49):
            return False
        if (
            m in (33, 41, 68, 76, 108)
            and b >= beat(m, 1.41)
            and e.name not in ("harp", "chimes", "swell")
        ):
            return False
        if e.name == "tambourine" and (
            m
            in (6, 28, 29, 32, 35, 37, 39, 40, 42, 62, 63, 66, 70, 71, 74, 103, 106, 110, 112, 115)
            or (m % 2 == 1 and e.beat % 1 != 0)
        ):
            return False
        if e.name == "bells" and m in (5, 26, 61, 101, 109):
            return False
        if m in (79, 80, 84, 89, 90, 91) and e.name == "flute":
            return False
        if m == 91 and b >= beat(91, 3.53):
            return False
        if m in (93, 94) and b >= beat(m, 2.2):
            return False
        return True

    events[:] = [e for e in events if retain(e)]

    # The weak upbeats belong to the next phrase even when the bass has not moved.
    for i, (b, k, d) in enumerate(song.melody):
        m = clock.bar_at(b)
        t = b - beat(m)
        pos = m + t / 4
        accent = 1.07 if t in (0, 1.5) else 0.89 if t % 1 else 0.98
        if d < 0.45:
            accent *= 0.83
        if i and song.melody[i - 1][1] == k and t % 1:
            accent *= 0.939
        if pos < 4.375:
            lead(m, t, k, d, "piano", 0.598 * accent)
            double(m, t, k, d, "flute" if m < 3 else "solo", 0.288 * accent)
            if d >= 0.96 and k >= 65:
                bell(m, t, k + 12, 0.132)
        elif pos < 8.375:
            lead(m, t, k, d, "violin1", 0.79 * accent)
            double(m, t, k, d, "flute", 0.35 * accent)
            double(m, t, k, d, "horns", 0.34 * accent, -12)
            if k >= 70:
                put("vlnshort", m, t, k, 0.188, 0.21 * accent, "spic", "fall", "double")
        elif pos < 17:
            a = pos < 12.375
            lead(m, t, k, d, "clarinet" if a else "oboe", (0.54 if a else 0.5) * accent)
            if k == 68 and t % 1 == 0:
                put("vlnshort", m, t, k, 0.22, 0.164, "pizz", "fall", "double")
            if not a:
                double(m, t, k, d, "cello", 0.25, -12)
            if m >= 15:
                double(m, t, k, d, "flute", 0.2, 12)
        elif pos < 25.375 or 51.875 <= pos < 60.375:
            later = pos >= 51.875
            up = pos >= 56 if later else pos >= 21
            if up:
                lead(m, t, k, d, "violin1", 0.685 * accent, 12)
                double(m, t, k, d, "horn", 0.438 * accent)
                double(m, t, k, d, "flute", 0.31 * accent, 12)
            else:
                lead(m, t, k, d, "cello" if later else "solo", 0.588 * accent)
                double(m, t, k, d, "violin1", 0.418 * accent, 12 if later else 0)
                double(m, t, k, d, "clarinet" if later else "oboe", 0.269)
        elif pos < 43.375 or 60.375 <= pos < 77.25 or 100.375 <= pos < 110:
            level = (
                0
                if pos < 33.375
                else 1
                if pos < 60
                else 2
                if pos < 68.375
                else 3
                if pos < 100
                else 4
            )
            g = (0.858, 0.907, 0.94, 0.958, 1.033)[level] * accent
            lead(m, t, k, d, "violin1", g)
            double(m, t, k, d, "section", 0.435 * g)
            if level > 0 or d >= 1:
                double(m, t, k, d, "violin2", 0.28 + 0.05 * level, -12)
            if level in (0, 1) and d < 1:
                double(m, t, k, d, "oboe" if level else "horn", 0.307 * accent, -12)
            if level >= 2:
                double(m, t, k, d, "horns", (0.4 + 0.043 * (level - 2)) * accent, -12)
                if level == 4 or (m % 4 in (2, 3) and d > 0.49):
                    double(m, t, k, d, "trumpet", 0.296 * accent, -12)
            if level == 2 or level == 3 or d < 0.9:
                double(m, t, k, d, "flute", 0.326 * g)
            if d >= 1 or (t == 1.5 and k == 70):
                bell(m, t, k + 12, 0.137 + 0.018 * level, 1.35)
            # The bow attack and the dry piano transient make repeated notes intelligible.
            if d < 1.1:
                put("vlnshort", m, t, k, 0.18, 0.194 * accent, "spic", "fall", "double")
            if t in (0, 1.5, 3) or d >= 1.4:
                put("piano", m, t, k, 0.67, 0.274 * g, "key", "arc", "double")
            if level == 4 and k >= 77 and m in (104, 105, 107):
                double(m, t, k, d, "piccolo", 0.149, 12)
        elif pos < 51.875:
            lead(m, t, k, d, "solo", 0.493 * accent)
            double(m, t, k, d, "flute" if pos < 47.375 and k >= 60 else "clarinet", 0.32 * accent)
            if pos >= 47.375:
                double(m, t, k, d, "violin1", 0.349 * accent)
        elif pos < 92.375:
            high = (
                80.5 <= pos < 84.5
                or 85.5 <= pos < 86.5
                or 87.5 <= pos < 88.375
                or 89.375 <= pos < 90.5
            )
            if high:
                lead(m, t, k, d, "solo", 0.578 * accent)
                double(m, t, k, d, "violin1", 0.59 * accent)
                double(m, t, k, d, "flute", 0.258, 12)
            else:
                lead(m, t, k, d, "cello", 0.815 * accent)
                double(m, t, k, d, "horn", 0.41 * accent)
                double(m, t, k, d, "bassoon" if m < 81 else "clarinet", 0.273 * accent)
                if m >= 88:
                    double(m, t, k, d, "violin1", 0.515, 12)
        elif pos < 100.375:
            if pos < 95:
                lead(m, t, k, d, "piano", 0.505 * accent)
                double(m, t, k, d, "clarinet", 0.361 * accent, -12)
            else:
                lead(m, t, k, d, "solo", 0.524 * accent)
                if m >= 97:
                    double(m, t, k, d, "violin1", 0.49 * accent)
                if m >= 98:
                    double(m, t, k, d, "horn", 0.35 * accent, -12)
        else:
            lead(m, t, k, d, "violin1", 0.818 * accent)
            double(m, t, k, d, "flute", 0.371 * accent)
            double(m, t, k, d, "horns", 0.476 * accent, -12)
            if m <= 114:
                double(m, t, k, d, "section", 0.382 * accent)
            if d >= 1:
                bell(m, t, k + 12, 0.187)
    # A sustained question, a turn, then the short upbeat into the tutti.
    hit("susp", 1, 0, 0.194, 3)
    hit("chimes", 1, 0.12, 0.17, 2.87)
    for m in (1, 2, 3, 4):
        h = next(h for h in song.harmony if h.bar == m)
        for n, c, v in [("cello", 49, 0.22), ("viola", 57, 0.142), ("violin2", 67, 0.12)]:
            put(n, m, 0, voice(h.pcs, c), 3.86 if m < 4 else 1.33, v, "air", "swell")
        if m == 4:
            break
        put("horn", m, 0.14, nearest(h.pcs[1], 59), 3.4, 0.205, "leg", "swell")
    bell(2, 1.54, 87, 0.109)
    bell(2, 2.51, 86, 0.114)
    bell(3, 1.5, 82, 0.135)
    hit("swell", 3, 1.68, 0.34, 3.68)
    glide(3, 3.66, 1.84, 48, 92, 0.23)
    flourish(4, 0.5, [67, 68, 70, 72, 74, 75, 77, 79], 0.343)
    for m in (5, 26, 34, 61, 69, 101, 109):
        t = 0.5 if m == 101 else 0
        v = {5: 0.9, 26: 0.79, 34: 0.87, 61: 0.945, 69: 0.94, 101: 1.09, 109: 1.03}[m]
        hit("cymbal", m, t, 0.375 * v, 3.81)
        if m != 101:
            hit("bassdrum", m, t, 0.875 * v, 1.74)
        bell(m, t, 87, 0.206 * v)
        if m != 101:
            timp(m, t, 39, 0.791 * v, 1.81)
        hit("triangle", m, t, 0.118, 1.98)
        if m in (5, 61, 109):
            hit("chimes", m, t, 0.227, 2.63)
    # An offbeat brass choir and floating inner line. Leave holes between answers.
    for h in song.harmony:
        m = h.bar
        t = h.start - beat(m)
        r = nearest(h.bass, 36)
        k = voice(h.pcs, 58)
        if m in (5, 6, 7) or 26 <= m <= 41 or 61 <= m <= 76 or 101 <= m <= 115:
            later = 61 <= m <= 76 or m >= 101
            g = 1.08 if m >= 101 else 1.01 if later else 0.87
            end = m in (33, 41, 68, 76, 108)
            if end and t:
                continue
            if m != 101:
                put(
                    "bass",
                    m,
                    t,
                    r,
                    min(1.29 if end else 3.48, h.length * 0.83),
                    0.41 * g,
                    "leg",
                    "fall",
                )
                put(
                    "cello",
                    m,
                    t,
                    r + 12,
                    min(1.22 if end else 2.67, h.length * 0.72),
                    0.239 * g,
                    "leg",
                    "swell",
                )
            if end:
                continue
            if m not in (35, 37, 63, 71, 101):
                put("viola", m, t, voice(h.pcs, 56), h.length * 0.85, 0.19 * g, "air", "swell")
            if m < 101 or m >= 109:
                for j in (0.5, 1.5, 3) if m % 2 == 0 else (0, 1.75, 2.5, 3.5):
                    if not t <= j < t + h.length:
                        continue
                    if j == 1.75 and not later:
                        continue
                    put("horns", m, j, k, 0.325, 0.305 * g, "marc", "fall")
                    put("trombone", m, j, voice(h.pcs, 46), 0.287, 0.231 * g, "marc", "fall")
                    if later and (j in (1.5, 2.5, 3.5)):
                        put("trumpet", m, j, voice(h.pcs, 67), 0.23, 0.208, "marc", "fall")
            if t:
                continue
            if m not in (101, 109, 26, 34, 61, 69, 5):
                if m < 101 or m >= 109:
                    if m % 2 == 0:
                        timp(m, 0, nearest(h.pcs[0], 44), 0.549 * g)
                    else:
                        timp(m, 3, nearest(h.pcs[0], 44), 0.397 * g, 0.77)
                if later and m % 2 == 1:
                    hit("bassdrum", m, 0, 0.522 * g, 1.21)
            if m % 4 in (0, 2):
                hit("snare", m, 1.926, 0.102, 0.29)
                hit("snare", m, 2, 0.249 * g, 0.62)
            if m % 4 in (1, 3):
                for j, w in [(1, 0.126), (3, 0.215), (3.5, 0.106), (3.75, 0.156)]:
                    hit("snare", m, j, w * g, 0.5)
            if m in (30, 38, 65, 73, 105, 113):
                hit("susp", m, 0, 0.301 * g, 3)
        if m in (
            26,
            28,
            30,
            32,
            34,
            36,
            38,
            40,
            61,
            63,
            65,
            67,
            69,
            71,
            73,
            75,
            103,
            105,
            107,
            111,
            113,
            115,
        ):
            if not t:
                put("bass", m, 3.02, r, 0.52, 0.287, "leg", "fall")
                if m >= 61:
                    put("tuba", m, 0.09, r, 1.43, 0.217, "leg", "fall")
        if 9 <= m <= 15 or 44 <= m <= 50:
            later = m > 40
            if m % 2 == 0 or later:
                put("bassoon", m, 0.08, r + 12, 1.53, 0.223, "leg", "fall")
                put("cello", m, 2.5, k, 0.47, 0.212, "leg", "fall")
            if not later and m in (9, 11, 13, 15):
                for j in (0, 1.5, 2.5):
                    put("violashort", m, j, voice(h.pcs, 57), 0.345, 0.194, "spic")
                if m in (11, 15):
                    put("horn", m, 1.65, voice(h.pcs, 58), 1.7, 0.18, "leg", "swell")
            if m >= 13:
                put("viola", m, 0.13, voice(h.pcs, 58), 3.44, 0.148, "air", "swell")
        if 17 <= m <= 24 or 52 <= m <= 59 or 85 <= m <= 91:
            i = m - (17 if m < 30 else 52 if m < 60 else 85)
            if i > 2:
                put("horns", m, t, k, h.length * 0.85, 0.177 + 0.022 * i, "leg", "rise")
                put(
                    "violin2",
                    m,
                    t,
                    voice(h.pcs, 67),
                    h.length * 0.94,
                    0.154 + 0.012 * i,
                    "trem" if i >= 6 else "air",
                    "swell",
                )
            if i % 2 == 0 or i >= 5:
                timp(m, t, nearest(h.pcs[0], 44), 0.448 + 0.044 * i)
            if not t and i >= 3:
                hit("snare", m, 2, 0.176 + 0.013 * i, 0.56)
                hit("snare", m, 3.5, 0.146, 0.33)
            if i >= 5 and not t:
                hit("bassdrum", m, 0, 0.572, 1.33)
        if 77 <= m <= 84 or 95 <= m <= 99:
            put(
                "viola",
                m,
                0,
                k,
                3.57 if m != 99 else 1.29,
                0.19 if m < 90 else 0.123,
                "air",
                "swell",
            )
            if m in (81, 83, 84, 98):
                put("bass", m, 0, r, 3.22, 0.289, "leg", "arc")
    # The same four-note fall moves from a flute solo to split desks and finally to the upper octave.
    for m, t, ns, g, step in [
        (5, 0.25, [87, 86, 82, 79, 77, 75, 74, 70], 0.284, 0.125),
        (7, 2.25, [75, 77, 79, 82, 84, 86, 87, 86, 82, 79, 77, 75], 0.299, 0.125),
        (10, 0.1, [70, 75, 79, 77, 75], 0.221, 0.18),
        (14, 2.75, [70, 74, 77, 82, 79, 77], 0.227, 0.186),
        (16, 2.53, [72, 75, 77, 79, 80, 82], 0.29, 0.233),
        (20, 2.5, [70, 72, 74, 75, 77, 79, 80, 82], 0.263, 0.18),
        (24, 2.75, [65, 67, 68, 70, 72, 74, 75, 77, 79, 82], 0.34, 0.125),
        (26, 0.25, [87, 86, 82, 79, 77, 75, 74, 70], 0.386, 0.125),
        (28, 0, [75, 79, 82, 84, 87, 91, 87, 84, 82, 79], 0.314, 0.144),
        (31, 0.17, [87, 82, 79, 75, 70, 67], 0.333, 0.19),
        (35, 0.16, [74, 77, 82, 86, 89, 86], 0.349, 0.188),
        (39, 0.1, [79, 82, 87, 89, 91, 89, 87, 82], 0.326, 0.167),
        (42, 0.56, [70, 75, 77, 79, 82, 87, 82, 79], 0.299, 0.218),
        (45, 0.1, [77, 74, 70, 65, 62], 0.248, 0.206),
        (49, 2.52, [70, 72, 74, 75, 77, 79, 80, 82], 0.23, 0.18),
        (51, 2.48, [80, 79, 75, 72, 68, 67, 63, 60], 0.229, 0.178),
        (54, 2.5, [72, 75, 77, 79, 80, 84], 0.298, 0.199),
        (57, 0.1, [81, 79, 77, 75, 72, 69], 0.284, 0.163),
        (61, 0.21, [87, 86, 82, 79, 77, 75, 74, 70], 0.391, 0.125),
        (63, 0.1, [75, 79, 82, 84, 87, 91, 87, 84, 82, 79], 0.339, 0.137),
        (66, 0.1, [87, 86, 82, 79, 77, 75, 74, 70], 0.35, 0.155),
        (71, 0.12, [87, 86, 82, 79, 75, 74, 72, 70], 0.341, 0.137),
        (75, 0.51, [72, 75, 77, 80, 84, 87, 89, 87], 0.321, 0.173),
        (79, 2, [70, 72, 75, 77, 79, 82, 79, 75], 0.215, 0.235),
        (84, 0.08, [70, 72, 74, 77, 82, 79, 77, 74], 0.279, 0.219),
        (90, 2.05, [84, 80, 79, 77, 75, 72, 70, 68], 0.319, 0.213),
        (98, 0.21, [75, 77, 79, 82, 87], 0.21, 0.236),
        (101, 0.51, [91, 87, 86, 82, 79, 75, 74], 0.408, 0.132),
        (103, 0.1, [79, 82, 84, 86, 87, 91, 87, 86, 84, 82], 0.422, 0.13),
        (106, 0.05, [79, 82, 87, 89, 91, 89, 87, 82], 0.358, 0.17),
        (109, 0.35, [87, 86, 82, 79, 77, 75, 74, 70], 0.363, 0.128),
        (114, 2, [70, 72, 74, 75, 77, 79, 80, 82], 0.305, 0.2),
        (116, 2.08, [70, 72, 74, 75, 77, 79, 80, 82, 86, 87], 0.375, 0.18),
    ]:
        flourish(m, t, ns, g, step, twin=m not in (10, 14, 16, 45, 49, 51, 79, 98))
    # Sustained countermelodies are saved for the second half of each refrain.
    for m, inst, keys, g in [
        (9, "cello", [51, 53, 55, 58, 60, 58, 56, 55], 0.19),
        (13, "solo", [70, 72, 74, 70, 67, 65, 63, 65], 0.215),
        (18, "clarinet", [70, 65, 62, 58, 60, 63, 67, 65], 0.206),
        (26, "clarinet", [67, 63, 67, 70, 74, 70, 65, 62], 0.24),
        (30, "horn", [63, 65, 67, 70, 67, 65, 63, 60], 0.269),
        (34, "trumpet", [63, 67, 70, 67, 65, 62, 65, 70], 0.281),
        (44, "bassoon", [51, 55, 50, 46, 43, 48, 44, 48], 0.212),
        (48, "oboe", [68, 67, 65, 63, 62, 65, 67, 68], 0.23),
        (56, "trumpet", [60, 63, 67, 65, 69, 67, 65, 63], 0.263),
        (61, "trumpet", [67, 70, 75, 70, 74, 70, 65, 70], 0.308),
        (65, "oboe", [75, 72, 68, 70, 67, 70, 75, 77], 0.231),
        (69, "horn", [63, 67, 70, 67, 65, 62, 65, 70], 0.321),
        (73, "trumpet", [60, 63, 67, 68, 70, 67, 65, 63], 0.264),
        (77, "solo", [79, 75, 72, 75, 72, 75, 80, 79], 0.192),
        (81, "clarinet", [60, 63, 65, 67, 68, 60, 63, 65], 0.212),
        (88, "trumpet", [62, 65, 70, 65, 63, 67, 70, 67], 0.264),
        (96, "flute", [82, 84, 86, 87, 84, 82, 80, 79], 0.19),
        (101, "trombone", [51, 55, 53, 50, 46, 53, 50, 46], 0.374),
        (105, "clarinet", [68, 67, 63, 65, 67, 70, 67, 65], 0.307),
        (109, "trumpet", [70, 67, 63, 67, 74, 70, 65, 62], 0.338),
    ]:
        for j, pitch in enumerate(keys):
            put(
                inst,
                m,
                j,
                pitch,
                0.85 if j in (1, 5, 7) else 1,
                g * (0.91 if j % 2 else 1.06),
                "leg",
                "fall",
                "counter",
            )
    for m, stroke in [
        (12, 0.094),
        (16, 0.105),
        (23, 0.137),
        (46, 0.096),
        (50, 0.129),
        (54, 0.098),
        (57, 0.125),
        (83, 0.11),
        (87, 0.145),
        (90, 0.159),
    ]:
        for t in (1, 3):
            hit("tambourine", m, t, stroke, 0.31)
        hit("triangle", m, 1.5, stroke * 0.65, 0.95)
    for m in (5, 28, 35, 37, 63, 66, 70, 74, 103, 106, 110, 112):
        for j in (1.5, 2.75, 3.5):
            if j == 2.75 and m % 2 == 0:
                continue
            hit("tambourine", m, j, 0.123 if j == 1.5 else 0.078, 0.24)
    for m in (8, 43):
        for j, key in enumerate(
            [44, 51, 56, 60, 63, 68, 75] if m == 8 else [46, 53, 58, 62, 65, 70, 77]
        ):
            put("harp", m, 0.035 * j, key, 1.36, 0.35, "pluck")
        hit("susp", m, 0, 0.234, 1.4)
        put("viola", m, 0, 60 if m == 8 else 62, 1.41, 0.23, "air", "fall")
        bell(m, 0.12, 87 if m == 8 else 89, 0.153)
    for m in (16, 24, 33, 41, 51, 59, 68, 75, 80, 84, 88, 91, 108, 112, 116):
        g = 0.235 if m in (16, 41, 51, 75, 80, 84, 88) else 0.371
        hit("swell", m, 0.24, g, 3.71)
        if m in (24, 59, 91, 108, 116):
            roll(m, 0.22, 3.71, 46, 0.622)
            glide(m, 2.44, 1.53, 48, 92, 0.204)
            for j in range(7):
                hit("snare", m, 2.25 + 0.25 * j, 0.117 + 0.022 * j, 0.36)
    for t, g in [(0, 0.97), (0.5, 0.66), (1, 0.91)]:
        for inst, k, w, sty in [
            ("horns", 56, 0.434, "marc"),
            ("trumpet", 66 if t < 1 else 65, 0.336, "marc"),
            ("vlnshort", 73 if t < 1 else 77, 0.314, "spic"),
            ("celloshort", 49, 0.54, "spic"),
        ]:
            put(inst, 25, t, k, 0.286, g * w, sty)
        timp(25, t, 37, 0.55 * g, 0.51)
    for inst, k, w in [
        ("viola", 56, 0.24),
        ("violin2", 65, 0.25),
        ("bass", 37, 0.47),
        ("cello", 49, 0.348),
        ("horns", 56, 0.35),
    ]:
        put(inst, 60, 0, k, 3.64, w, "leg", "swell")
    glide(60, 2.6, 1.35, 49, 92, 0.219)
    hit("swell", 60, 1.8, 0.298, 2.16)
    hit("susp", 60, 0, 0.261, 1.64)
    for t, g in [(0, 0.86), (0.5, 0.67)]:
        snap(100, t, g)
    for m in (25, 42, 60, 81, 85, 89, 92, 100, 117):
        hit("bassdrum", m, 0, 0.937 if m in (92, 117) else 0.746, 1.95)
        if m not in (25, 100):
            hit("susp", m, 0, 0.34, 2.95)
    snap(92, 0, 1.1)
    put("harp", 92, 1.15, 46, 1.11, 0.288, "pluck")
    bell(95, 0, 87, 0.093, 2.71)
    hit("swell", 100, 1.94, 0.414, 2.48)
    roll(100, 2, 2.42, 46, 0.744)
    glide(100, 2.67, 1.73, 41, 96, 0.271)
    for j in range(8):
        hit("snare", 100, 2.32 + 0.25 * j, 0.133 + 0.02 * j, 0.34)
    for j, key in enumerate([39, 46, 51, 58, 63, 67, 70, 75, 79, 82, 87]):
        put("harp", 117, 0.042 * j, key, 3.79, 0.426, "pluck")
    for inst, key, g, d in [
        ("bass", 39, 0.436, 3.26),
        ("tuba", 39, 0.265, 2.09),
        ("trombone", 46, 0.354, 2.89),
        ("cello", 51, 0.454, 3.4),
        ("horn", 55, 0.355, 3.2),
        ("viola", 58, 0.275, 3.41),
        ("violin2", 65, 0.272, 3.56),
        ("oboe", 67, 0.209, 3.29),
        ("trumpet", 70, 0.305, 2.74),
        ("section", 79, 0.355, 3.49),
        ("piccolo", 91, 0.153, 2.59),
    ]:
        put(inst, 117, 0, key, d, g, "leg", "dissolve")
    hit("cymbal", 117, 0, 0.394, 4.44)
    hit("chimes", 117, 0.224, 0.162, 3.11)
    timp(117, 0, 39, 0.889, 2.73)
    return {
        "short": [
            (1, 0),
            (8, 0),
            (9, -0.5),
            (16, 0),
            (24, 0),
            (26, -0.34),
            (51, 0),
            (52, -0.98),
            (59, -0.47),
            (61, 0),
            (84, 0),
            (85, -0.87),
            (91, -0.57),
            (92, 0),
        ],
        "master": [
            (1, 0.94),
            (3, 1.13),
            (4.35, 0.32),
            (5, 0.4),
            (7, 0.1),
            (8.38, 1.18),
            (13, 0.77),
            (16, 0.66),
            (17, 0),
            (22, 0.1),
            (25, 0.6),
            (26, 0.04),
            (34, 0.16),
            (41, 0.1),
            (43, 0.82),
            (47, 1.1),
            (52, 0),
            (60, 0.19),
            (61, 0.65),
            (69, 0.67),
            (76, 0),
            (77, 0.37),
            (80, 1.3),
            (83, 0.76),
            (85, 0.35),
            (91, 0.44),
            (92, 0),
            (92.4, -1.69),
            (96, -0.73),
            (99, 0.67),
            (100, 0.3),
            (101, 1.34),
            (105, 1.18),
            (109, 0.38),
            (112, 0.19),
            (115, 0),
            (117, -0.15),
            (118, -2),
        ],
    }
