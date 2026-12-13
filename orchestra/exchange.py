"""Editable, single-line interchange over a project's existing harmony and bar grid."""

from fractions import Fraction
from pathlib import Path
from tempfile import TemporaryDirectory
from xml.etree import ElementTree as ET

import mido

from . import song
from .midi import division, write_midi


def midi_line(path, track):
    seq = mido.MidiFile(path, charset="latin1")
    if seq.type == 2 or not 1 <= track <= len(seq.tracks):
        raise ValueError(f"select a synchronized MIDI track from 1..{len(seq.tracks)}")
    notes = []
    t = 0
    active = None
    for msg in seq.tracks[track - 1]:
        t += msg.time
        if msg.type not in ("note_on", "note_off"):
            continue
        key = (msg.channel, msg.note)
        if msg.type == "note_on" and msg.velocity:
            if active:
                raise ValueError(f"polyphonic MIDI track at tick {t}, supply the melody alone")
            active = key, t
        else:
            if not active or active[0] != key:
                raise ValueError(f"unpaired note-off at tick {t}")
            notes.append(
                (
                    Fraction(active[1], seq.ticks_per_beat),
                    msg.note,
                    Fraction(t - active[1], seq.ticks_per_beat),
                )
            )
            active = None
    if active:
        raise ValueError("missing note-off")
    return notes


def xml_line(path, track, song_data):
    if path.stat().st_size > 16_000_000:
        raise ValueError("supply a single uncompressed melody part under 16 MB")
    root = ET.parse(path).getroot()
    parts = root.findall("part")
    if root.tag != "score-partwise" or not 1 <= track <= len(parts):
        raise ValueError("select a 1-based MusicXML part in a partwise score")
    measures = parts[track - 1].findall("measure")
    clock = song_data.clock
    if len(measures) != clock.bars:
        raise ValueError("edited part must keep the source bar count")
    notes = []
    divisions = 1
    tied = None
    for i, measure in enumerate(measures):
        t = Fraction(clock.starts[i])
        for el in measure:
            if el.tag == "attributes":
                divisions = int(el.findtext("divisions", divisions))
                if divisions <= 0 or el.find("transpose") is not None:
                    raise ValueError("use positive divisions and concert pitch")
            elif el.tag in ("backup", "forward"):
                raise ValueError("supply one voice with explicit rests")
            elif el.tag == "note":
                if any(el.find(k) is not None for k in ("chord", "grace", "unpitched")):
                    raise ValueError("supply one melodic line without chords or grace notes")
                duration = Fraction(int(el.findtext("duration", "0")), divisions)
                if duration <= 0:
                    raise ValueError("expected positive MusicXML duration")
                if el.find("rest") is not None:
                    if tied is not None:
                        raise ValueError(f"tie before rest at bar {i + 1}")
                else:
                    k = song.pitch(
                        el.findtext("pitch/step", "") + el.findtext("pitch/octave", "")
                    ) + int(el.findtext("pitch/alter", "0"))
                    ties = {el.get("type") for el in el.findall("tie")}
                    if ("stop" in ties) != (tied is not None) or (tied is not None and k != tied):
                        raise ValueError(f"broken tie at bar {i + 1}")
                    if tied is not None:
                        notes[-1][2] += duration
                    else:
                        notes.append([t, k, duration])
                    tied = k if "start" in ties else None
                t += duration
        if t != clock.starts[i + 1]:
            raise ValueError(f"MusicXML duration mismatch at bar {i + 1}")
    if tied is not None:
        raise ValueError("unfinished tie")
    return notes


def split_bars(line, clock):
    if not line:
        raise ValueError("empty melody")
    bars = []
    last = 0
    for t, k, d in line:
        if not (
            last <= t and d > 0 and t + d <= clock.starts[-1] and type(k) is int and 21 <= k <= 108
        ):
            raise ValueError(f"invalid or overlapping melody note {t}, {k}, {d}")
        last = t + d
    for start, end in zip(clock.starts, clock.starts[1:]):
        left, right = Fraction(start), Fraction(end)
        cur = left
        tokens = []
        for t, k, d in line:
            if t >= right:
                break
            if t + d <= left:
                continue
            if t > cur:
                tokens.append((None, t - cur, False, False))
            cur = min(right, t + d)
            tokens.append((k, cur - max(left, t), t < left, t + d > right))
        if cur < right:
            tokens.append((None, right - cur, False, False))
        bars.append(tokens)
    return bars


