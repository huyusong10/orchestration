"""A small vocabulary of register-aware parts. Each technique consumes one harmonic span."""

from dataclasses import dataclass
from math import ceil

from .instruments import FIXED
from .model import Event
from .song import Harmony


def nearest(pc, target):
    return pc + 12 * round((target - pc) / 12)


def place(p, low, high):
    while p < low:
        p += 12
    while p > high:
        p -= 12
    return p


def voice(pcs, center):
    return min((nearest(pc, center) for pc in pcs), key=lambda p: abs(p - center))


@dataclass
class Part:
    h: Harmony
    gain: float
    variant: int
    index: int
    end: bool
    events: list
    melody: list
    pulse: float

    def add(self, name, t, key, d, v, style="leg", shape="arc", role="accomp", lag=0):
        self.events.append(
            Event(name, self.h.start + t, key, d, v * self.gain, style, shape, role, lag)
        )

    def hit(self, name, t, vol, d=1):
        self.add(name, t, FIXED[name], d, vol, "hit", "plain", "percussion")

    def steps(self, divisions):
        step = self.pulse / divisions
        for i in range(ceil(self.h.length / step - 1e-7)):
            yield i, i * step, min(step, self.h.length - i * step)

    @property
    def root(self):
        return nearest(self.h.bass, 36)


def pedal(p):
    """Bowed bass and open fifths, lifted before changes."""
    p.add("bass", 0, p.root, p.h.length * 0.87, 0.34, "leg", "fall")
    p.add("cello", 0, voice(p.h.pcs, 47), p.h.length * 0.69, 0.23, "leg", "swell")


def canopy(p):
    """Divided strings with nearest-position voice leading."""
    for name, k, g in (("viola", 55, 0.19), ("violin2", 64, 0.20), ("violin1", 70, 0.16)):
        p.add(name, 0, voice(p.h.pcs, k), p.h.length * 0.94, g, "air", "swell")


