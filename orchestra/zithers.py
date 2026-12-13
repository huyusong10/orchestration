"""Individual strings from two pinned recordings, with moving pitch and resonant tails."""

from functools import lru_cache

import numpy as np
import soundfile as sf
from scipy import fft, signal

from .interpolation import interpolate
from .paths import SR

# Concert MIDI pitch (including measured tuning offset), start in seconds and clean duration.
# Notes are cut before the next stroke. Two plucks of a string alternate where available.
# fmt: off
STRINGS = {
    "guqin": (
        (35.965, 0.114, .795), (37.955, .946, .85), (40.921, 1.85, .77),
        (42.961, 2.67, .874), (45.044, 3.598, .89), (48.006, 4.55, 1.00),
        (50.017, 5.636, 1.21),
    ),
    "guzheng": (
        (38.32, 129.103, 2.71), (41.20, 117.217, 2.8), (42.91, 110.464, 2.6),
        (45.07, 104.020, 2.6), (48.10, 96.249, 2.97), (50.12, 89.437, 2.3),
        (53.16, 80.897, 2.25), (55.074, 74.51, 2.8), (55.067, 77.958, 2.5),
        (57.108, 53.848, 2.85), (57.122, 59.217, 2.85), (60.083, 43.997, 2.31),
        (60.076, 50.989, 2.35), (62.006, 38.205, 2.48), (64.964, 26.768, 1.98),
        (64.962, 29.977, 2.17), (67.003, 21.919, 1.95), (66.984, 24.281, 2.04),
        (72.023, 17.229, 1.54), (73.982, 11.967, 1.68),
    ),
}
# fmt: on
CREDITS = {
    "guqin": "Guqin-open-strings.wav by RafaelCaro (https://freesound.org/s/176266/) CC BY 4.0 https://creativecommons.org/licenses/by/4.0/",
    "guzheng": "LOVELY CHINESE GUZHENG PLUCKED.wav by Pufermufin (https://freesound.org/s/396868/) CC0 1.0",
}


def credits(events):
    used = {e.name for e in events}
    sources = [credit for name, credit in CREDITS.items() if name in used]
    return "Edited, retuned and layered samples: " + " / ".join(sources) if sources else ""


def regions(name):
    previous = None
    for key, _, _ in STRINGS[name]:
        yield key, int(previous == round(key))
        previous = round(key)


def string(path, key, name):
    _, start, length = next(row for row in STRINGS[name] if row[0] == key)
    x, rate = sf.read(
        path, start=round(start * SR), frames=round(length * SR), always_2d=True, dtype="f"
    )
    if rate != SR or len(x) != round(length * SR):
        raise ValueError(f"Unusable string recording: {path.name}")
    # Suppress earlier open strings on the qin, preserving the unpitched finger transient.
    x = x.mean(axis=1)
    f = 440 * 2 ** ((key - 69) / 12)
    x = signal.sosfilt(signal.butter(2, 0.73 * f, fs=SR, output="sos", btype="high"), x)
    if name == "guqin":
        freq = fft.rfftfreq(len(x), 1 / SR)
        delta = freq - np.maximum(1, np.rint(freq / f)) * f
        keep = np.exp(-0.5 * (delta / (4.3 + freq * 0.0025)) ** 2)
        cleaned = fft.irfft(fft.rfft(x) * keep, n=len(x))
        time = np.arange(len(x)) / SR
        x = cleaned + (x - cleaned) * (0.068 + 0.76 * np.exp(-(((time - 0.024) / 0.023) ** 2)))
    x *= np.clip(np.arange(len(x))[::-1] / (0.075 * SR), 0, 1)
    x /= max(1e-6, np.sqrt(np.mean(x[: round(SR * 0.14)] ** 2)))
    attack = 0.017 if name == "guqin" else (0.015 if round(key) == 72 else 0.006)
    return x.astype("f"), key, attack, attack + 0.006


def motion(e, t, length, rng, qin, singing):
    # A stopped string leans towards pitch, then rocks around it. Do not quantize bends.
    shift = rng.uniform(3, 8) * np.exp(-t / 0.043)
    if e.style == "slide":
        slide = min(0.112 if qin else 0.087, length * 0.30)
        shift -= rng.uniform(31, 66 if qin else 44) * (
            0.5 + 0.5 * np.cos(np.pi * np.minimum(1, t / slide))
        )
    if qin and singing and length > 0.355:
        # The left hand rolls away gently before the following attack.
        turn = np.clip((t - length * 0.61) / min(0.23, 0.39 * length), 0, 1)
        shift -= rng.uniform(4, 14) * np.sin(np.pi * turn)
    if singing and length > 0.19:
        phase = np.maximum(0, t - (0.095 if qin else 0.081))
        depth = (10 if qin else 6) * rng.uniform(0.68, 1.23)
        shift += (
            depth
            * np.minimum(1, phase / 0.117)
            * np.sin(2 * np.pi * phase * (rng.uniform(4.5, 5.8) + 0.24 * phase))
        )
    return np.cumsum(2 ** (shift / 1200))