def spelling(k):
    return "C Db D Eb E F Gb G Ab A Bb B".split()[k % 12] + str(k // 12 - 1)


def import_line(path, track, raw):
    parsed = song.parse(raw)
    ext = path.suffix.lower()
    if ext in (".mid", ".midi"):
        line = midi_line(path, track)
    elif ext in (".musicxml", ".xml"):
        try:
            line = xml_line(path, track, parsed)
        except ET.ParseError as exc:
            raise ValueError(f"invalid MusicXML: {exc}") from exc
    else:
        raise ValueError("use .mid or uncompressed .musicxml")
    # Imported melody owns its attacks. Never assign another line's confidence or lyrics to it.
    for key in ("phrases", "evidence", "repeats", "expression", "voices"):
        raw.pop(key, None)
    bars = split_bars(line, parsed.clock)
    for bar, tokens in zip(
        (bar for sec in raw["sections"] for bar in sec["bars"]), bars, strict=True
    ):
        bar[1] = " ".join(
            f"{'_' if tie else '.' if k is None else spelling(k)}:{d}" for k, d, tie, _ in tokens
        )
    song.parse(raw)
    return raw


def item(el, name, value=None, **attrs):
    child = ET.SubElement(el, name, attrs)
    if value is not None:
        child.text = str(value)
    return child


def write_xml(project, path):
    s = project.song
    c = s.clock
    root = ET.Element("score-partwise", version="4.0")
    item(item(root, "work"), "work-title", project.settings["title"])
    item(item(item(root, "part-list"), "score-part", id="P1"), "part-name", "Melody")
    part = item(root, "part", id="P1")
    line = [
        (Fraction(t).limit_denominator(9600), k, Fraction(d).limit_denominator(9600))
        for t, k, d in s.melody
    ]
    bars = split_bars(line, c)
    for bar, tokens in enumerate(bars, 1):
        measure = item(part, "measure", number=str(bar))
        attrs = item(measure, "attributes")
        item(attrs, "divisions", division)
        if bar in c.keys:
            key = c.keys[bar]
            minor = key.endswith("m")
            circle = (
                "Ab Eb Bb F C G D A E B F# C# G# D# A#".split()
                if minor
                else "Cb Gb Db Ab Eb Bb F C G D A E B F# C#".split()
            )
            key_node = item(attrs, "key")
            item(key_node, "fifths", circle.index(key.removesuffix("m")) - 7)
            item(key_node, "mode", "minor" if minor else "major")
        if bar in c.meters:
            time = item(attrs, "time")
            n, d = c.meters[bar]
            item(time, "beats", n)
            item(time, "beat-type", d)
        if bar == 1:
            clef = item(attrs, "clef")
            item(clef, "sign", "G")
            item(clef, "line", 2)
        if bar in c.markers:
            item(item(item(measure, "direction"), "direction-type"), "rehearsal", c.markers[bar])
        item(measure, "sound", tempo=f"{c.tempi[round(c.bar_beat(bar) * 4)]:.4f}")
        for h in s.harmony:
            if h.bar != bar:
                continue
            direction = item(measure, "direction", placement="above")
            item(item(direction, "direction-type"), "words", h.symbol)
            item(direction, "offset", round((h.start - c.bar_beat(bar)) * division))
        for k, d, stop, start in tokens:
            note = item(measure, "note")
            if k is None:
                item(note, "rest")
            else:
                n = spelling(k)
                pitch = item(note, "pitch")
                item(pitch, "step", n[0])
                if "b" in n:
                    item(pitch, "alter", -1)
                item(pitch, "octave", k // 12 - 1)
            if (d * division).denominator != 1:
                raise ValueError(f"bar {bar} is not representable at {division} PPQ")
            item(note, "duration", int(d * division))
            ties = (["stop"] if stop else []) + (["start"] if start else [])
            for kind in ties:
                item(note, "tie", type=kind)
            if ties:
                marks = item(note, "notations")
                for kind in ties:
                    item(marks, "tied", type=kind)
    ET.indent(root)
    ET.ElementTree(root).write(path, encoding="utf-8", xml_declaration=True)


def sheet(project, fmt):
    """Validate an editable lead before publishing. Keep it separate from the full GM reduction."""
    folder = project.folder / "outputs" / "sheets" / project.base_id
    folder.mkdir(parents=True, exist_ok=True)
    name = "melody." + ("mid" if fmt == "midi" else "musicxml")
    with TemporaryDirectory(dir=folder) as tmp:
        path = Path(tmp) / name
        if fmt == "midi":
            s = project.base()
            s.events = [e for e in s.events if e.role == "theme"]
            write_midi(path, s)
            line = midi_line(path, 2)
        else:
            write_xml(project, path)
            line = xml_line(path, 1, project.song)
        if len(line) != len(project.song.melody) or any(
            k != n or abs(b - t) > 0.0011 or abs(d - w) > 0.0011
            for (b, k, d), (t, n, w) in zip(line, project.song.melody)
        ):
            raise ValueError("edited line failed pitch/timing comparison")
        path.replace(folder / name)
    return dict(file=str(folder / name), notes=len(line), track=2 if fmt == "midi" else 1)