def pizzicato(p):
    """Plucked bass on the pulse, upper desks answering off the beat."""
    ns = p.h.tones(55, 75)
    for i, t, d in p.steps(2):
        if i % 4 == 0:
            p.add("celloshort", t, p.root + 12, d * 1.12, 0.46 if not i else 0.32, "pizz", "fall")
        elif i % 2 and not (i == 3 and p.variant == 1):
            p.add(
                "vlnshort",
                t,
                ns[(i // 2 + p.variant) % len(ns)],
                d * 0.54,
                0.26 if i % 4 == 1 else 0.18,
                "pizz",
            )
            p.add("violashort", t, voice(p.h.pcs, 56), d * 0.60, 0.175, "pizz")


def skipping(p):
    """Two answering desks. Gaps in the upper bow let the syncopation speak."""
    ns = p.h.tones(60, 81)
    contours = [[0, 2, 3, 1, 2, 1, 0, 1], [3, 2, 1, 2, 0, 2, 1, 3], [1, 0, 2, 1, 3, 1, 2, 0]]
    contour = contours[p.variant % 3]
    for i, t, d in p.steps(4):
        j = i % 8
        if j in (1, 5) or j == 3 and (p.index + p.variant) % 2:
            continue
        if i % 2 == 0:
            p.add(
                "violashort",
                t,
                voice(p.h.pcs, 55 if j in (0, 6) else 60),
                d * 1.24,
                0.25 if j == 0 else 0.19,
                "spic",
            )
        if j == 4 and p.variant == 2:
            continue
        p.add(
            "vlnshort",
            t,
            ns[contour[j] % len(ns)],
            d * 0.77,
            (0.34, 0.18, 0.26, 0.21, 0.27, 0.18, 0.36, 0.18)[j],
            "spic",
        )


def bass_steps(p):
    """Cello ostinato with alternating inversions and displaced accents."""
    ns = p.h.tones(41, 56)
    for i, t, d in p.steps(2):
        if i % 8 in ((3, 6) if p.variant == 1 else (1, 5)):
            continue
        k = place(p.root, 36, 50) if i % 4 in (0, 3) else ns[(i // 2) % len(ns)]
        p.add(
            "celloshort",
            t,
            k,
            d * 0.68,
            [0.58, 0.25, 0.32, 0.46, 0.33, 0.21, 0.46, 0.26][i % 8],
            "spic",
        )


def harp(p):
    """Broken chords fan out from the bass to the upper strings."""
    ns = p.h.tones(52, 84)
    for i, t, d in p.steps(2):
        row = [0, 2, 4, 5, 7, 5, 4, 2] if p.variant != 1 else [0, 3, 6, 4, 5, 3, 2, 1]
        key = p.root + 12 if not i else ns[min(row[i % 8], len(ns) - 1)]
        p.add("harp", t, key, min(1.5, d * 3.5), 0.36 if i % 4 == 0 else 0.265, "pluck")


def answer(p):
    """Leave the melody attack open. Answer long notes or rests with one woodwind."""
    if not p.index % 2 and not p.end:
        return
    d = min(p.h.length, 1.5 * p.pulse)
    start = p.h.length - d
    attacks = [t - p.h.start for t, k, w in p.melody if p.h.start <= t < p.h.start + p.h.length]

    def conflicts(t):
        return sum(t - 0.03 <= a < t + d - 0.01 for a in attacks)

    start = min((start, start * 0.5, 0), key=conflicts)
    if conflicts(start) > 2:
        return
    ns = p.h.tones(67, 88)
    row = [[0, 1, 2, 4, 3, 2], [4, 3, 2, 1, 2, 0], [1, 2, 1, 3, 4, 3]][p.variant % 3]
    for i, k in enumerate(row):
        inst = "clarinet" if p.variant == 2 else "flute"
        p.add(
            inst,
            start + i * d / 6,
            ns[min(len(ns) - 1, k)] - (12 if inst == "clarinet" else 0),
            d * 0.15,
            0.255 * (1 - 0.05 * i),
            "leg",
            "fall",
            "counter",
        )


def sparkle(p):
    """Bells on selected chord peaks and light tambourine upbeats."""
    if p.index % 2 == 0:
        p.add("bells", 0, voice(p.h.pcs, 87), 1.35, 0.19, "pluck")
    if p.index % 4 == 0:
        p.hit("triangle", 0, 0.115, 1.25)
    for i, t, d in p.steps(2):
        if i % 4 in (2, 3):
            p.hit("tambourine", t, 0.19 if i % 4 == 2 else 0.091, d * 0.5)


def brass(p):
    """Horns sustain the third. Short trombones punctuate strong beats."""
    p.add("horns", 0, nearest(p.h.pcs[1], 60), p.h.length * 0.89, 0.32, "leg", "swell")
    p.add("trombone", 0, p.root + 12, p.h.length * 0.58, 0.28, "leg", "arc")
    if p.index % 2 == 0:
        p.add("tuba", 0, p.root, p.h.length * 0.71, 0.245)
    for i, t, d in p.steps(2):
        if i % 8 in ((0, 3, 6) if p.variant != 1 else (0, 2, 5)):
            p.add("horn", t, voice(p.h.pcs, 56), d * 0.75, 0.32, "marc")
            p.add("trombone", t, voice(p.h.pcs, 47), d * 0.78, 0.26, "marc")


def drums(p):
    """Tuned low attacks and a suspended cymbal leading to a section change."""
    p.add("timpani", 0, nearest(p.h.pcs[0], 45), 1.4, 0.72, "hit", "plain", "percussion")
    if p.index % 2 == 0:
        p.hit("bassdrum", 0, 0.78, 1.8)
    if not p.index:
        p.hit("susp", 0, 0.305, 3.25)
    if p.end:
        d = min(3.5, p.h.length)
        p.hit("swell", p.h.length - d, 0.34, d)
        p.add(
            "timproll",
            p.h.length - d,
            nearest(p.h.pcs[0], 45),
            d,
            0.57,
            "roll",
            "rise",
            "percussion",
        )


def echo(p):
    """Support only held melody tones in a contrasting register."""
    for t, k, d in p.melody:
        if d >= 0.94 and p.h.start <= t < p.h.start + p.h.length:
            p.add("horn", t - p.h.start, place(k, 50, 68), d * 0.91, 0.39, "sing", "arc", "double")
            p.add(
                "flute", t - p.h.start, place(k, 72, 89), d * 0.93, 0.29, "sing", "fall", "double"
            )


def shimmer(p):
    """A rising harp gesture into the next phrase."""
    if not p.end:
        return
    ns = p.h.tones(43, 92)
    d = min(p.h.length, 1.52)
    for i, k in enumerate(ns):
        p.add(
            "harp", p.h.length - d + d * (i / len(ns)) ** 0.89, k, 1.12, 0.22 + i * 0.005, "pluck"
        )
    p.hit("chimes", p.h.length - d, 0.142, 2.4)


def keys(p):
    """Rocking piano accompaniment, soft attacks and a moving inner voice."""
    ns = p.h.tones(48, 73)
    p.add("piano", 0, p.root, p.h.length * 0.82, 0.36, "key")
    for i, t, d in p.steps(2):
        k = [0, 2, 4, 3, 5, 3, 4, 2][(i + 2 * p.variant) % 8]
        p.add(
            "piano",
            t,
            ns[min(k, len(ns) - 1)],
            d * 1.72,
            0.255 + (0.05 if i % 4 == 0 else 0),
            "key",
        )


def ripples(p):
    """Alternating high harp and piano, with a single point of light at the crest."""
    ns = p.h.tones(55, 93)
    for j, t, d in p.steps(3):
        k = min(len(ns) - 1, [0, 2, 3, 5, 7, 6, 4, 3, 2][j % 9])
        if j % 2:
            p.add("piano", t, ns[k], min(1.1, d * 3), 0.205, "key")
        else:
            p.add("harp", t, ns[k], 1.35, 0.255, "pluck")
    if not p.index % 3:
        p.add("bells", 0.06, voice(p.h.pcs, 91), 1.7, 0.095, "pluck")


def continuo(p):
    """Walking cello with detached viola responses in contrary motion."""
    ns = p.h.tones(39, 57)
    high = p.h.tones(55, 72)[::-1]
    for j, t, d in p.steps(2):
        p.add(
            "cello",
            t,
            ns[(j + p.variant) % len(ns)],
            d * 0.73,
            0.38 if j % 2 == 0 else 0.26,
            "leg",
            "fall",
        )
        if j % 2:
            p.add("viola", t, high[j % len(high)], d * 0.78, 0.29, "spic")


def motor(p):
    """Interlocking piano and pizzicato cells of unequal lengths."""
    ns = p.h.tones(48, 75)
    for j, t, d in p.steps(4):
        pos = j + p.index * 2
        if pos % 3 == 0:
            p.add("piano", t, ns[(pos // 3) % len(ns)], d * 1.8, 0.39, "key")
        if pos % 5 in [1, 4]:
            p.add(
                "vlnshort", t, voice(p.h.pcs, 66 if pos % 5 == 1 else 73), d * 0.98, 0.263, "pizz"
            )
        if pos % 4 == 0:
            p.add("celloshort", t, p.root + 12, d, 0.32, "pizz")


def reed_choir(p):
    """A bassoon foundation with breathing clarinet and oboe suspensions."""
    for name, center, offset, g in [
        ("bassoon", 49, 0, 0.34),
        ("clarinet", 60, 0.075, 0.216),
        ("oboe", 68, 0.155, 0.15),
    ]:
        p.add(
            name,
            offset * p.h.length,
            voice(p.h.pcs, center),
            p.h.length * (0.91 - offset),
            g,
            "air",
            "swell",
        )


def lilt(p):
    """Compound-meter dance bowing with open fifths and a low drone."""
    p.add("viola", 0, nearest(p.h.pcs[0], 57), p.h.length * 0.89, 0.26, "leg", "arc")
    for i, t, d in p.steps(3):
        key = nearest(p.h.pcs[(i + 2) % 3], 67)
        if i % 3 == 0:
            p.add("celloshort", t, p.root + 12, d * 1.33, 0.48, "spic")
        else:
            p.add("vlnshort", t, key, d * 0.71, 0.295 if i % 3 == 2 else 0.18, "spic")
        if i % 6 == 3:
            p.hit("tambourine", t, 0.125, d)


def cantabile(p):
    """Arching second line sung by cello and divided violins."""
    n = p.h.tones(43, 60)
    for j, k in enumerate([0, 2, 1]):
        p.add(
            "cello",
            p.h.length * j / 3,
            n[k],
            p.h.length / 3,
            0.33 if not j else 0.275,
            "sing",
            "arc",
            "counter",
        )
    p.add("violin2", 0, voice(p.h.pcs, 69), p.h.length * 0.98, 0.228, "leg", "swell")


def theatre(p):
    """Syncopated chord replies with alternating string attacks and light brass."""
    for i, t, d in p.steps(4):
        if i % 8 not in ((0, 3, 6) if p.index % 2 == 0 else (2, 5, 7)):
            continue
        brass = i % 8 in (3, 5)
        if brass and p.index % 4 != 3:
            p.add("horns", t, voice(p.h.pcs, 60), d * 1.32, 0.331, "marc", "fall")
            p.add("trombone", t, voice(p.h.pcs, 47), d * 1.18, 0.216, "marc", "fall")
        else:
            p.add(
                "vlnshort", t, voice(p.h.pcs, 69 if i % 3 else 74), d * 0.85, 0.313, "spic", "fall"
            )
            p.add("violashort", t, voice(p.h.pcs, 58), d * 1.15, 0.204, "spic", "fall")


TECHNIQUES = {
    f.__name__: f
    for f in (
        pedal,
        canopy,
        pizzicato,
        skipping,
        bass_steps,
        harp,
        answer,
        sparkle,
        brass,
        drums,
        echo,
        shimmer,
        keys,
        ripples,
        continuo,
        motor,
        reed_choir,
        lilt,
        cantabile,
        theatre,
    )
}