def play(e, x, ratio, length, rng, release):
    """Retain the recorded attack, even when the note needs a longer sounding string."""
    qin = e.name == "guqin"
    harmonic = e.style == "harmonic"
    damped = e.style == "mute"
    roll = e.style == "trem" and length > 0.31
    singing = e.style in ("sing", "slide", "trem")
    ring = (0.079 if damped else 0.265 if singing else 0.45 if harmonic else 0.22) * release
    length = min(length, 0.103) if damped else length
    n = round((length + ring) * SR)
    t = np.arange(n) / SR
    path = motion(e, t, length, rng, qin, singing)
    pos = path * ratio
    source = np.arange(len(x))
    y = np.interp(pos, source, x, right=0)
    if roll:
        # Alternating inward and outward strokes. Let the string ring across reversals.
        offset = 0.059
        inward = True
        y *= np.exp(-t * 7.1)
        while offset < length - 0.038:
            at = round(offset * SR)
            cnt = min(n - at, round(0.345 * SR))
            tt = t[:cnt]
            timbre = rng.uniform(0.998, 1.002)
            stroke = np.interp(
                (pos[at : at + cnt] - pos[at]) * timbre + int(SR * rng.uniform(0.0005, 0.004)),
                source,
                x,
                right=0,
            )
            loud = rng.uniform(0.26, 0.43) * (0.84 if inward else 1)
            # Decrescendo into the vibrating string when a phrase spans several beats.
            if length > 1.35:
                loud *= max(0, 1 - max(0, offset - 0.48) / min(1.12, length - 0.48))
            y[at : at + cnt] += (
                loud * stroke * np.exp(-tt * 10.8) * (0.79 + 0.31 * np.sin(np.pi * offset / length))
            )
            offset += rng.uniform(0.065, 0.083)
            inward = not inward
    f = 440 * 2 ** ((e.key - 69) / 12)
    phase = (path / SR) * 2 * np.pi * f
    if harmonic:
        y *= 0.146
        partials = (1.04, 0.125, 0.094, 0.053)
    elif qin:
        partials = (0.73, 0.41, 0.196, 0.109, 0.073)
        y *= 0.677 if singing else 0.845
    else:
        partials = (0.46, 0.23, 0.113, 0.071)
        y *= 0.88
    body = np.zeros(n)
    decay = (0.98 if qin else 0.82) + 0.0005 * f
    if harmonic or length > 2.3:
        decay *= 0.62
    if roll:
        decay *= 0.32
    for i, amp in enumerate(partials, 1):
        phi = phase * i * (1 + 0.000018 * (i * i - 1)) + rng.random() * 2 * np.pi
        body += amp * np.sin(phi) * np.exp(-t * decay * (1 + 0.43 * (i - 1)))
    y += body * (1 - np.exp(-t * (115 if qin else 223)))
    # Nail, softer return and damping have different high-frequency balances.
    cutoff = (4050 if qin else 7850) * (0.54 + 0.42 * min(1.22, e.vol)) * rng.uniform(0.90, 1.08)
    if qin and singing and e.key >= 52:
        # The nail brushes against the string before a softer, pressed attack.
        noise = np.random.default_rng(rng.getrandbits(32)).standard_normal(n)
        rub = 0.089 * np.exp(-t / 0.019)
        if e.style == "slide":
            rub += 0.057 * np.exp(-(((t - 0.063) / 0.052) ** 2))
        y += noise * rub
        cutoff *= 0.82 if e.vol < 0.825 else 0.95
    if roll:
        cutoff *= 0.70
    if damped:
        cutoff *= 0.64
    y = signal.sosfilt(signal.butter(2, cutoff, fs=SR, output="sos"), y)
    y *= np.minimum(1, t / (0.009 if qin and singing else 0.005 if qin else 0.002))
    y *= 0.5 + 0.5 * np.cos(np.pi * np.clip((t - length) / ring, 0, 1))
    return np.repeat(y.astype("f")[:, None], 2, axis=1)


@lru_cache(maxsize=24)
def _pair(path, key):
    _, start, length = next(row for row in STRINGS["guzheng"] if row[0] == key)
    x, rate = sf.read(
        path, start=round(start * SR), frames=round(length * SR), dtype="float32", always_2d=True
    )
    if rate != SR or x.shape != (round(length * SR), 2):
        raise ValueError("expected stereo guzheng recording")
    f = 440 * 2 ** ((key - 69) / 12)
    x = signal.sosfilt(signal.butter(2, 0.73 * f, fs=SR, output="sos", btype="high"), x, axis=0)
    x *= np.clip(np.arange(len(x))[::-1] / (0.075 * SR), 0, 1)[:, None]
    return (x / max(1e-6, np.sqrt(np.mean(x[: round(SR * 0.14)] ** 2)))).astype("f")


