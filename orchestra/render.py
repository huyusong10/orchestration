"""Play score events through the calibrated sampler, one mix group at a time."""

import math
import random
import time
from collections import Counter

import numpy as np

from . import grand, performance
from .bank import brasses, filt, mallets, one_shot, read, selection, winds
from .instruments import assign, group
from .interpolation import interpolate
from .paths import BUSES, SR


def env(N, idx, vals):
    return np.interp(np.arange(N, dtype=np.float32), np.array(idx) * N, vals).astype(np.float32)


def addcurve(y, att, rel, shape, long):
    size = len(y)
    profile = {
        "swell": [0.51, 0.7, 1, 0.91, 0.6],
        "rise": [0.22, 0.41, 0.76, 0.91, 1.08],
        "arc": [0.84, 1, 0.93, 0.99, 0.82],
        "fall": [0.87, 1, 0.92, 0.78, 0.57],
        "dissolve": [0.85, 1, 0.79, 0.39, 0.115],
        "plain": [1] * 5,
    }
    if long:
        ampl = env(size, [0, 0.18, 0.52, 0.77, 1], profile[shape])
        y *= ampl[:, None]
    start = min(int(att * SR), int(size * 0.42))
    end = min(int(rel * SR), int(size * 0.76))
    if start > 0:
        y[:start] *= (0.5 - 0.5 * np.cos(np.linspace(0, np.pi, start, dtype="f")))[:, None]
    if end > 0:
        y[-end:] *= (0.5 + 0.5 * np.cos(np.linspace(0, np.pi, end, dtype="f")))[:, None]


def take(x, at, d, ratio, bend=0, *, acoustic=False):
    n = int(d * SR)
    start = max(0, round(at * SR))
    xl = min(len(x) - start, int(n * ratio + 400))
    if xl < 2:
        raise ValueError([start, len(x), d, ratio])
    x = x[start : start + xl]
    # Interpolate with a short, shallow pitch transition into sustained melody notes.
    pos = np.arange(n, dtype="d")
    if bend:
        pos += bend / 1731 * 2440 * (1 - np.exp(-pos / 2440))
    pos *= ratio
    n = min(n, np.searchsorted(pos, len(x) - 1))
    pos = pos[:n]
    if acoustic:
        return interpolate(x, pos, ratio * (1 + max(0, bend) / 1731))
    y = np.empty((n, 2), dtype="float32")
    base = np.arange(len(x), dtype="d")
    for i in range(2):
        y[:, i] = np.interp(pos, base, x[:, i])
    return y


