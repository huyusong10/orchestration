"""Concert-pitch material and tempo map for the 117-bar concert arrangement of Spiral."""

import numpy as np

from orchestra.metadata import ARTIST, COMMENT
from orchestra.model import Event

BASENAME = "Spiral-Symphonic-V2"
MIDI_TITLE = "Spiral - Concert Edition V2"
MIDI_CREDIT = "Music by Hiroya Hirai / LONGMAN. Symphonic arrangement for virtual orchestra."
KEY = "Eb"
TAGS = {
    "title": "spiral（纯管弦乐版 V2）",
    "composer": "HIROYA HIRAI",
    "artist": ARTIST,
    "album_artist": ARTIST,
    "album": "spiral · Concert Edition V2",
    "genre": "Orchestral",
    "comment": COMMENT,
    "credits": "Instrumental arrangement of LONGMAN’s “spiral” from Mushoku Tensei II.",
}


def bar_beat(m, x=0):
    return (m - 1) * 4 + x


def between(b, points):
    return float(np.interp(b, *zip(*points)))


# Keep a live pulse through the three refrains. The approach to the last
# refrain pulls back, then picks up time before the strings enter alone.
tempo_points = [
    (1, 110),
    (2, 117),
    (4, 119),
    (5, 121),
    (7.5, 120),
    (8, 113),
    (8.5, 112),
    (9, 116),
    (11, 117),
    (12.5, 115),
    (13, 117),
    (15, 118),
    (16, 114),
    (16.8, 110),
    (17, 119),
    (19, 119),
    (20, 117),
    (21, 119),
    (23, 122),
    (24, 121),
    (24.8, 117),
    (25, 114),
    (25.375, 120),
    (26, 122),
    (29, 122),
    (30, 121),
    (33, 122),
    (34, 123),
    (37, 123),
    (39, 121),
    (41, 119),
    (42, 116),
    (43, 114),
    (44, 117),
    (47, 119),
    (49, 118),
    (51, 116),
    (51.68, 113),
    (52, 121),
    (55, 121),
    (56, 119),
    (58, 122),
    (59, 122),
    (60, 119),
    (60.5, 122),
    (61, 123),
    (64, 123),
    (66, 122),
    (69, 124),
    (72, 123),
    (74, 122),
    (76, 120),
    (77, 117),
    (79, 119),
    (81, 120),
    (84, 121),
    (85, 122),
    (88, 124),
    (89, 123),
    (91, 120),
    (91.85, 116),
    (92, 105),
    (92.38, 99),
    (93, 110),
    (94, 113),
    (96, 110),
    (97, 114),
    (98, 117),
    (99, 112),
    (99.55, 103),
    (100, 109),
    (100.35, 121),
    (101, 123),
    (103, 124),
    (105, 122),
    (107, 120),
    (108, 117),
    (109, 120),
    (111, 121),
    (113, 120),
    (114, 116),
    (115, 112),
    (116, 106),
    (116.5, 91),
    (116.87, 78),
    (117, 72),
    (118, 60),
    (120, 60),
]
LAST_BAR = 117
LEAD_IN = 0.24
beats = np.arange(0, (LAST_BAR + 3) * 4, 0.25)
grid = np.r_[beats, beats[-1] + 0.25]
tempi = np.interp(beats / 4 + 1, *zip(*tempo_points)) * (
    1 + 0.003 * np.sin((beats - 0.7) * np.pi * 0.5)
)
seconds = np.r_[0, np.cumsum(15 / tempi)] + LEAD_IN


def beat_time(beat):
    return np.interp(beat, grid, seconds)


def bar_time(bar, offset=0):
    return beat_time(bar_beat(bar, offset))


# The held final bar includes the release. Leave space for the hall tail.
DURATION = round(float(bar_time(LAST_BAR + 1)) + 2.88, 2)
markers = {
    1: "Overture",
    9: "Verse I",
    17: "Pre-chorus I",
    26: "Refrain I",
    42: "Interlude",
    44: "Verse II",
    52: "Pre-chorus II",
    61: "Refrain II",
    77: "Bridge",
    85: "Antiphony",
    93: "Sotto voce",
    101: "Grandioso",
    109: "Coda",
    117: "Fermata",
}
# Tuneful lines in Eb. An underscore prolongs a note from the previous bar.
pitches = dict(zip("abxdrstuvwy", [55, 58, 59, 62, 48, 50, 51, 53, 56, 60, 61]))
pitches.update(
    dict(zip("1234567ijklmnopq", [63, 65, 67, 68, 70, 72, 74, 75, 77, 79, 80, 82, 84, 86, 87, 89]))
)
pitches.update({"g": 57, "z": 66, "f": 69, "h": 71, "e": 73, "K": 78, "Y": 81, "L": 83})


