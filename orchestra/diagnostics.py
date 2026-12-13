"""Inspect the recordings selected by this score, independently from the mix."""

import csv
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from itertools import groupby

import numpy as np
import soundfile as sf
from scipy.signal import find_peaks

from .bank import SR, read, selection
from .paths import BUILD


def selected_samples(events, recording=None):
    if recording:
        from .instruments import group

        specs = set()
        # An instrument can alternate between the lead and accompaniment buses.
        # Each rendered group owns a separate sequence of repeated strikes.
        for _, part in groupby(sorted(events, key=group), key=group):
            repeats = Counter()
            for e in part:
                key = e.name, e.key
                specs.add(selection(e, repeats[key], recording))
                repeats[key] += 1
        return sorted(specs)
    # Test every round-robin position, including soft snare variations.
    return sorted({selection(e, i) for e in events for i in range(6)})


def measure(spec):
    path, key, group = spec
    x, tuned, start, rise = read(*spec)
    chunk = x[: int(2.5 * SR)].mean(axis=1)
    n = 262144
    spectrum = np.abs(np.fft.rfft(chunk, n))
    peaks = find_peaks(spectrum, distance=40)[0]
    strong = peaks[np.argsort(-spectrum[peaks])[:4]]
    hz = " ".join(f"{p * SR / n:.2f}" for p in strong)
    return [
        group,
        path.name,
        key,
        round((tuned - key) * 100, 2),
        round(start * 1000),
        round(rise * 1000),
        round(float(np.max(abs(x[:SR]))), 3),
        hz,
    ]


def analyze(events):
    BUILD.mkdir(exist_ok=True)
    dest = BUILD / "sample-analysis.tsv"
    with dest.open("w", newline="", encoding="utf-8") as out, ThreadPoolExecutor(4) as pool:
        writer = csv.writer(out, delimiter="\t")
        writer.writerow(
            (
                "group",
                "file",
                "key",
                "offset_cents",
                "onset_ms",
                "rise_ms",
                "peak_ratio",
                "strong_partials_hz",
            )
        )
        rows = list(pool.map(measure, selected_samples(events)))
        writer.writerows(rows)
    read.cache_clear()
    print(
        f"{len(rows)} recordings across {len(Counter(row[0] for row in rows))} instrument groups: {dest}"
    )


def doctor(events, recording=None):
    from .master import ffmpeg

    # Exercise the true-peak meter used by the WAV-only path.
    ffmpeg(
        "-v",
        "error",
        "-f",
        "lavfi",
        "-i",
        "anullsrc=r=44100:cl=stereo",
        "-t",
        "0.1",
        "-af",
        "ebur128=peak=true",
        "-f",
        "null",
        "-",
    )
    specs = selected_samples(events, recording)
    for path, _, _ in specs:
        info = sf.info(path)
        if info.channels not in (1, 2) or info.frames <= 0:
            raise ValueError(f"Unsupported or empty audio: {path}")
    print(
        f"Sampler OK: {len(events)} events, {len(specs)} possible recordings. FFmpeg true-peak meter OK."
    )
