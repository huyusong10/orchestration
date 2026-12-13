"""Shared release credits and cover art for WAV and MP3 masters."""

import hashlib

from mutagen import id3
from mutagen.mp3 import MP3
from mutagen.wave import WAVE

from .data import fields, identifier
from .paths import ROOT

ARTIST = "星界爱乐乐团 Astral Philharmonic"
COMMENT = "诞生于数据，演奏于星辰之间。"
DEFAULT_COVER = ROOT / "artwork" / "astral-philharmonic" / "astral-concert-hall-square.png"


def validate_release(release):
    fields(release, "album tracks", where="release")
    tracks = release["tracks"]
    if not isinstance(tracks, list) or not tracks:
        raise ValueError("release.tracks must be a nonempty list")
    seen = set()
    for track in tracks:
        fields(track, "style title", where="release track")
        style = identifier(track["style"])
        if style in seen:
            raise ValueError(f"duplicate release style: {style}")
        seen.add(style)
    for text in [release["album"], *(t["title"] for t in tracks)]:
        if not isinstance(text, str) or not text.strip() or "\0" in text:
            raise ValueError("invalid release album or track title")


def release_tags(settings, style):
    title = settings["title"]
    tags = dict(
        title=f"{title} · {style}",
        album=title,
        artist=ARTIST,
        album_artist=ARTIST,
        composer=settings.get("composer", ""),
        genre="Instrumental",
        comment=COMMENT,
    )
    release = settings.get("release")
    if release:
        tracks = release["tracks"]
        for n, track in enumerate(tracks, 1):
            if track["style"] == style:
                tags.update(
                    album=release["album"], title=track["title"], track=f"{n}/{len(tracks)}"
                )
                break
    return tags


def cover_art(folder):
    path = folder / "cover.png"
    data = (path if path.exists() else DEFAULT_COVER).read_bytes()
    if not data.startswith(b"\x89PNG\r\n\x1a\n") or len(data) < 24 or data[16:20] != data[20:24]:
        raise ValueError("expected a square PNG cover")
    return data


def manifest(score):
    return dict(**score.tags, cover_sha256=hashlib.sha256(score.cover).hexdigest())


def write_info(stream, tags):
    """Keep the standard WAV INFO fields usable for readers without ID3 support."""
    for key in ("title", "artist", "album", "genre", "comment"):
        setattr(stream, key, tags[key])
    if "track" in tags:
        stream.tracknumber = tags["track"]


def verify_tags(path, score):
    if not score.cover:
        return
    saved = WAVE(path).tags
    keys = dict(
        title="TIT2",
        artist="TPE1",
        album_artist="TPE2",
        album="TALB",
        composer="TCOM",
        track="TRCK",
        genre="TCON",
        credits="TXXX:Credits",
    )
    if not saved or any(
        str(saved.get(frame, "")) != str(score.tags.get(k, "")) for k, frame in keys.items()
    ):
        raise ValueError("release or source tags differ from score")
    if [c.text for c in saved.getall("COMM")] != [[score.tags["comment"]]]:
        raise ValueError("release comment differs from score")
    if [p.data for p in saved.getall("APIC")] != [score.cover]:
        raise ValueError("release cover differs from score")


def write_id3(path, tags, cover):
    """Called only on fresh exports. Keep source credits separate from the public comment."""
    reader = WAVE if path.suffix == ".wav" else MP3
    audio = reader(path)
    if audio.tags is None:
        audio.add_tags()
    for key, frame in (
        ("title", id3.TIT2),
        ("artist", id3.TPE1),
        ("album_artist", id3.TPE2),
        ("album", id3.TALB),
        ("composer", id3.TCOM),
        ("track", id3.TRCK),
        ("genre", id3.TCON),
    ):
        if tags.get(key):
            audio.tags.add(frame(encoding=1, text=tags[key]))
    audio.tags.add(id3.COMM(encoding=1, lang="zho", text=tags["comment"]))
    if tags.get("credits"):
        audio.tags.add(id3.TXXX(encoding=1, desc="Credits", text=tags["credits"]))
    audio.tags.add(id3.APIC(encoding=1, mime="image/png", type=3, data=cover))
    audio.save(v2_version=3)
    saved = reader(path).tags
    for key, frame in audio.tags.items():
        if key not in saved or saved[key] != frame:
            raise ValueError(f"{path.name}: failed to preserve ID3 field {key}")
