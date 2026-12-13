"""Equalization, concert hall responses and level automation."""

from time import time

import numpy as np
import soundfile as sf
from scipy import signal
from scipy.ndimage import uniform_filter1d

from .meters import db, names, stem
from .paths import PREMASTER
from .paths import SR as sr

# Gain, room send, low-cut, warmth, presence, high roll-off
params = {
    "guqin": (0, 0.94, 41, 0.08, -1.73, 10100),
    "guzheng": (-0.26, 1.02, 52, -0.7, -1.34, 13700),
    "lowwind": (-0.6, 1.03, 42, -1.0, -0.6, 10500),
    "heavy": (-1.0, 1.08, 33, -1.4, -0.6, 9600),
    "mallets": (0.36, 1.16, 82, -1.2, -0.85, 13000),
    "choir": (0.22, 1.46, 105, -1.25, -1.05, 10800),
    "piano": (0.65, 0.78, 36, -1.2, 0.26, 14500),
    "harp": (-0.63, 0.8, 48, 0.55, 0.9, 13300),
    "bells": (0.8, 1.29, 440, 0, -1.1, 11600),
    "melody": (0.99, 0.96, 71, -0.24, -2.33, 13900),
    "fanfare": (-0.4, 1.12, 85, -0.65, -0.65, 12400),
    "reed": (0.68, 0.92, 120, 0.28, -1.46, 13600),
    "wind": (0.68, 0.96, 128, 0.05, -1.3, 13100),
    "strings": (-0.25, 1.09, 90, -0.65, -1, 12600),
    "cello": (-0.45, 0.92, 52, -0.9, -0.8, 12350),
    "bass": (-1.19, 0.71, 31, -1.6, -1, 8200),
    "brass": (-1.4, 1.15, 67, -1, -0.9, 11200),
    "short": (1.02, 0.79, 66, -0.76, -0.49, 13800),
    "metal": (0.12, 1.14, 275, 0, -0.65, 14900),
    "drums": (-1.2, 0.85, 28, -0.65, -0.85, 9500),
    "timp": (-0.69, 1.03, 44, -1.37, -0.5, 9800),
    "snare": (0.13, 1.09, 103, 0.54, -0.59, 11500),
}


def sos(f, mode, n=2):
    return signal.butter(n, f, fs=sr, output="sos", btype=mode)


def bell(f, q, db_):
    g = 10 ** (db_ / 40)
    w = 2 * np.pi * f / sr
    a = np.sin(w) / (2 * q)
    b = -2 * np.cos(w)
    return np.array([1 + a * g, b, 1 - a * g, 1 + a / g, b, 1 - a / g])[None, :] / (1 + a / g)


def eq(x, *filters):
    return signal.sosfilt(np.concatenate(filters, axis=0).astype("f"), x, axis=0)


def gainline(bar_time, sigs, L, off=0):
    aa = ([bar_time(k) * sr - off for k, g in sigs], [10 ** (g / 20) for k, g in sigs])
    return np.interp(np.arange(L), *aa).astype("f")[:, None]