def steel_string(y, key, delay, rng):
    """Blend a picked steel string with the acoustic attack and body of a sampled harp."""
    start = max(0, round(delay * SR))
    if start >= len(y):
        return
    # The wound strings have a strong fundamental. Trebles speak through the upper partials.
    # Relative harmonic amplitudes in order from the fundamental upwards.
    # fmt: off
    body = [
        1.000, 0.120, 0.090, 0.068, 0.050, 0.032, 0.063, 0.083,
        0.122, 0.040, 0.034, 0.041, 0.043, 0.030, 0.063, 0.026,
    ]
    treble = [
        0.910, 0.260, 0.130, 0.760, 0.100, 0.190, 0.060, 0.120,
        0.390, 0.250, 0.160, 0.170, 0.060, 0.035, 0.150, 0.070,
    ]
    bright = [
        0.570, 0.450, 0.850, 0.440, 0.350, 0.210, 0.090, 0.340,
        0.430, 0.060, 0.090, 0.060, 0.030, 0.020, 0.030, 0.020,
    ]
    overtones = [
        0.012, 0.037, 0.024, 0.022, 0.045, 0.026, 0.033, 0.014,
        0.061, 0.021, 0.049, 0.022, 0.026, 0.005, 0.046, 0.012,
        0.021, 0.042, 0.018, 0.039,
    ]
    # fmt: on
    mix = np.clip((key - 52) / 6, 0, 1)
    top = np.clip((key - 59) / 4, 0, 1)
    parts = (1 - mix) * np.array(body) + (mix - top) * np.array(treble) + top * np.array(bright)
    parts[1] += 0.35 * np.clip((51 - key) / 5, 0, 1)
    parts = np.r_[parts, overtones]
    # A hard treble stroke rings out above the low alternating thumb.
    parts[16:] *= 0.45 + 0.71 * mix + 1.21 * top
    parts[:3] *= [1 - 0.14 * mix, 1 - 0.20 * top, 1 + 0.12 * top]
    parts /= np.linalg.norm(parts)
    f = 440 * 2 ** ((key - 69 + rng.uniform(-0.027, 0.027)) / 12)
    t = np.arange(len(y) - start) / SR
    phase = t + 0.00015 * (1 - np.exp(-t / 0.017))
    phase += 0.000043 * np.sin(2 * np.pi * t * rng.uniform(2.8, 4.5))
    tone = np.zeros_like(t)
    for h, weight in enumerate(parts, 1):
        hz = f * h * (1 + 0.000006 * (h * h - 1))
        if hz > 9000:
            break
        amp = weight * rng.uniform(0.87, 1.13)
        decay = 1.54 + 0.00058 * hz + 0.00000014 * hz**2
        tone += (
            amp * np.sin(2 * np.pi * hz * phase + rng.uniform(0, 2 * np.pi)) * np.exp(-t * decay)
        )
    # Brief pick noise and muted resonances around the sound hole.
    noise = np.random.default_rng(rng.getrandbits(32)).standard_normal(len(t))
    strength = rng.uniform(0.15, 0.27) * (1.6 if key >= 60 else 1)
    tone += strength * filt(noise, 10500, "lowpass") * np.exp(-t * 87)
    tone += 0.092 * top * filt(noise, 4900) * np.exp(-t * 8.8)
    tone += 0.063 * np.sin(2 * np.pi * rng.uniform(1250, 1540) * t) * np.exp(-t * 7.6)
    tone += 0.27 * np.sin(2 * np.pi * (1875 * t - 27200 * t**2)) * np.exp(-t * 148)
    tone += 0.15 * np.sin(2 * np.pi * (3150 * t + 18750 * t**2)) * np.exp(-t * 120)
    tone += (0.213 * np.sin(2 * np.pi * 106 * t) + 0.107 * np.sin(2 * np.pi * 205 * t)) * np.exp(
        -t * 39
    )
    y *= 0.18
    y[start:] += (1.35 * tone * (1 - np.exp(-t * 650)))[:, None]


