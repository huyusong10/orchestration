"""Fractional stereo playback for the acoustic renderers."""

from functools import lru_cache

import numpy as np

PHASES = 1024


@lru_cache(maxsize=32)
def _filters(speed):
    # Narrow the passband on upward transposition. Scale the window as well for
    # large shifts such as stopped notes made from an open guqin string.
    radius = min(80, round(14 * speed))
    t = np.arange(1 - radius, radius + 1) - np.arange(PHASES + 1)[:, None] / PHASES
    window = np.i0(7.5 * np.sqrt(np.maximum(0, 1 - (t / radius) ** 2)))
    weights = window * np.sinc(t / speed)
    return (weights / weights.sum(axis=1, keepdims=True)).astype("f")


def interpolate(stereo, positions, speed):
    """Sample along a pitch trajectory. Both channels use exactly the same phase."""
    # Round cutoff down rather than leave a band that folds back into the output.
    weights = _filters(max(1, np.ceil(speed * 64) / 64))
    radius = weights.shape[1] // 2
    data = np.pad(stereo, ((radius - 1, radius), (0, 0)), mode="edge")
    windows = np.lib.stride_tricks.sliding_window_view(data, 2 * radius, axis=0)
    out = np.empty((len(positions), 2), "f")
    for start in range(0, len(out), 4096):
        section = slice(start, start + 4096)
        pos = np.clip(positions[section], 0, len(stereo) - 1)
        i = pos.astype(np.intp)
        phase = np.rint((pos - i) * PHASES).astype(np.intp)
        out[section] = np.einsum("ijk,ik->ij", windows[i], weights[phase])
    return out
