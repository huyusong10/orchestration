"""Orchestration, ordered by section. Pickups can precede the named bar."""

import math

from .spiral import (
    again,
    answer_one,
    answer_two,
    between,
    bridge_high,
    bridge_low,
    dialogue,
    dynamics,
    events,
    finale,
    first,
    halves,
    line,
    note,
    pre,
    pre_two,
    progression,
    quiet,
    segments,
    tune,
    verse,
    verse_two,
    voicing,
)


def harp(m, sequence, v=0.42, step=0.5, t=0, hold=1.6):
    for i, p in enumerate(sequence):
        if p is None:
            continue
        note(
            "harp",
            m,
            t + step * i,
            p,
            hold,
            v * ([1.03, 0.83, 0.81, 0.98, 0.92, 0.78, 0.8, 0.73][i % 8]),
            "pluck",
        )


def roll(m, t, seq, v=0.42, spread=0.25, hold=2.7):
    for i, p in enumerate(seq):
        note(
            "harp",
            m,
            t + spread * (i / max(len(seq) - 1, 1)) ** 1.2,
            p,
            hold,
            v * (1 - 0.19 * math.sin(i * math.pi / len(seq))),
            "pluck",
        )


def bow(m, name, p, v, t=0, d=4, shape="swell", style="leg"):
    note(name, m, t, p, d, v, style, shape)


def hit(m, t, kind, v, d=1.6, p=None):
    if not p:
        p = {
            "bassdrum": 36,
            "snare": 38,
            "cymbal": 49,
            "susp": 57,
            "swell": 55,
            "triangle": 81,
        }.get(kind, 46)
    note(kind, m, t, p, d, v, "hit", "plain", "percussion")


def timp(m, t, p, v, d=1.2):
    hit(m, t, "timpani", v, d, p)


def sweep(m, t, d, v):
    hit(m, t, "swell", v, d)


def drumroll(m, t, d, p, v):
    note("timproll", m, t, p, d, v, "roll", "rise", "percussion")


def bells(m, t, p, v, d=2.5):
    note("bells", m, t, p, d, v, "pluck")


def slap(m, t, v, flam=False):
    if flam:
        hit(m, t - 0.067, "snare", v * 0.4, 0.32)
    hit(m, t, "snare", v, 0.65)


def run(m, t, scale, v, spacing=0.25, name="flute"):
    for j, k in enumerate(scale):
        note(
            name,
            m,
            t + j * spacing,
            k,
            spacing * 0.97,
            v * (1 - j * 0.028),
            "leg",
            "arc",
            "counter",
        )


def gliss(m, t, d, low, high, v):
    seq = [n for n in range(low, high + 1) if n % 12 in [0, 2, 3, 5, 7, 8, 10]]
    for j, p in enumerate(seq):
        note(
            "harp",
            m,
            t + d * (j / len(seq)) ** 0.92,
            p,
            1.7,
            v * (0.76 + 0.36 * j / len(seq)),
            "pluck",
        )


def arpeggio(m, v, pattern=0):
    root = voicing(m)[0] + 12
    if pattern == 0:
        harp(m, [root, 58, root, 63, root, 58, root, 58], v)
    elif pattern == 1:
        harp(m, [root, 58, root, 63, root, 58, root, 65], v)
    elif pattern == 2:
        harp(m, [root, 58, root, 63, root, 62, 58, 62], v)
    else:
        harp(m, [root, 58, root, 63, root, 60, 63, 65], v)


def ripples(m, v, rev=False, octave=0):
    for x, d, (r, c, a, b, k, q) in segments(m):
        ns = (
            [r + 12, c + 12, a + 12, b + 12, k + 12, b + 12, a + 12, c + 12]
            if d == 4
            else [r + 12, c + 12, a + 12, b + 12]
        )
        if rev:
            ns = ns[::-1]
        harp(m, [i + octave for i in ns], v, 0.5, x, 1.4)