def sample(e, rr, previous, score, R, stroke=None, audit=None):
    beat_time = score.clock.beat_time
    p, rootkey, k = selection(e, rr, score.recording)
    x, n, a, peak = read(p, rootkey, k)
    inst = e.name
    pos, vol, _ = assign[inst]
    vol *= e.vol * R.uniform(0.944, 1.064)
    sec = beat_time(e.beat)
    d = beat_time(e.beat + e.dur) - sec
    isline = e.role == "theme"
    if isline and e.dur < 1.1:
        gate = score.performance.get("gate", 1)
        if stroke and stroke.connected and stroke.voice.family in ("wind", "brass", "bowed"):
            # Keep a tongue stroke on repeated pitches but carry air right up to a change.
            gate = max(gate, 0.925 if stroke.repeated else 0.99)
        d *= gate
    iswind = inst in winds or inst in brasses
    isbrass = inst in brasses
    instream = (
        previous and e.beat - previous.beat - previous.dur < 0.14 and previous.beat + 0.1 < e.beat
    )
    slur = instream and previous.key != e.key
    cents = R.gauss(0, 1.7 if iswind or isline else 2.6)
    if inst in ("harp", "harp2", "bells", *mallets):
        cents *= 0.45
    if inst in ("snare", "susp", "cymbal", "swell", "bassdrum", "triangle", "tambourine", "chimes"):
        cents = R.uniform(-45, 45)
    if inst in ("section", "violin2"):
        cents -= 2.5
    if stroke:
        vol *= stroke.gain
        if inst == "piano":
            cents *= 0.14
        elif stroke.voice.family in ("bowed", "wind", "choir", "brass"):
            cents *= 0.64
    ratio = 2 ** ((e.key - n + cents * 0.01) / 12)
    jitter = 0.006 if inst in ("harp", "snare") else 0.008 if isline else 0.011
    lag = np.clip(R.gauss(0, jitter * score.performance.get("timing", 1)), -0.022, 0.025) + e.lag
    if inst in ("bass", "trombone", "cello"):
        lag += 0.005
    if isline and e.dur > 1.1:
        lag += 0.005
    if e.style == "spic":
        # Inner strings must speak together to keep the sixteenth notes legible.
        lag = lag * 0.61
    if audit is not None:
        audit.observe(score, e, stroke, (p, rootkey, k), d, len(x) / SR / ratio)
    if stroke and inst == "piano":
        at = max(0, a - 0.045)
        pre = ((a - at) * 0.77 + (peak - at) * 0.23) / ratio
        y = performance.keyboard(take, addcurve, x, at, pre, d, ratio, score, e, stroke, sec)
        lag -= pre
    elif inst in ("guqin", "guzheng"):
        from .zithers import play

        if stroke:
            from .zithers import recorded

            y = recorded(e, p, rootkey, x, ratio, d, R, score, stroke)
        else:
            y = play(e, x, ratio, d, R, score.performance.get("release", 1))
        lag -= a / ratio
        pos = (0.56 if isline else 1.53) * pos + 0.0035 * (e.key - 61)
        if e.role == "counter":
            pos *= -1.2
        if e.style == "harmonic":
            pos *= 1.24
    elif inst == "swell":
        at = 3.24 - d * ratio
        y = take(x, at, d + 0.50, ratio, acoustic=bool(stroke))
        addcurve(y, 0.22, 0.5, "plain", False)
    elif inst == "timproll":
        y = take(x, R.uniform(0.2, 3.9), d + 0.145, ratio, acoustic=bool(stroke))
        addcurve(y, 0.17, 0.15, "rise", True)
    elif e.style in ["pizz", "spic", "marc"] or inst in one_shot:
        at = max(0, a - 0.045)
        pre = ((a - at) * 0.77 + (peak - at) * 0.23) / ratio
        if inst == "piano":
            total = d + 0.265
            rel = min(0.36, d * 0.48 + 0.09)
        elif inst == "guitar":
            total = d + (0.43 if e.key >= 55 else 0.35)
            rel = min(total * 0.55, 0.236)
        elif inst in ("harp", "harp2"):
            total = d + 0.33
            rel = min(0.4, d * 0.55)
            vol *= 0.97 if e.key < 64 else 0.9
        elif inst in mallets:
            total = d + (0.80 if inst in ("vibraphone", "tubular", "celeste") else 0.22)
            rel = min(total * 0.62, 0.8)
        elif inst == "gong":
            total = d + 1
            rel = 1.1
        elif inst in ("sleigh", "belltree"):
            total = d + 0.61
            rel = 0.54
        elif inst == "bells":
            total = d + 0.93
            rel = 1.0
        elif inst in ["susp", "cymbal", "triangle", "tambourine", "chimes"]:
            total = d + 0.84
            rel = 0.95
        elif inst == "snare":
            total = 0.53
            rel = 0.18
        elif inst in ["timpani", "bassdrum"]:
            total = d + 0.36
            rel = 0.43
        elif e.style == "pizz":
            total = d + 0.23
            rel = 0.26
        else:
            total = min(0.56, d + 0.19)
            rel = 0.162
            if e.style == "spic" and e.dur < 0.3:
                vol *= 0.9
                total -= 0.04
        if e.style in ("spic", "marc", "pizz"):
            factor = score.performance.get("release", 1)
            total = d + (total - d) * factor
            rel *= factor
        if stroke:
            extension = (total - d) * stroke.voice.release
            if stroke.voice.family == "plucked":
                extension = min(extension, max(0.060, stroke.again - d + 0.065))
            total = d + max(0, extension)
            rel *= stroke.voice.release
        y = take(x, at, total + pre, ratio, acoustic=bool(stroke))
        if inst == "guitar":
            steel_string(y, e.key, pre, R)
        lag -= pre
        addcurve(y, 0.0014, rel, "plain", False)
    else:
        # Compensate for untrimmed bow attacks as well as slower breath attacks.
        fast = isline or d < 0.69
        arc = e.style == "air"
        if fast:
            pre = R.uniform(0.024, 0.035) if iswind else R.uniform(0.041, 0.055)
            if slur:
                pre += 0.009
            att = pre * (1.98 if slur else 1.55)
            rel = (0.056 if iswind else 0.093) * R.uniform(0.88, 1.13)
            if d > 0.74:
                rel += 0.039
            if not instream and not isline:
                rel += 0.035
            if (iswind and not slur) or (not iswind and (not instream) and d > 0.6):
                start = max(a - 0.02, peak - pre * 0.77)
                if isbrass or inst == "oboe":
                    start = max(0, start - 0.024)
            else:
                start = max(a + 0.053, peak) + R.uniform(0.045, 0.34)
                if instream and not slur and fast and not iswind:
                    start += R.uniform(0.08, 0.67)
            if inst == "solo":
                # Soft solo violin recordings have a slow initial bow attack.
                start = max(a + 0.41, peak + 0.11) + R.uniform(0.07, 0.89)
            if d < 0.188:
                pre *= 0.68
                att *= 0.64
                rel *= 0.65
        else:
            pre = min(0.163, max(0.063, (peak - a) * 0.48 + 0.051))
            att = pre * 1.78 if not arc else pre * 2.28
            rel = R.uniform(0.136, 0.207) if not arc else 0.295
            start = max(0, 0.66 * peak + 0.34 * a - pre * ratio)
            if e.shape == "dissolve":
                rel = 0.94
        if inst in ("choirhigh", "choirlow"):
            start = max(0, a - 0.04) + R.uniform(0.04, 0.2)
            pre, att, rel = 0.123, 0.28, 0.27
        # Use an audible part of short recordings for the entire phrase.
        if inst in (
            "firsts",
            "seconds",
            "cellosolo",
            "celli",
            "altos",
            "basses",
            "horn2",
            "horn4",
            "oboes",
            "flutes",
            "clarinets",
            "bassoons",
            "coranglais",
            "basstrombone",
            "bassclarinet",
            "trombones",
            "trumpets",
            "contrabassoon",
        ):
            start = min(start, max(a, len(x) / SR - (d + pre + rel + 0.12) * ratio))
        if stroke:
            if stroke.connected and not stroke.repeated:
                rel += min(0.045, 0.19 * d)
            if stroke.arriving and iswind:
                # Ease into a handoff without delaying the notated attack.
                lead = min(0.026, 0.09 * d)
                pre += lead
                att += 1.85 * lead
            rel *= stroke.voice.release
            att *= min(1.24, 0.85 + stroke.voice.attack_ms * 0.007)
            if slur:
                rel *= 1.11
            elif stroke.voice.family == "wind":
                rel *= 0.93
        bend = 0
        if e.style == "sing" and d > 0.165:
            if slur:
                bend = -np.sign(e.key - previous.key) * R.uniform(5, 15)
            elif not instream:
                bend = -R.uniform(3, 9)
        y = take(x, start, d + rel + pre, ratio, bend, acoustic=bool(stroke))
        if stroke and len(y) + 1 < round((d + rel + pre) * SR):
            y = performance.sustain(y, d + rel + pre, e.key)
        if fast or inst in ("violin1", "violin2", "viola", "cello", "bass"):
            y0 = y[int(0.82 * pre * SR) : round(SR * (d + pre))]
            # Keep quiet attacks comprehensible while retaining recorded dynamics.
            rms = float(np.mean(y0 * y0) ** 0.5)
            vol *= np.clip((0.834 / max(0.07, rms)) ** 0.84, 0.68, 2.75)
        if not stroke and inst == "solo":
            # Round off the close microphone edge, keeping the player's vibrato.
            y = filt(y, 5360, "lowpass")
        if fast and d < 0.17:
            vol *= 0.92
        if not stroke and inst in ("clarinet", "oboe") and isline:
            if inst == "clarinet":
                y = filt(y, 2670, "lowpass")
                vol *= 1.035
            else:
                y = filt(y, 2940, "lowpass")
        if inst in ("violin1", "violin2", "section") and not fast:
            vol *= 1.04
        if not stroke and e.style == "air":
            y = filt(y, 4100, "lowpass")
            vol *= 0.94
        lag -= pre
        addcurve(y, att, rel, e.shape, True)
        if stroke:
            stroke.breath(y, slur, d)
    if stroke:
        stroke.shade(y, e.style)
    if inst not in ("bassdrum", "timpani", "timproll", "swell", "cymbal", "snare", "susp"):
        if e.key > 76:
            vol *= 10 ** (-0.009 * (e.key - 76))
        if 38 <= e.key <= 51:
            vol *= 1.075
    if inst == "piano" and "piano_width" in score.performance:
        # A closer stereo pair on the recital grand. Keep the middle register central.
        pos = score.performance["piano_width"] * max(-0.96, min(0.96, (e.key - 60) / 36))
    elif inst in ("harp", "piano"):
        pos += 0.003 * (e.key - 61)
    pos += R.uniform(-0.016, 0.016)
    width = 0.67 if not iswind else 0.51
    if inst in [
        "section",
        "violin1",
        "violin2",
        "cello",
        "susp",
        "swell",
        "cymbal",
        "firsts",
        "seconds",
        "altos",
        "celli",
        "choirhigh",
        "choirlow",
    ]:
        width = 0.86
    if inst in ["bass", "bassdrum", "timpani", "timproll", "tuba"]:
        width = 0.42
    if stroke:
        width = stroke.voice.width
    mid = (y[:, 0] + y[:, 1]) * 0.5
    diff = (y[:, 0] - y[:, 1]) * (0.5 * width)
    y[:, 0] = math.sqrt(1 - pos) * (mid + diff)
    y[:, 1] = math.sqrt(1 + pos) * (mid - diff)
    y *= vol
    if inst == "piano" and stroke and score.recording["quality"] == "studio":
        grand.align_attack(y)
    return round((sec + lag) * SR), y


