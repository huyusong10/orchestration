"""Local analysis. Keep candidates separate from the score and from the sampler."""

from fractions import Fraction
from math import gcd
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
import soundfile as sf
from scipy import signal
from scipy.ndimage import gaussian_filter1d, maximum_filter1d

from .data import digest, dump, number
from .exchange import spelling, split_bars
from .song import parse

RATE = 16000


def read_mono(path):
    y, sr = sf.read(path, dtype="float32", always_2d=True)
    if len(y) < sr * 0.3 or not np.isfinite(y).all():
        raise ValueError("expected at least 0.3 seconds of finite audio")
    r = gcd(RATE, sr)
    return signal.resample_poly(y.mean(1), RATE // r, sr // r)


def spectrum(y, piano=False):
    """10 ms frames. Score the fundamental and partials independently of onset strength."""
    n = 1536
    windows = np.lib.stride_tricks.sliding_window_view(np.pad(y, n // 2), n)[::160]
    hz = 440 * 2 ** ((np.arange(21, 109) - 69) / 12)
    positions = np.rint(hz[:, None] * np.arange(1, 7) * 8192 / RATE).astype(int).clip(1, 4096)
    table = []
    for i in range(0, len(windows), 300):
        block = windows[i : i + 300] * np.hanning(n)
        spec = np.abs(np.fft.rfft(block, 8192))[:, :4097]
        spec = maximum_filter1d(spec, 5, axis=1)
        values = spec[:, positions]
        fundamental = values[:, :, 0]
        if piano:
            # The octave can be louder than the fundamental. Odd partials distinguish it
            # from an actual note one octave higher. Compress before accumulating energy.
            amp = values / np.maximum(1e-7, spec.max(axis=1)[:, None, None])
            rank = np.log1p(40 * amp) @ np.array([1, 0.9, 0.84, 0.5, 0.42, 0.21])
            rank *= 0.26 + 0.74 * np.minimum(1, amp[:, :, 0] / 0.09)
            salience = rank**2
        else:
            upper = values[:, :, 1:] @ np.array([0.42, 0.45, 0.18, 0.18, 0.09])
            clarity = 1 / (1 + np.maximum(0.0, upper / (fundamental + 0.003) - 3) * 0.27)
            salience = (fundamental + upper) * clarity
        table.append(np.stack([fundamental, salience], axis=1).astype("f"))
    fundamental, salience = np.concatenate(table, axis=0).transpose(1, 0, 2)
    energy = np.sqrt((windows**2).mean(1))
    return np.arange(len(energy)) * 0.01, fundamental, salience, energy


def note_model(path, model):
    """Optional Basic Pitch ICASSP model. No automatic dependency install or model downloads."""
    try:
        import onnxruntime as rt
    except ImportError as exc:
        raise ValueError("install onnxruntime in the analysis environment for --model") from exc
    y, sr = sf.read(path, dtype="float32", always_2d=True)
    r = gcd(22050, sr)
    y = signal.resample_poly(y.mean(1), 22050 // r, sr // r)
    opt = rt.SessionOptions()
    opt.intra_op_num_threads = 3
    model = rt.InferenceSession(str(model), sess_options=opt, providers=["CPUExecutionProvider"])
    windows = np.lib.stride_tricks.sliding_window_view(np.pad(y, (256 * 18, 43844)), 43844)[
        :: 256 * 136
    ]
    batches = []
    for i in range(0, len(windows), 12):
        batch = model.run(
            ["StatefulPartitionedCall:1", "StatefulPartitionedCall:2"],
            {model.get_inputs()[0].name: windows[i : i + 12, :, None].copy()},
        )
        batches.append(np.stack(batch)[:, :, 18:154, :])
    p, o = np.concatenate(batches, axis=1).reshape(2, -1, 88)
    return np.arange(len(p)) * 256 / 22050, p, o


def resolve(scores, keys, change):
    """Viterbi decoding with an explicit silence state and finite costs for real leaps."""
    distances = abs(keys[:, None] - keys)
    transition = change * (0.75 + np.minimum(1.4, distances * 0.083))
    transition[:, 0] = transition[0, :] = change * 0.68
    np.fill_diagonal(transition, 0)
    values = scores[0]
    parents = []
    for row in scores[1:]:
        table = values[:, None] - transition
        parents.append(table.argmax(0))
        values = table.max(0) + row
    path = [values.argmax()]
    for p in reversed(parents):
        path.append(p[path[-1]])
    return np.array(path[::-1])


def normalize(arr):
    return arr / np.maximum(1e-6, arr.max(axis=1, keepdims=True))


def sample_grid(t, features, edges, how=np.mean):
    ix = np.searchsorted(t, edges)
    return np.array(
        [
            how(features[a:b], axis=0) if a < b else np.zeros_like(features[0])
            for a, b in zip(ix, ix[1:])
        ]
    )


def repeat_candidates(y, clock, offset, n=2):
    """Pitch fingerprints nominate pairs. Waveform agreement distinguishes near-identical audio."""
    step = 192
    frames = np.lib.stride_tricks.sliding_window_view(np.pad(y, 512), 1024)[::step]
    hz = np.arange(1, 151) * RATE / 1024
    pc = np.rint(69 + 12 * np.log2(hz / 440)).astype(int) % 12
    chroma = np.vstack(
        [
            (abs(np.fft.rfft(frames[i : i + 1000] * np.hanning(1024)))[:, 1:151] ** 0.8)
            @ np.eye(12)[pc]
            for i in range(0, len(frames), 1000)
        ]
    )
    starts = np.array(clock.beat_time(clock.starts)) - clock.lead_in + offset
    edges = np.r_[
        np.concatenate([np.linspace(a, b, 9)[:-1] for a, b in zip(starts, starts[1:])]), starts[-1]
    ]
    feat = sample_grid(np.arange(len(chroma)) * step / RATE, chroma, edges).reshape(clock.bars, -1)
    feat -= feat.mean(1, keepdims=True)
    feat /= np.maximum(1e-5, np.linalg.norm(feat, axis=1, keepdims=True))
    size = clock.bars + 1 - n
    if size < n + 1:
        return []
    sim = sum(feat[i : i + size] @ feat[i : i + size].T for i in range(n)) / n
    rows = []
    for j in range(n, size):
        candidates = sim[j, : j + 1 - n]
        best = None
        for i in candidates.argsort()[-3:][::-1]:
            if sim[i, j] < 0.77:
                continue
            a, b, c, d = [round(starts[k] * RATE) for k in (i, i + n, j, j + n)]
            pad = min(950, c, len(y) - d)
            if a < 0 or pad <= 0 or abs(b - a - (d - c)) > 2 or b - a < 3200:
                continue
            x = y[a:b].astype(float)
            z = y[c - pad : c + pad + b - a].astype(float)
            if len(z) < len(x) or np.std(x) < 1e-5:
                continue
            cross = signal.correlate(z, x, mode="valid", method="fft")
            jmax = int(np.argmax(cross))
            corr = float(
                cross[jmax] / (np.linalg.norm(x) * np.linalg.norm(z[jmax : jmax + len(x)]) + 1e-9)
            )
            row = dict(
                first=int(i + 1),
                again=j + 1,
                bars=n,
                similarity=round(float(sim[i, j]), 3),
                correlation=round(corr, 3),
                lag_ms=round(1000 * (jmax - pad) / RATE, 2),
            )
            if best is None or corr > best["correlation"]:
                best = row
        if best is not None:
            rows.append(best)
    return rows


def track(clock, y, mode, offset, model=None, division=8, low=None, high=None):
    """Return multiple pitch candidates, attacks, intensity and a provisional unaccompanied line."""
    if mode not in ("vocal", "piano", "music"):
        raise ValueError("mode: vocal, piano or music")
    vocal = mode == "vocal"
    lo = low if low is not None else 53 if vocal else 49
    hi = high if high is not None else 82 if vocal else 96
    if not 21 <= lo < hi <= 108 or division not in (2, 4, 8):
        raise ValueError("invalid range or division")
    edges = (
        clock.beat_time(np.arange(round(clock.starts[-1] * division) + 1) / division)
        - clock.lead_in
        + offset
    )
    t, raw, harmonic, energy = spectrum(y, mode == "piano")
    keys = np.arange(lo, hi + 1)
    f = raw[:, keys - 21]
    h = harmonic[:, keys - 21]
    power = np.clip(energy / max(np.percentile(energy, 94), 1e-6), 0, 1.4)
    sal = 0.32 * normalize(f) + 0.68 * normalize(h)
    if mode == "piano":
        sal = normalize(h)
    attack = normalize(np.maximum(0, np.diff(f, axis=0, prepend=f[:1])))
    if model is not None:
        times, notes, onsets = model
        ix = (np.searchsorted(times, t + 0.007) - 1).clip(0, len(times) - 1)
        net = np.maximum(notes[ix][:, keys - 21] - 0.13, 0)
        sal = (0.61 if vocal else 0.37) * sal + (0.39 if vocal else 0.63) * normalize(net)
        attack = 0.24 * attack + 0.76 * onsets[ix][:, keys - 21]
    level = sample_grid(t, power, edges)
    evidence = sample_grid(t, sal, edges)
    onset = sample_grid(t, attack, edges - 0.018, np.max)
    confidence = evidence.copy()
    evidence *= np.minimum(1, (level[:, None] / (0.36 if vocal else 0.18)) ** 0.76)
    if not vocal:
        evidence += 0.21 * onset * np.minimum(1, level[:, None] / 0.17)
    evidence -= 0.0015 * abs(keys - (65 if vocal else 70))
    if vocal:
        # Strengthen pitches within the local key without forcing chromatic ornaments into it.
        from .song import pitch

        keys_at = list(clock.keys.items())
        for idx, (bar, key) in enumerate(keys_at):
            root = pitch(key.rstrip("m") + "3") % 12
            scale = (0, 2, 3, 5, 7, 8, 10) if key.endswith("m") else (0, 2, 4, 5, 7, 9, 11)
            start = round(clock.bar_beat(bar) * division)
            end = (
                round(clock.bar_beat(keys_at[idx + 1][0]) * division)
                if idx + 1 < len(keys_at)
                else len(level)
            )
            evidence[start:end] -= 0.093 * (~np.isin((keys - root) % 12, scale))
        # A subharmonic in a doubled vocal must compete with the continuous upper voice.
        if len(keys) > 12:
            evidence[:, 12:] += np.minimum(0.115, 0.18 * evidence[:, :-12].copy()) * (
                keys[12:] <= 75
            )
            evidence[:, :-12] += 0.04 * evidence[:, 12:].copy() * (keys[:-12] >= 56)
    scores = np.column_stack((np.full(len(level), 0.26 if vocal else 0.39), evidence))
    path = resolve(scores, np.r_[0, keys], (0.315 if vocal else 0.48) * division / 4)
    pitches = np.r_[0, keys][path]
    breaks = np.r_[True, np.diff(pitches) != 0]
    # Rearticulations must have an energy valley, not just a pitch estimator fluctuation.
    env = gaussian_filter1d(power, 1.1)
    if mode == "piano":
        # A forte repetition can have almost the same broadband level as the decaying key.
        attacks = np.sqrt(
            np.mean(
                np.lib.stride_tricks.sliding_window_view(np.pad(y, (160, 160)), 320)[::160] ** 2,
                axis=1,
            )
        )
        env = gaussian_filter1d(attacks / max(np.percentile(attacks, 90), 1e-6), 0.8)
    peaks, _ = signal.find_peaks(
        env, prominence=0.135 if vocal else 0.09, distance=10 if vocal else 7
    )
    for peak in peaks:
        onset_frame = peak
        while onset_frame > max(peak - 9, 0) and env[onset_frame - 1] < env[onset_frame]:
            onset_frame -= 1
        j = np.searchsorted(edges, t[onset_frame] + 0.015) - 1
        if not 1 <= j < len(pitches) or pitches[j] == 0:
            continue
        if mode == "piano":
            # Anchor repeated keys on the rising edge, not at the bottom of the trough.
            edge = (
                onset_frame + int(np.argmax(np.diff(env[onset_frame : peak + 1])))
                if peak > onset_frame
                else peak
            )
            j = int(np.argmin(abs(edges - t[edge])))
            if (
                1 <= j < len(pitches)
                and pitches[j]
                and env[onset_frame] < 0.81 * env[peak]
                and not breaks[max(j - 1, 0) : j + 2].any()
            ):
                breaks[j] = True
            continue
        width = max(1, division // 3)
        if (
            env[onset_frame] < (0.54 if vocal else 0.71) * env[peak]
            and not breaks[max(0, j - width + 1) : j + width].any()
            and onset[j, path[j] - 1] > 0.30
        ):
            breaks[j] = True
    if vocal:
        for j in np.flatnonzero(breaks):
            if not pitches[j] or not j or pitches[j - 1] != pitches[j]:
                continue
            if level[j] < 0.17:
                breaks[j] = False
    points = np.r_[np.flatnonzero(breaks), len(level)]
    notes = []
    for a, b in zip(points, points[1:]):
        key = int(pitches[a])
        if not key:
            continue
        p = confidence[a:b].mean(axis=0)
        strength = round(float(level[a:b].mean()), 3)
        alternatives = sorted(range(len(keys)), key=lambda x: -p[x])[:3]
        notes.append(
            dict(
                beat=float(a / division),
                key=key,
                duration=float((b - a) / division),
                source_s=round(float(edges[a]), 3),
                strength=strength,
                support=round(float(p[key - lo]), 3),
                candidates=[[int(keys[k]), round(float(p[k]), 3)] for k in alternatives],
            )
        )
    return notes


def replace_line(raw, line):
    clock = parse(raw).clock
    bars = split_bars(
        [
            (Fraction(t).limit_denominator(960), k, Fraction(d).limit_denominator(960))
            for t, k, d in line
        ],
        clock,
    )
    for row, tokens in zip((r for s in raw["sections"] for r in s["bars"]), bars, strict=True):
        row[1] = " ".join(
            ("_" if tie else "." if k is None else spelling(k))
            + ("" if d == Fraction(1, 2) else f":{d}")
            for k, d, tie, _ in tokens
        )
    for k in ("phrases", "repeats", "evidence", "expression", "voices"):
        raw.pop(k, None)
    parse(raw)
    return raw


def analyze(project, audio, mode, offset, model=None, low=None, high=None, device=None):
    from copy import deepcopy

    from .studio import checksum

    number(offset, -3600, 3600, "offset")
    clock = project.song.clock
    with TemporaryDirectory() as work:
        if device and mode == "piano":
            raise ValueError("piano mode expects an isolated instrument")
        stems = separate(audio, Path(work), device) if device else {}
        target = stems.get("vocals" if mode == "vocal" else "other", audio)
        y = read_mono(target)
        evidence = note_model(target, model) if model else None
        parts = layers(clock, evidence, offset, mode) if model and mode != "vocal" else {}
        if stems and model:
            other = note_model(stems["other"], model) if mode == "vocal" else evidence
            parts = layers(clock, other, offset)
            parts["bass"] = layers(clock, note_model(stems["bass"], model), offset).get("bass", [])

    notes = track(clock, y, mode, offset, evidence, low=low, high=high)
    if not notes:
        raise ValueError("no supported notes, check source and alignment")
    raw = replace_line(
        deepcopy(project.source), [(e["beat"], e["key"], e["duration"]) for e in notes]
    )
    raw["evidence"] = dict(source=mode, offset=offset, notes=[min(1, e["support"]) for e in notes])
    parse(raw)
    data = dict(
        base=project.base_id,
        audio_sha256=checksum(Path(audio)),
        mode=mode,
        offset=offset,
        model_sha256=checksum(Path(model)) if model else None,
        notes=notes,
        separated=bool(device),
        layers=parts,
        repeats=repeat_candidates(read_mono(audio) if device else y, clock, offset),
    )
    folder = project.folder / "outputs" / "analysis" / digest(data)[:16]
    folder.mkdir(exist_ok=True, parents=True)
    with TemporaryDirectory(dir=folder) as tmp:
        for name, body in [("candidates.json", data), ("draft.json", raw)]:
            path = Path(tmp) / name
            dump(path, body)
            path.replace(folder / name)
    return dict(
        candidates=str(folder / "candidates.json"),
        draft=str(folder / "draft.json"),
        notes=len(notes),
        repeat_candidates=len(data["repeats"]),
    )


def layers(clock, model, offset, mode="music"):
    """Preserve independent polyphonic note attacks, including simultaneous notes."""
    times, prob, attack = model
    beat = np.interp(times - offset + clock.lead_in, clock.seconds, clock.grid)
    result = {"bass": [], "inner": [], "upper": []}
    for j in range(88):
        pitch = j + 21
        role = "bass" if pitch < 50 else "upper" if pitch >= 72 else "inner"
        peaks = signal.find_peaks(
            attack[:, j], height=0.36 if mode == "piano" else 0.41, distance=7
        )[0]
        for start in peaks:
            local = prob[start : start + 9, j]
            if local.max() < 0.29:
                continue
            stop = start + int(local.argmax()) + 1
            while stop < len(times) - 1 and prob[stop, j] > 0.22 and stop - start < 400:
                stop += 1
            if (
                stop >= len(times)
                or times[start] < offset - 0.06
                or beat[start] >= clock.starts[-1]
            ):
                continue
            t = round(float(beat[start]) * 8) / 8
            d = min(clock.starts[-1] - t, round(float(beat[stop] - beat[start]) * 8) / 8)
            if d >= 0.125:
                strength = round(float(min(1, (attack[start, j] + local.max()) * 0.5)), 3)
                result[role].append([t, pitch, d, strength])
    return {name: sorted(seq) for name, seq in result.items() if seq}


def separate(path, folder, device="cpu"):
    """Opt-in source separation for a local mix. Only the temporary working set has audio."""
    try:
        import torch
        from demucs.apply import apply_model
        from demucs.pretrained import get_model
    except ImportError as exc:
        raise ValueError("optional separation requires demucs, torch and torchaudio") from exc
    model = get_model("htdemucs").eval()
    y, sr = sf.read(path, dtype="float32", always_2d=True)
    if y.shape[1] not in (1, 2):
        raise ValueError("use a mono or stereo mix")
    r = gcd(sr, model.samplerate)
    y = signal.resample_poly(y, model.samplerate // r, sr // r, axis=0)
    if y.shape[1] == 1:
        y = np.repeat(y, 2, axis=1)
    src = torch.from_numpy(y.T.copy())
    mono = src.mean(0)
    scale = mono.std().clamp_min(1e-8)
    with torch.inference_mode():
        tracks = (
            apply_model(
                model,
                ((src - mono.mean()) / scale)[None],
                device=device,
                shifts=0,
                overlap=0.25,
                progress=False,
            )[0].cpu()
            * scale
        )
    paths = {}
    for name, stem in zip(model.sources, tracks, strict=True):
        paths[name] = folder / (name + ".wav")
        sf.write(paths[name], stem.mean(0).numpy(), model.samplerate, "PCM_24")
    return paths
