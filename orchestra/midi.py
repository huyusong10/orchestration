"""Build and validate the single-port General MIDI edition."""

from collections import defaultdict

import mido
import numpy as np
from mido import Message, MetaMessage, MidiFile, MidiTrack

from .instruments import DESKS

division = 960
# A single-port General MIDI reduction retains independent controls for each family.
tracks = [
    ("Flute and piccolo", 73, 53, 95),
    ("Oboe", 68, 72, 93),
    ("Clarinet and bassoon", 71, 60, 96),
    ("French horns", 60, 48, 95),
    ("Trumpets", 56, 71, 89),
    ("Trombones and tuba", 57, 79, 89),
    ("Harp", 46, 41, 99),
    ("Glockenspiel", 9, 62, 80),
    ("Timpani", 47, 57, 101),
    ("Orchestral percussion", None, 64, 93),
    ("Violins I and solo", 48, 45, 109),
    ("Violins II", 48, 51, 95),
    ("Violas", 41, 71, 93),
    ("Cellos", 42, 82, 102),
    ("Double basses", 43, 78, 100),
    ("Plucked and short strings", 45, 65, 88),
]
channel = dict(
    section=10,
    tambourine=9,
    chimes=9,
    triangle=9,
    piccolo=0,
    bassoon=2,
    solo=10,
    snare=9,
    bassdrum=9,
    cymbal=9,
    swell=9,
    susp=9,
    flute=0,
    oboe=1,
    clarinet=2,
    horn=3,
    horns=3,
    trumpet=4,
    trombone=5,
    tuba=5,
    guitar=6,
    harp=6,
    bells=7,
    timpani=8,
    timproll=8,
    violin1=10,
    violin2=11,
    viola=12,
    cello=13,
    bass=14,
    violashort=15,
    vlnshort=15,
    celloshort=15,
)


# Absolute ticks allow a single deterministic ordering for coincident offs and ons.
def ticks(b):
    return round(b * division)


def assemble(name, rows, end):
    tr = MidiTrack([MetaMessage("track_name", name=name, time=0)])
    t = 0
    for tick, priority, msg in sorted(rows, key=lambda x: (x[0], x[1])):
        assert tick >= t
        tr.append(msg.copy(time=tick - t))
        t = tick
    tr.append(MetaMessage("end_of_track", time=max(0, end - t)))
    return tr


def routing(score):
    routes = dict(channel)
    routes.update({name: v[-1] for name, v in DESKS.items()})
    desks = tracks.copy()
    # General MIDI has no dedicated qin or zheng. Keep the two parts on separate channels.
    used = {e.name for e in score.events}
    for name, program, pan in (("guqin", 106, 52), ("guzheng", 107, 76)):
        channel_id = routes[name]
        if name in used and not any(routes.get(n) == channel_id for n in used - {name}):
            desks[channel_id] = (name.title(), program, pan, 99)
    if any(e.name == "piano" for e in score.events):
        free = set(range(16)) - {routes[e.name] for e in score.events if e.name != "piano"} - {9}
        if not free:
            routes.update(vlnshort=11, violashort=12, celloshort=13)
        ch = min(free) if free else 15
        desks[ch] = ("Piano", 0, 64, 100)
        routes["piano"] = ch
    return routes, desks


