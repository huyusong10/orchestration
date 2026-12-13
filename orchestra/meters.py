"""Read trimmed stereo buses and display their K-weighted levels by section."""

import numpy as np
import pyloudnorm as pyln
from scipy import signal

from .paths import SR as sr

names = [
    "guqin",
    "guzheng",
    "piano",
    "harp",
    "bells",
    "melody",
    "fanfare",
    "reed",
    "wind",
    "strings",
    "cello",
    "bass",
    "brass",
    "short",
    "metal",
    "drums",
    "timp",
    "snare",
    "lowwind",
    "heavy",
    "mallets",
    "choir",
]


def db(x):
    return 20 * np.log10(np.maximum(x, 1e-5))


def filt(x):
    return signal.sosfilt(
        np.array([np.r_[f.b, f.a] for f in pyln.Meter(sr)._filters.values()]).astype("f"), x, axis=0
    )


def parts(x, bounds, bar_time, off=0):
    for m, z in zip(bounds, bounds[1:]):
        start = max(0, int(bar_time(m) * sr) - off)
        end = max(0, int(bar_time(z) * sr) - off)
        if start >= end or start >= len(x):
            yield -90
        else:
            yield db(np.sqrt(np.mean(x[start:end] ** 2)))


def stem(n, path):
    if not path.exists():
        raise RuntimeError(f"Missing {n} bus. Run ./orchestrate render first.")
    with np.load(path, allow_pickle=False) as data:
        return data["audio"], int(data["start"])


def print_levels(score, buses):
    bounds = sorted(set(score.clock.markers) | {score.clock.bars + 1})
    names = list(buses)
    rows = []
    for n in names:
        x, off = stem(n, buses[n])
        rows.append(list(parts(filt(x), bounds, score.clock.bar_time, off)))
    print("bars  " + " ".join("%4s" % n[:4] for n in names))
    for m, row in zip(bounds, np.array(rows).T):
        print("%4.1f " % m, " ".join("    " if v < -48 else "%4.0f" % v for v in row))