# Dance of the upper desks. This figure returns under the final long note.
def filigree(m, strength, start=0, stop=4, variant=0):
    for j in range(round(start * 4), round(stop * 4)):
        r, c, a, b, k, q = voicing(m, j / 4)
        # Neighbouring chord tones, laid out in position rather than wide leaps.
        ns = sorted({x + 12 * n for x in (a, b, k, c) for n in range(4) if 61 <= x + 12 * n <= 88})
        motif = (
            (0, 2, 1, 2, 0, 2, 1, 3, 2, 1, 0, 1, 0, 1, 2, 3),
            (3, 2, 1, 2, 0, 1, 2, 1, 0, 2, 1, 2, 3, 2, 4, 3),
            (1, 0, 1, 2, 3, 2, 1, 2, 1, 2, 3, 4, 3, 2, 1, 0),
        )[variant % 3]
        pitch = ns[motif[j] % len(ns)]
        vel = (1.10, 0.65, 0.81, 0.65)[j % 4] * (1.04 if j in (0, 6, 12) else 0.96)
        note("vlnshort", m, j / 4, pitch, 0.221, strength * vel, "spic")
        if j % 4 in (0, 2):
            note(
                "violashort",
                m,
                j / 4,
                [a, c + 12, b, c + 12][j // 2 % 4],
                0.34,
                strength * 0.79 * vel,
                "spic",
            )


def pedalpitch(m, x=0):
    return {
        "E": 39,
        "Ed": 46,
        "B7": 46,
        "D": 46,
        "C": 48,
        "G": 43,
        "A": 44,
        "B": 46,
        "S": 46,
        "F": 41,
        "Fa": 41,
        "Bd": 41,
        "Db": 37,
        "DbS": 37,
        "E9": 39,
    }[halves[m] if x >= 2 and m in halves else progression[m]]


def low_strings(m, g, pattern=0, end=4):
    for j in range(round(end * 2)):
        r, c, a, b, k, q = voicing(m, j / 2)
        r = r if r >= 36 else r + 12
        c = c if c != r else a
        pitches = (
            [r, c, r + 12, r, c, r + 12, r, c],
            [r, r, c, r + 12, r, c, r, r + 12],
            [r, c, r, r, c, r + 12, r, c],
        )[pattern % 3]
        v = (1, 0.53, 0.65, 0.92, 0.71, 0.57, 0.93, 0.54)[j]
        note("celloshort", m, j / 2, pitches[j], 0.41, g * v, "spic")


def sprinkles(m, t, keys, v):
    # Bring out the upper octave only in the top half of the run.
    run(m, t, keys, v)
    for j, p in enumerate(keys):
        if p >= 82 and j % 2 == 0:
            note("piccolo", m, t + 0.25 * j, p + 12, 0.24, v * 0.45, "leg", "fall", "counter")


def procession(m, g, last=False):
    for off, d, (r, c, a, b, k, q) in segments(m):
        bow(m, "bass", r, 0.47 * g, off, d - 0.14, "arc")
        bow(m, "cello", r + 12, 0.29 * g, off, d - 0.09, "fall")
        bow(m, "viola", a, 0.22 * g, off, d - 0.08, "swell")
        bow(m, "violin2", b, 0.22 * g, off, d - 0.08, "rise")
        bow(m, "trombone", r + 12, 0.30 * g, off, d * 0.79, "arc")
        if last:
            bow(m, "tuba", r, 0.22 * g, off, d * 0.88, "arc")
        for t in (0, 1.5, 3):
            if off <= t < off + d:
                note("horns", m, t, c + 12, 0.42, (0.29 if not t else 0.23) * g, "marc", "arc")
                note("trombone", m, t, c, 0.4, 0.21 * g, "marc", "fall")
        roll(m, off, [r + 12, c + 12, a + 12, b + 12, k + 12], 0.27 * g, 0.16, 1.8)
    low_strings(m, 0.49 * g, m)
    filigree(m, 0.34 * g, variant=m - 1)
    if m % 2:
        hit(m, 0, "bassdrum", 0.94 * g, 2.4)
        timp(m, 0, pedalpitch(m), 0.82 * g, 2)
        timp(m, 3, pedalpitch(m), 0.51 * g)
        slap(m, 2, 0.29 * g, True)
    else:
        timp(m, 1.5, pedalpitch(m), 0.47 * g)
        slap(m, 2, 0.27 * g)
        for k in range(3):
            slap(m, 3.25 + 0.25 * k, (0.116, 0.185, 0.204)[k] * g)


# Overture. Present the pickup from Spiral as a horn call before letting
# the first violins carry it into the high register.
for m, g in enumerate([1.08, 0.91, 0.98, 0.89, 1.09, 0.99, 1.02], 1):
    procession(m, g)
hit(1, 0, "cymbal", 0.405, 4.6)
hit(1, 0, "triangle", 0.129, 2.4)
bells(1, 0, 87, 0.188, 3)
line("horn", 1, "18 | d4 22 52 | 34 22 12 | w3 5 3 2 1 1 | _6 .2", 0.46, 0, "sing", "arc", "theme")
call = "53 5 k j i i | _3 . 72 52 | 63 5 32 12 | 43 5 k j i i | _3 i i i k k | _ j2 5 k j i i | _3 52 3 2 1"
line(
    "violin1",
    1,
    call,
    dynamics((1, 0.73), (3, 0.62), (5, 0.86), (6, 0.76), (7.7, 0.51)),
    0,
    "sing",
    "arc",
    "theme",
)
line("section", 1, call, 0.40, 0, "sing", "arc", "theme")
line("horns", 1, call, 0.44, -12, "sing", "arc", "theme")
line(
    "trumpet",
    1,
    "32 . 5 k j i i | _2 . 22 d2 b | w6 .2 | .3 5 k j i i | _3 . i2 k2 | _ j2 5 k j i i | _3 .4 .",
    0.326,
    -12,
    "sing",
    "arc",
    "theme",
)
line("flute", 1, "38 | 22 32 54 | 63 5 3 2 1 2 | 43 3 2 1 w b", 0.247, 12, "leg", "swell")
sprinkles(4, 2, [72, 74, 75, 77, 79, 80, 82, 86], 0.262)
gliss(4, 2.37, 1.63, 48, 94, 0.24)
sweep(4, 0.4, 3.58, 0.376)
drumroll(4, 0, 3.97, 44, 0.64)
hit(5, 0, "susp", 0.356, 4)
bells(5, 0, 87, 0.19)
line("flute", 5, "i3 i i i k k | _ j2 5 k j i i | _3 . k2 j2", 0.289, 0, "sing", "arc", "theme")
line("oboe", 5, "54 32 52 | 72 52 22 d2 | 14 32 22", 0.28)
run(7, 2.5, [87, 86, 82, 80, 79, 77, 75, 70, 67, 65], 0.23)
filigree(8, 0.223, 0, 1.5, 2)
roll(8, 0, [32, 44, 51, 60, 63, 68, 75], 0.367, 0.24, 1.87)
for name, key, v in [
    ("bass", 32, 0.36),
    ("cello", 44, 0.37),
    ("viola", 60, 0.24),
    ("violin2", 63, 0.22),
    ("violin1", 75, 0.44),
    ("horn", 56, 0.318),
]:
    bow(8, name, key, v, 0, 1.47, "fall")
timp(8, 0, 44, 0.54, 1.4)
hit(8, 0, "susp", 0.192, 1.4)


# The harp follows the guitar rhythm. Pizzicato marks the repeated notes.
def verse_accompaniment(start, second_time=False):
    for i in range(8):
        m = start + i
        r, c, a, b, k, q = voicing(m)
        gain = 1 if not second_time else 1.14
        if i < 7:
            arpeggio(m, (0.302 if not i % 2 else 0.28) * gain, [0, 2, 1, 3, 0, 2, 1][i])
        else:
            harp(m, [44, 51, 58, 60, 63, 65], 0.285 * gain)
        bow(m, "bass", r, 0.175 * gain, 0, 3.7 if i < 7 else 2.65, "fall")
        if not second_time:
            note("cello", m, 0, r + 12, 1.14, 0.432, "pizz")
            if i in (0, 2, 4, 6):
                note("cello", m, 2, c + 12, 0.73, 0.247, "pizz")
        else:
            for j in (0, 1.5, 2.5, 3):
                if i == 7 and j >= 2.5:
                    continue
                note(
                    "celloshort",
                    m,
                    j,
                    r + 12 if j in (0, 3) else c,
                    0.72,
                    0.395 if j == 0 else 0.25,
                    "pizz",
                )
            for j in (1, 2.5, 3.5):
                if i == 7 and j >= 2.5:
                    continue
                note("violin2", m, j, k if j == 1 else b, 0.37, 0.255 if j == 1 else 0.20, "pizz")
                note("viola", m, j, a, 0.37, 0.205, "pizz")
            if i % 2 == 0:
                timp(m, 0, pedalpitch(m), 0.322, 1.15)
            if i >= 4:
                hit(m, 0, "bassdrum", 0.36, 1)
        if i >= 2 or second_time:
            bow(m, "viola", a, 0.117 + 0.014 * i, 0, 3.84, "swell")
        if i >= 4:
            bow(m, "violin2", b, 0.108 + 0.011 * i, 0, 3.91, "swell")
    sweep(start + 7, 0.94, 3.03, 0.205 if not second_time else 0.265)


verse_accompaniment(9)
for beat, pitch, dur in verse:
    if pitch == 68 and beat < 14:
        note("vlnshort", 8, beat, pitch, 0.273, 0.155 if beat % 1 == 0 else 0.105, "pizz")
tune("clarinet", 8, verse, dynamics((8, 0.59), (10, 0.64), (12, 0.57)), 0, 0, 17.5)
tune("oboe", 8, verse, dynamics((12, 0.536), (14, 0.51), (16, 0.564)), 0, 17.5)
tune("cello", 8, verse, 0.337, -12, 17.5, 32)
line("flute", 9, ".6 32 | 2 3 54 .2 | .5 1 2 3 | 52 34 .2", 0.183, 12, shape="fall")
line("solo", 13, "56 62 | 74 52 22 | 38 | 16 .2", 0.192, 0, "air", "swell")
line("bassoon", 14, ".4 22 d2 | 13 3 54 | 42 32 22 .2", 0.172, -12, "leg", "fall")
tune("flute", 8, verse, 0.22, 12, 32)
bells(16, 2.52, 91, 0.076, 1.45)

# Two-bar answer to the first cadence. The second verse brings the upper
# voice back with a solo violin over pizzicato and quiet timpani.
for m in (42, 43):
    r, c, a, b, k, q = voicing(m)
    bow(m, "bass", r, 0.29, 0, 3.5, "fall")
    bow(m, "viola", a, 0.178, 0, 3.6, "swell")
    roll(m, 0, [r + 12, c + 12, a + 12, b + 12, k + 12], 0.32)
    filigree(m, 0.257 if m == 42 else 0.197, 0, 4 if m == 42 else 1.5, m)
line("flute", 42, ".3 5 k j i i | _ j2 52 .3", 0.27, 0, "leg", "fall")
line("cello", 42, "t4 a2 b2 | u3 .5", 0.37)
hit(42, 0, "susp", 0.32, 3)
hit(42, 0, "bassdrum", 0.795, 2)
timp(42, 0, 39, 0.728, 2.5)
bells(42, 0, 87, 0.168)
verse_accompaniment(44, True)
tune(
    "solo", 43, verse_two, dynamics((43, 0.521), (45, 0.516), (47, 0.545), (49, 0.526), (51, 0.504))
)
tune("flute", 43, verse_two, 0.419, 0, 0, 17.5)
tune("violin1", 43, verse_two, 0.392, 0, 17.5)
tune("clarinet", 43, verse_two, 0.223, 0, 17.5)
line("bassoon", 44, "18 | d4 b2 u2 | a3 b w2 b2 | v4 t2 .2", 0.229, -12)
line(
    "oboe",
    44,
    ".6 3 5 | 72 62 54 | .8 | .4 12 22 | 42 32 23 1 | b4 32 52 | 42 3 2 14",
    0.246,
    0,
    "leg",
    "fall",
)
line("flute", 48, ".4 1 2 3 5 | 73 5 22 d2 | .4 6 5 3 2 | 15 .3", 0.217, 12)
line("horn", 50, "w3 1 34 | 42 32 24", 0.278, -12, "leg", "rise")
timp(51, 3, 44, 0.53, 1)


# First climb, then a more urgent second climb with its own tune.
def climb(start, second_time=False):
    for i in range(8):
        m = start + i
        u = (0.73, 0.78, 0.81, 0.765, 0.854, 0.937, 1.0, 1.045)[i] * (1.115 if second_time else 1)
        for x, d, (r, c, a, b, k, q) in segments(m):
            bow(m, "bass", r, 0.366 * u, x, d - 0.11, "arc")
            bow(m, "violin2", b, 0.219 * u, x, d - 0.06)
            bow(m, "viola", a, 0.243 * u, x, d - 0.07)
            bow(m, "cello", c, 0.275 * u, x, d * 0.74, "fall")
            if i >= 4 or second_time:
                bow(m, "horns", c + 12, 0.224 * u, x, d - 0.11, "rise")
            if i >= 6:
                bow(m, "trombone", r + 12, 0.227 * u, x, d - 0.19, "rise")
            if i == 0 or i == 4:
                roll(m, x, [r + 12, c + 12, a + 12, b + 12, k + 12], 0.252 * u)
        low_strings(m, 0.537 * u, i)
        if i > 4 or (second_time and i % 2):
            filigree(m, 0.227 * u, variant=i)
        else:
            r, c, a, b, k, q = voicing(m)
            for j in (1, 3, 5, 7):
                note("violashort", m, 0.5 * j, [a, b, a, c + 12][j // 2], 0.389, 0.22 * u, "spic")
        if i not in (0, 4):
            ripples(m, 0.211 * u, rev=i in (1, 3))
        else:
            harp(m, [b + 12, k + 12, b + 12, a + 12, c + 12], 0.2 * u, 0.5, 1.5, 1.18)
        if not i % 2:
            timp(m, 0, pedalpitch(m), 0.629 * u)
            hit(m, 0, "bassdrum", 0.654 * u, 1.8)
        if second_time and i in (1, 3, 4, 5):
            slap(m, 2, 0.226 * u)
            timp(m, 3, pedalpitch(m), 0.426 * u)
        if i == 6:
            slap(m, 2, 0.247 * u, True)
        if i == 7:
            for j, v in ((1.5, 0.15), (2, 0.246), (3, 0.162), (3.5, 0.237), (3.75, 0.217)):
                slap(m, j, v * u)
            drumroll(m, 0, 3.96, 46, 0.744 * u)
            sweep(m, 0.04, 3.93, 0.39 * u)
    m = start + 8
    # The first break is three sharply detached chords. The second sustains
    # the Db chord so the singer's long pickup can crest over it.
    if not second_time:
        for i, (t, vel) in enumerate([(0, 0.93), (0.5, 0.72), (1, 0.87)]):
            for name, keys, w in [
                ("horns", [56, 56, 53], 0.38),
                ("trumpet", [66, 68, 65], 0.302),
                ("trombone", [49] * 3, 0.39),
                ("bass", [37] * 3, 0.43),
                ("vlnshort", [73, 78, 77], 0.312),
                ("celloshort", [49, 44, 49], 0.575),
            ]:
                style = "spic" if "short" in name else "marc" if name != "bass" else "leg"
                note(name, m, t, keys[i], 0.302, w * vel, style, "fall")
            timp(m, t, 37, 0.627 * vel, 0.5)
    else:
        for name, p, g in [
            ("bass", 37, 0.38),
            ("cello", 49, 0.332),
            ("viola", 56, 0.272),
            ("horns", 56, 0.36),
            ("violin2", 73, 0.26),
            ("trombone", 49, 0.328),
        ]:
            bow(m, name, p, g, 0, 3.67, "swell")
        low_strings(m, 0.438)
        filigree(m, 0.218, 0, 2.5)
        timp(m, 0, 37, 0.691, 1.86)
        sweep(m, 1.1, 2.86, 0.314)
        roll(m, 0, [37, 49, 56, 61, 65, 68, 73], 0.356, 0.174, 2.77)
        for j in range(5):
            slap(m, 2.75 + 0.25 * j, 0.129 + 0.038 * j)
    hit(m, 0, "susp", 0.224, 1.29)
    hit(m, 0, "bassdrum", 0.702, 1.13)


climb(17)
tune("violin1", 17, pre, dynamics((17, 0.68), (19, 0.747), (20, 0.69)), 0, 0, 16)
tune("oboe", 17, pre, 0.357, 0, 0, 16)
tune("flute", 17, pre, 0.208, 12, 0, 11)
tune("violin1", 17, pre, dynamics((21, 0.61), (23, 0.735), (24, 0.81)), 12, 16)
tune("horn", 17, pre, 0.495, 0, 16)
tune("flute", 17, pre, 0.249, 12, 23)
line("clarinet", 17, "32 52 64 | 52 22 d4 | w2 12 34 | 24 d2 b2", 0.219, 0, "leg", "arc")
run(20, 2, [70, 72, 74, 75, 77, 79, 80, 82], 0.247)
line("trumpet", 23, "13 23 32 | 14 d4", 0.224, 0, "leg", "rise")
slap(22, 3.5, 0.174, True)
gliss(24, 2.18, 1.73, 46, 86, 0.185)

climb(52, True)
tune("cello", 51, pre_two, 0.528, 0, 3.5, 20)
tune(
    "violin1",
    51,
    pre_two,
    dynamics((52, 0.546), (54, 0.618), (56, 0.631), (58, 0.783), (60, 0.812)),
    12,
)
tune("horn", 51, pre_two, 0.463, 0, 3.5)
tune("clarinet", 51, pre_two, 0.215, 0, 3.5, 17)
tune("flute", 51, pre_two, 0.296, 12, 20)
line("oboe", 52, ".5 1 3 4 | 54 .2 52 | 4 3 12 w2 12 | 34 22 d2", 0.251)
line("trumpet", 56, "w4 12 32 | f4 32 22 | 12 w2 42 32 | 24 d4", 0.244, 0, "leg", "rise")
sprinkles(55, 2.5, [70, 72, 74, 75, 77, 79], 0.268)
gliss(59, 2.46, 1.49, 46, 86, 0.213)


# The melody stays distinct from fast figuration. Doublings, drum weight
# and the brass section open up progressively over the three statements.
def refrain(start, seq, level):
    m = start - 1
    scale = (0.96, 1.0, 1.036, 1.073, 1.19)[level]
    curve = dynamics(
        (m, 0.866), (m + 1, 0.943), (m + 3, 0.905), (m + 5, 0.975), (m + 6, 0.935), (m + 8, 0.894)
    )
    tune("violin1", m, seq, lambda bar: scale * curve(bar))
    tune("section", m, seq, 0.477 * scale)
    if level < 2:
        tune("horn", m, seq, 0.466, -12, 0, 17.5)
        tune("oboe", m, seq, 0.388, -12, 17.5)
        tune("flute", m, seq, 0.264, 0, 0, 10.75)
        tune("flute", m, seq, 0.278, 0, 27.4)
        if level == 1:
            tune("violin2", m, seq, 0.359, -12, 0, 17.5)
    else:
        tune("horns", m, seq, 0.497 if level < 4 else 0.645, -12)
        tune("violin2", m, seq, 0.448 if level < 4 else 0.578, -12)
        tune("flute", m, seq, 0.327 if level < 4 else 0.417)
        if level == 2:
            tune("trumpet", m, seq, 0.326, -12, 18)
        elif level == 3:
            tune("trumpet", m, seq, 0.392, -12, 0, 15.5)
            tune("solo", m, seq, 0.31, 0, 15.5)
        else:
            tune("trumpet", m, seq, 0.464, -12)
            tune("oboe", m, seq, 0.32, -12, 15)
            tune("piccolo", m, seq, 0.166, 12, 20)
    for x, p, d in seq:
        if (d >= 1.4 and p <= 82) or (level == 4 and d >= 0.98 and p >= 79):
            bells(m, x, p + 12, 0.109 + 0.024 * level, 2.3)
        if d < 0.6 and (p in (75, 79) or level >= 2):
            note("vlnshort", m, x, p, 0.254, 0.122 + 0.014 * level, "spic", "arc", "theme")
    for i in range(8):
        bar = start + i
        u = [1.1, 0.889, 1.012, 0.9, 1.06, 0.948, 1.06, 0.97][i] * [
            0.93,
            0.981,
            1.034,
            1.076,
            1.18,
        ][level]
        if bar in (41, 76):
            u *= 0.88
        for x, d, (r, c, a, b, k, q) in segments(bar):
            # A split downbeat at the final entry leaves the lead exposed.
            silence = 0.436 if bar == 101 else 0
            t = x + silence
            length = d - silence
            bow(bar, "bass", r, 0.499 * u, t, length - 0.118, "arc")
            bow(bar, "cello", r + 12 if r < 36 else r, 0.328 * u, t, length - 0.11, "arc")
            bow(bar, "viola", a, 0.235 * u, t, length - 0.071, "swell")
            if level == 0 or level == 1 and i >= 4:
                bow(bar, "violin2", b, 0.254 * u, t, length - 0.086, "arc")
            if level < 2:
                bow(bar, "horns", c + 12, 0.271 * u, t, length - 0.11, "swell")
            else:
                bow(bar, "horn", b, 0.247 * u, t, length - 0.12, "arc")
            if not i % 2 or i == 7 or level >= 2:
                bow(
                    bar,
                    "trombone",
                    r + 12,
                    0.312 * u,
                    t,
                    length * (0.86 if level >= 2 else 0.57),
                    "arc",
                )
                if level >= 2 and (i % 2 == 0 or level == 4):
                    bow(bar, "tuba", r, 0.227 * u, t, length * 0.81, "arc")
            if level >= 2:
                note("trombone", bar, t, c, 0.58, 0.243 * u, "marc", "fall")
                if i in (1, 3, 5) and d >= 3:
                    note("horns", bar, 2.5, c + 12, 0.465, 0.269 * u, "marc", "fall")
            if i in (0, 4, 6) or level >= 2:
                roll(bar, t, [r + 12, c + 12, a + 12, b + 12, k + 12], 0.245 * u, 0.14, 1.62)
            if i in (1, 3, 5):
                harp(bar, [c + 12, b, k, a + 12, b + 12, k, a + 12, b], 0.212 * u, 0.5, t, 1.46)
        delay = 0.5 if bar == 101 else 0
        if not delay:
            low_strings(bar, 0.552 * u, i + level)
        else:
            for j in range(1, 8):
                note(
                    "celloshort",
                    bar,
                    j * 0.5,
                    [39, 39, 46, 51, 39, 46, 39, 46][j],
                    0.41,
                    0.464 * u,
                    "spic",
                )
        if level >= 2 or i in (2, 6, 7):
            filigree(bar, (0.225 if level < 2 else 0.28) * u, delay, 4, i + level)
        else:
            for j in range(8):
                if i in (3, 5) and not j % 2:
                    continue
                r, c, a, b, k, q = voicing(bar, j / 2)
                note(
                    "violashort",
                    bar,
                    j / 2,
                    [a, b, c + 12, b][j % 4],
                    0.39,
                    (0.301 if j % 3 == 0 else 0.228) * u,
                    "spic",
                )
                if j % 2:
                    note("vlnshort", bar, j / 2, k, 0.327, 0.191 * u, "spic")
        percussion(bar, i, level, u, delay)


def percussion(bar, i, level, u, t):
    if not i % 2 or level >= 2:
        hit(bar, t, "bassdrum", (0.936 if i in (0, 4) else 0.665) * u, 2.1)
        timp(bar, t, pedalpitch(bar), 0.836 * u, 1.67)
    if i in (1, 3, 5):
        timp(bar, 3, pedalpitch(bar), 0.473 * u, 1.1)
        if level >= 2:
            timp(bar, 3.5, pedalpitch(bar), 0.348 * u, 0.6)
    elif i in (0, 2, 4) and level:
        timp(bar, 1.5, pedalpitch(bar), 0.458 * u, 0.946)
        if i == 4:
            timp(bar, 3, pedalpitch(bar), 0.519 * u, 0.81)
    elif i == 6:
        timp(bar, 2, pedalpitch(bar, 2), 0.691 * u, 1.25)
    if i == 0:
        hit(
            bar,
            t,
            "cymbal" if level % 2 == 0 else "susp",
            (0.319, 0.29, 0.37, 0.351, 0.428)[level] * u,
            5.1,
        )
        hit(bar, t, "triangle", 0.095 * u, 2)
    elif i == 4:
        hit(bar, 0, "susp", 0.295 * u, 3.84)
    if i != 7:
        slap(bar, 2, 0.318 * u, flam=i in (0, 4) or level >= 2)
        if i % 2:
            for tt, v in ((3.25, 0.11), (3.5, 0.197), (3.75, 0.16)):
                slap(bar, tt, v * u)
        if level >= 2 and not i % 2:
            slap(bar, 0.75, 0.117 * u)
            slap(bar, 1, 0.226 * u)
        if level >= 2 and i in (3, 5):
            hit(bar, 2, "bassdrum", 0.501 * u, 1.52)
        if level == 4:
            if i in (1, 3, 5):
                slap(bar, 1, 0.207 * u)
                slap(bar, 3, 0.242 * u)
            hit(bar, 1.5, "triangle", 0.077 * u, 1.21)
    elif bar in (41, 76):
        if bar == 41:
            timp(bar, 0, 46, 0.636, 2)
        sweep(bar, 0.22, 3.67, 0.219)
        if bar == 76:
            slap(bar, 2, 0.266, True)
    else:
        sweep(bar, 0.27, 3.71, 0.384 * u)
        drumroll(bar, 0, 3.95, 46, 0.741 * u)
        for j in range(9):
            slap(bar, 1 + j * 0.25, (0.11 + 0.019 * j) * u)


refrain(26, first, 0)
refrain(34, answer_one, 1)
refrain(61, again, 2)
refrain(69, answer_two, 3)
refrain(101, finale, 4)

# Answers in the gaps, with the woodwinds climbing above the top of the strings.
line("clarinet", 26, "32 12 32 52 | 72 52 24 | w4 32 42 | 54 .4", 0.239)
line("trumpet", 26, "34 52 32 | 23 d 22 52 | 32 52 64 | 54 .4", 0.214)
line("horn", 30, "13 23 32 | 52 34 22 | 12 w2 v2 g2 | b3 .5", 0.29)
sprinkles(29, 2.5, [70, 74, 77, 79, 82, 86], 0.286)
run(31, 0.5, [82, 79, 75, 70, 67, 65], 0.295)
gliss(33, 2.4, 1.54, 48, 89, 0.23)
line(
    "trumpet",
    34,
    "12 . 3 52 32 | 24 .2 d2 | 13 3 52 62 | 24 33 2 | 12 w2 12 32 | 52 32 22 12 | 44 32 22 | d5 .3",
    0.251,
)
line("oboe", 34, ".4 12 22 | 33 2 d4 | w4 12 22 | 34 .4", 0.223, 12)
run(37, 2, [74, 75, 77, 79, 82, 79, 77, 74], 0.226)
gliss(40, 3, 1, 55, 89, 0.217)
line(
    "clarinet",
    61,
    "32 22 1 2 3 5 | 64 52 22 | 32 12 w2 32 | d3 2 54 | 44 13 w | 54 32 22 | 12 w2 42 32 | 24 d4",
    0.25,
)
line("oboe", 61, ".3 3 5 i 7 6 | 52 2 3 54 | 62 5 3 24 | 53 .5", 0.24)
line("trumpet", 61, "32 . 5 i2 52 | 72 52 24 | 32 1 3 52 62 | 54 .4", 0.308)
sprinkles(64, 2.5, [74, 75, 77, 79, 82, 86], 0.293)
line("piccolo", 65, ".4 1 2 3 4 | 53 3 1 2 3 5 | 63 5 42 .2", 0.139, 24)
gliss(68, 2.33, 1.63, 46, 93, 0.249)
line(
    "oboe",
    69,
    "35 2 1 2 | 24 52 32 | 62 5 3 14 | 23 3 54 | w3 1 42 32 | 12 32 52 32 | 44 32 22 | 24 d4",
    0.257,
)
line("trumpet", 73, "w3 1 32 42 | 54 32 22 | 14 w3 1 | 24 d4", 0.314)
sprinkles(71, 2, [87, 86, 82, 79, 75, 74, 72, 70], 0.293)
sprinkles(75, 0.5, [72, 75, 77, 80, 84, 87, 89, 87], 0.285)
sweep(75, 1.12, 2.84, 0.246)
line(
    "trombone",
    101,
    ". 13 32 22 | d3 b 24 | w3 b a4 | a4 u2 b2 | v3 w 12 w2 | 14 32 22 | w3 1 42 32 | 24 d4",
    0.354,
    -12,
)
line(
    "clarinet",
    101,
    ". 35 1 2 | 24 52 32 | 62 5 3 14 | 23 3 54 | 43 1 w2 12 | 32 52 34 | 24 12 w2 | b3 2 54",
    0.289,
)
sprinkles(102, 2, [82, 79, 77, 74, 70, 74, 77, 82], 0.326)
sprinkles(104, 2.5, [74, 75, 77, 79, 82, 86], 0.35)
gliss(104, 2.13, 1.83, 44, 93, 0.247)
gliss(108, 2.34, 1.62, 46, 94, 0.284)

# Original bridge. The exchange accelerates from four-bar phrases to
# one-bar replies. Players sustain the end of one phrase into the next.
tune("cello", 77, bridge_low, 0.789)
tune("bassoon", 77, bridge_low, 0.296)
tune("horn", 77, bridge_low, 0.373)
tune("solo", 80, bridge_high, 0.627)
tune("violin1", 80, bridge_high, 0.62)
tune("oboe", 80, bridge_high, 0.324)
tune("flute", 80, bridge_high, 0.218, 12, 10)
for left, right, upper in [
    (2, 6, False),
    (6, 10, True),
    (10, 14, False),
    (14, 17.5, True),
    (17.5, 21.5, False),
    (21.5, 26, True),
    (26, 34, False),
]:
    if upper:
        tune("solo", 84, dialogue, 0.554, 0, left, right)
        tune("violin1", 84, dialogue, 0.758, 0, left, right)
        tune("flute", 84, dialogue, 0.265, 12, left, right)
        tune("oboe", 84, dialogue, 0.301, 0, left, right)
    else:
        tune("cello", 84, dialogue, 0.807, 0, left, right)
        tune("horn", 84, dialogue, 0.509, 0, left, right)
        tune("clarinet", 84, dialogue, 0.315, 0, left, right)
        if left >= 17.5:
            tune("violin1", 84, dialogue, 0.548, 12, left, right)
for m in range(77, 92):
    i = m - 77
    u = between(
        m,
        [
            (77, 0.732),
            (78, 0.69),
            (80, 0.765),
            (81, 0.89),
            (83, 0.95),
            (85, 1.04),
            (88, 1.096),
            (91, 1.18),
        ],
    )
    r, c, a, b, k, q = voicing(m)
    for t, d, (r, c, a, b, k, q) in segments(m):
        bow(m, "bass", r, 0.387 * u, t, d - 0.12, "arc")
        bow(m, "viola", a, 0.202 * u, t, d - 0.11, "swell")
        bow(m, "violin2", b, 0.226 * u, t, d - 0.12, "rise", "trem" if i >= 12 else "leg")
        if m >= 81:
            bow(m, "horns", c + 12, 0.206 * u, t, d - 0.17, "swell")
        if m >= 85:
            bow(m, "trombone", r + 12, 0.247 * u, t, d * 0.74, "arc")
        if not i % 2:
            roll(m, t, [r + 12, c + 12, b, k, b + 12], 0.289 * u, 0.21, 2.45)
    low_strings(m, 0.512 * u, i + 1)
    if i < 4:
        for t in (1, 2.5, 3.5):
            note("violin2", m, t, k, 0.47, 0.226, "pizz")
        if i % 2:
            ripples(m, 0.197)
    elif i in (4, 6, 8, 9):
        filigree(m, 0.226 * u, 2, 4, i)
    else:
        filigree(m, 0.249 * u, variant=i)
    if i % 2 == 0 or i >= 8:
        hit(m, 0, "bassdrum", 0.753 * u, 1.63)
        timp(m, 0, pedalpitch(m), 0.739 * u, 1.34)
    if i % 2:
        timp(m, 1.5, pedalpitch(m), 0.45 * u)
        timp(m, 3, pedalpitch(m), 0.62 * u)
    if m >= 80:
        slap(m, 2, 0.27 * u, m % 2 == 1)
        if m % 2 == 0:
            slap(m, 3.5, 0.19 * u)
            slap(m, 3.75, 0.137 * u)
    if m in (81, 85, 89):
        hit(m, 0, "susp", 0.319 * u, 3.4)
    if m in (80, 84, 88, 91):
        sweep(m, 0.11, 3.86, 0.291 * u)
# Viola anchors the exchanges while the upper parts change hands.
line(
    "viola",
    84,
    ".4 d4 | 13 2 3 2 12 | w3 1 42 32 | 12 32 22 12 | d2 b2 24 | 32 52 62 52 | 43 3 12 w2 | 14 24",
    0.25,
    0,
    "leg",
    "swell",
)
line("solo", 77, "33 2 14 | w2 12 42 32 | 52 32 12 22 | d3 .5", 0.222, 12, "air", "swell")
line("clarinet", 81, "w2 12 32 12 | 42 w2 12 22 | 34 52 32 | 23 .5", 0.214)
line("trumpet", 89, "14 32 52 | 44 32 12 | 14 24", 0.306)
run(84, 1.5, [70, 72, 74, 77, 82, 79, 77, 74], 0.232)
gliss(88, 2.52, 1.4, 48, 87, 0.192)
drumroll(91, 0, 3.94, 46, 0.815)
hit(92, 0, "cymbal", 0.351, 2.6)
hit(92, 0, "bassdrum", 0.943, 1.75)
timp(92, 0, 46, 0.802, 1.3)
for name, p, vel in (
    ("bass", 34, 0.51),
    ("trombone", 46, 0.401),
    ("viola", 53, 0.269),
    ("violin2", 62, 0.311),
):
    bow(92, name, p, vel, 0, 1.31, "fall")
note("harp", 92, 1.1, 46, 1.2, 0.25, "pluck")

# Quiet restatement, a held breath and the unaccompanied pickup.
tune(
    "clarinet",
    92,
    quiet,
    dynamics((92, 0.554), (94, 0.603), (96, 0.557), (98, 0.638)),
    -12,
    0,
    23.5,
)
tune("solo", 92, quiet, dynamics((94, 0.312), (96, 0.425), (98, 0.497), (99, 0.551)), 0, 9.5, 33.5)
tune("violin1", 92, quiet, 0.586, 0, 23.5)
tune("horn", 92, quiet, 0.416, -12, 23.5)
for m in range(93, 100):
    r, c, a, b, k, q = voicing(m)
    i = m - 93
    g = [0.59, 0.625, 0.703, 0.792, 0.926, 1.015, 1.075][i]
    end = 1.38 if m == 99 else 3.83
    bow(m, "cello", c, 0.273 * g, 0, end, "swell")
    bow(m, "viola", a, 0.176 * g, 0, end, "swell")
    if i >= 2:
        bow(m, "bass", r, 0.205 * g, 0, end, "arc")
    if i >= 3:
        bow(m, "violin2", b, 0.206 * g, 0, end, "swell")
    if i < 3:
        arpeggio(m, 0.286 if i == 0 else 0.26, i)
    elif m != 99:
        ripples(m, 0.289 * g, rev=m == 97)
    else:
        roll(m, 0, [44, 51, 60, 63, 68, 75], 0.32, 0.235, 1.38)
    if m in (97, 98):
        for j in (0, 1.5, 2, 3):
            note("celloshort", m, j, r if r >= 36 else r + 12, 0.368, 0.226 * g, "spic")
bells(95, 0, 87, 0.081)
line("flute", 96, ".4 5 6 7 i | 63 5 42 32 | 34 22 12 | 13 .5", 0.204, 12, "leg", "fall")
hit(99, 0, "susp", 0.185, 1.33)
for j in (0, 0.5):
    note("celloshort", 100, j, 46, 0.37, 0.42, "spic")
    note("horns", 100, j, 58, 0.32, 0.35, "marc", "arc")
    timp(100, j, 46, 0.591, 0.738)
slap(100, 0, 0.266, True)
sweep(100, 1.77, 2.61, 0.438)
drumroll(100, 2.1, 2.26, 46, 0.791)
gliss(100, 2.62, 1.304, 48, 94, 0.222)
for j in range(6):
    slap(100, 2.5 + 0.25 * j, 0.154 + 0.026 * j)

# The winds catch the held syllables without obscuring their starts.
run(2, 2.5, [77, 79, 82, 86, 89, 86], 0.265)
run(6, 0.5, [77, 79, 82, 86, 89, 91, 94, 91], 0.175, name="piccolo")
run(18, 2.5, [70, 72, 74, 77, 79, 82], 0.244)
run(22, 2, [81, 79, 77, 75, 72, 69, 65, 63], 0.268, name="clarinet")
run(28, 0.5, [79, 82, 84, 86, 87, 84, 82, 79], 0.264)
run(32, 1, [75, 77, 80, 84, 81, 79, 77, 75], 0.245)
run(35, 2.5, [74, 77, 82, 86, 89, 86], 0.248)
sprinkles(39, 0.5, [79, 82, 87, 89, 91, 89, 87, 82], 0.278)
run(54, 2.5, [72, 75, 77, 79, 80, 84], 0.266)
run(58, 0.5, [80, 77, 75, 72, 68, 65], 0.259, name="clarinet")
sprinkles(62, 0.5, [77, 79, 82, 86, 89, 86, 82, 77], 0.256)
sprinkles(67, 1, [75, 77, 80, 84, 81, 79, 77, 75], 0.26)
run(70, 0.5, [86, 89, 91, 94, 98, 94, 91, 89], 0.189, name="piccolo")
run(73, 2, [80, 79, 77, 75, 72, 70, 68, 65], 0.273, name="clarinet")
run(79, 2, [70, 72, 75, 77, 79, 82, 79, 75], 0.197)
run(90, 2, [84, 80, 79, 77, 75, 72, 70, 68], 0.23)
run(106, 0.5, [79, 82, 87, 89, 91, 89, 87, 82], 0.311)
run(107, 2, [75, 77, 80, 82, 84, 86, 87, 89], 0.275)

# The coda follows the song's bass motion and folds the overture back in.
for m, g in enumerate([1.13, 1.028, 1.008, 0.988, 1.039, 0.954, 0.884], 109):
    procession(m, g, True)
hit(109, 0, "cymbal", 0.522, 5.6)
hit(109, 0, "triangle", 0.129, 2.7)
bells(109, 0, 87, 0.224, 3.95)
line(
    "horns",
    109,
    "38 | 23 5 32 42 | 3 4 33 w 2 1 | _4 w 53 | _ 4 3 42 3 2 1 | _4 34 | 53 5 k j i i | _4 72 52",
    0.554,
    0,
    "sing",
    "arc",
    "theme",
)
coda = ".8 | k3 l l2 l2 | k l k3 6 j i | _4 6 m3 | _ l k l2 k j i | _4 k4 | m3 5 k j i i | _4 72 52"
line(
    "violin1",
    109,
    coda,
    dynamics((109, 0.691), (110, 0.856), (113, 0.898), (115, 0.728), (116, 0.673)),
    0,
    "sing",
    "arc",
    "theme",
)
line("section", 109, coda, 0.398, 0, "sing", "arc", "theme")
line(
    "flute",
    110,
    "k3 l l2 l2 | k l k3 6 j i | _4 6 m3 | _ l k l2 k j i | _2 .6",
    0.357,
    0,
    "sing",
    "arc",
    "theme",
)
line(
    "trumpet",
    109,
    "58 | 74 52 d2 | 14 52 32 | d4 24 | 13 w 42 32 | 12 32 54 | 43 5 k j i i | _4 j2 72",
    0.316,
    0,
    "leg",
    "arc",
)
line("piccolo", 109, ".8 | j3 i 72 52 | 63 5 32 12 | 24 .4", 0.182, 12)
sweep(112, 0.35, 3.59, 0.331)
gliss(112, 2.4, 1.52, 50, 92, 0.215)
hit(113, 0, "susp", 0.353, 4)
sprinkles(114, 2, [70, 72, 74, 75, 77, 79, 80, 82], 0.303)
for t, d, (r, c, a, b, k, q) in segments(116):
    for name, p, vol in (
        ("bass", r, 0.433),
        ("cello", c, 0.336),
        ("viola", a, 0.246),
        ("violin2", b, 0.302),
        ("trombone", r + 12, 0.277),
    ):
        bow(116, name, p, vol, t, d - 0.065, "rise")
    roll(116, t, [r + 12, c + 12, a + 12, b + 12, k + 12], 0.25, 0.18, 1.9)
filigree(116, 0.255, 0, 2, 1)
run(116, 2, [70, 72, 74, 75, 77, 79, 80, 82], 0.325)
gliss(116, 2.37, 1.604, 46, 94, 0.242)
drumroll(116, 0, 3.937, 46, 0.789)
sweep(116, 0, 3.95, 0.368)
# Eb add9. Let the inner voices subside first and leave the harp ringing.
for name, key, vol, d in [
    ("bass", 39, 0.452, 3.31),
    ("tuba", 39, 0.314, 2.34),
    ("trombone", 46, 0.397, 2.886),
    ("cello", 51, 0.47, 3.49),
    ("horns", 55, 0.434, 3.28),
    ("viola", 58, 0.267, 3.34),
    ("horn", 63, 0.408, 3.68),
    ("violin2", 65, 0.216, 3.85),
    ("oboe", 67, 0.219, 3.56),
    ("trumpet", 70, 0.279, 2.88),
    ("violin1", 75, 0.729, 4.02),
    ("section", 79, 0.392, 3.62),
    ("flute", 87, 0.358, 3.51),
    ("piccolo", 91, 0.165, 2.82),
]:
    bow(117, name, key, vol, 0, d, "dissolve")
hit(117, 0, "cymbal", 0.403, 4.59)
hit(117, 0, "bassdrum", 1.034, 2.83)
timp(117, 0, 39, 0.924, 2.95)
bells(117, 0.044, 87, 0.205, 4.52)
roll(117, 0, [39, 46, 51, 58, 63, 67, 70, 75, 79, 82, 87], 0.435, 0.419, 4.42)
events.sort(key=lambda e: e.beat)