def write_midi(path, score=None):
    if score is None:
        from scores.concert import score as default

        score = default()
    c = score.clock
    bar_beat = c.bar_beat
    markers = c.markers
    events = score.events
    routes, desks = routing(score)
    seq = MidiFile(type=1, ticks_per_beat=division, charset="utf8")
    conductor = [
        (ticks(bar_beat(bar)), 0, MetaMessage("time_signature", numerator=n, denominator=d))
        for bar, (n, d) in c.meters.items()
    ]
    conductor.extend(
        (ticks(bar_beat(bar)), 0, MetaMessage("key_signature", key=key))
        for bar, key in c.keys.items()
    )
    conductor.append((0, 0, MetaMessage("text", text=score.credit)))
    endbeat = np.interp(c.duration, c.seconds, c.grid)
    beats = c.grid[:-1]
    tempi = c.tempi
    for i, bpm in enumerate(tempi):
        if beats[i] >= endbeat:
            break
        conductor.append((ticks(beats[i]), 1, MetaMessage("set_tempo", tempo=mido.bpm2tempo(bpm))))
    for m, tag in markers.items():
        conductor.append((ticks(bar_beat(m)), 2, MetaMessage("marker", text=tag)))
    seq.tracks.append(assemble(score.title, conductor, ticks(endbeat)))
    notes = defaultdict(lambda: defaultdict(dict))

    def put(ch, at, p, d, v):
        i = ticks(at)
        j = max(i + 10, ticks(at + d))
        velocity = max(5, min(124, int(round(v))))
        if i in notes[ch][p]:
            j0, v0 = notes[ch][p][i]
            j, v0 = max(j, j0), max(velocity, v0)
            velocity = min(125, v0 + 2)
        notes[ch][p][i] = (j, velocity)

    for e in events:
        if score.legacy and e.name == "section":
            continue
        ch = routes[e.name]
        v = 13 + 86 * min(1.24, e.vol) ** 0.65
        if e.role == "theme":
            v += 10
        if e.name == "harp":
            v += 6
        if e.name in ("swell", "timproll"):
            count = round(e.dur * 7)
            for z in range(count):
                k = z / count
                put(
                    ch,
                    e.beat + e.dur * k,
                    51 if ch == 9 else e.key,
                    0.119,
                    v * (0.21 + 0.62 * k) * (0.69 if ch == 9 else 1),
                )
            continue
        hold = e.dur
        if e.style == "spic":
            hold *= 0.68
        if e.style == "marc":
            hold *= 0.85
        if e.name in ("bassdrum", "snare"):
            hold = 0.16
        if e.name in ("susp", "cymbal"):
            hold = 0.55
        put(ch, e.beat, e.key, hold, v)
    for ch, (label, pg, pan, gain) in enumerate(desks):
        if ch not in notes:
            continue
        data = []
        if pg is not None:
            data.append((0, 0, Message("program_change", channel=ch, program=pg)))
        for cc, val in [(7, gain), (10, pan), (91, 39 if ch != 9 else 33)]:
            data.append((0, 1, Message("control_change", channel=ch, control=cc, value=val)))
        for pitch, nl in notes[ch].items():
            starts = sorted(nl)
            for i, start in enumerate(starts):
                finish, vel = nl[start]
                if i + 1 < len(starts):
                    finish = min(finish, starts[i + 1] - (2 if score.legacy else 0))
                if finish <= start:
                    raise ValueError(f"Overlapping MIDI note: {label} / {pitch}")
                data.extend(
                    [
                        (start, 3, Message("note_on", channel=ch, note=pitch, velocity=vel)),
                        (finish, 2, Message("note_off", channel=ch, note=pitch, velocity=0)),
                    ]
                )
        seq.tracks.append(assemble(label, data, ticks(endbeat)))
    seq.save(path)
    verify_midi(path, score)


def verify_midi(path, score=None):
    if score is None:
        from scores.concert import score as default

        score = default()
    c = score.clock
    DURATION, LEAD_IN, markers, bar_time = c.duration, c.lead_in, c.markers, c.bar_time
    seq = MidiFile(path, charset="utf8")
    routes, _ = routing(score)
    expected = {routes[e.name] for e in score.events if not score.legacy or e.name != "section"}
    if seq.type != 1 or len(seq.tracks) != len(expected) + 1:
        raise ValueError("Expected a type 1 conductor track and one track per active channel")
    if abs(seq.length - (DURATION - LEAD_IN)) > 0.03:
        raise ValueError("MIDI length differs from the score")
    active = set()
    total = 0
    elapsed = 0.0
    cues = []
    for msg in seq:
        elapsed += msg.time
        if msg.type == "marker":
            cues.append((msg.text, elapsed))
        if msg.type not in ("note_on", "note_off"):
            continue
        key = (msg.channel, msg.note)
        if msg.type == "note_on" and msg.velocity:
            if key in active:
                raise ValueError(f"Overlapping MIDI note {key} at {elapsed:.3f}s")
            active.add(key)
            total += 1
        elif key not in active:
            raise ValueError(f"Unexpected MIDI note-off {key} at {elapsed:.3f}s")
        else:
            active.remove(key)
    if active or not total:
        raise ValueError("MIDI contains unfinished notes or no notes")
    if len(cues) != len(markers):
        raise ValueError("MIDI cue count differs from the score")
    for (tag, actual), (bar, expected) in zip(cues, markers.items()):
        if tag != expected or abs(actual - (bar_time(bar) - LEAD_IN)) > 0.005:
            raise ValueError(f"Incorrect MIDI cue at bar {bar}")
    print(
        f"MIDI: {len(seq.tracks) - 1} parts, {total} notes, {len(cues)} markers, {seq.length:.3f}s"
    )
