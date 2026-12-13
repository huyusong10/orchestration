"""Keyboard pedalling, restrained release recordings and pitch zones."""

from functools import lru_cache

import numpy as np
import soundfile as sf
from scipy import signal

from .interpolation import interpolate
from .paths import SR
from .samples import SALAMANDER

CREDIT = (
    "Salamander Grand Piano v3 by Alexander Holm (FLAC edition by kinwie / sfzinstruments), "
    "https://github.com/sfzinstruments/SalamanderGrandPiano, CC BY 3.0 "
    "https://creativecommons.org/licenses/by/3.0/ . Samples remapped, resampled, "
    "layered, filtered and mixed."
)
ROOT = SALAMANDER / "Samples"


def note(key):
    return ("C", "D#", "F#", "A")[(key % 12) // 3] + str(key // 12 - 1)


def layer(velocity):
    return 1 + (velocity - 1) // 8


def key_sample(key, velocity):
    root = 3 * round(key / 3)
    return ROOT / f"{note(root)}v{layer(velocity)}.flac", root, "piano"


def resonance(key, velocity):
    if key > 88:
        return None
    n = 3 * round(key / 3)
    pressure = "L" if velocity < 55 else "S" if velocity < 88 else "V3"
    return ROOT / f"harm{pressure}{note(n)}.flac", n


def hammer(key):
    return ROOT / f"rel{key - 20}.flac"


def sustain(score, e, sec, d, again):
    """Actual finger release and acoustic damping are separate. Never sustain into a restrike."""
    amount = score.recording["pedal"]
    if not amount or not score.harmony:
        return d
    chord = next((h for h in score.harmony if h.start <= e.beat < h.start + h.length), None)
    if chord is None:
        return d
    change = score.clock.beat_time(chord.start + chord.length) - sec
    depth = 0.34 if e.role == "theme" else 0.67 if e.key > 50 else 1.02
    if e.key % 12 not in chord.pcs:
        depth *= 0.64
    return max(d, min(change - 0.039, again - 0.040, d + depth * amount))


@lru_cache(maxsize=96)
def _fx(path):
    """Low-level pedal, key and string recordings. Keep stereo balance within each strike."""
    x, sr = sf.read(path, frames=96000, dtype="float32", always_2d=True)
    if sr != SR:
        x = signal.resample_poly(x, SR, sr, axis=0)
    x = signal.sosfilt(signal.butter(2, 58, fs=SR, btype="high", output="sos"), x, axis=0)
    # Bound the mechanical layer, including the initial impact, independently of the music.
    peak = max(1e-4, abs(x).max())
    return (x / peak).astype("f")


def _add(y, at, path, amplitude, seconds, ratio=1.0):
    i = max(0, round(at * SR))
    if i >= len(y) or amplitude <= 0:
        return
    x = _fx(path)
    n = min(int((len(x) - 1) / ratio), len(y) - i, round(SR * seconds))
    if n < 8:
        return
    if ratio != 1.0:
        pos = np.arange(n) * ratio
        x = interpolate(x[: round(pos[-1]) + 32], pos, ratio)
    env = (
        amplitude
        * np.minimum(1, np.arange(n) / 80)
        * np.minimum(1.0, np.arange(n, 0, -1) / (min(n // 2, round(0.062 * SR))))
    )
    y[i : i + n] += env[:, None] * x[:n]


def finish(y, e, velocity, score, pre, finger, stop):
    """Add the recorded key return and a damped string resonance after the primary strike."""
    amount = score.recording["resonance"]
    if not amount:
        return y
    time = max(finger, stop)
    target = round((pre + time + 0.64) * SR)
    if len(y) < target:
        y = np.pad(y, ((0, target - len(y)), (0, 0)))
    _add(y, pre + finger, hammer(e.key), amount * 0.027 * np.exp(-0.51 * finger), 0.31)
    spec = resonance(e.key, velocity)
    if spec:
        path, root = spec
        _add(
            y,
            pre + time - 0.012,
            path,
            amount * 0.134 * np.exp(-0.87 * time),
            0.62,
            2 ** ((e.key - root) / 12),
        )
    return y


def pedal_noise(y, score):
    """One paired pedal action per occupied harmony, never per note."""
    amount = score.recording["pedal"] * score.recording["resonance"]
    if not amount:
        return
    notes = [e.beat for e in score.events if e.name == "piano"]
    for i, h in enumerate(score.harmony):
        a, b = score.clock.beat_time([h.start, h.start + h.length])
        if b - a < 0.38 or not any(h.start <= beat < h.start + h.length for beat in notes):
            continue
        for action, at in (("D", a + 0.039), ("U", b - 0.036)):
            _add(y, at, ROOT / f"pedal{action}{1 + i % 2}.flac", 0.012 * amount, 0.245)


def align_attack(y):
    """Correct a delayed stereo partner only when the attack cancels on fold-down."""
    limit = round(0.00068 * SR)
    x = y[: round(0.18 * SR)]
    if len(x) < 4 * limit:
        return
    left = x[limit:-limit, 0]
    right = x[limit:-limit, 1]
    norm = float(np.sqrt((left @ left) * (right @ right)))
    if norm < 1e-10 or left @ right >= -0.32 * norm:
        return
    # Prefer the shortest offset that gives the note a stable centre. Do not
    # collapse the room to mono or rotate the phase of unrelated piano keys.
    corr = np.correlate(x[:, 1], left, "valid") / norm
    best = float(corr.max())
    if best < 0.25:
        return
    offsets = np.flatnonzero(corr >= min(0.56, best * 0.95)) - limit
    shift = int(offsets[np.argmin(abs(offsets))])
    ch = int(shift > 0)
    n = abs(shift)
    y[:-n, ch] = y[n:, ch].copy()
    y[-n:, ch] = 0
    y *= 0.94