def parse(spec):
    out = []
    for j, measure in enumerate(spec.strip().split("|")):
        x = 0
        for note in measure.strip().split():
            sign = note[0]
            length = float(note[1:]) / 2 if len(note) > 1 else 0.5
            if length <= 0 or not np.isfinite(length) or sign not in (*pitches, ".", "_"):
                raise ValueError(f"Invalid note at bar {j + 1}: {note}")
            if sign == "_":
                if not out or abs(out[-1][0] + out[-1][2] - (4 * j + x)) >= 0.01:
                    raise ValueError(f"Invalid tie at bar {j + 1}")
                out[-1][2] += length
            elif sign != ".":
                out.append([4 * j + x, pitches[sign], length])
            x += length
        if abs(x - 4) >= 0.001:
            raise ValueError(f"Bar {j + 1} contains {x} beats, expected 4: {measure}")
    return out


# Each vocal phrase starts in the bar preceding the downbeat unless annotated.
verse = parse(
    """
.3 b 4 4 4 4 | 4 32 21.5 20.5 3 12 | _2 . b 4 4 4 4 | 4 32 22 3 12 |
_ .2 b 4 4 4 4 | 35 b 3 2 | _2 3 2 d2 d 1 | _5 .2 b | 1 12 22 32 .
"""
)
verse_two = parse(
    """
.3 b 4 4 4 4 | 4 32 21.5 20.5 3 1 d | _ .2 b 4 4 4 4 | 4 32 22 3 12 |
_ .2 b 4 4 4 4 | 34 1 w 3 2 | _2 3 22 d d 1 | _4 .3 b | 1 12 22 32 .
"""
)
# First pre-chorus begins on the first bar of the new harmony.
pre = parse(
    """
.2.5 11.5 12 6 5 | _2 . 52 4 3 4 | _ 12 12 2 1 3 | _2 . 3 2 1 d 1 |
_2 . 1 12 6 5 | _ 32 32 22 3 | 4 3 4 42 3 3 5 | _8
"""
)
# Second verse has an independent pickup and different pre-chorus melody.
pre_two = parse(
    """
.7 a | 12 w2 12 12 | 12 b2 1 12 1 | 32 1 1 33 3 |
23 12 d2 w | _ . w2 11.5 .0.5 w b | _2 b2 3 1 w 1 | 23 12 1 w b |
_3 12 d2 2 | _2 .6
"""
)

# The first half of each refrain has a second pickup in the cadence bar.
opening = "5 k j i i | _3 i i i k k | _ j2 5 k j i i | _3 i i i m m"
first = parse(
    ".3 "
    + opening
    + """ | _ j2 j2 k2 k | l k k i2 6 6 i |
_3 . i2 k2 | l l k i2 n2 n | m3 .5"""
)
again = parse(
    ".3 "
    + opening
    + """ | _ j2 j j k2 k | l k k i2 62 i |
_3 . i2 k k | l k2 i2 n m n | m2 .6"""
)
# In the full song the two second halves resolve differently.
answer_one = parse(
    ".3 "
    + opening
    + """ | _ j2 j j k2 k | l k k i2 62 i |
_3 . i2 k l | _ k i i2 6 6 l | _ k k i 62 6 i | _6 .2"""
)
answer_two = parse(
    ".3 "
    + opening
    + """ | _ j2 j2 k2 k | l2 k i 62 6 i |
_2 . i i i k l | _ k i i2 62 l | _ k2 i 6 62 i | _2 .6"""
)

# Two four-bar phrases, then a handover every bar. Concert pitch,
# preserving the change of register between the original voices.
bridge_low = parse(
    """
.2 b2 b v a v | _ a2 t t r2 r | b2 b a2 u2 a | u3 .5
"""
)
bridge_high = parse(
    """
.4 1 3 4 4 | 3 1 14 2 1 | _4 .2 5 5 | _ 52 32 22 3 | 23 .5
"""
)
dialogue = parse(
    """
.4 a a v v | a u t2 5 4 3 4 | 3 1 12 b b b b | w b3 5 5 5 5 |
6 52 b b b2 w | _ 12 5 52 5 6 | _ i3 2 1 b2 | _2 b 12 d2 2 | _3 .5
"""
)
quiet = parse(
    """
.3 5 k j i i | _3 i i i k k | _ j2 5 k j i 7 | i2 . i2 i . m |
_ j2 j j k2 k | l k k i2 62 i | _3 i2 . k k | l k i i2 n m n | m2 .6
"""
)
finale = parse(
    """
.3 5 k j i i | _2 . i2 i k k | _ j2 5 k j i i | _3 i i i m m |
_3 k2 k m m | n i2 62 l2 l | k3 6 i i k l | _ k i i2 52 l | _ k2 i 62 6 i | _8
"""
)


