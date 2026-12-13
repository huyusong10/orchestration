"""Bounded-memory audio observations. Never treat a stereo mix as an isolated part."""

import hashlib
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy import signal


def measure(path, start=0, stop=None):
    path = Path(path)
    with sf.SoundFile(path) as f:
        sr = f.samplerate
        stop = len(f) / sr if stop is None else stop
        if not 0 <= start < stop <= len(f) / sr or stop - start < 2:
            raise ValueError("reference: select at least 2 s within the recording")
        f.seek(round(start * sr))
        if sr < 16000:
            raise ValueError("reference: expected at least 16 kHz")
        n = round((stop - start) * sr)
        width = round(0.04 * sr)
        hop = round(0.01 * sr)
        window = np.hanning(width).astype("f")
        freq = np.fft.rfftfreq(width, 1 / sr)
        bands = [(40, 200), (200, 2000), (2000, 6500), (6500, 10000)]
        energy = []
        levels = []
        flux = []
        balance = []
        prev = None
        while n >= width:
            data = f.read(min(n, sr * 6), dtype="float32", always_2d=True)
            if len(data) < width:
                break
            if not np.isfinite(data).all():
                raise ValueError("reference: non-finite audio")
            if data.shape[1] > 1:
                left, right = data[:, 0], data[:, 1]
                balance.append(
                    [float(np.sum((left - right) ** 2)), float(np.sum((left + right) ** 2))]
                )
            x = data.mean(axis=1)
            frames = np.lib.stride_tricks.sliding_window_view(x, width)[::hop]
            levels.extend(np.mean(frames**2, axis=1))
            spec = abs(np.fft.rfft(frames * window, axis=1))
            energy.extend(
                np.stack(
                    [np.sum(spec[:, (freq >= lo) & (freq < hi)] ** 2, axis=1) for lo, hi in bands],
                    1,
                )
            )
            mag = np.sqrt(spec[:, (freq > 200) & (freq < 8000)])
            delta = np.diff(mag, axis=0, prepend=mag[:1] if prev is None else prev)
            flux.extend(np.maximum(delta, 0).sum(axis=1) / np.maximum(1e-8, mag.sum(axis=1)))
            prev = mag[-1:]
            move = len(frames) * hop
            n -= move
            if n >= width:
                f.seek(move - len(data), 1)
        power = np.array(levels)
        if not len(power) or power.max() < 1e-10:
            raise ValueError("reference: silent audio")
        db = 10 * np.log10(power + 1e-15)
        active = db > np.percentile(db, 98) - 35

        def describe(a, b):
            mask = active[a:b]
            e = np.sum(np.array(energy[a:b])[mask], axis=0)
            e = e / max(e.sum(), 1e-15)
            loud = db[a:b][mask]
            peaks = signal.find_peaks(np.array(flux[a:b]) * mask, distance=8, prominence=0.028)[0]
            return dict(
                low_pct=round(e[0] * 100, 2),
                presence_pct=round(e[2:].sum() * 100, 2),
                air_pct=round(e[3] * 100, 2),
                contrast_db=round(float(np.ptp(np.percentile(loud, [10, 90]))), 2)
                if len(loud)
                else 0,
                onsets_per_s=round(len(peaks) * sr / (max(1, mask.sum()) * hop), 2),
            )

        result = describe(0, len(db))
        if balance:
            a, b = np.sum(balance, axis=0)
            result["side_mid_db"] = round(10 * np.log10((a + 1e-10) / (b + 1e-10)), 2)
        with path.open("rb") as handle:
            digest = hashlib.file_digest(handle, "sha256").hexdigest()
        return dict(
            sha256=digest,
            region_s=[round(start, 3), round(stop, 3)],
            measures=result,
            windows=[
                dict(start_s=round(start + i * hop / sr, 2), **describe(i, i + 800))
                for i in range(0, len(db) - 99, 800)
            ],
        )


