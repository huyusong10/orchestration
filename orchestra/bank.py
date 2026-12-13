"""Instrument mapping, articulation selection and sample calibration."""

import re
from collections import defaultdict
from functools import lru_cache

import numpy as np
import soundfile as sf
from scipy import fft, signal

from .paths import CACHE, GARAGEBAND, SR
from .samples import concert_manifest, manifest


def mid(s):
    m = re.search(r"([A-G]#?)(\d)", s)
    return 12 * (int(m.group(2)) + 1) + "C C# D D# E F F# G G# A A# B".split().index(m.group(1))


def fft_tune(x, root, sr):
    # Estimate the local offsets of the strongest partials that belong to the played note.
    x = x[int(0.28 * sr) : int(2.1 * sr)].mean(axis=1)
    sz = 131072
    w = abs(fft.rfft(x * np.hanning(len(x)).astype("f"), sz))
    h = 440 * 2 ** ((root - 69) / 12) * sz / sr
    bins = np.arange(1, min(11, int(7500 / (h * sr / sz)) + 1)) * h
    cents = np.arange(-39, 40, 0.5)
    grid = bins[None, :] * 2 ** (cents[:, None] / 1200)
    vals = np.interp(grid, np.arange(len(w)), w)
    prominence = vals**1.35 / (np.arange(len(bins)) + 1) ** 0.48
    mag = np.sum(prominence, axis=1)
    mag = np.maximum(0, mag - 0.4 * np.median(mag))
    if not sum(mag):
        return 0.0
    offset = np.sum(mag * cents) / sum(mag)
    return offset / 100


def tone(n):
    return mid(n.split("_")[-1])


FOLDERS = dict(
    [
        ("clarinet", "Clarinet Solo"),
        ("flute", "Flute Solo"),
        ("horn", "Horn Solo"),
        ("horns", "French Horns"),
        ("trumpet", "Trumpets"),
        ("trombone", "Trombones"),
        ("tuba", "Tuba Solo"),
        ("section", "String Ensemble"),
    ]
)

library = defaultdict(list)


def check_local():
    missing = [
        folder for folder in FOLDERS.values() if not any((GARAGEBAND / folder).rglob("*.wav"))
    ]
    if missing:
        raise RuntimeError(
            f"Missing GarageBand instruments under {GARAGEBAND}: {', '.join(missing)}. "
            "Check ORCHESTRA_GARAGEBAND or use ./orchestrate midi."
        )


def index_bank(backend="legacy"):
    library.clear()
    root = GARAGEBAND

    def put(inst, key, path, layer=0, rr=0):
        library[inst].append((key, layer, rr, path))

    for name, folder in FOLDERS.items() if backend != "portable" else ():
        for p in sorted((root / folder).rglob("*.wav")):
            if name == "section":
                n = mid(p.name)
                put(name, n, p, int(p.name[2] == "f"))
            elif "sus_" in p.name:
                put(name, tone(p.name), p, int("sus_f" in p.name))
            elif "stac_" in p.name or "hA_" in p.name or "8-120" in p.name:
                put(name + "_s", tone(p.name), p, int("_f" in p.name))
    for relative, _, _ in manifest(backend):
        p = CACHE / relative
        filename = p.name
        s = "/" + relative.as_posix().lower()
        if filename.startswith("UR1_"):
            put("piano", mid(filename), p, int("_mf_" in filename))
        elif filename.startswith("Tamb1-Hit"):
            put("tambourine", 54, p, int("v2" in filename), int("rr2" in filename))
        elif filename.startswith("windchimes_"):
            put("chimes", 84, p)
        elif relative.parts[1] in (
            "F Horn",
            "Tenor Trombone",
            "Trumpet",
            "Tuba",
            "Flute",
            "Clarinet",
        ):
            name = {"F Horn": "horn", "Tenor Trombone": "trombone"}.get(
                relative.parts[1], relative.parts[1].lower()
            )
            suffix = "_s" if "stac" in s else ""
            for desk in ("horn", "horns") if name == "horn" else (name,):
                put(desk + suffix, mid(filename) + 12, p, int("_v1_" not in filename))
        elif "/strings/harp/" in s:
            if "G1_mp" not in filename:
                put("harp", mid(filename), p)
        elif "oboe/" in s:
            put("oboe", mid(filename) + 12, p, int("v3" in filename))
        elif "/solo violin/" in s:
            put("solo", mid(filename), p, int(filename.endswith("_f.wav")))
        elif "/piccolo/" in s:
            put("piccolo", mid(filename) + 12, p)
        elif "/bassoon/" in s:
            put("bassoon", mid(filename) + 12, p)
        elif "/strings/" in s:
            name = {
                "Violin Section": "violin",
                "Viola Section": "viola",
                "Cello Section": "cello",
                "Solo Contrabass": "bass",
            }[relative.parts[1]]
            kin = (
                "spic"
                if "/spic/" in s
                else "pizz"
                if "/pizz" in s
                else "trem"
                if "/trem/" in s
                else "long"
            )
            put(
                name + "_" + kin,
                mid(filename) + 12,
                p,
                int("v1" not in filename),
                int("rr2" in filename.lower()),
            )
        elif "/glock/" in s:
            put("bells", mid(filename) + 12, p)
        elif "timpani" in s:
            roll = "_roll" in s
            key = (
                [41.7, 47.25, 49.12, 52.1, 55.6] if roll else [41.65, 46.74, 49.36, 52.34, 54.53]
            )[int(filename[7]) - 1]
            put("timproll" if roll else "timpani", key, p)
        elif "bdrum_" in s:
            put("bassdrum", 36, p, 2 if "_ff_" in s else int("_f_" in s))
        elif "snare3_" in s:
            put("snare", 38, p, 2 if "_f_" in s else int("_mp_" in s), int(filename[-5]) - 1)
        elif "triangle6" in s:
            put("triangle", 81, p, 0, int("rr2" in s))
        elif "crash" in s:
            put("cymbal", 49, p, 2 if "_ff_" in s else int("_mf_" in s), int("rr2" in s))
        elif "susp_hit" in s:
            if "roll" in s:
                put("swell", 55, p)
            else:
                put("susp", 57, p, int("_f." in s))

    if backend != "legacy":
        for desk, key, bank, (path, _, _) in concert_manifest():
            if bank == "freesound":
                from .zithers import regions

                for pitch, rr in regions(desk):
                    put(desk, pitch, CACHE.parent / bank / path, rr=rr)
            else:
                put(desk, key, CACHE.parent / bank / path, rr=int("rr2" in path.name))
        library["horn4"] = library["horn2"]
    if backend == "portable":
        for fam, lo, hi in [("cello", 0, 48), ("viola", 48, 60), ("violin", 60, 128)]:
            library["section"].extend(row for row in library[fam + "_long"] if lo <= row[0] < hi)


