"""Read lead sheets. Bars carry harmony and a monophonic line with rests and ties."""

import re
from dataclasses import dataclass
from fractions import Fraction

import mido
import numpy as np

from . import material
from .data import fields, identifier, number
from .model import Timeline

NOTES = dict(C=0, D=2, E=4, F=5, G=7, A=9, B=11)
ACCIDENTAL = {"b": -1, "": 0, "#": 1}
CHORDS = {
    "": (0, 4, 7),
    "m": (0, 3, 7),
    "7": (0, 4, 7, 10),
    "maj7": (0, 4, 7, 11),
    "m7": (0, 3, 7, 10),
    "dim": (0, 3, 6),
    "dim7": (0, 3, 6, 9),
    "m7b5": (0, 3, 6, 10),
    "aug": (0, 4, 8),
    "sus4": (0, 5, 7),
    "sus2": (0, 2, 7),
    "add9": (0, 4, 7, 14),
    "6": (0, 4, 7, 9),
    "m6": (0, 3, 7, 9),
    "9": (0, 4, 7, 10, 14),
}


def pitch(text):
    match = re.fullmatch(r"([A-G])([#b]?)(-?\d)", text)
    if not match:
        raise ValueError(f"invalid concert pitch {text!r}")
    a, b, c = match.groups()
    return number((int(c) + 1) * 12 + NOTES[a] + ACCIDENTAL[b], 0, 127, text)


def chord(symbol):
    match = re.fullmatch(r"([A-G][#b]?)([^/]*)(?:/([A-G][#b]?))?", symbol)
    if not match or match[2] not in CHORDS:
        raise ValueError(f"unknown chord {symbol}")
    root = pitch(match[1] + "3") % 12
    bass = pitch((match[3] or match[1]) + "3") % 12
    return bass, tuple((root + i) % 12 for i in CHORDS[match[2]])


@dataclass(frozen=True)
class Harmony:
    start: float
    length: float
    bass: int
    pcs: tuple[int, ...]
    bar: int
    symbol: str

    def tones(self, lo, hi):
        return [k for k in range(lo, hi + 1) if k % 12 in self.pcs]


@dataclass(frozen=True)
class Section:
    id: str
    kind: str
    first: int
    end: int


@dataclass(frozen=True)
class Song:
    clock: Timeline
    sections: list[Section]
    harmony: list[Harmony]
    melody: list[tuple[float, int, float]]
    material: material.Material


def parse(data):
    fields(
        data,
        "version key meter bpm sections",
        "tempo phrases voices expression repeats evidence",
        "song",
    )
    if type(data["version"]) is not int or data["version"] != 1:
        raise ValueError("unknown song version")
    if not isinstance(data["sections"], list) or not data["sections"]:
        raise ValueError("empty sections")
    starts = [0.0]
    markers, meters, keys = {}, {}, {}
    sections, melody, harmony, points = [], [], [], []
    for section in data["sections"]:
        fields(section, "id kind bars", "key meter bpm", "section")
        first = len(starts)
        name = identifier(section["id"])
        if name in markers.values():
            raise ValueError(f"duplicate section {name}")
        markers[first] = name
        if first == 1 and any(field in section for field in ("meter", "key", "bpm")):
            raise ValueError("set the initial meter, key and bpm on the song")
        if first == 1 or "key" in section:
            key = section.get("key", data["key"])
            mido.MetaMessage("key_signature", key=key)
            keys[first] = key
        if first == 1 or "meter" in section:
            n, d = map(int, section.get("meter", data["meter"]).split("/"))
            if not 1 <= n <= 32 or d not in [1, 2, 4, 8, 16]:
                raise ValueError(f"{name}: invalid meter {n}/{d}")
            meters[first] = (n, d)
            size = Fraction(4 * n, d)
        if first == 1 or "bpm" in section:
            bpm = number(section.get("bpm", data["bpm"]), 20, 360, "bpm")
            if points:
                points.append((starts[-1] - 0.25, points[-1][1]))
            points.append((starts[-1], bpm))
        if not isinstance(section["bars"], list) or not section["bars"]:
            raise ValueError(f"empty section {name}")
        for row in section["bars"]:
            bar = len(starts)
            origin = starts[-1]
            if (
                not isinstance(row, list)
                or len(row) != 2
                or not all(isinstance(x, str) for x in row)
            ):
                raise ValueError(f'bar {bar}: use ["chords","notes"]')
            harmonies = row[0].split()
            if not harmonies:
                raise ValueError(f"bar {bar}: missing harmony")
            length = float(size / len(harmonies))
            for j, sym in enumerate(harmonies):
                bass, pcs = chord(sym)
                harmony.append(Harmony(origin + j * length, length, bass, pcs, bar, sym))
            t = Fraction(0)
            for token in row[1].split():
                tone, sep, dur = token.partition(":")
                try:
                    value = Fraction(dur) if sep else Fraction(1, 2)
                except (ZeroDivisionError, ValueError):
                    raise ValueError(f"bar {bar}: invalid duration {token}") from None
                if value <= 0:
                    raise ValueError(f"bar {bar}: nonpositive duration {token}")
                at = origin + float(t)
                if tone == "_":
                    if not melody or abs(melody[-1][0] + melody[-1][2] - at) > 1e-7:
                        raise ValueError(f"bar {bar}: tie after silence")
                    melody[-1][2] += float(value)
                elif tone != ".":
                    melody.append([at, pitch(tone), float(value)])
                t += value
            if t != size:
                raise ValueError(f"{name}, bar {bar}: {t} quarters, expected {size}")
            starts.append(origin + float(size))
        sections.append(Section(name, identifier(section["kind"]), first, len(starts)))
    if not melody:
        raise ValueError("empty melody: supply at least one pitched note")
    if "tempo" in data:
        if len(points) > 1:
            raise ValueError("choose section BPM or a continuous tempo map")
        points = []
        for bar, bpm in data["tempo"]:
            i = int(number(bar, 1, len(starts), "tempo bar"))
            b = (
                starts[i - 1] + (bar - i) * (starts[i] - starts[i - 1])
                if i < len(starts)
                else starts[-1]
            )
            if points and b <= points[-1][0]:
                raise ValueError("tempo points must ascend")
            points.append((b, number(bpm, 20, 360, "bpm")))
        if not points or points[0][0] != 0 or points[0][1] != data["bpm"]:
            raise ValueError("tempo starts at bar 1 with the given bpm")
    grid = np.arange(0, starts[-1] + 24.25, 0.25)
    tempi = np.interp(grid[:-1], *zip(*points))
    seconds = np.r_[0, np.cumsum(15 / tempi)] + 0.24
    duration = round(float(np.interp(starts[-1], grid, seconds)) + 3.8, 3)
    clock = Timeline(markers, meters, keys, tuple(starts), grid, seconds, tempi, duration)
    line = [tuple(row) for row in melody]
    return Song(clock, sections, harmony, line, material.read(data, clock, line, harmony))