# Moderately wide orchestral hall with frequency-dependent late decay and independent reflections.
def room(seed, other=False, space=None, *, split=False):
    R = np.random.default_rng(seed)
    # Predelay, RT60 by octave group, low-band weight, same/cross late field,
    # early reflections, time scale of the reflection pattern.
    delay, rt60, bass, direct, cross, early_gain, scale = {
        None: (0.038, (2.55, 2.21, 1.895, 1.37), 0.74, 0.246, 0.183, 1.0, 1.0),
        "close": (0.013, (0.54, 0.63, 0.56, 0.39), 0.42, 0.118, 0.052, 0.62, 0.48),
        "chamber": (0.031, (1.13, 1.38, 1.24, 0.91), 0.52, 0.226, 0.138, 0.88, 0.72),
        "hall": (0.046, (2.01, 2.26, 2.09, 1.62), 0.52, 0.297, 0.215, 0.87, 0.96),
        "airy": (0.069, (1.37, 2.19, 2.79, 2.36), 0.25, 0.451, 0.354, 0.56, 1.16),
    }[space]
    ts = np.arange(round((4.2 if space == "airy" else 3.35) * sr)) / sr
    env = np.maximum(ts - delay, 0)
    h = np.zeros(len(ts))
    for (lo, hi, amp), rt in zip(
        [
            (34, 210, bass),
            (210, 1150, 0.75 if space == "airy" else 0.97),
            (1150, 4020, 0.96 if space == "airy" else 0.91),
            (4020, 12800, 0.82 if space == "airy" else 0.66),
        ],
        rt60,
    ):
        n = eq(R.normal(size=len(ts)).astype("f"), sos([lo, hi], "bandpass", 2))
        h += n * np.exp(-6.908 * env / rt) * amp * (1 - np.exp(-env / 0.047))
    h /= np.linalg.norm(h)
    h *= direct if not other else cross
    early = np.zeros(len(h))
    for k, ct in enumerate(
        (
            0.019,
            0.027,
            0.034,
            0.042,
            0.051,
            0.063,
            0.071,
            0.083,
            0.095,
            0.111,
            0.137,
            0.154,
            0.176,
            0.202,
            0.236,
        )
    ):
        t = ct * scale + R.uniform(-0.003, 0.003) + (0.004 if other else 0)
        taps = 1 + k // 2
        for j in range(taps):
            idx = round(sr * (t + R.uniform(0, 0.00054 * j)))
            early[idx] += (
                R.choice([-1, 1]) * (0.104 if not other else 0.073) * np.exp(-ct * 11) / taps**0.5
            )
    taps = early_gain * eq(
        early.astype("f"), sos(7350, "lowpass"), sos(190 if space == "airy" else 100, "highpass")
    )
    if split:
        return taps[: round(0.31 * sr)], h.astype("f")
    return (h + taps).astype("f")