shorts = {"celloshort": "cello", "violashort": "viola", "vlnshort": "violin"}
longs = {
    "violin1": "violin",
    "violin2": "violin",
    "viola": "viola",
    "cello": "cello",
    "bass": "bass",
}
brasses = ("horn", "horns", "trumpet", "trombone", "tuba")
winds = ("oboe", "clarinet", "flute", "piccolo", "bassoon")
brasses += ("horn2", "horn4", "basstrombone", "trumpets", "trombones")
winds += ("flutes", "oboes", "clarinets", "bassclarinet", "bassoons", "contrabassoon", "coranglais")
mallets = ("celeste", "vibraphone", "marimba", "xylo", "tubular")
one_shot = (
    *mallets,
    "guitar",
    "harp2",
    "sleigh",
    "belltree",
    "gong",
    "piano",
    "tambourine",
    "chimes",
    "triangle",
    "snare",
    "susp",
    "swell",
    "cymbal",
    "bassdrum",
    "timpani",
    "bells",
    "harp",
)


def identify(e):
    if e.name == "guitar":
        return "harp"
    if e.name in shorts or e.name in longs:
        fam = shorts.get(e.name, longs.get(e.name))
        return fam + "_" + (e.style if e.style in ["spic", "pizz", "trem"] else "long")
    if e.name in (*brasses, "flute", "clarinet") and e.style == "marc":
        return e.name + "_s"
    return e.name


def selection(e, repeat, recording=None):
    if recording:
        from .grand import key_sample
        from .voicing import velocity

        strength = velocity(e, recording, repeat)
        if e.name == "piano" and recording["quality"] == "studio":
            return key_sample(e.key, strength)
        rows = library[identify(e)]
        if not rows:
            raise RuntimeError(f"Missing instrument: {e.name}")
        if e.name == "piano":
            # Map light attacks to the actual soft recording even on a foreground part.
            level = int(strength >= 46)
        else:
            level = min(
                int(strength * (1 + max(r[1] for r in rows)) / 128), max(r[1] for r in rows)
            )
        # Select a pitch zone before alternating takes. Never change key to obtain a round robin.
        best = min(abs(n - e.key) + abs(lay - level) * 2.6 for n, lay, _, _ in rows)
        pool = [r for r in rows if abs(r[0] - e.key) + abs(r[1] - level) * 2.6 <= best + 0.05]
        if e.name == "guqin" and e.key > 54 and repeat % 3 == 1:
            # A neighbouring open string gives the repeated attack a different recorded transient.
            n, _, _, p = rows[-2]
            return p, n, e.name
        root = pool[0][0]
        options = [r for r in pool if r[1] == pool[0][1] and round(r[0]) == round(root)]
        n, _, _, p = options[repeat % len(options)]
        return p, n, identify(e)
    return original_selection(e, repeat)