def _ring(x, pos, root, resonance):
    """Overlap adjacent stretches of the vibrating string at whole periods.
    Preserve the transient, then slow the decay of transposed samples.
    """
    period = SR / (440 * 2 ** ((root - 69) / 12))
    advance = round(0.09 * SR / period) * period
    span = round(0.17 * SR / period) * period
    # Pitch transposition shortens the recording. Advance through the real string more slowly.
    ratio = pos[-1] / len(pos)
    lag = np.maximum(0, pos - 0.105 * SR) * max(0, 1 - 1 / max(1, ratio))
    lag = np.maximum(lag, pos - (len(x) - 0.12 * SR))
    count = np.floor(lag / advance)
    fade = 0.5 - 0.5 * np.cos(np.pi * (lag / advance - count))
    a = pos - count * advance
    speed = np.max(np.diff(pos), initial=1.0)
    y = interpolate(x, a, speed)
    blend = fade > 0
    if blend.any():
        y[blend] += (interpolate(x, a[blend] - advance, speed) - y[blend]) * fade[blend, None]
    late = np.maximum(0, np.arange(len(y)) - (len(x) - span)) / SR
    return y * np.exp(-late[:, None] * (1.85 - 1.06 * resonance))


def recorded(e, path, root, x, ratio, d, rng, score, stroke):
    """Acoustic string tails and alternating nail transients for the enhanced profiles."""
    qin = e.name == "guqin"
    mute = e.style == "mute"
    singing = e.style in ("sing", "slide", "trem")
    harmonic = e.style == "harmonic"
    roll = e.style == "trem" and d > 0.31
    depth = score.recording["resonance"]
    tail = 0.08 if mute else 0.48 if harmonic else 0.31 if singing else 0.24
    tail *= score.performance.get("release", 1) * stroke.voice.release
    if mute:
        d = min(d, 0.103)
    tail = min(tail, max(0.046, stroke.again - d + 0.05))
    t = np.arange(round((d + tail) * SR)) / SR
    curve = motion(e, t, d, rng, qin, singing)
    src = np.column_stack((x, x)) if qin else _pair(path, root)
    y = _ring(src, curve * ratio, root, depth)
    f = 440 * 2 ** ((e.key - 69) / 12)
    if roll:
        # Alternate takes and finger direction. Use a nearby string when no second take exists.
        pairs = sorted(
            (k for k, *_ in STRINGS["guzheng"] if k != root), key=lambda k: abs(root - k)
        )
        alternate = pairs[0]
        y *= np.exp(-t * 6.7)[:, None]
        at = 0.066
        inward = True
        while at < d - 0.032:
            j = round(at * SR)
            tt = t[: min(len(t) - j, round(0.38 * SR))]
            k = alternate if inward else root
            pos = (curve[j : j + len(tt)] - curve[j]) * ratio * 2 ** ((root - k) / 12)
            z = interpolate(
                _pair(path, k),
                pos + rng.uniform(0.3, 2.9) * 0.001 * SR,
                np.max(np.diff(pos), initial=1.0),
            )
            width = 0.30 + 0.15 * np.sin(np.pi * at / d)
            env = (0.83 if inward else 1) * width * np.exp(-tt * 10) * np.minimum(1, tt * 380)
            y[j : j + len(tt)] += env[:, None] * z
            at += rng.uniform(0.061, 0.081)
            inward = not inward
    if qin or harmonic:
        # Let the measured fundamental speak through the attack. No oscillator replaces the tail.
        body = signal.sosfilt(signal.butter(2, 1.49 * f, fs=SR, output="sos"), y, axis=0)
        power = np.sqrt(np.mean(body[: SR // 7] ** 2))
        strength = min(3.0, 0.5 / max(0.09, power))
        y = y * (0.27 if harmonic else 0.80) + body * strength * (1.2 if harmonic else depth)
    edge = (3600 if qin else 9350) * (0.72 + 0.46 * stroke.pressure)
    if mute or roll:
        edge *= 0.71 if mute else 0.86
    if harmonic:
        edge = 1.8 * f
    y = signal.sosfilt(signal.butter(2, min(0.44 * SR, edge), fs=SR, output="sos"), y, axis=0)
    env = np.minimum(1, t / (0.006 if qin else 0.002)) * (
        0.5 + 0.5 * np.cos(np.pi * np.clip((t - d) / tail, 0, 1))
    )
    return (y * env[:, None]).astype("f")