# Production comparisons use the stereo power sum. The mono descriptors used for style
# matching above remain independent, so recalibrating a recording cannot change a style.
BANDS = (20, 125, 500, 1000, 2000, 4000, 8000, 12000, 16000)


def acoustics(data, rate, lufs):
    """Describe one passage at a common -20 LUFS, without changing or storing the input."""
    if not np.isfinite(lufs):
        return None
    step = round(rate * 0.02)
    frames = data[: len(data) // step * step].reshape(-1, step * data.shape[1])
    power = np.mean(np.square(frames, dtype="d"), axis=1)
    level = 10 * np.log10(np.maximum(1e-15, power))
    active = level > np.max(level) - 40
    # An attack indicator, not an onset count. Do not measure jumps from digital silence.
    change = np.diff(level)[active[1:] & active[:-1]]
    if len(change):
        attack = float(np.percentile(np.maximum(0, change), 95))
    else:
        attack = 0.0
    width = min(len(data), 4096)
    # Count both channels even where a wide stereo source cancels in mono.
    freq, spectrum = signal.welch(data, rate, axis=0, nperseg=width)
    density = spectrum.sum(axis=1, dtype="d") * rate / width
    bands = {}
    for low, high in zip(BANDS, BANDS[1:]):
        if high <= rate / 2:
            band = density[(freq >= low) & (freq < high)].sum()
            bands[f"{low}-{high}"] = round(float(10 * np.log10(max(1e-15, band)) - 20 - lufs), 2)
    crest = 20 * np.log10(np.max(np.abs(data))) - 10 * np.log10(np.mean(np.square(data, dtype="d")))
    result = dict(bands_db=bands, crest_db=round(float(crest), 2), rise_20ms_db=round(attack, 2))
    if data.shape[1] == 2:
        left, right = data.T
        side = np.sum((left - right) ** 2, dtype="d")
        mid = np.sum((left + right) ** 2, dtype="d")
        result["side_mid_db"] = round(float(10 * np.log10((side + 1e-15) / (mid + 1e-15))), 2)
    return result


def _passage(path, region):
    """Median of independently matched windows. Keep memory bounded for long recordings."""
    import pyloudnorm as pyln

    with sf.SoundFile(path) as audio:
        rate = audio.samplerate
        start, stop = region or (0, len(audio) / rate)
        if audio.channels > 2 or rate < 16000:
            raise ValueError("comparison expects mono or stereo audio at 16 kHz or above")
        if not 0 <= start < stop <= len(audio) / rate or stop - start < 2:
            raise ValueError("comparison requires a region of at least 2 seconds")
        audio.seek(round(start * rate))
        remaining = round(stop * rate) - audio.tell()
        # Equal-sized windows include the end of the chosen passage.
        size = int(np.ceil(remaining / np.ceil(remaining / (rate * 8))))
        windows = []
        meter = pyln.Meter(rate)
        while remaining:
            data = audio.read(min(size, remaining), dtype="f", always_2d=True)
            if len(data) < rate * 0.4 or not np.isfinite(data).all():
                raise ValueError("invalid or truncated recording")
            remaining -= len(data)
            observation = acoustics(data, rate, meter.integrated_loudness(data))
            if observation:
                windows.append(observation)
        if not windows:
            raise ValueError("comparison: silent audio")

    def median(rows):
        return {k: round(float(np.median([row[k] for row in rows])), 2) for k in rows[0]}

    bands = median([w.pop("bands_db") for w in windows])
    with Path(path).open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    return dict(
        sha256=digest,
        region_s=[start, stop],
        windows=len(windows),
        bands_db=bands,
        **median(windows),
    )


def compare_recordings(path, baseline, region=None, baseline_region=None):
    """No alignment or isolated-source inference. Deltas are target minus baseline."""
    target = _passage(path, region)
    other = _passage(baseline, baseline_region)
    difference = {
        key: round(value - other["bands_db"][key], 2)
        for key, value in target["bands_db"].items()
        if key in other["bands_db"]
    }
    return dict(match_lufs=-20, target=target, baseline=other, delta_bands_db=difference)