def render(score, buses=(), dest=BUSES, audit=None):
    evidence = performance.Audit() if audit is not None and score.recording else None
    events = score.events
    R = random.Random(score.seed)
    time0 = time.time()
    dest.mkdir(parents=True, exist_ok=True)
    length = int(round((score.clock.duration + 6) * SR))
    history = {}
    reps = Counter()
    for bus in sorted(set(group(e) for e in events)):
        if buses and bus not in buses:
            # Preserve round-robin indices even when rendering one group in isolation.
            reps.update((e.name, e.style, e.key) for e in events if group(e) == bus)
            continue
        selection0 = [e for e in events if group(e) == bus]
        mix = np.zeros((length, 2), "f")
        R.seed(score.seed + sum(map(ord, bus)))
        for e, stroke in zip(selection0, performance.strokes(score, selection0)):
            key = e.name, e.style, e.key
            prev_key = (bus, e.name, e.role) if stroke else (bus, e.name)
            at, y = sample(
                e,
                stroke.ordinal if stroke else reps[key],
                history.get(prev_key),
                score,
                R,
                stroke,
                evidence,
            )
            history[prev_key] = e
            reps[key] += 1
            if at < 0 or at + len(y) > length:
                raise ValueError(f"Event outside render window: {e}")
            mix[at : at + len(y)] += y
        if bus == "piano" and score.recording.get("quality") == "studio":
            grand.pedal_noise(mix, score)
        pk = abs(mix).max()
        if not np.isfinite(pk) or pk < 1e-6:
            raise RuntimeError(f"Invalid or silent bus: {bus}")
        print(
            f"{bus:10s} {len(selection0):4d} events   peak {pk:.3f}   elapsed {time.time() - time0:.1f}s",
            flush=True,
        )
        nz = np.where((abs(mix) > 0.000001).any(axis=1))[0]
        left = max(0, nz[0] - 10)
        right = nz[-1] + 11
        np.savez(dest / (bus + ".npz"), audio=mix[left:right], start=left)
    if evidence is not None:
        audit.update(evidence.report())
    read.cache_clear()
