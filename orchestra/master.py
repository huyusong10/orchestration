"""Create and verify the WAV master, optional MP3 and listening excerpts."""

import re
import subprocess

import imageio_ffmpeg
import numpy as np
import pyloudnorm as pyln
import soundfile as sf
from mutagen.mp3 import MP3
from scipy.ndimage import maximum_filter1d, uniform_filter1d

from . import metadata
from .meters import db
from .paths import BUILD, OUTPUT, PREMASTER, SR

TARGET_LUFS = -15.85


def ffmpeg(*args):
    command = [imageio_ffmpeg.get_ffmpeg_exe(), "-hide_banner", "-nostdin", "-nostats", *args]
    proc = subprocess.run(command, capture_output=True, text=True)
    if proc.returncode:
        raise RuntimeError(f"FFmpeg failed:\n{proc.stderr[-1000:]}")
    return proc.stderr


def limit(x):
    """Link the channels. Reduce only peaks with a smooth look-ahead envelope."""
    peaks = np.max(np.abs(x), axis=1)
    gain = 1.0
    for size, ceiling in [(3101, -1.63), (501, -1.43)]:
        window = maximum_filter1d(peaks, size)
        curve = np.minimum(1, 10 ** (ceiling / 20) / np.maximum(window, 1e-8))
        curve = uniform_filter1d(curve, size // 2)
        curve = uniform_filter1d(curve, size // 2)
        x *= curve[:, None]
        peaks *= curve
        gain *= curve
    print(f"Max gain reduction: {-db(gain.min()):.2f} dB")


def master(directory, score, premaster=PREMASTER):
    FRAMES = score.frames
    BASENAME = score.basename
    TAGS = score.tags
    if not premaster.exists():
        raise RuntimeError("Missing premaster. Run ./orchestrate mix first.")
    x, rate = sf.read(premaster, dtype="float32", frames=FRAMES, always_2d=True)
    if rate != SR or x.shape != (FRAMES, 2) or not np.all(np.isfinite(x)):
        raise ValueError("Invalid premaster length, channels, rate or sample values")
    x[-SR:] *= np.linspace(1, 0, SR)[:, None]
    start_lufs = pyln.Meter(SR).integrated_loudness(x)
    if not np.isfinite(start_lufs):
        raise ValueError("Silent or invalid premaster")
    x *= 10 ** ((TARGET_LUFS - start_lufs) / 20)
    limit(x)
    if not np.isfinite(x).all() or np.max(np.abs(x)) >= 0.865:
        raise ValueError("Unexpected peak level after limiting")
    # Triangular dither for 24-bit PCM.
    rand = np.random.default_rng(39412)
    x += (rand.random(x.shape, dtype="float32") - rand.random(x.shape, dtype="float32")) / 8388608
    wav = directory / f"{BASENAME}.wav"
    with sf.SoundFile(wav, mode="w", samplerate=SR, channels=2, subtype="PCM_24") as stream:
        metadata.write_info(stream, TAGS)
        stream.write(x)
    if score.cover:
        metadata.write_id3(wav, TAGS, score.cover)
    return verify_audio(directory, score)


def export_mp3(directory, score, source=OUTPUT):
    BASENAME = score.basename
    TAGS = score.tags
    wav = source / f"{BASENAME}.wav"
    if not wav.exists():
        raise RuntimeError("No WAV master. Run ./orchestrate all first.")
    mp3 = directory / f"{BASENAME}.mp3"
    ffmpeg(
        "-v",
        "error",
        "-y",
        "-i",
        wav,
        "-vn",
        "-map_metadata",
        "-1",
        "-c:a",
        "libmp3lame",
        "-b:a",
        "320k",
        "-ar",
        str(SR),
        "-ac",
        "2",
        "-id3v2_version",
        "3",
        mp3,
    )
    metadata.write_id3(mp3, TAGS, score.cover)
    return verify_audio(directory, score, "mp3")


def verify_audio(directory, score, ext="wav"):
    BASENAME = score.basename
    FRAMES = score.frames
    path = directory / f"{BASENAME}.{ext}"
    info = sf.info(path)
    if ext == "wav" and (info.format != "WAV" or info.subtype != "PCM_24"):
        raise ValueError(f"{path.name} must be a 24-bit PCM WAV")
    if ext == "mp3" and (info.format != "MP3" or abs(MP3(path).info.bitrate - 320000) > 1000):
        raise ValueError(f"{path.name} must be a 320 kbps MP3")
    data, sr = sf.read(path, dtype="float32", always_2d=True)
    if sr != SR or data.shape != (FRAMES, 2) or not np.isfinite(data).all():
        raise ValueError(f"{path.name} has invalid audio data or duration")
    loudness = pyln.Meter(sr).integrated_loudness(data)
    if not np.isfinite(loudness) or abs(loudness - TARGET_LUFS) > 0.5:
        raise ValueError(f"{path.name} outside target loudness: {loudness} LUFS")
    if np.max(np.abs(data[-SR // 10 :])) > 0.001:
        raise ValueError(f"{path.name} ends before its audio tail fades out")
    report = ffmpeg(
        "-i", path, "-vn", "-af", "ebur128=peak=true:framelog=verbose", "-f", "null", "-"
    )
    found = re.findall(r"Peak:\s*([-+0-9.]+)\s*dBFS", report)
    if not found:
        raise RuntimeError("FFmpeg returned no true-peak meter result")
    peak = float(found[-1])
    if peak >= 0 or np.max(np.abs(data)) >= 1:
        raise ValueError(f"{path.name} clipped or reached full scale")
    print(
        f"{ext.upper()}: {sr} Hz stereo, {len(data) / sr:.2f}s, "
        f"{loudness:.2f} LUFS, true peak {peak:.1f} dBTP"
    )

    return dict(
        rate=sr, seconds=len(data) / sr, lufs=round(float(loudness), 2), true_peak_dbtp=peak
    )


def preview(ranges, score, source_dir=OUTPUT, dest=BUILD):
    source = source_dir / f"{score.basename}.wav"
    if not source.exists():
        raise RuntimeError("No WAV master. Run ./orchestrate all first.")
    dest.mkdir(exist_ok=True, parents=True)
    parts = []
    with sf.SoundFile(source) as audio:
        for interval in ranges:
            start, stop = map(float, interval.split(","))
            if not 0 <= start < stop <= len(audio) / audio.samplerate or stop - start < 0.2:
                raise ValueError(f"Invalid listening interval (seconds): {interval}")
            audio.seek(round(start * SR))
            part = audio.read(round(stop * SR) - round(start * SR), dtype="float32")
            part[: round(0.03 * SR)] *= np.linspace(0, 1, round(0.03 * SR))[:, None]
            part[-round(0.1 * SR) :] *= np.linspace(1, 0, round(0.1 * SR))[:, None]
            parts.extend([part, np.zeros((int(0.10 * SR), 2), dtype="float32")])
    path = dest / "preview.wav"
    sf.write(path, np.vstack(parts), SR, subtype="PCM_24")
    print(f"Listening excerpts: {path}")