def _phrases(score, length):
    """Map the lead to its actual mix group at 100 Hz, including changes of soloist."""
    from .instruments import group
    from .voicing import PLAYERS

    depth = {}
    active = {}
    for e in score.events:
        bus = group(e)
        depth.setdefault(bus, set()).add(PLAYERS[e.name].distance)
        if e.role != "theme":
            continue
        if bus not in active:
            active[bus] = np.zeros(length // (sr // 100) + 2, "f")
        start, end = score.clock.beat_time([e.beat, e.beat + e.dur])
        active[bus][max(0, round(start * 100) - 5) : max(0, round(end * 100) + 12)] = 1
    return depth, active


def _clearance(x, name, offset, active):
    """Ease back overlapping accompaniment. Never duck the lead or stop a ringing note."""
    if not active:
        return x
    if name in ("strings", "cello", "brass", "heavy", "wind", "lowwind", "short", "harp", "choir"):
        bands = (bell(448, 0.71, -2.8), bell(1690, 0.78, -0.95))
    elif name in ("piano", "guqin", "guzheng", "mallets", "bells"):
        bands = (bell(555, 0.81, -1.85),)
    elif name in ("bass", "drums", "timp"):
        bands = (bell(172, 0.85, -1.35),)
    else:
        return x
    competing = np.maximum.reduce(list(active.values())) * (1 - active.get(name, 0))
    if not np.any(competing):
        return x
    ramp = uniform_filter1d(uniform_filter1d(competing, 17), 13)
    weight = np.interp(np.arange(len(x)) + offset, np.arange(len(ramp)) * (sr // 100), ramp)
    # A parallel band cut keeps consonants, articulation and the stereo image intact.
    x += (eq(x, *bands) - x) * weight.astype("f")[:, None]
    return x


def _balance(name, warmth, presence, high, studio):
    """The upright and the extended-bass grand need different low-register support."""
    extra = ()
    if name == "piano" and studio:
        extra = (
            bell(82, 0.62, -4.45),
            bell(196, 0.83, -1.18),
            bell(564, 1.29, -1.15),
            bell(3010, 0.81, 1.05),
        )
    elif name in ("melody", "fanfare", "reed"):
        warmth -= 0.72
        presence += 0.45 if name == "melody" else 1.48
        extra = (bell(9850, 0.93, 1.55),)
    elif name in ("bass", "drums", "timp", "heavy"):
        warmth -= 0.38
    elif name not in ("metal", "bells", "snare"):
        presence += 0.72
        extra = (bell(9580, 0.81, 1.18),)
    high = min(18400, high * (1.07 if name in ("metal", "bells", "snare") else 1.24))
    return (bell(296, 0.83, warmth), bell(3070, 1.04, presence), sos(high, "lowpass"), *extra)


def _space(send, dry, space):
    """Keep early localization stable while making room for moving notes in the late field."""
    wet = np.zeros_like(send)
    early = np.zeros_like(send) if space else None
    for ch in (0, 1):
        for source in (0, 1):
            ir = room(73812 + ch * 201 + source * 64, ch != source, space, split=bool(space))
            if space:
                reflection, ir = ir
                early[:, ch] += signal.oaconvolve(send[:, source], reflection)[: len(send)]
            wet[:, ch] += signal.oaconvolve(send[:, source], ir)[: len(send)]
    if space:
        power = np.mean(dry**2, axis=1)
        floor = max(1e-12, float(np.mean(power)))
        envelope = np.maximum(
            0, uniform_filter1d(uniform_filter1d(power, round(sr * 0.18)), round(sr * 0.22))
        )
        activity = envelope / (envelope + floor * 1.16)
        attenuation = {"close": 1.0, "chamber": 2.2, "hall": 3.3, "airy": 6.25}[space]
        wet *= (10 ** (-attenuation * activity / 20))[:, None]
        wet += early
    return eq(
        wet,
        sos(136 if space == "airy" else 79, "highpass"),
        bell(395, 0.81, -3.45 if space else -2.5),
        bell(2645, 0.65, -0.3 if space else 0.8),
        sos(12900 if space else 9900, "lowpass"),
    )


def mix(score, buses, destination=PREMASTER):
    t = time()
    bar_time = score.clock.bar_time
    L = round(
        (bar_time(score.clock.bars + 1) + 6.4 if score.legacy else score.clock.duration + 6) * sr
    )
    res = np.zeros((L, 2), "f")
    send = np.zeros_like(res)
    space = score.recording.get("space")
    distances, leads = _phrases(score, L) if space else ({}, {})
    for n in names:
        if n not in buses:
            continue
        x, off = stem(n, buses[n])
        gain, wet, lo, warmth, p, h = params[n]
        if n in distances:
            depths = sorted(distances[n])
            wet *= sum(depths) / len(depths)
            if space == "airy":
                wet *= (
                    1.16
                    if n == "piano"
                    else 0.89
                    if n in ("bass", "timp", "drums", "metal")
                    else 0.96
                )
        gain += score.mix.get("gains", {}).get(n, 0)
        if space:
            filters = _balance(n, warmth, p, h, score.recording["quality"] == "studio")
        else:
            filters = (bell(296, 0.83, warmth), bell(3070, 1.04, p), sos(h, "lowpass"))
        x = eq(x, sos(lo, "highpass"), *filters)
        if space and n == "piano" and len(x) > 16:
            # Focus the lower part of a wide stereo pair without collapsing the hammer transients.
            side = 0.5 * (x[:, 0] - x[:, 1])
            body = signal.sosfiltfilt(sos(970, "lowpass").astype("f"), side)
            x[:, 0] -= 0.33 * body
            x[:, 1] += 0.33 * body
        x = _clearance(x, n, off, leads)
        x *= 10 ** (gain / 20)
        if n == "reed":
            x = eq(x, bell(1400, 1.36, -1.6))
        if n == "harp":
            x = eq(x, bell(2710, 0.76, 2.1))
        if n in score.curves:
            x *= gainline(bar_time, score.curves[n], len(x), off)
        res[off : off + len(x)] += x
        send[off : off + len(x)] += wet * x
    print("Summed", np.round(time() - t, 2), flush=True)
    wet = _space(send, res, space)
    wet *= 0.798 * score.mix.get("room", 1)
    ratio = float(db(np.linalg.norm(wet) / np.linalg.norm(res)))
    print("Wet/dry", ratio, flush=True)
    res += wet
    res = eq(
        res,
        sos(26, "highpass"),
        bell(75, 0.7, 1.0),
        bell(235, 0.85, -0.67),
        bell(865, 0.71, -0.49),
        bell(6300, 0.58, 1.43 + score.mix.get("air_db", 0)),
    )
    if "presence_db" in score.mix or "warmth_db" in score.mix:
        res = eq(
            res,
            bell(148, 0.69, score.mix.get("warmth_db", 0)),
            bell(3180, 0.79, score.mix.get("presence_db", 0)),
        )
    if "master" in score.curves:
        res *= gainline(bar_time, score.curves["master"], L)
    res[-2 * sr :] *= (0.5 + 0.5 * np.cos(np.linspace(0, np.pi, 2 * sr)))[:, None]
    print(f"Premaster: {destination}", flush=True)
    sf.write(destination, res, sr, subtype="FLOAT")
    return dict(room_to_direct_db=round(ratio, 2))
