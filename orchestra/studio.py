"""Artifact isolation, deterministic base tracks and verified, atomic WAV export."""

import hashlib
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
import pyloudnorm as pyln
import soundfile as sf

from . import bank, diagnostics, master, midi, mix, reference, render, samples
from .data import digest, dump, load
from .instruments import group
from .paths import SR


def prepare(backend, download=False, events=()):
    if backend != "portable":
        bank.check_local()
    if download:
        samples.fetch(backend=backend)
    else:
        samples.require_samples(backend=backend)
    samples.prepare_desks({e.name for e in events}, download)
    bank.index_bank(backend)


def checksum(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def inspect_score(score, download):
    from .voicing import grand

    if grand(score):
        samples.prepare_piano(download)
    diagnostics.doctor(score.events, score.recording)


def run(score, dest):
    audit = {}
    inspect_score(score, download=True)
    with TemporaryDirectory(dir=dest) as work:
        d = Path(work)
        render.render(score, dest=d, audit=audit)
        balance = mix.mix(
            score, {n: d / f"{n}.npz" for n in set(map(group, score.events))}, d / "mix.wav"
        )
        result = master.master(dest, score, d / "mix.wav")
        if audit:
            result["performance"] = audit
            result["space"] = balance
        return result


def base(project):
    folder = project.base_dir
    wav = folder / "base.wav"
    if folder.exists():
        if (
            digest(load(folder / "song.json")) != digest(project.source)
            or checksum(wav) != load(folder / "base.json")["wav_sha256"]
        ):
            raise ValueError(
                f"base files changed under {folder}, restore the snapshot before reuse"
            )
        return wav
    folder.parent.mkdir(exist_ok=True, parents=True)
    with TemporaryDirectory(dir=folder.parent) as temp:
        stage = Path(temp) / "new"
        stage.mkdir()
        metrics = run(project.base(), stage)
        dump(stage / "song.json", project.source)
        dump(
            stage / "base.json",
            dict(base=project.base_id, audio=metrics, wav_sha256=checksum(stage / wav.name)),
        )
        try:
            stage.rename(folder)
        except OSError:
            # Another style can publish this same immutable base during our render.
            if not folder.is_dir() or not wav.is_file():
                raise
            if (
                digest(load(folder / "song.json")) != digest(project.source)
                or checksum(wav) != load(folder / "base.json")["wav_sha256"]
            ):
                raise ValueError(f"conflicting base track: {folder}") from None
    return wav


def section_levels(score, wav):
    meter = pyln.Meter(SR)
    levels = []
    with sf.SoundFile(wav) as stream:
        for name in score.clock.markers.values():
            a, b = score.clock.span(name)
            start = round(score.clock.bar_time(a) * SR)
            stop = round(score.clock.bar_time(b) * SR)
            stream.seek(start)
            data = stream.read(stop - start, dtype="float32")
            value = meter.integrated_loudness(data) if len(data) >= SR * 0.4 else -np.inf
            row = dict(id=name, lufs=round(float(value), 2) if np.isfinite(value) else None)
            if score.recording and np.isfinite(value):
                row["acoustics"] = reference.acoustics(data, SR, value)
            levels.append(row)
    return levels


def build(plan):
    guide = base(plan.project)
    folder = plan.output
    folder.parent.mkdir(exist_ok=True, parents=True)
    s = plan.score
    wav = folder / (s.basename + ".wav")
    with TemporaryDirectory(dir=folder.parent) as temp:
        stage = Path(temp)
        metrics = run(s, stage)
        audit = metrics.pop("performance", {})
        report = plan.report()
        if "space" in metrics:
            report["space"] = metrics.pop("space")
        report.update(
            audio=metrics,
            performance=audit,
            wav_sha256=checksum(stage / wav.name),
            levels=section_levels(s, stage / wav.name),
        )
        dump(stage / "report.json", report)
        dump(stage / "profile.json", plan.profile)
        folder.mkdir(exist_ok=True)
        for name in ("profile.json", "report.json", wav.name):
            (stage / name).replace(folder / name)
    return dict(
        style=plan.profile["id"],
        base=plan.project.base_id,
        guide=str(guide),
        wav=str(wav),
        report=str(folder / "report.json"),
        **metrics,
    )


def checked_master(plan):
    """Match an existing master to the compiled score without rendering or downloading."""
    s = plan.score
    folder = plan.output
    report = load(folder / "report.json")
    if report["identity"] != plan.identity or not (
        report["profile_sha256"] == digest(plan.profile) == digest(load(folder / "profile.json"))
    ):
        raise ValueError("score or style has changed")
    path = folder / (s.basename + ".wav")
    if checksum(path) != report["wav_sha256"]:
        raise ValueError("WAV checksum mismatch")
    if not plan.project.base_dir.exists():
        raise ValueError("missing base track")
    base(plan.project)
    from .metadata import verify_tags

    verify_tags(path, s)
    return path, report["wav_sha256"]


def verify(plan):
    checked_master(plan)
    return master.verify_audio(plan.output, plan.score)


def album(project):
    """Read only declared studio masters in release order, never glob earlier exports."""
    from . import metadata, projects

    release = project.settings.get("release")
    if not release:
        raise ValueError("album requires release.album and release.tracks in project.json")
    tracks = []
    for track in release["tracks"]:
        plan = projects.compile_plan(project, track["style"])
        path, sha = checked_master(plan)
        tracks.append(
            dict(
                style=track["style"],
                metadata=metadata.manifest(plan.score),
                wav=str(path),
                wav_sha256=sha,
                audio=master.verify_audio(path.parent, plan.score),
            )
        )
    return dict(
        project=project.folder.name,
        base=project.base_id,
        album=release["album"],
        brief=str(project.folder / "brief.md"),
        tracks=tracks,
    )


def export(plan, fmt):
    folder = plan.output
    folder.mkdir(exist_ok=True, parents=True)
    filename = plan.score.basename + (".mid" if fmt == "midi" else ".mp3")
    with TemporaryDirectory(dir=folder) as temp:
        stage = Path(temp)
        if fmt == "midi":
            midi.write_midi(stage / filename, plan.score)
        else:
            verify(plan)
            master.export_mp3(stage, plan.score, folder)
        (stage / filename).replace(folder / filename)
    return dict(file=str(folder / filename))


def clip(plan, name, pickup=0, beats=None, prepared=False):
    """Read a master if available. Otherwise render only the phrase and nearby attacks."""
    s = plan.score
    c = s.clock
    a, b = c.span(name)
    first = c.bar_beat(a) - pickup
    last = c.bar_beat(b) if beats is None else first + beats
    if not 0 <= first < last <= c.starts[-1] or pickup < 0:
        raise ValueError("phrase outside score")
    start = 0 if first == 0 else float(c.beat_time(first))
    end = float(c.beat_time(last)) if last < c.starts[-1] else c.duration
    if end - start < 0.42:
        raise ValueError("select a longer excerpt (minimum 0.42 s)")
    wav = plan.output / f"{s.basename}.wav"
    mode = "master"
    with TemporaryDirectory() as temp:
        offset = 0
        if not (
            wav.exists()
            and (plan.output / "report.json").exists()
            and checksum(wav) == load(plan.output / "report.json")["wav_sha256"]
        ):
            if not prepared:
                prepare(plan.project.backend, True, s.events)
            # Include incoming ties and a short pre-roll. Preserve the score clock and gain curves.
            events = [
                e
                for e in s.events
                if e.beat < last and (e.beat + e.dur >= first - 2 or e.beat >= first - 5)
            ]
            if not events:
                raise ValueError("silent section")
            offset = max(0, round((c.beat_time(events[0].beat) - 0.4) * SR))
            tail = max(end, max(c.beat_time(e.beat + e.dur) for e in events))
            short = replace(
                s,
                cover=b"",
                clock=replace(
                    c, seconds=c.seconds - offset / SR, duration=float(tail - offset / SR + 3.6)
                ),
                events=events,
            )
            stage = Path(temp)
            run(short, stage)
            wav = stage / f"{s.basename}.wav"
            mode = "isolated"
        with sf.SoundFile(wav) as stream:
            stream.seek(round(start * SR) - offset)
            data = stream.read(round(end * SR) - round(start * SR), dtype="float32")
    data[: round(SR * 0.018)] *= np.linspace(0, 1, round(SR * 0.018))[:, None]
    data[-round(SR * 0.14) :] *= np.linspace(1, 0, round(SR * 0.14))[:, None]
    return data, mode


def write_excerpt(out, data, plans):
    source = " / ".join(
        dict.fromkeys(
            plan.score.tags["credits"] for plan in plans if plan.score.tags.get("credits")
        )
    )
    with sf.SoundFile(out, "w", SR, 2, "PCM_24") as stream:
        if source:
            stream.comment = source
        stream.write(data)


def preview(plan, name, pickup=0, beats=None):
    data, mode = clip(plan, name, pickup, beats)
    folder = plan.project.folder / "build" / plan.identity[:16]
    folder.mkdir(exist_ok=True, parents=True)
    out = folder / f"{name}.wav"
    write_excerpt(out, data, [plan])
    return dict(file=str(out), mode=mode, section=name)


def compare(plans, name, pickup=0, beats=None):
    """Match integrated levels without changing the dynamics inside each excerpt."""
    if not plans:
        raise ValueError("no styles to compare")
    project = plans[0].project
    if any(p.project.base_id != project.base_id for p in plans):
        raise ValueError("different bases")
    meter = pyln.Meter(SR)
    clips = []
    markers = []
    gap = np.zeros((round(0.34 * SR), 2), "f")
    length = 0
    for plan in plans:
        data, mode = clip(plan, name, pickup, beats, prepared=True)
        lufs = meter.integrated_loudness(data)
        if not np.isfinite(lufs):
            raise ValueError(f"silent phrase {plan.profile['id']}")
        data *= 10 ** ((-18 - lufs) / 20)
        markers.append(dict(style=plan.profile["id"], start_s=round(length / SR, 3), mode=mode))
        clips.extend([data, gap])
        length += len(data) + len(gap)
    montage = np.vstack(clips)
    montage *= min(1, 0.78 / float(np.max(abs(montage))))
    folder = (
        project.folder
        / "build"
        / "compare"
        / digest([name, pickup, beats, [p.identity for p in plans]])[:16]
    )
    folder.mkdir(exist_ok=True, parents=True)
    out = folder / "compare.wav"
    write_excerpt(out, montage, plans)
    details = dict(base=project.base_id, section=name, pickup=pickup, beats=beats, markers=markers)
    dump(folder / "index.json", details)
    return dict(file=str(out), **details)


def guides(project):
    """The original base directory stays immutable, including for old scores."""
    result = {"harmony": str(base(project))}
    for view in ("melody", "reduction"):
        score = project.base(view)
        score.tags["title"] = project.settings["title"] + " · " + view
        folder = project.folder / "outputs" / "guides" / project.base_id
        folder.mkdir(exist_ok=True, parents=True)
        with TemporaryDirectory(dir=folder) as tmp:
            stage = Path(tmp)
            run(score, stage)
            target = folder / (view + ".wav")
            (stage / "base.wav").replace(target)
            result[view] = str(target)
    return dict(base=project.base_id, **result)