def crop(seq, begin=0, end=1e4):
    return [[at - begin, n, min(d, end - at)] for at, n, d in seq if begin <= at < end]


# Full orchestra event list with main themes distinguished for mix and articulation.
events = []


def note(name, m, t, p, d, v, style="leg", shape="arc", role="accomp", lag=0):
    if isinstance(p, str):
        p = pitches[p]
    if not (0 < v < 2.6 and d > 0 and 15 <= p <= 108):
        raise ValueError((name, m, t, p, d, v))
    events.append(Event(name, bar_beat(m, t), int(p), float(d), v, style, shape, role, lag))


def line(name, m, spec, v, shift=0, style="leg", shape="arc", role="counter", lag=0):
    for at, p, d in parse(spec) if isinstance(spec, str) else spec:
        vol = v(at / 4 + m) if callable(v) else v
        if not vol:
            continue
        vol *= (1 if d >= 0.75 else 0.93) * (
            1.07 if at % 2 == 0 else (0.95 if at % 1 == 0.5 else 1)
        )
        note(name, m, at, p + shift, d, vol, style, shape, role, lag)


def tune(name, m, seq, v, shift=0, start=0, stop=1000, style="sing"):
    arr = crop(seq, start, stop)
    for i, (a, n, d) in enumerate(arr):
        at = a + start
        amt = v(m + at / 4) if callable(v) else v
        if not amt:
            continue
        nextgap = (arr[i + 1][0] - a - d) if i < len(arr) - 1 else 1
        rep = i > 0 and arr[i - 1][1] == n and abs(a - arr[i - 1][0] - arr[i - 1][2]) < 0.02
        short = d < 0.45
        vol = (
            amt
            * (1.045 if at % 2 == 0 else 1.012 if at % 1 == 0 else 0.976)
            * (0.84 if short else 1.04 if d >= 1.3 else 1)
        )
        if rep:
            vol *= 0.935 if at % 1 != 0 else 1.0
        if nextgap > 0.22:
            frac = 0.92 if d > 0.6 else 0.95
        elif i + 1 < len(arr) and arr[i + 1][1] == n:
            frac = 0.72 if name in ("clarinet", "oboe", "flute") else 0.792
        elif rep:
            frac = 0.97
        else:
            frac = 1.0
        note(
            name,
            m,
            at,
            n + shift,
            d * frac,
            vol,
            style,
            "fall" if nextgap > 0.22 else "arc",
            "theme",
        )


def dynamics(*pairs):
    return lambda bar: between(bar, pairs)


# Source harmonies, with inner voices assigned by register and outer voices by direction.
chords = {
    #     bass  cello  viola violin II  descant  tension
    "E": (39, 46, 55, 63, 70, 77),
    "D": (38, 46, 53, 62, 70, 72),
    "Ed": (38, 46, 55, 63, 70, 77),
    "C": (36, 43, 55, 63, 70, 75),
    "A": (32, 44, 51, 60, 68, 70),
    "G": (31, 43, 53, 58, 67, 74),
    "F": (41, 48, 57, 63, 69, 72),
    "Fa": (33, 41, 53, 60, 69, 75),
    "B": (34, 46, 53, 62, 70, 77),
    "B7": (34, 46, 56, 62, 70, 77),
    "S": (34, 46, 53, 63, 70, 75),
    "Db": (37, 44, 56, 65, 68, 75),
    "DbS": (37, 44, 56, 66, 68, 73),
    "Bd": (35, 41, 53, 62, 68, 77),
    "E9": (39, 46, 55, 65, 70, 75),
}
progression = {}


def setprog(m, string):
    for i, k in enumerate(string.split()):
        progression[i + m] = k


setprog(1, "E Ed C A E Ed C A")
setprog(9, "E D C A E D C A C B A G C F A S DbS")
setprog(26, "E D C G A E A B7 E D C G A E A S")
setprog(42, "E B E D C A E D C A C B A E C F A S Db")
setprog(61, "E D C G A E A B7 E D C G A E A S")
setprog(77, "C A E B7 C A E B7 C A E B7 C A S B")
setprog(93, "E D C S A E A B E D C G A E A S")
setprog(109, "E Ed C G A E A S E9")
halves = {
    24: "B",
    25: "Db",
    32: "Fa",
    41: "B",
    55: "D",
    59: "B",
    67: "Fa",
    76: "Bd",
    92: "Bd",
    108: "B",
    116: "B",
}


def voicing(m, x=0):
    return chords[halves[m] if x >= 2 and m in halves else progression[m]]


def segments(m):
    return (
        [(0.0, 2.0, voicing(m)), (2.0, 2.0, voicing(m, 2))]
        if m in halves
        else [(0.0, 4.0, voicing(m))]
    )


if set(progression) != set(range(1, LAST_BAR + 1)):
    raise ValueError("Missing chord or unexpected bar in progression")