def original_selection(e, repeat):
    group = identify(e)
    intensity = e.vol
    if e.name == "piano":
        layer = int(e.vol >= 0.38)
    elif e.name == "tambourine":
        layer = int(e.vol > 0.21)
    elif e.name == "bassdrum":
        layer = 2 if intensity >= 1.06 else int(intensity > 0.68)
    elif e.name == "snare":
        layer = 2 if intensity >= 0.29 else int(intensity > 0.205)
    elif e.name in ("horns", "horn", "trumpet", "trombone"):
        layer = int(intensity >= 0.58 or e.style == "marc")
    elif e.name == "cymbal":
        layer = 2 if intensity >= 0.465 else int(intensity >= 0.33)
    elif e.name == "solo":
        layer = int(intensity >= 0.6)
    elif e.name == "susp":
        layer = int(intensity >= 0.32)
    elif e.name == "oboe":
        layer = int(e.vol > 0.5)
    elif e.style == "spic":
        layer = int(e.vol > 0.15)
    elif e.name == "section":
        layer = int(intensity > 0.4)
    elif e.name == "violin1":
        layer = int(e.vol > 0.54)
    elif e.name == "violin2":
        layer = int(e.vol > 0.39)
    elif e.name == "viola":
        layer = int(e.vol > 0.29)
    elif e.name == "cello":
        layer = int(e.vol > 0.40)
    else:
        layer = 0
    if group == "snare" and layer == 1 and repeat % 2 == 1:
        layer = 0

    def prioritize(item):
        n, lay, rr, p = item
        cost = abs(n - e.key) + abs(layer - lay) * 2.9 + abs(rr - (repeat % 2)) * 0.43
        if group == "snare" and layer == 0:
            cost = abs(rr - repeat % 3) * 0.25 + abs(layer - lay) * 3
        return cost

    if not library[group]:
        raise RuntimeError(f"Missing instrument: {group}. Check ./orchestrate doctor.")
    n, _, _, p = min(library[group], key=prioritize)
    return p, n, group


def filt(x, hz, kind="highpass", order=2):
    return signal.sosfilt(
        signal.butter(order, hz, fs=SR, btype=kind, output="sos").astype(np.float32), x, axis=0
    )


def level(x, ms):
    size = round(SR * ms * 0.001)
    return np.sqrt(np.mean(x[: len(x) // size * size].reshape(-1, size * 2) ** 2, axis=1) + 1e-14)


@lru_cache(maxsize=192)
def read(p, n, kind):
    if kind in ("guqin", "guzheng"):
        from .zithers import string

        return string(p, n, kind)
    x, s = sf.read(str(p), dtype="float32", always_2d=True)
    if x.shape[1] == 1:
        x = x.repeat(2, axis=1)
    if s != SR:
        x = signal.resample_poly(x, SR, s, axis=0)
    sustained = (
        kind not in one_shot and not kind.endswith(("_pizz", "_spic", "_s")) and kind != "timproll"
    )
    offset = 0
    if sustained:
        offset = fft_tune(x, n, SR)
        if not np.isfinite(offset):
            offset = 0
        if "violin" in kind or "viola" in kind:
            offset *= 0.78
    elif kind == "piano":
        offset = 0.0
    elif kind == "harp":
        offset = -0.085
    elif kind == "bells":
        offset = 0.106
    elif kind.endswith("spic"):
        offset = 0.035
    lowcut = 30 if kind not in ["bassdrum", "timpani", "timproll"] else 24
    if sustained or kind.endswith(("_pizz", "_spic", "_s")) or kind in ["bells", "harp"]:
        lowcut = max(lowcut, min(285, 440 * 2 ** ((n - 69) / 12) * 0.49))
    if kind in (
        "cymbal",
        "susp",
        "swell",
        "triangle",
        "chimes",
        "tambourine",
        "belltree",
        "sleigh",
    ):
        lowcut = 285
    if kind == "snare":
        lowcut = 93
    x = filt(x, lowcut)
    # RMS reference for the note body, distinct from hard transients and decays.
    if sustained:
        energy = level(x[: int(2.75 * SR)], 22)
        ref = np.percentile(energy, 77)
        ref = max(ref, max(energy) * 0.55)
    elif kind in ("swell", "timproll"):
        ref = max(level(x[: SR * 5], 58))
    else:
        ref = max(level(x[:SR], 44 if kind != "snare" else 26))
    envelope = level(x[: SR * 2], 5)

    def onset(quant):
        hits = np.flatnonzero(envelope > ref * quant)
        return 0.005 * int(hits[0]) if len(hits) else 0

    if not sustained:
        a = onset(0.14)
        peak = onset(0.54)
    else:
        a = onset(0.115)
        peak = min(0.42, onset(0.66))
    x /= max(ref, 0.00001)
    # Avoid one-sided samples skewing the seating plan.
    ll, rr = np.mean(x[: SR * 3] ** 2, axis=0) ** 0.5
    diff = np.clip(np.log(max(0.04, ll) / max(0.04, rr)) * 0.35, -0.32, 0.32)
    x[:, 0] *= np.exp(-diff)
    x[:, 1] *= np.exp(diff)
    return x, n + offset, a, max(peak, a + 0.004)
