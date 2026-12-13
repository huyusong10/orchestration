"""Spiral. Guitar figure, pick-ups, vocal exchanges and cadences peculiar to this score."""

from math import pi, sin

from orchestra.instruments import FIXED
from orchestra.model import Event
from orchestra.techniques import nearest, place, voice


def arrange(song, events, choices):
    clock = song.clock
    beat = clock.bar_beat
    chords = {h.bar: h for h in reversed(song.harmony)}
    choir = any(e.name == "choirhigh" for e in events)
    section = {s.id: s for s in song.sections}
    level = {c["id"]: c["intensity"] for c in choices}

    def add(name, m, t, k, d, g, style="leg", shape="arc", role="accomp", lag=0):
        events.append(Event(name, beat(m, t), k, d, g, style, shape, role, lag))

    def hit(name, m, t, v, d=1.45):
        add(name, m, t, FIXED[name], d, v, "hit", "plain", "percussion")

    def timp(m, t, k, v, d=1.32):
        add("timpani", m, t, k, d, v, "hit", "plain", "percussion")

    def roll(m, t, k, g, d):
        add("timproll", m, t, k, d, g, "roll", "rise", "percussion")
        hit("swell", m, t, g * 0.57, d)

    def lift(m, t, span, lo, hi, g):
        tones = [k for k in range(lo, hi + 1) if k % 12 in (0, 2, 3, 5, 7, 8, 10)]
        for j, k in enumerate(tones):
            f = j / len(tones)
            add(
                "harp2" if j % 2 else "harp",
                m,
                t + span * f**0.93,
                k,
                1.21,
                g * (0.76 + 0.51 * f),
                "pluck",
            )

    def flight(m, t, ks, g, desk="flute", step=0.25, partner=None):
        for i, k in enumerate(ks):
            amp = g * (0.84 + 0.24 * sin(pi * i / len(ks)))
            add(desk, m, t + i * step, k, step * 1.02, amp, "leg", "fall", "counter", -0.007)
            if partner == "piccolo" and k >= 67:
                add(
                    "piccolo",
                    m,
                    t + i * step,
                    k + 12,
                    0.97 * step,
                    amp * 0.51,
                    "leg",
                    "fall",
                    "counter",
                )
            if partner == "bow":
                add(
                    "vlnshort",
                    m,
                    t + i * step,
                    k,
                    0.86 * step,
                    amp * 0.92,
                    "spic",
                    "fall",
                    "counter",
                )
            if partner == "keys":
                add(
                    "celeste",
                    m,
                    t + i * step,
                    place(k + 12, 68, 96),
                    0.69,
                    amp * 0.67,
                    "pluck",
                    "arc",
                    "counter",
                )

    def accent(m, t, bass, top, g, wide=False):
        for name, k, v in [
            ("celloshort", place(bass, 36, 49), 0.68),
            ("violashort", top - 12, 0.49),
            ("vlnshort", top, 0.52),
            ("horns", top - 12, 0.534),
            ("trombone", place(bass, 40, 51), 0.43),
            ("trumpet", top, 0.37),
        ]:
            add(name, m, t, k, 0.32, v * g, "spic" if name.endswith("short") else "marc", "fall")
        if wide:
            add("tuba", m, t, bass, 0.5, 0.56 * g, "marc", "fall")
            timp(m, t, place(bass, 39, 51), 0.76 * g, 0.62)
            hit("bassdrum", m, t, 0.94 * g, 1.24)

    # The main tune preserves the exact rhythmic locations of every vocal entry.
    # Breaks are written against the lead sheet, independently of the background textures.
    def keep(e, m, t):
        if e.role == "theme":
            return False
        if m <= 4 or m in (16, 33, 55, 72, 104, 112, 140, 141):
            return False
        if m in (24, 63, 103, 111, 136) and t >= 2.42:
            return False
        if m == 113 and t < 0.5:
            return False
        if m in (12, 41, 49, 80, 88, 120, 128, 139) and e.name in (
            "snare",
            "swell",
            "timproll",
            "belltree",
        ):
            return False
        if m in (41, 49, 80, 88, 120, 128) and t >= 1.42 and e.role != "double":
            return False
        if (
            m in (10, 14, 37, 43, 52, 77, 83, 96, 115, 124, 134)
            and 1.43 <= t < 2.97
            and e.role != "double"
        ):
            return e.name in (
                "harp",
                "harp2",
                "celeste",
                "clarinet",
                "flute",
                "vlnshort",
                "violin2",
            )
        if m in (42, 43, 81, 82, 121, 122, 129, 130) and e.name in (
            "tuba",
            "trombones",
            "trombone",
            "basstrombone",
            "trumpets",
            "trumpet",
            "contrabassoon",
            "bassdrum",
            "susp",
            "cymbal",
            "tubular",
            "oboes",
            "horns",
            "horn4",
            "choirhigh",
            "choirlow",
        ):
            return False
        if m in (17, 18, 19, 20, 56, 57, 89, 90, 93, 94) and e.name in (
            "basses",
            "trombone",
            "horn2",
            "bells",
            "oboes",
            "marimba",
        ):
            return False
        if m in (105, 106):
            return False
        if e.name in ("choirhigh", "choirlow") and m not in (
            5,
            7,
            9,
            11,
            38,
            40,
            77,
            79,
            85,
            87,
            *range(113, 121),
            *range(125, 129),
            133,
            135,
            137,
            139,
        ):
            return False
        if m in (34, 35, 36, 37) and e.name in ("tubular", "trumpets", "trombones"):
            return False
        if m in (32, 71, 103) and e.name in ("timproll", "swell", "belltree"):
            return False
        return True

    kept = []
    for e in events:
        m = clock.bar_at(e.beat)
        t = e.beat - beat(m)
        if keep(e, m, t):
            if e.name in (
                "bass",
                "basses",
                "celli",
                "horn2",
                "horn4",
                "tuba",
                "trombones",
                "seconds",
                "altos",
            ) and m in (41, 49, 80, 88, 120, 128):
                e = e._replace(dur=min(e.dur, 1.36 - t))
                if e.dur <= 0.05:
                    continue
            kept.append(e)
    events[:] = kept

    # Repeated vocal notes get a shorter bow, an occasional keyed onset and a breath.
    for j, (b, k, d) in enumerate(song.melody):
        m = clock.bar_at(b)
        t = b - beat(m)
        sec = next(s for s in section.values() if s.first <= m < s.end)
        repeat = (
            j > 0
            and k == song.melody[j - 1][1]
            and song.melody[j - 1][0] + song.melody[j - 1][2] == b
        )
        long = d > 1.1
        name = next(c["lead"] for c in choices if c["id"] == sec.id)
        gain = 0.924 * level[sec.id] ** 0.56
        if m <= 4:
            name = "piano" if m <= 2 else "oboe"
            gain = 0.72 if m <= 2 else 0.69
        elif 13 <= m <= 16:
            name = "firsts" if m < 15 else "flute"
        elif 17 <= m < 25:
            name = "clarinet" if m < 20 or m == 20 and t < 1.5 else "oboe"
        elif 25 <= m <= 32:
            name = "solo" if m <= 28 else "firsts"
        elif 50 <= m <= 55:
            name = "solo" if m in (50, 51) else "flute"
        elif 56 <= m < 64:
            name = "solo" if m < 59 or m == 59 and t < 1.5 else "clarinet"
            if m == 63 and t >= 3.5:
                name = "cellosolo"
        elif 64 <= m < 72:
            name = "cellosolo" if m < 68 else "violin1"
        elif 89 <= m <= 104:
            name = "cellosolo" if k < 62 else ("solo" if m < 97 else "firsts")
            if m >= 97 and k >= 62 and k < 70:
                name = "oboe"
        elif 105 <= m < 112:
            name = "piano" if m <= 106 else ("solo" if m <= 109 else "firsts")
            gain = 0.76 if m < 110 else 0.9
        if m in (4, 33, 72, 104, 112) and t >= 1.5:
            name = "piano" if m == 104 else "violin1"
            gain = 0.766 if m == 104 else 0.99
        if m in (16, 55) and t >= 1.5:
            name = "clarinet" if m == 16 else "solo"
            gain = 0.883
        if name == "flute" and k < 60:
            name = "clarinet"
        if name in ("solo", "violin1", "firsts", "oboe") and k < 58:
            name = "cellosolo" if k < 50 else "clarinet"
        if name == "cellosolo" and k > 77:
            name = "firsts"
        if name == "clarinet" and k < 50:
            name = "cellosolo"
        gain *= 0.912 if repeat else 1.025 if t % 1 == 0 else 0.977
        gain *= 0.945 if d < 0.36 else 1
        add(name, m, t, k, d, gain, "sing", "fall" if repeat or t > 3 else "arc", "theme")
        if sec.kind in ("chorus", "finale", "coda") and m != 141:
            # Different colours for the early and late declarations of the tune.
            if (
                m
                in (
                    5,
                    6,
                    7,
                    8,
                    34,
                    36,
                    42,
                    43,
                    73,
                    74,
                    75,
                    76,
                    81,
                    82,
                    85,
                    113,
                    115,
                    117,
                    119,
                    125,
                    127,
                    137,
                    138,
                )
                and k >= 65
            ):
                add(
                    "piano",
                    m,
                    t,
                    k - 12,
                    d * 0.89,
                    0.341 if repeat else 0.274,
                    "key",
                    "arc",
                    "double",
                )
            if m in (
                5,
                7,
                9,
                11,
                38,
                46,
                74,
                77,
                79,
                85,
                87,
                113,
                114,
                116,
                118,
                119,
                125,
                126,
                127,
                137,
                139,
            ):
                add(
                    "horn",
                    m,
                    t,
                    place(k - 12, 49, 76),
                    d * 0.90,
                    0.455,
                    "sing",
                    "arc",
                    "double",
                    0.012,
                )
            if (
                m
                in (9, 10, 39, 47, 78, 79, 86, 87, 114, 115, 117, 119, 124, 125, 126, 127, 133, 135)
                and k >= 66
            ):
                add("section", m, t, k - 12, d * 0.958, 0.475, "sing", "arc", "double", 0.014)
            if (long or t == 0) and k <= 89 and m not in (42, 43, 81, 82, 121, 122):
                add("piccolo", m, t, k + 12, d * 0.826, 0.132, "air", "arc", "double", 0.013)
            if m >= 113 and m not in (121, 122) and k >= 66 and (repeat or long or t % 1 == 0):
                add("trumpets", m, t, k - 12, d * 0.91, 0.315, "sing", "arc", "double")
        elif m <= 4:
            if m == 4 and t >= 1.5:
                add("firsts", m, t, k, d, 0.44, "sing", "arc", "double")
                add("flutes", m, t, k, d, 0.31, "sing", "arc", "double")
            else:
                add("harp2", m, t, k, 1.38, 0.41, "pluck", "arc", "double")
        elif m in (16, 55) and t >= 1.5:
            add("piano", m, t, k, d * 0.84, 0.263, "key", "arc", "double")
        elif m in (33, 72, 112) and t >= 1.5:
            add("firsts", m, t, k, d, 0.51, "sing", "arc", "double", 0.008)
            add("flutes", m, t, k, d, 0.348, "sing", "arc", "double")
        elif m in (21, 22, 23, 24, 58, 59, 61, 62, 63) and k >= 57:
            add("altos", m, t, k, d * 0.966, 0.32, "sing", "arc", "double", 0.008)
        elif 25 <= m <= 32 or 64 <= m < 72 or 97 <= m < 104:
            add(
                "violin2" if k >= 55 else "celli",
                m,
                t,
                k,
                d * 0.961,
                0.379,
                "sing",
                "arc",
                "double",
                0.009,
            )
            if m >= 68 and m <= 71 and k <= 72:
                add("firsts", m, t, k + 12, d * 0.95, 0.44, "sing", "arc", "double")
        elif 89 <= m < 97:
            add(
                "bassclarinet" if k < 62 else "oboes",
                m,
                t,
                k,
                d * 0.87,
                0.253,
                "air",
                "arc",
                "double",
            )
        elif m in (110, 111):
            add("violin1", m, t, k, d * 0.95, 0.385, "sing", "arc", "double")

    # Let the suspended Ab resolve to G over the running bass before the chorus pickup.
    for m, root in enumerate((51, 50, 48, 44), 1):
        for i in range(8 if m != 4 else 4):
            t = i * 0.5
            key = root if not i % 2 else (63 if i == 3 else 58)
            g = [0.56, 0.38, 0.43, 0.475, 0.49, 0.37, 0.39, 0.38][i]
            add("harp", m, t, key, 0.98, g, "pluck")
            add("piano", m, t, key, 0.73, 0.61 * g, "key")
            if i % 2 == 0:
                add("celloshort", m, t, key, 0.45, 0.328, "pizz", "fall")
            elif m >= 2:
                add("violashort", m, t, key, 0.33, 0.27, "pizz", "fall")
        add("basses", m, 0, root - 12, 3.63 if m < 4 else 1.55, 0.38, "leg", "swell")
        add("horn2", m, 0, 58, 3.45 if m < 4 else 1.6, 0.224, "air", "arc")
        if m >= 2:
            add("celli", m, 0, root, 3.34 if m < 4 else 1.3, 0.27, "leg", "rise")
            add("altos", m, 1.5, 63, 2.35 if m < 4 else 0.38, 0.213, "leg", "swell")
        if m == 2:
            flight(m, 2.5, [70, 72, 75, 77, 79, 77], 0.25, partner="keys")
        if m == 3:
            hit("triangle", 3, 0, 0.152)
            add("violin2", 3, 0, 70, 3.86, 0.315, "trem", "rise")
            flight(3, 2, [63, 65, 67, 68, 70, 72, 75, 77], 0.298, "clarinet", partner="bow")
    roll(4, 0, 44, 0.83, 3.96)
    lift(4, 1.5, 2.42, 43, 93, 0.318)
    hit("chimes", 4, 1.5, 0.183, 2.52)
    for i, v in enumerate([0.128, 0.173, 0.22, 0.268]):
        hit("snare", 4, 3 + i * 0.25, v, 0.35)
    accent(5, 0, 39, 70, 1.075)
    hit("gong", 5, 0, 0.178, 3.9)
    hit("susp", 5, 0.015, 0.31, 3)
    add("tubular", 5, 0, 63, 2.34, 0.26, "pluck")

    # Exchanges grow from two bars to eight. The responses are different on each return.
    for m, t, notes, g, desk, partner in [
        (5, 0.15, [67, 68, 70, 72, 75], 0.31, "clarinet", "keys"),
        (6, 2, [82, 80, 79, 77, 75, 74, 72, 70], 0.329, "flute", "bow"),
        (7, 0.25, [79, 77, 75, 72, 70], 0.36, "flute", "piccolo"),
        (8, 2.5, [58, 62, 65, 67, 70, 74], 0.37, "clarinet", "bow"),
        (10, 0.25, [82, 79, 77, 75, 72, 70], 0.367, "flute", "keys"),
        (11, 2.5, [65, 67, 69, 70, 72, 75], 0.325, "oboe", "bow"),
        (12, 2, [70, 72, 74, 75, 77, 79, 80, 82], 0.333, "flute", "piccolo"),
        (13, 0.5, [63, 65, 67, 70, 75], 0.331, "clarinet", None),
        (14, 1.75, [82, 80, 77, 74, 72, 70], 0.29, "flute", "keys"),
        (15, 2, [63, 67, 70, 72, 75, 77, 79, 82], 0.336, "flute", "bow"),
        (18, 0.15, [75, 77, 79, 77, 74], 0.288, "flute", "keys"),
        (20, 0.25, [75, 72, 70, 68], 0.292, "oboe", None),
        (21, 0.5, [70, 67, 63, 62, 63, 67, 70], 0.273, "clarinet", None),
        (23, 1, [63, 67, 70, 72, 75, 77, 79, 82], 0.314, "flute", None),
        (26, 0.1, [65, 67, 70, 74, 77], 0.27, "flute", None),
        (28, 0.15, [74, 70, 67, 65, 62], 0.31, "clarinet", None),
        (32, 0, [70, 72, 75, 77, 80, 82], 0.34, "flute", "bow"),
        (34, 0.17, [75, 77, 79, 82, 84], 0.357, "flute", "piccolo"),
        (36, 0.08, [70, 72, 75, 77, 79], 0.312, "clarinet", "keys"),
        (39, 0.15, [67, 70, 75, 77, 79, 82], 0.389, "flute", "bow"),
        (42, 0.13, [75, 72, 70, 67, 65], 0.327, "oboe", None),
        (44, 0.33, [67, 70, 72, 75, 79], 0.34, "flute", "keys"),
        (47, 0.15, [82, 79, 77, 75, 70, 67, 65], 0.38, "flute", "bow"),
        (50, 0.5, [58, 63, 67, 70, 75, 77, 79, 82], 0.39, "clarinet", "bow"),
        (53, 0.5, [84, 82, 80, 79, 77, 75], 0.268, "flute", None),
        (54, 2, [67, 70, 75, 77, 79, 82, 87, 89], 0.32, "flute", "piccolo"),
        (57, 0.08, [70, 74, 77, 79, 77], 0.329, "flute", "keys"),
        (59, 0.25, [72, 70, 68, 67, 65], 0.3, "clarinet", None),
        (62, 0.63, [67, 70, 72, 75, 79, 77, 75], 0.306, "flute", "bow"),
        (65, 1, [77, 75, 74, 72, 70, 68, 65], 0.302, "flute", None),
        (68, 1, [60, 63, 67, 70, 72], 0.33, "clarinet", "keys"),
        (73, 0.07, [70, 75, 77, 79, 82, 87], 0.367, "flute", "piccolo"),
        (75, 0.1, [84, 82, 79, 77, 75], 0.39, "flute", "keys"),
        (78, 0.18, [82, 79, 77, 75, 72, 70], 0.341, "oboe", "bow"),
        (81, 0.14, [63, 67, 70, 75, 79], 0.31, "clarinet", None),
        (83, 0.06, [72, 75, 77, 79, 82], 0.365, "flute", "piccolo"),
        (86, 0.09, [82, 79, 77, 75, 70], 0.374, "flute", "keys"),
        (92, 0.62, [58, 62, 65, 68, 70], 0.32, "clarinet", None),
        (94, 0.5, [80, 79, 77, 75, 72, 70, 68, 67], 0.28, "flute", "keys"),
        (96, 0.26, [65, 68, 70, 74, 77], 0.34, "clarinet", "bow"),
        (103, 0.08, [58, 63, 65, 68, 70, 75, 77, 80], 0.365, "clarinet", "bow"),
        (107, 0.41, [70, 72, 75, 79], 0.262, "flute", None),
        (113, 0.56, [67, 70, 75, 77], 0.39, "flute", "bow"),
        (115, 0.07, [82, 79, 77, 75, 72], 0.39, "flute", "piccolo"),
        (116, 0.25, [58, 62, 65, 67, 70, 74, 77], 0.31, "clarinet", "bow"),
        (118, 0.25, [87, 82, 79, 77, 75], 0.41, "flute", "keys"),
        (121, 0.2, [70, 67, 63, 62, 63], 0.377, "clarinet", None),
        (123, 0.16, [72, 75, 79, 82, 84], 0.34, "flute", "bow"),
        (126, 0.25, [75, 77, 79, 82, 84, 87], 0.413, "flute", "piccolo"),
        (129, 0.24, [63, 67, 70, 75, 77, 79, 82, 87], 0.35, "flute", "keys"),
        (132, 0.25, [79, 77, 74, 70, 67, 65, 62], 0.337, "clarinet", "bow"),
        (134, 0.27, [70, 72, 75, 77, 79, 82], 0.305, "flute", "keys"),
        (137, 0.12, [67, 70, 75, 77, 79, 82], 0.394, "flute", "piccolo"),
        (139, 1.5, [68, 70, 72, 75, 77, 80, 82, 84], 0.38, "flute", "bow"),
    ]:
        flight(m, t, notes, g, desk, partner=partner)
    # Syncopated call and response: low strings on the beat, reed/harp echo just behind.
    for m in [17, 19, 21, 23, 56, 58, 60, 62, 89, 91, 93, 95]:
        for j in range(2):
            h = chords[m + j]
            b = nearest(h.bass, 36)
            g = 0.91 if m < 24 else 1.025
            if m >= 89:
                g *= 0.86
            add("celli", m + j, 0, b + 12, 1.28, 0.34 * g, "leg", "fall")
            add("viola", m + j, 1.46, voice(h.pcs, 58), 1.96, 0.211 * g, "air", "swell")
            if m in (19, 21, 23, 58, 60, 62, 93, 95):
                add("seconds", m + j, 0.47, voice(h.pcs, 70), 2.94, 0.189 * g, "air", "swell")
            for i, t in enumerate([0.5, 1.25, 2.5, 3.25] if not j else [0.75, 1.5, 2.25, 2.75]):
                k = voice(h.pcs, [58, 66, 63, 69][i])
                add("piano", m + j, t, k, 0.47, (0.205 if i % 2 else 0.251) * g, "key", "fall")
                if m >= 56 and m < 89:
                    add("xylo", m + j, t, k + 12, 0.18, 0.134 if i % 2 else 0.151, "pluck")
                if m < 89 and i % 2:
                    add("clarinets", m + j, t, voice(h.pcs, 63), 0.295, 0.165, "leg", "fall")
            if m < 89 and (m > 17 or j):
                hit("tambourine", m + j, 1, 0.143, 0.4)
                hit("triangle", m + j, 3, 0.095, 0.42)
            if 56 <= m < 89:
                hit("bassdrum", m + j, 0, 0.417, 1)
                if j:
                    hit("sleigh", m + j, 3, 0.17, 0.86)

    # Let the moving inner voice cross the held melody at the ends of two-bar phrases.
    for m, line, inst, g in [
        (5, [51, 55, 58, 63, 62, 58, 53, 50, 48, 51, 55, 58, 55, 53, 50, 46], "celli", 0.426),
        (9, [60, 63, 68, 67, 63, 58, 55, 58], "coranglais", 0.337),
        (25, [55, 58, 63, 67, 65, 62, 58, 53, 56, 60, 63, 68, 67, 65, 62, 58], "altos", 0.326),
        (34, [67, 70, 75, 74, 70, 65, 62, 65, 67, 70, 72, 75, 74, 70, 67, 65], "seconds", 0.368),
        (38, [68, 63, 60, 63, 67, 63, 58, 55], "horn2", 0.367),
        (42, [51, 55, 58, 63, 62, 58, 53, 50, 48, 51, 55, 60, 58, 55, 53, 50], "celli", 0.49),
        (64, [67, 70, 75, 72, 70, 65, 62, 65, 68, 72, 75, 77, 75, 70, 65, 62], "seconds", 0.338),
        (73, [63, 58, 55, 51, 53, 58, 62, 65, 67, 63, 60, 55, 53, 55, 58, 62], "horn2", 0.41),
        (77, [68, 63, 60, 63, 67, 70, 75, 70], "oboes", 0.343),
        (81, [67, 70, 75, 74, 70, 65, 62, 65, 67, 70, 72, 75, 74, 70, 67, 65], "seconds", 0.42),
        (89, [67, 63, 60, 58, 60, 63, 68, 70, 67, 63, 58, 55, 53, 58, 62, 65], "altos", 0.262),
        (97, [67, 70, 72, 75, 72, 68, 63, 60, 58, 63, 67, 70, 68, 65, 62, 58], "seconds", 0.334),
        (113, [63, 58, 55, 51, 50, 53, 58, 62, 63, 60, 55, 51, 53, 55, 58, 62], "celli", 0.512),
        (117, [68, 72, 75, 72, 70, 67, 63, 58], "coranglais", 0.373),
        (121, [75, 70, 67, 63, 65, 70, 74, 77, 79, 75, 72, 70, 67, 65, 62, 58], "seconds", 0.457),
        (129, [67, 63, 58, 55, 58, 63, 67, 70, 72, 67, 63, 60, 58, 55, 53, 50], "horn2", 0.39),
        (137, [51, 55, 58, 63, 62, 58, 53, 50, 48, 51, 56, 60], "celli", 0.455),
    ]:
        end = beat(m) + len(line)
        events[:] = [
            e
            for e in events
            if not (e.name == inst and e.role != "theme" and beat(m) <= e.beat < end)
        ]
        for i, k in enumerate(line):
            t = (0, 1.5, 2, 3)[i % 4]
            d = (1.46, 0.49, 0.94, 0.83)[i % 4]
            if m == 113 and i == 0:
                t, d = 0.5, 0.9
            add(
                inst,
                m + i // 4,
                t,
                k,
                d,
                g * (1.03 if i % 2 == 0 else 0.88),
                "sing",
                "arc",
                "counter",
                0.009,
            )
    # Release into both verses. Bass remains in motion even during the drop.
    for m in (16, 55):
        root = 32 if m == 16 else 34
        accent(m, 0, root, 68 if m == 16 else 70, 0.855, True)
        for i, k in enumerate([75, 72, 70, 68] if m == 16 else [77, 75, 74, 70]):
            add("harp2", m, i * 0.25, k, 0.83, 0.32, "pluck")
            add("celeste", m, i * 0.25, k + 12, 0.74, 0.184, "pluck")
        add("bass", m, 2, root, 1.24, 0.274, "leg", "fall")
        add("piano", m, 2.5, 58, 0.84, 0.21, "key")
        add("vlnshort", m, 3.5, 63, 0.24, 0.22, "pizz")
    # Two builds and the false start before the final declaration.
    for m in (33, 72):
        roll(m - 1, 1, 46, 0.85, 2.96)
        lift(m - 1, 2, 1.97, 45, 86, 0.29)
        for i, vol in enumerate((0.95, 0.78, 0.88)):
            accent(m, i * 0.5, 37, 66 if i < 2 else 65, vol, i == 0)
        hit("cymbal", m, 0, 0.32, 1.17)
        if m == 72:
            flight(72, 1.55, [56, 58, 61, 65, 68, 70, 73, 77], 0.284, "clarinet", 0.24)
            add("basses", m, 0, 37, 3.45, 0.54, "leg", "arc")
        lift(m, 2.82, 1.14, 56, 93, 0.337)
        roll(m, 2.5, 46, 0.795, 1.45)
        for j, v in enumerate([0.14, 0.165, 0.22, 0.256, 0.285, 0.346]):
            hit("snare", m, 3 + j / 6, v, 0.26)
    for m, root in ((12, 34), (41, 34), (49, 34), (80, 34), (88, 35), (120, 34), (128, 34)):
        g = 1.08 if m >= 80 else 0.992
        roll(m, 0.25, 46, 0.705 * g, 3.69)
        lift(m, 2.5, 1.44, 46, 91, 0.29 * g)
        if m in (41, 80):
            accent(m, 1, 34, 68, 0.92)
        if m in (49, 88, 120, 128):
            accent(m, 2.5, root, 65, 0.93)
            accent(m, 3.25, root, 65, 0.77)
        for j, v in enumerate([0.142, 0.105, 0.19, 0.15, 0.22, 0.266]):
            hit("snare", m, 3 + j / 6, v * g, 0.33)
    for m in (5, 9, 13, 29, 34, 38, 46, 50, 60, 68, 73, 77, 85, 97, 101, 117, 125, 129, 133, 137):
        h = chords[m]
        b = nearest(h.bass, 36)
        k = voice(h.pcs, 71)
        if m != 5:
            accent(m, 0, b, k, 0.765)
        if m in (5, 34, 73, 117, 125, 129, 137):
            hit("sleigh", m, 0, 0.22, 1.17)
        if m in (13, 29, 46, 68, 85, 101, 117, 125, 133):
            hit("cymbal", m, 0, 0.389, 2.37)
            hit("bassdrum", m, 0, 0.82, 1.56)

    # The final quiet statement has a pulse even when only the piano and harp remain.
    accent(104, 0, 34, 65, 0.86, True)
    add("harp", 104, 0.5, 58, 0.75, 0.32, "pluck")
    add("piano", 104, 0.5, 53, 0.66, 0.35, "key")
    for m in (105, 106, 107, 108, 109, 110, 111, 112):
        h = chords[m]
        b = nearest(h.bass, 36)
        g = 0.84 + 0.065 * (m - 105)
        if m < 108:
            add("piano", m, 0, b, 2.24, 0.355 * g, "key")
            for j, t in enumerate([0, 0.5, 1, 1.5, 2, 2.5, 3, 3.5]):
                k = h.tones(48, 73)[[0, 2, 3, 5, 4, 3, 2, 4][j]]
                add("harp2", m, t, k, 0.89, 0.235 * g, "pluck")
            add("cellosolo", m, 0, b + 12, 3.26, 0.205 * g, "air", "swell")
        if m >= 107:
            add("celli", m, 0, b + 12, 2.37, 0.247 * g, "leg", "rise")
            if m < 111:
                for j in range(8):
                    v = [0.32, 0.17, 0.21, 0.19, 0.26, 0.18, 0.29, 0.22][j]
                    add(
                        "violashort",
                        m,
                        j * 0.5,
                        voice(h.pcs, 53 if not j % 2 else 59),
                        0.28,
                        v * g,
                        "pizz" if m < 109 else "spic",
                        "fall",
                    )
        if 108 <= m <= 110:
            add("seconds", m, 0, voice(h.pcs, 68), 3.61, 0.241 * g, "leg", "rise")
            add("horn2", m, 0.64, voice(h.pcs, 60), 2.8, 0.254 * g, "leg", "swell")
        if m in (109, 110):
            for j in range(16):
                if j % 8 in (1, 4):
                    continue
                k = h.tones(60, 82)[[0, 1, 2, 1, 3, 2, 4, 3][j % 8]]
                add("vlnshort", m, 0.25 * j, k, 0.187, (0.165 + 0.012 * j) * g, "spic", "arc")
    roll(110, 1.5, 46, 0.63, 2.44)
    accent(111, 0, 32, 72, 0.89, True)
    hit("susp", 111, 0, 0.227, 1.24)
    # Cut off together. Do not let any long background note hang across the break.
    for i, e in enumerate(events):
        if (
            e.role != "theme"
            and beat(111) <= e.beat < beat(111, 2.42)
            and e.dur + e.beat > beat(111, 2.43)
        ):
            events[i] = e._replace(dur=beat(111, 2.43) - e.beat)
    accent(112, 0, 34, 65, 1, True)
    add("bass", 112, 0, 34, 2.51, 0.44, "leg", "arc")
    lift(112, 1.55, 2.4, 39, 94, 0.36)
    roll(112, 0.55, 46, 0.99, 3.32)
    for j in range(12):
        hit("snare", 112, 2 + j / 6, 0.118 + 0.018 * j, 0.35)
    accent(113, 0.5, 39, 70, 1.21, True)
    for name, k, g in [
        ("basses", 39, 0.78),
        ("celli", 51, 0.45),
        ("altos", 55, 0.37),
        ("horn4", 51, 0.42),
        ("tuba", 39, 0.48),
        ("seconds", 67, 0.43),
        ("trombones", 46, 0.342),
        ("horn2", 55, 0.38),
        ("horns", 63, 0.34),
    ]:
        add(name, 113, 0.5, k, 2.52, g, "leg", "arc")
    hit("cymbal", 113, 0.48, 0.61, 3.69)
    hit("susp", 113, 0.5, 0.34, 3.77)
    hit("gong", 113, 0.5, 0.284, 4.46)
    add("tubular", 113, 0.5, 63, 2.78, 0.37, "pluck")
    if choir:
        for k in (51, 58, 67, 75):
            add("choirhigh" if k >= 67 else "choirlow", 113, 0.5, k, 3.24, 0.317, "air", "arc")
    # Last exchange and closing fanfare. Finish the ascending figures before the chord.
    for m in (117, 125, 129, 137):
        lift(m - 1, 2.5, 1.48, 50, 91, 0.27)
        hit("chimes", m - 1, 3, 0.166, 1.25)
    for m in (137, 138, 139):
        h = chords[m]
        for i, t in enumerate([0, 0.75, 1.5, 2.5, 3]):
            add(
                "trumpet",
                m,
                t,
                voice(h.pcs, [67, 70, 75, 74, 70][i]),
                0.33,
                0.374 if i % 2 else 0.435,
                "marc",
                "fall",
                "counter",
            )
            if i % 2 == 0:
                hit("snare", m, t, 0.26, 0.33)
    for j, t in enumerate([0, 0.75, 1.5, 2.5]):
        accent(140, t, 34, 63 if j < 3 else 65, 1.04 - j * 0.034, j in (0, 2))
    lift(140, 0.5, 2.54, 46, 94, 0.421)
    roll(140, 0.23, 46, 1.09, 3.22)
    for j in range(12):
        hit("snare", 140, 1.5 + j / 6, 0.162 + 0.0149 * j, 0.28)
    accent(141, 0, 39, 70, 1.066, True)
    for name, k, g in [
        ("basses", 39, 0.75),
        ("tuba", 39, 0.432),
        ("celli", 51, 0.495),
        ("viola", 55, 0.335),
        ("altos", 58, 0.3),
        ("seconds", 70, 0.36),
        ("violin1", 75, 0.582),
        ("violin2", 79, 0.352),
        ("basstrombone", 39, 0.3),
        ("trombones", 46, 0.319),
        ("horn4", 51, 0.32),
        ("horn2", 55, 0.34),
        ("horns", 58, 0.32),
        ("horn", 63, 0.405),
        ("trumpets", 70, 0.27),
        ("flutes", 87, 0.24),
        ("oboes", 67, 0.202),
        ("clarinets", 65, 0.183),
        ("bassoons", 51, 0.24),
        ("piccolo", 87, 0.135),
    ]:
        add(name, 141, 0, k, 3.496, g, "leg", "arc")
    if choir:
        for k in (51, 58, 67, 75):
            add("choirhigh" if k >= 67 else "choirlow", 141, 0, k, 3.35, 0.36, "air", "arc")
    for name, k, g in [
        ("tubular", 63, 0.365),
        ("bells", 87, 0.244),
        ("celeste", 79, 0.28),
        ("harp", 51, 0.44),
        ("harp2", 70, 0.33),
    ]:
        add(name, 141, 0, k, 3.195, g, "pluck")
    hit("gong", 141, 0, 0.25, 4)
    hit("susp", 141, 0, 0.42, 4)
    hit("cymbal", 141, 0.005, 0.53, 3.72)
    # Give the refrain different rhythmic profiles at each return. Make the close
    # exchanges read as a single line by leaving the answering desk clear.
    for m in (
        5,
        6,
        7,
        8,
        9,
        10,
        11,
        34,
        35,
        36,
        37,
        38,
        39,
        40,
        73,
        74,
        75,
        76,
        77,
        78,
        79,
        113,
        114,
        115,
        116,
        117,
        118,
        119,
        125,
        126,
        127,
        137,
        138,
        139,
    ):
        h = chords[m]
        b = nearest(h.bass, 36)
        full = m >= 73
        for j, t in enumerate((0.75, 1.5, 2.5, 3.5) if m % 2 else (0.5, 1.5, 2.75, 3.5)):
            if m == 113 and j == 0:
                continue
            k = voice(h.pcs, [51, 55, 50, 46][j])
            if j in (1, 3):
                add("bass", m, t, b, 0.38, 0.48 if full else 0.374, "leg", "fall")
                add("bassoons", m, t, place(b, 38, 49), 0.37, 0.256, "leg", "fall")
            elif full:
                add("marimba", m, t, k, 0.38, 0.202, "pluck")
        if m in (6, 8, 10, 35, 37, 39, 74, 76, 78, 114, 116, 118, 126, 138):
            for j, t in enumerate((0.5, 1, 1.5, 2, 2.5, 3, 3.5)):
                if j in (0, 2, 6):
                    hit("tambourine", m, t, 0.137 if j != 6 else 0.201, 0.37)
                if j in (1, 5):
                    hit("snare", m, t, 0.212, 0.29)
            if m not in (10, 35, 74, 114):
                hit("bassdrum", m, 2.5, 0.47, 0.78)
        if m in (5, 7, 34, 36, 38, 73, 75, 77, 115, 117, 125):
            # Fast diatonic contrary motion on a long vocal note.
            top = voice(h.pcs, 79)
            step = [
                a for a in range(top - 12, top + 4) if a % 12 in (0, 2, 3, 5, 7, 8, 10) or a == top
            ]
            index = step.index(top)
            for i, z in enumerate([0, 1, 2, 3, 2, 4]):
                add(
                    "vlnshort",
                    m,
                    i * 0.25,
                    step[index - z],
                    0.182,
                    0.32 + 0.015 * i,
                    "spic",
                    "fall",
                    "counter",
                )
    # Second halves consciously thin out: tuned percussion and two winds
    # take over the figures while the cellos and horn answer in another register.
    for m in (42, 43, 44, 45, 81, 82, 83, 84, 121, 122, 123, 124):
        h = chords[m]
        ns = h.tones(56, 83)
        for j, t in enumerate([0, 0.5, 0.75, 1.5, 2, 2.75, 3, 3.5]):
            k = ns[
                min(
                    len(ns) - 1,
                    ([0, 2, 3, 4, 2, 5, 4, 3] if m % 2 else [4, 3, 2, 0, 5, 4, 3, 1])[j],
                )
            ]
            add("piano", m, t, k, 0.464, (0.325 if j in (0, 3, 5) else 0.24), "key")
            if j % 2:
                add(
                    "celeste" if m >= 81 else "marimba",
                    m,
                    t,
                    k + 12 if k < 80 else k,
                    0.485,
                    0.241,
                    "pluck",
                )
        if m in (43, 82, 122):
            flight(m, 2, [77, 75, 74, 72, 70, 68, 67, 65], 0.408, "flute", partner="bow")

    # Across the original last long vocal note, replay the opening gesture without
    # cutting short the cadence. The upper line takes it back in the following bar.
    for i, k in enumerate([51, 58, 51, 63, 51, 58, 51, 58]):
        add("harp", 121, 0.5 * i, k, 0.85, 0.38, "pluck")
    for i, k in enumerate([68, 67]):
        add("oboe", 121, i * 1.5, k, 1.42 if not i else 2.32, 0.456, "sing", "arc", "counter")
    # Wordless answers for the alternate performance.
    if choir:
        for m, voices in [
            (6, [50, 58, 65, 74]),
            (10, [51, 58, 67, 75]),
            (39, [51, 58, 67, 75]),
            (74, [50, 58, 65, 74]),
            (78, [51, 58, 67, 75]),
            (86, [51, 58, 67, 75]),
            (121, [51, 58, 67, 75]),
            (123, [48, 55, 67, 72]),
            (138, [50, 58, 65, 74]),
        ]:
            for j, k in enumerate(voices):
                add(
                    "choirhigh" if j >= 2 else "choirlow",
                    m,
                    0.016 * j,
                    k,
                    2.41,
                    0.271,
                    "air",
                    "fall",
                )
        for m in (4, 112):
            for k in [44, 51, 68, 72] if m == 4 else [46, 53, 65, 70]:
                add("choirhigh" if k >= 65 else "choirlow", m, 0.05, k, 3.6, 0.273, "air", "rise")
        for m in (110, 111, 132, 136):
            h = chords[m]
            for j, (pc, target) in enumerate(zip(h.pcs[:3], (48, 59, 73))):
                add(
                    "choirhigh" if j == 2 else "choirlow",
                    m,
                    0.09 * j,
                    nearest(pc, target),
                    1.95 if m == 111 else 3.25,
                    0.25,
                    "air",
                    "swell",
                )
    # Retain the main line or the louder attack where two parts coincide on one desk.
    unisons = {}
    for e in events:
        key = (e.name, round(e.beat, 6), e.key)
        prev = unisons.get(key)
        if prev is None or e.role == "theme" or (prev.role != "theme" and e.vol > prev.vol):
            unisons[key] = e
    events[:] = list(unisons.values())
    for i, e in enumerate(events):
        m = clock.bar_at(e.beat)
        if e.name == "tambourine":
            events[i] = e._replace(vol=e.vol * (0.42 if m < 34 or 56 <= m <= 68 else 0.82))
    return {
        "reed": [
            (1, -0.8),
            (4, 0),
            (17, 0.54),
            (21, 1.19),
            (25, 0),
            (58, 0),
            (60, 1.05),
            (63, 1.2),
            (64, 0),
        ],
        "choir": [
            (1, 1.5),
            (9, 0.83),
            (34, 0.62),
            (73, 1.36),
            (113, 1.99),
            (122, 0.22),
            (125, 1.33),
            (141, 1.34),
        ],
        "master": [
            (1, 0.75),
            (3, 0.61),
            (4.5, 0),
            (5, 0.78),
            (9, 0.26),
            (12, 0.1),
            (15, -0.24),
            (16.2, -0.53),
            (17, -0.25),
            (23, 0.18),
            (25, 0),
            (29, -0.43),
            (32, 0.38),
            (33.25, -0.38),
            (34, 0.92),
            (39, 0.12),
            (41, 0.25),
            (42, 0.2),
            (46, 0.42),
            (49, 0.79),
            (50, -0.32),
            (53, -0.58),
            (55, 0.02),
            (56, -0.43),
            (63, -0.14),
            (64, 0.21),
            (68, 0.32),
            (71, 0.52),
            (72, -0.28),
            (73, 1.25),
            (77, 0.75),
            (80, 0.36),
            (81, 0.28),
            (85, 1.01),
            (88, 0.72),
            (89, -0.79),
            (93, -0.57),
            (97, -0.28),
            (101, 0.23),
            (103, 1),
            (104, -0.11),
            (104.5, -1.56),
            (107, -1.09),
            (109, -0.51),
            (110.9, 0.22),
            (111.7, -0.65),
            (112.83, -0.12),
            (113.14, 1.94),
            (117, 1.44),
            (120, 1.05),
            (121, -0.39),
            (123, 0.29),
            (125, 1.37),
            (128, 1.72),
            (129, 0.43),
            (132, -0.22),
            (136, -0.6),
            (137, 0.74),
            (140, 1.17),
            (141, 1.6),
            (142, -0.44),
        ],
        "brass": [
            (1, -0.83),
            (5, 0.49),
            (12, 0.05),
            (17, -1),
            (33, 0.23),
            (45, -0.26),
            (73, 0.53),
            (88, 0.58),
            (89, -1.43),
            (101, 0.23),
            (113, 0.98),
            (127, 1.16),
            (130, -0.45),
            (137, 0.92),
            (141, 1.2),
        ],
        "short": [
            (1, -0.45),
            (4, 0.93),
            (14, 1),
            (17, -0.93),
            (23, 0.13),
            (30, 1.15),
            (50, 0.72),
            (56, -0.32),
            (62, 0.87),
            (74, 1.48),
            (88, 1.09),
            (90, -0.85),
            (99, 0.53),
            (108, 0.45),
            (113, 1.35),
            (140, 0.48),
        ],
        "wind": [
            (1, -0.69),
            (4, 0.06),
            (17, -0.35),
            (23, 0.48),
            (33, 0.32),
            (50, 0.01),
            (56, -0.25),
            (73, 0.34),
            (85, 0.11),
            (97, -0.48),
            (112, 0.09),
            (121, 0.73),
            (141, 0.37),
        ],
    }
