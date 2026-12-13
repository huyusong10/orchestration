"""LONGMAN's short pickup, two contrasting voices and a return from the exposed refrain."""

from orchestra.instruments import FIXED, group
from orchestra.model import Event
from orchestra.techniques import nearest, voice


def arrange(song, events, choices):
    clock = song.clock
    beat = clock.bar_beat
    first = {h.bar: h for h in reversed(song.harmony)}
    parts = {c["id"]: c for c in choices}
    lead = {m: parts[s.id] for s in song.sections for m in range(s.first, s.end)}
    full = set(range(22, 38)) | set(range(57, 73)) | set(range(97, 113))

    # Keep the concert desks in the big sections. Reserve the guitar figure,
    # stops, late half-time entrance and sustained last chord for the song.
    def keep(e, m, t):
        if (
            e.role in ("theme", "double")
            or m <= 12
            or m in (21, 38, 39, 56, 88, 112)
            or 89 <= m <= 96
            or m >= 113
        ):
            return False
        if m in (20, 55, 87) and t >= 3:
            return False
        if m in (29, 37, 64, 72, 104) and t >= 1.45:
            return False
        if e.name in ("snare", "tambourine", "belltree", "bassdrum", "swell", "timproll"):
            return False
        if (
            m in (13, 14, 17, 18, 48, 49, 73, 74, 77, 78, 100, 101)
            and e.role == "counter"
            and e.name != "cello"
        ):
            return False
        if m in (30, 31, 65, 66, 73, 74, 81, 82, 105, 106) and group(e) in (
            "heavy",
            "brass",
            "bells",
        ):
            return False
        if 40 <= m <= 43 and e.name not in (
            "bass",
            "violashort",
            "celloshort",
            "harp",
            "harp2",
            "vlnshort",
            "marimba",
        ):
            return False
        if 97 <= m <= 100 and e.name in ("vlnshort", "violashort", "celloshort", "celeste"):
            return t % 1 in (0, 0.5)
        return True

    retained = []
    for e in events:
        m = clock.bar_at(e.beat)
        t = e.beat - beat(m)
        if keep(e, m, t):
            if m in (20, 55, 87) and e.dur + t > 3:
                e = e._replace(dur=3 - t)
            if m in (29, 37, 64, 72, 104) and e.dur + t > 1.45:
                e = e._replace(dur=1.45 - t)
            if e.role == "counter" and m in full:
                e = e._replace(vol=e.vol * 0.80)
            retained.append(e)
    events[:] = retained

    def put(name, m, t, k, d, v, style="leg", shape="arc", role="accomp", lag=0):
        events.append(Event(name, beat(m, t), k, d, v, style, shape, role, lag))

    def hit(name, m, t, v, d=1.35):
        put(name, m, t, FIXED[name], d, v, "hit", "plain", "percussion")

    def strings(m, t, keys, d, v, shape="swell"):
        for i, (desk, k) in enumerate(
            zip(("basses", "celli", "altos", "seconds", "violin2"), keys)
        ):
            put(
                desk,
                m,
                t,
                k,
                d,
                v * (1.24 if i == 0 else 0.89 if i == 4 else 1),
                "leg",
                shape,
                lag=0.004 * i - 0.006,
            )

    # Before the singer enters, the lower picking pattern carries the melody.
    # Let the right-hand answer fall behind the alternating bass and open strings.
    for t, k, d, v in [
        (0, 68, 1.45, 0.49),
        (1.5, 67, 3.95, 0.31),
        (3, 63, 1.72, 0.14),
        (8, 68, 1.48, 0.43),
        (9.5, 67, 1.47, 0.32),
        (11, 70, 2.27, 0.38),
        (12.5, 63, 1.5, 0.17),
    ]:
        put("harp2", 1, t, k, d, v * 1.29, "pluck")
        if k >= 67:
            put("violin2", 1, t, k, 0.41, 0.56 * v, "pizz", "fall", lag=0.006)
            put("seconds", 1, t + 0.05, k, d * 0.88, 0.264 * v, "air", "fall", lag=0.009)
    # Tiny percussive highlights on the two pronounced finger attacks.
    put("xylo", 1, 0, 87, 0.15, 0.268, "pluck", "fall", lag=-0.002)
    put("xylo", 2, 2, 89, 0.10, 0.312, "pluck", "fall", lag=-0.008)
    put("marimba", 2, 2, 77, 0.12, 0.207, "pluck", "fall", lag=-0.006)
    for m in range(1, 13):
        root = [51, 50, 48, 44][(m - 1) % 4]
        for i in range(8):
            t = i / 2
            if beat(m, t) < 13.5:
                continue
            k = root if i % 2 == 0 else 63 if i == 3 else 58
            vol = (0.495 if i % 2 == 0 else 0.347) * (1 if m < 9 else 0.74)
            put(
                "guitar",
                m,
                t,
                k,
                0.77 if i % 2 == 0 else 1.1,
                vol,
                "pluck",
                "plain",
                lag=0.006 if i % 2 else -0.006,
            )
        if m < 5:
            continue
        put("basses", m, 0, root - 12, 3.94, 0.465, "leg", "fall")
        if m >= 7:
            put(
                "altos",
                m,
                0.45,
                58 if m <= 9 else voice(first[m].pcs, 58),
                3.37,
                0.203,
                "air",
                "swell",
            )
        if m >= 9:
            put("seconds", m, 0, voice(first[m].pcs, 67), 3.84, 0.222, "leg", "swell")
            for i, t in enumerate((0, 0.75, 1.5, 2.5, 3)):
                put(
                    "celloshort",
                    m,
                    t,
                    root - 12 if root >= 48 else root,
                    0.42,
                    0.343 if i in (0, 2) else 0.258,
                    "pizz",
                )
                if i in (2, 3, 4):
                    put("violashort", m, t, voice(first[m].pcs, 60), 0.35, 0.182, "pizz")
    for i, k in enumerate((35, 36, 38)):
        put("bass", 4, 2.5 + i * 0.5, k, 0.45, 0.421 + i * 0.074, "leg", "rise")
    for m, notes in [
        (6, [70, 67, 65]),
        (8, [63, 65, 67]),
        (11, [67, 65, 63, 58, 60]),
        (46, [67, 70, 75, 77, 75]),
    ]:
        for i, k in enumerate(notes):
            put(
                "flute" if k >= 60 else "clarinet",
                m,
                0.52 + i * 0.33 if m < 9 else 1.66 + i * 0.34,
                k,
                0.4,
                0.215 if m < 9 else 0.29,
                "leg",
                "fall",
                "counter",
            )

    # Use the actual vocal registers. Each change of singer includes the pickup.
    def voice_at(m, t, key):
        if m <= 12:
            return "cellosolo"
        if (m in (21, 56) and t >= 1.5) or (m == 96 and t >= 1.5):
            return "violin1"
        if m == 39 and t >= 1.5:
            return "solo"
        if 73 <= m <= 86:
            return (
                ("cellosolo" if m < 81 else "celli")
                if key <= 60
                else ("solo" if m < 81 else "firsts")
            )
        if (m == 88 and t >= 1.5) or 89 <= m < 96:
            return "solo"
        return lead[m]["lead"]

    for j, (b, k, d) in enumerate(song.melody):
        m = clock.bar_at(b)
        t = b - beat(m)
        if b < 13.5:
            i = round(t * 2)
            gain = [1.13, 0.636, 0.861, 0.71, 0.875, 0.618, 0.824, 0.605][i]
            if i == 0:
                gain *= (1.31, 0.715, 0.684, 0.865)[m - 1]
            put(
                "guitar",
                m,
                t,
                k,
                d,
                gain,
                "pluck",
                "plain",
                "theme",
                [0, 0.015, 0.007, 0.008, -0.001, -0.003, -0.014, -0.008][i],
            )
            continue
        name = voice_at(m, t, k)
        last, key, held = song.melody[j - 1]
        repeat = k == key and abs(last + held - b) < 0.01
        gain = 0.961 * lead[m]["intensity"] ** 0.59
        if name == "cellosolo":
            gain *= 1.044
        if t % 1 == 0:
            gain *= 1.024
        if repeat:
            gain *= 0.873
        if d < 0.38:
            gain *= 0.903
        if m in (4, 6, 8, 39) and t == 1.5:
            gain *= 0.77
        shape = "fall" if repeat or t >= 3.49 else "arc"
        put(name, m, t, k, d, gain, "sing", shape, "theme", -0.004 if repeat else 0)
        if (repeat and d <= 1) or (m in (4, 6, 8, 39, 41, 43) and t == 2):
            # Consonants and reiterations need a crisp new attack under the bow.
            desk = "celloshort" if k < 55 or name == "cellosolo" else "vlnshort"
            put(
                desk,
                m,
                t,
                k,
                min(0.22, d * 0.56),
                0.202 if m < 13 else 0.244,
                "spic",
                "fall",
                "double",
                -0.012,
            )

        def double(desk, pitch, v, art="sing", offset=0.009):
            put(desk, m, t, pitch, d * 0.974, v, art, shape, "double", offset)

        if 4 <= m <= 12:
            if m >= 9 and k >= 46:
                double("violin2", k + 12, 0.266 if m <= 10 else 0.334)
            if repeat or t % 1 == 0:
                double("piano", k, 0.133, "key", -0.013)
        elif 13 <= m <= 20:
            double("violin1", k + 12, 0.529 if m <= 16 else 0.639)
            if m >= 17:
                double("altos", k, 0.279)
        elif m in full or m in (21, 56, 96) and t >= 1.5:
            high = "firsts" if name == "violin1" else "violin1"
            amp = 0.677 if m >= 96 else 0.597 if m >= 57 else 0.573
            if m in (30, 31, 65, 66, 105, 106):
                amp *= 0.77
            double(high, k + 12, amp)
            double("violin2", k, 0.328)
            if m in (22, 24, 27, 36, 57, 58, 61, 66, 70, 97, 99, 102, 107, 109, 111):
                double("flutes", k + 12, 0.243, "sing", -0.009)
            if (t == 0 or d >= 0.95) and m not in (30, 31, 65, 66):
                double("horn", k - 12, 0.365)
            if m in (26, 28, 34, 63, 69, 71, 97, 98, 100, 101, 103, 108, 109):
                double("celli", k - 12, 0.357)
        elif 39 <= m <= 47:
            if m >= 42 and k >= 55:
                double("firsts", k, 0.288 if m < 44 else 0.4)
        elif 48 <= m <= 55 or 73 <= m <= 87:
            if m <= 55 or m >= 81:
                double("violin2", k if k >= 55 else k + 12, 0.413)
            if 52 <= m <= 55 or 85 <= m <= 87:
                double("firsts" if name != "firsts" else "violin1", k + 12, 0.406)
            if 73 <= m <= 80:
                double("altos" if k < 61 else "seconds", k, 0.298)
        elif 92 <= m < 96:
            double("violin2", k, 0.334)

    # The drum set's upbeats become low string strokes. Keep one clear
    # counter-line in each gap instead of competing with the sung rhythm.
    def run(m, t, notes, desk, v, step=0.25):
        for i, k in enumerate(notes):
            put(
                desk,
                m,
                t + i * step,
                k,
                step * 1.035,
                v * (0.84 + 0.22 * i / len(notes)),
                "leg",
                "fall",
                "counter",
                -0.012,
            )

    def roll(m, t, root, d, v):
        put("timproll", m, t, root, d, v, "roll", "rise", "percussion")
        hit("swell", m, t, 0.52 * v, d)

    def down(m, k, v, crash=False):
        hit("bassdrum", m, 0, 0.95 * v, 1.48)
        put("timpani", m, 0, nearest(k, 45), 1.23, 0.71 * v, "hit", "fall", "percussion")
        if crash:
            hit("cymbal", m, 0, 0.451 * v, 3.68)

    def lift(m, t, span, v):
        scale = [k for k in range(51, 89) if k % 12 in (0, 2, 3, 5, 7, 8, 10)]
        for i, k in enumerate(scale):
            f = i / len(scale)
            put(
                "harp" if i % 2 else "harp2",
                m,
                t + f**0.94 * span,
                k,
                0.88,
                v * (0.61 + 0.44 * f),
                "pluck",
            )

    # Hold the lower line through the vocal replies and the exposed bridge.
    verse_lifts = (13, 15, 17, 19, 48, 50, 52, 54)
    refrain_lifts = (22, 23, 24, 26, 30, 31, 32, 34, 36, 57, 58, 59, 61, 65, 66, 67, 69, 71)
    last_lifts = (97, 98, 99, 101, 103, 105, 106, 107, 109, 111)
    for m in sorted((*verse_lifts, *refrain_lifts, *range(73, 87), *last_lifts)):
        root = nearest(first[m].bass, 35)
        put("bass", m, 1.5, root, 1.92, 0.362, "leg", "fall")
        if 73 <= m <= 86:
            put("horn2", m, 0.41, voice(first[m].pcs, 57), 2.76, 0.33, "air", "swell")
            put("violin2", m, 0.32, voice(first[m].pcs, 69), 3.21, 0.255, "leg", "swell")
            for i, t in enumerate((0, 0.5, 1.5, 2.5, 3.5)):
                put(
                    "violashort",
                    m,
                    t,
                    voice(first[m].pcs, 57 if i % 2 else 62),
                    0.34,
                    0.31,
                    "spic",
                    "fall",
                )
    roll(12, 2, 44, 1.95, 0.637)
    for i, v in enumerate([0.132, 0.166, 0.217, 0.27]):
        hit("snare", 12, 3 + i / 4, v, 0.44)
    for m in (
        13,
        17,
        22,
        26,
        30,
        34,
        48,
        52,
        57,
        61,
        65,
        69,
        73,
        77,
        81,
        85,
        97,
        101,
        105,
        109,
        111,
    ):
        down(
            m,
            first[m].bass,
            1.09 if m in (22, 57, 101, 105) else 0.81,
            m in (13, 22, 30, 48, 57, 65, 81, 105, 109),
        )
    for m in range(13, 112):
        if 38 <= m < 48 or 88 <= m <= 96 or m in (21, 56):
            continue
        root = nearest(first[m].bass, 37)
        strong = m in full
        gain = 1.06 if strong else 0.82
        if m not in (29, 37, 64, 72, 104):
            for j, t in enumerate([1, 3]):
                hit("snare", m, t, gain * (0.236 if not j else 0.272), 0.39)
                if (strong and m % 4 in (1, 2)) or m in (19, 20, 54, 55, 85, 86):
                    hit("tambourine", m, t, gain * 0.161, 0.51)
            accents = (0.5, 2.5) if strong or m >= 81 else (0.5, 2)
            for t in accents:
                put("celli", m, t, root + 12, 0.365, 0.284 * gain, "leg", "fall")
                hit("bassdrum", m, t, 0.56 * gain, 0.57)
        if m in (16, 20, 25, 33, 37, 51, 55, 60, 68, 72, 80, 87, 100, 104, 108):
            for j, v in enumerate((0.105, 0.159, 0.206, 0.247)):
                hit("snare", m, 3 + j * 0.25, v, 0.355)
        if m in (16, 19, 25, 28, 33, 36, 51, 54, 60, 63, 68, 71, 80, 86, 100, 103, 108, 111):
            roll(m, 2, nearest(root, 45), 1.92, 0.732)
    for m in (21, 56):
        strings(m, 0, (37, 49, 56, 65, 68), 1.42, 0.421, "fall")
        down(m, 37, 0.917)
        for t, v in [(0, 0.432), (0.5, 0.221), (1, 0.329)]:
            put("celloshort", m, t, 49, 0.33, v, "spic")
            put("vlnshort", m, t, 68, 0.33, v, "spic")
            put("horns", m, t, 56, 0.38, v, "marc")
        for t in (1.5, 2.5, 3.5):
            put("violashort", m, t, 56, 0.31, 0.281, "spic")
            put("celloshort", m, t, 49, 0.33, 0.394, "spic")
        roll(m, 1.52, 49, 2.47, 0.835)
        lift(m, 2.45, 1.53, 0.28)
        for i in range(6):
            hit("snare", m, 2.5 + i * 0.25, 0.16 + 0.026 * i, 0.29)
    for m, t, notes, desk, v in [
        (13, 0.0, [63, 67, 70, 72], "violin2", 0.362),
        (15, 0, [75, 70, 68, 67], "flute", 0.306),
        (20, 1.72, [65, 67, 68, 70, 72], "violin2", 0.395),
        (22, 0, [58, 63, 67, 70, 75, 79], "seconds", 0.37),
        (24, 0, [84, 82, 79, 77, 75, 72], "flute", 0.291),
        (27, 0.33, [67, 65, 63, 58, 55], "viola", 0.359),
        (30, 0.02, [63, 67, 70, 75, 79, 82], "flute", 0.348),
        (35, 0.09, [58, 63, 67, 70, 75, 77], "violin2", 0.387),
        (48, 0, [72, 75, 70, 67], "flute", 0.27),
        (52, 0, [48, 55, 58, 60], "cello", 0.373),
        (57, 0, [63, 67, 70, 75, 79, 82], "violin2", 0.434),
        (59, 0.01, [84, 82, 79, 77, 75, 72], "flute", 0.322),
        (62, 0.32, [55, 58, 63, 65, 67, 70], "viola", 0.316),
        (65, 0, [70, 67, 63, 58, 63, 67], "clarinet", 0.374),
        (70, 0, [58, 63, 67, 70], "violin2", 0.379),
        (74, 2.5, [63, 65, 67, 68, 70, 72], "flute", 0.315),
        (78, 0.5, [72, 70, 68, 67, 65, 63], "violin2", 0.35),
        (87, 0.02, [58, 63, 65, 68, 70, 75], "clarinet", 0.317),
        (100, 0.04, [67, 70, 74, 77, 79, 82], "violin2", 0.403),
        (102, 0.07, [58, 63, 67, 70, 75, 79], "violin2", 0.369),
        (105, 0.31, [82, 79, 77, 75, 70, 67], "flute", 0.437),
        (110, 0.03, [55, 58, 63, 65, 67, 70, 75, 79], "violin2", 0.428),
    ]:
        run(m, t, notes, desk, v)
    # First chorus releases into the brief two-bar turnaround, with bass motion
    # continuing under the pickup to the upper voice.
    strings(38, 0, (39, 51, 58, 67, 70), 2.79, 0.408, "fall")
    down(38, 39, 0.99, True)
    put("horn", 38, 0, 58, 2.44, 0.354, "leg", "fall")
    for i, k in enumerate((39, 41, 43, 46, 48, 50)):
        put("celloshort", 38, 2.5 + i * 0.25, k, 0.31, 0.34 + i * 0.036, "spic")
    for i, k in enumerate([46, 47, 48, 41, 41, 41, 41, 41]):
        put("celli", 39, i * 0.5, k, 0.48, 0.512, "leg", "fall")
    down(39, 46, 0.898)
    for i, k in enumerate((53, 58, 62, 65)):
        put("harp", 39, i * 0.24, k, 1.03, 0.403, "pluck")
    for m in range(40, 48):
        bass = nearest(first[m].bass, 36)
        for i, t in enumerate((0, 0.5, 1.5, 2, 2.75, 3.5)):
            put(
                "celloshort",
                m,
                t,
                bass + 12 if i in (0, 3) else voice(first[m].pcs, 54),
                0.42,
                0.325 if i % 3 == 0 else 0.251,
                "pizz",
            )
            if i in (1, 2, 4, 5):
                put("violin2", m, t, voice(first[m].pcs, 67), 0.31, 0.228, "pizz")
        if m >= 44:
            put("celli", m, 0, bass + 12, 2.94, 0.325, "leg", "swell")
    roll(47, 1.5, 44, 2.5, 0.72)

    # Expose the soloist over short chord answers. Keep bar 95's breath,
    # then return on the high note a bar before the final refrain.
    strings(88, 0, (34, 46, 53, 62, 65), 1.28, 0.49, "fall")
    down(88, 34, 0.772)
    roll(88, 1.51, 47, 2.48, 0.463)
    for m in range(89, 96):
        h = first[m]
        bass = nearest(h.bass, 36)
        for j, t in enumerate([0, 1.5, 3] if m != 95 else [0, 1.5]):
            v = 0.391 if j == 0 else 0.304
            for i, (desk, k) in enumerate(
                [
                    ("celloshort", bass + 12),
                    ("violashort", voice(h.pcs, 58)),
                    ("vlnshort", voice(h.pcs, 66)),
                ]
            ):
                put(desk, m, t, k, 0.427, v * (1 - 0.128 * i), "pizz", "arc", lag=0.008 * i)
            put("harp", m, t, bass + 12, 0.87, v * 0.74, "pluck")
        if 91 <= m <= 94:
            put("viola", m, 0, voice(h.pcs, 55), 3.34, 0.164 + 0.031 * (m - 91), "air", "swell")
    down(96, 34, 1.21, True)
    strings(96, 0, (34, 46, 53, 62, 65), 3.75, 0.604, "arc")
    for i, k in enumerate((46, 53, 58, 65, 70)):
        put(
            ("tuba", "trombone", "horn2", "horns", "trumpets")[i],
            96,
            0,
            k,
            1.42,
            0.462,
            "leg",
            "fall",
        )
    for i in range(8):
        put("celloshort", 96, i * 0.5, 46, 0.323, 0.56 if i % 2 == 0 else 0.378, "spic")
        put("violashort", 96, i * 0.5, 53 if i % 2 else 58, 0.316, 0.396, "spic")
    roll(96, 1.43, 46, 2.54, 0.94)
    lift(96, 2.51, 1.48, 0.282)
    # Last two beats of the band fill and a single ringing cadence.
    strings(112, 0, (34, 46, 53, 63, 68), 1.86, 0.39, "arc")
    strings(112, 2, (34, 46, 53, 62, 65), 1.85, 0.5, "rise")
    run(112, 2, [58, 62, 65, 68, 70, 74, 77, 82], "violin2", 0.457)
    roll(112, 0, 46, 3.98, 1.02)
    for j in range(8):
        hit("snare", 112, 2 + j * 0.25, 0.164 + j * 0.037, 0.28)
    lift(112, 2.75, 1.21, 0.305)
    down(113, 39, 1.22, True)
    strings(113, 0, (39, 51, 58, 67, 70), 7.62, 0.6, "dissolve")
    for name, k, d, v in [
        ("tuba", 39, 2.79, 0.432),
        ("trombones", 51, 3.46, 0.473),
        ("horns", 58, 4.12, 0.486),
        ("horn2", 63, 5.39, 0.342),
        ("trumpets", 67, 2.91, 0.382),
        ("firsts", 75, 5.49, 0.533),
        ("flute", 82, 3.7, 0.322),
        ("violin1", 75, 7.36, 0.394),
        ("bass", 39, 6.95, 0.539),
    ]:
        put(name, 113, 0, k, d, v, "leg", "dissolve")
    for i, k in enumerate([39, 46, 51, 55, 58, 63, 67, 70, 75, 82]):
        put("harp2" if i % 2 else "harp", 113, i * 0.028, k, 4.7, 0.411, "pluck")
    put("tubular", 113, 0, 63, 4, 0.298, "pluck")

    # Staggered changes of bow let the chord ring after the last drum hit.
    for desk, key, at, dur, v in [
        ("bass", 39, 2.8, 9.05, 0.289),
        ("cello", 51, 3.38, 9.51, 0.335),
        ("viola", 58, 3.22, 9.26, 0.361),
        ("violin2", 67, 3.04, 9.08, 0.259),
        ("firsts", 75, 3.62, 9.87, 0.329),
        ("horn2", 63, 3.75, 7.14, 0.225),
        ("celli", 51, 7.31, 6.39, 0.264),
        ("seconds", 70, 7.11, 6.62, 0.217),
        ("altos", 63, 6.89, 6.71, 0.299),
        ("violin1", 75, 7.23, 6.54, 0.212),
    ]:
        put(desk, 113, at, key, dur, v, "air", "swell")
    # One attack per desk at a unison, always protecting the primary voice.
    desks = {}
    for e in events:
        key = (e.name, round(e.beat, 6), e.key)
        prev = desks.get(key)
        if prev is None or e.role == "theme" or prev.role != "theme" and e.vol > prev.vol:
            desks[key] = e
    events[:] = desks.values()
    return {
        "master": [
            (1, -8.82),
            (4, -8.75),
            (4.3, -8.62),
            (4.37, -1.39),
            (4.50, -0.04),
            (5, 0.09),
            (9, 0.24),
            (12, 0.09),
            (13, -0.12),
            (20, 0.76),
            (21, -0.22),
            (22, 0.97),
            (26, 0.31),
            (30, 0.55),
            (34, 0.76),
            (38, 1.73),
            (39, 1.67),
            (40, 0.08),
            (46, 0.42),
            (48, 0.47),
            (55, 0.61),
            (56, -0.13),
            (57, 0.73),
            (63, 0.48),
            (65, 0.17),
            (69, 0.82),
            (72.9, -0.12),
            (73.32, 1.55),
            (79, 1.66),
            (80, 0.89),
            (81, 0.82),
            (86, 0.95),
            (88, 0.46),
            (89, 1.39),
            (94, 1.24),
            (95, 0.28),
            (96, 0.71),
            (97, 0.96),
            (100, 0.73),
            (104, 0.89),
            (105, 0.87),
            (108, 0.73),
            (111, 0.28),
            (112, -0.07),
            (113, -0.97),
            (113.61, -1.49),
            (114, -0.66),
            (114.55, 0.16),
            (115, -2.1),
        ],
        "melody": [
            (1, 0),
            (4, 0.62),
            (8, 0.07),
            (13, 0.32),
            (20, 0.46),
            (22, 0.51),
            (38, 0.05),
            (40, -0.73),
            (48, 0.32),
            (57, 0.56),
            (72, 0.57),
            (73, 0.06),
            (81, 0.47),
            (88, 0.19),
            (89, -0.15),
            (95, 0.04),
            (96, 0.84),
            (109, 0.67),
            (113, -1.27),
            (115, -12),
        ],
        "harp": [
            (1, 1.13),
            (4, 0.97),
            (4.32, 0.73),
            (4.42, -2.11),
            (5, -2.03),
            (11, -1.31),
            (13, 0.11),
            (29, 0.51),
            (38, 0.09),
            (48, 0.39),
            (72, 0.25),
            (88, -0.18),
            (95, -0.32),
            (96, 0.73),
            (113, 0.31),
        ],
        "brass": [
            (1, -0.86),
            (22, 0.1),
            (29, -0.47),
            (39, -1.68),
            (57, 0.14),
            (65, -0.47),
            (73, -1.6),
            (88, -0.52),
            (96, 0.27),
            (101, 0.61),
            (110, 0.06),
            (113, 0.57),
        ],
    }
