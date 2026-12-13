"""Score-synchronised observations on a complete master, for listening review only."""

from itertools import groupby
from statistics import median

import numpy as np
import soundfile as sf
from scipy.fft import rfft, rfftfreq

from . import continuity, studio
from .meters import filt
from .paths import SR

WINDOWS = (90, 155, 220)
BANDS = (40, 125, 250, 500, 1000, 2000, 4000, 8000, 16000)


def _acoustics(audio, starts, ends):
    """Signed level changes. Compare adjacent attacks separately from the entry itself."""
    lengths = ends - starts
    if np.any(np.diff(starts) <= 0) or np.any(lengths <= 0):
        raise ValueError("transitions require successive melodic attacks of positive duration")
    integral = np.r_[0.0, np.cumsum((filt(audio) ** 2).sum(axis=1), dtype="d")]

    def level(a, b):
        i, j = np.rint(a * SR).astype(int), np.rint(b * SR).astype(int)
        if np.any(i < 0) or np.any(j > len(audio)) or np.any(j <= i):
            raise ValueError("transition window outside the master or shorter than one sample")
        return 10 * np.log10(np.maximum((integral[j] - integral[i]) / (j - i), 1e-10))

    result = {}
    for ms in WINDOWS:
        attack = np.minimum(ms / 1000, lengths * 0.9)
        edge = np.minimum(attack[1:], 0.9 * np.diff(starts))
        t = starts[1:]
        result[f"head_{ms}_dB"] = np.diff(level(starts, starts + attack))
        result[f"edge_{ms}_dB"] = level(t, t + edge) - level(t - edge, t)
    for field in ("head", "edge"):
        values = [np.abs(result[f"{field}_{ms}_dB"]) for ms in WINDOWS]
        result[field + "_top5_all_windows"] = np.logical_and.reduce(
            [(x > 0) & (x >= np.quantile(x, 0.95)) for x in values]
        )

    # Keep the stereo powers separate so opposite-polarity attacks do not disappear.
    frequency = rfftfreq(8192, 1 / SR)

    def spectrum(t, d):
        samples = audio[round(t * SR) : round((t + min(0.12, d * 0.9)) * SR)]
        windowed = samples * np.hanning(len(samples))[:, None]
        power = (np.abs(rfft(windowed, n=8192, axis=0)) ** 2).sum(axis=1)
        bands = np.histogram(frequency, bins=BANDS, weights=power)[0]
        return bands / max(1e-14, sum(bands))

    fractions = np.array([spectrum(t, d) for t, d in zip(starts, lengths)])
    result["spectrum_distance"] = np.abs(np.diff(fractions, axis=0)).sum(axis=1) / 2
    return result


def _piano(a, b, notes):
    """Separate the path through a rest from the leap back into the next phrase."""
    # Include decoration under a held note when measuring the register excursion.
    high = max((e.key for e in notes), default=None)
    upper = (e for e in notes if e.beat >= a.beat + a.dur - 1e-7 and e.key >= min(a.key, b.key) - 7)
    fill = [max(e.key for e in chord) for _, chord in groupby(upper, key=lambda e: e.beat)]
    distance = sum(abs(y - x) for x, y in zip([a.key, *fill], fill))
    return dict(
        piano_fill_midi=fill,
        backtrack=distance - abs(fill[-1] - a.key) if fill else None,
        return_interval=b.key - fill[-1] if fill else None,
        piano_above=max(0, high - max(a.key, b.key)) if high is not None else None,
    )


def _boundaries(plan, line, audio):
    score = plan.score
    clock = score.clock
    starts = clock.beat_time([e.beat for e in line])
    ends = clock.beat_time([e.beat + e.dur for e in line])
    data = _acoustics(audio, starts, ends)
    backing = [e for e in score.events if e.role not in ("theme", "double")]
    times = clock.beat_time([e.beat for e in backing])
    piano = [e for e in backing if e.name == "piano"]
    keys = [e.beat for e in piano]
    left = np.searchsorted(keys, [e.beat + 1e-7 for e in line])
    right = np.searchsorted(keys, [e.beat - 1e-7 for e in line])
    counts = np.searchsorted(times, starts + 0.065) - np.searchsorted(
        times, starts - 0.065, side="right"
    )
    source = plan.project.song.melody
    for i, (a, b) in enumerate(zip(line, line[1:])):
        t = starts[i + 1]
        yield dict(
            time_s=round(float(t), 5),
            bar=clock.bar_at(b.beat),
            outgoing=a.name,
            incoming=b.name,
            wind_change=continuity.wind_change(a, b),
            interval=b.key - a.key,
            source_interval=source[i + 1][1] - source[i][1] if plan.policy != "free" else None,
            rest_ms=round(1000 * (t - ends[i])),
            backing_onsets_65ms=int(counts[i + 1]),
            **_piano(a, b, piano[left[i] : right[i + 1]]),
            **{
                key: bool(v[i]) if v.dtype == bool else round(float(v[i]), 5)
                for key, v in data.items()
            },
        )


def _measure(plan):
    path, checksum = studio.checked_master(plan)
    with sf.SoundFile(path) as stream:
        if (
            stream.format != "WAV"
            or stream.subtype != "PCM_24"
            or stream.samplerate != SR
            or stream.channels != 2
            or len(stream) != plan.score.frames
        ):
            raise ValueError("transition audio differs from the expected master format or length")
        audio = stream.read(dtype="float32")
    line = [e for e in plan.score.events if e.role == "theme"]
    rows = list(_boundaries(plan, line, audio)) if len(line) > 1 else []
    return rows, dict(
        project=plan.project.folder.name,
        style=plan.profile["id"],
        base=plan.project.base_id,
        identity=plan.identity,
        wav_sha256=checksum,
    )


def _medians(rows):
    return {
        name: round(median(abs(row[f"{name}_155_dB"]) for row in rows), 6) if rows else None
        for name in ("head", "edge")
    }


def review(plan, only="all", against=None):
    """Use the same entries on both masters, even when the earlier soloist differed."""
    filters = {
        "all": lambda r: True,
        "wind": lambda r: r["wind_change"],
        "extremes": lambda r: r["head_top5_all_windows"] or r["edge_top5_all_windows"],
    }
    if only not in filters:
        raise ValueError("unknown transition filter")
    if against is not None:

        def timing(p):
            return [(e.beat, e.dur) for e in p.score.events if e.role == "theme"]

        if plan.project.base_id != against.project.base_id or timing(plan) != timing(against):
            raise ValueError("transition comparison requires the same base and melody timing")

    all_rows, result = _measure(plan)
    indices = [i for i, row in enumerate(all_rows) if filters[only](row)]
    rows = [all_rows[i] for i in indices]
    result.update(only=only, total=len(all_rows), selected=len(rows), median_abs_db=_medians(rows))
    if against is not None:
        baseline, reference = _measure(against)
        paired = [baseline[i] for i in indices]
        reference["median_abs_db"] = _medians(paired)
        result["against"] = reference
        for row, previous in zip(rows, paired, strict=True):
            row.update({f"prior_{k}": v for k, v in previous.items() if k not in ("bar", "time_s")})
    return dict(**result, rows=rows)
