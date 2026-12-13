"""Phrase-level orchestration shared by the concert hall and piano-led styles."""

from bisect import bisect_left
from collections import Counter
from math import pi, sin
from statistics import median

from . import continuity, ensemble
from .instruments import RANGES, group
from .model import Event
from .recital import recital, release_keys
from .styles import KEYBOARD, check_duet, check_piano
from .techniques import nearest, place, voice


def pulse(clock, bar):
    n, d = next(v for b, v in reversed(clock.meters.items()) if b <= bar)
    return 12 / d if d == 8 and n > 3 and n % 3 == 0 else 4 / d


def handoff(line, starts, t, reach):
    """Prefer a breath or the pickup of a tied phrase to a cut inside a run."""
    i = bisect_left(starts, t)
    if not i or i == len(line):
        return i
    lower = bisect_left(starts, t - reach)
    if line[i - 1].beat + line[i - 1].dur > t + 0.1:
        for j in range(lower, i):
            if line[j].dur < reach * 0.75 and (j == lower or line[j - 1].dur >= 1):
                return j
    for j in range(i - 1, max(0, lower - 1), -1):
        last = line[j - 1]
        if line[j].beat - last.beat - last.dur >= 0.35 and starts[i] - t < 0.5:
            return j
    return i


def phrases(song, choices, profile, local, line, keyboard):
    """Choose whole phrases from each section pool, keeping explicit section leads."""
    clock = song.clock
    times = [e.beat for e in line]
    counts = Counter()
    duet = profile.get("phrasing") == "duet"
    last = None
    for section_index, (s, choice) in enumerate(zip(song.sections, choices)):
        row = {**profile["sections"][s.kind], **local.get(s.id, {})}
        if keyboard:
            check_piano(row, s.id)
        if duet:
            check_duet(row, s.id)
        pool = row["leads"]
        count = counts[s.kind]
        counts[s.kind] += 1
        index = pool.index(choice["lead"])
        if len(pool) > 1 and choice["freedom"] > 0:
            index = (index + count) % len(pool)
            if not duet and pool[index] == last:
                index = (index + 1) % len(pool)
        stride = 4 if s.kind in ("chorus", "finale", "coda", "intro") else 2
        if duet and s.kind in ("chorus", "finale", "coda", "quiet"):
            stride = 8
        if keyboard or profile.get("ensemble", {}).get("handoff") == "section":
            stride = s.end - s.first
        locked = "leads" in local.get(s.id, {})
        if section_index:
            locked |= "leads" in local.get(song.sections[section_index - 1].id, {})
        for n, bar in enumerate(range(s.first, s.end, stride)):
            t = clock.bar_beat(bar)
            player = pool[(index + n) % len(pool)]
            if n == 0 and locked:
                start = bisect_left(times, t)
            else:
                reach = min(2.5, (clock.bar_beat(bar + 1) - t) * 0.625)
                start = handoff(line, times, t, reach)
                if (
                    n == 0
                    and s.kind == "verse"
                    and bar > 1
                    and bar == song.sections[0].end
                    and song.sections[0].kind == "intro"
                ):
                    # A descending bass followed by a recurring repeated note is a vocal pickup.
                    left = bisect_left(times, t - reach)
                    stop = bisect_left(times, t)
                    if stop - left >= 4 and len({e.key for e in line[left + 1 : stop]}) == 1:
                        start = left
            yield start, player, s.kind, choice["intensity"]
            last = player


def sing(song, line, cuts, policy, keyboard):
    result = []
    weight = {
        "piano": 0.795,
        "oboe": 1.04,
        "horn": 1.13,
        "trumpet": 0.93,
        "solo": 1.05,
        "flute": 1.1,
        "cellosolo": 1.09,
        "clarinet": 1.08,
    }
    for i, (a, desk, kind, level, *planned) in enumerate(cuts):
        b = cuts[i + 1][0] if i + 1 < len(cuts) else len(line)
        part = line[a:b]
        if not part:
            continue
        keys = [e.key for e in part]
        mid = median(keys)
        shift = planned[0] if planned else 0
        if not planned and policy != "exact" and not (kind == "intro" and desk == "piano"):
            if keyboard:
                target = {"quiet": 76, "finale": 74, "chorus": 72, "verse": 66, "coda": 68}.get(
                    kind, 68
                )
                if (
                    kind in ("quiet", "finale", "chorus")
                    and 54 <= mid <= (66 if kind == "chorus" else 69)
                    and max(keys) <= 79
                ):
                    shift = 12
                elif mid < 58 or mid > 81:
                    shift = round((target - mid) / 12) * 12
            else:
                target = {
                    "guqin": 51 if kind == "intro" else 60,
                    "guzheng": 74 if kind in ("chorus", "finale") else 69,
                    "flute": 78,
                    "horn": 62,
                    "cellosolo": 56,
                    "trumpet": 70,
                    "clarinet": 66,
                    "piano": 76 if kind == "quiet" else 68,
                }.get(desk, 72)
                lo, hi = RANGES[desk]
                shift = min(
                    range(-48, 49, 12),
                    key=lambda x: (
                        abs(mid + x - target)
                        + 0.16 * abs(x)
                        + 8 * sum(not lo <= k + x <= hi for k in keys)
                    ),
                )
        for j, e in enumerate(part):
            bar = song.clock.bar_at(e.beat)
            t = e.beat - song.clock.bar_beat(bar)
            rep = (
                result
                and result[-1].key == e.key + shift
                and abs(result[-1].beat + result[-1].dur - e.beat) < 0.1
            )
            g = 0.952 * level**0.55 * weight.get(desk, 1)
            g *= 0.89 if rep else 1.035 if t % 1 == 0 else 0.982
            g *= 0.89 if e.dur < 0.35 else 1.035 if e.dur >= 1.25 else 1
            g *= 0.988 + 0.061 * sin(pi * j / max(1, len(part) - 1))
            if desk == "piano" and kind == "intro" and min(keys) < 55:
                g *= 0.78 if e.key < 55 and t else 1.07 if not t else 0.91
            if keyboard and kind in ("finale", "chorus"):
                g *= 1.48 if kind == "finale" else 1.305
            result.append(
                e._replace(
                    name=desk,
                    key=e.key + shift,
                    vol=g,
                    style="key" if desk == "piano" else "sing",
                    shape="fall" if rep else e.shape,
                )
            )
    return result


def sustain(song, line, backing, solo):
    """Let an extended coda chord decay until the next pickup or the end."""
    clock = song.clock
    for section in song.sections:
        if section.kind != "coda":
            continue
        for note in line:
            bar = clock.bar_at(note.beat)
            if not section.first <= bar < section.end:
                continue
            start = clock.bar_beat(bar)
            if note.beat - start > 1.01 or note.dur < 1.6 * (clock.bar_beat(bar + 1) - start):
                continue
            stop = min(clock.starts[-1], note.beat + note.dur)
            changes = [h for h in song.harmony if start <= h.start < stop]
            if len({(h.bass, h.pcs) for h in changes}) != 1:
                continue
            h = changes[0]
            hold = stop - note.beat
            root = nearest(h.bass, 33 if solo else 39)
            backing[:] = [e for e in backing if not start <= e.beat < stop]
            for i, k in enumerate(
                (root, root + 12, voice(h.pcs, 56), voice(h.pcs, 65), voice(h.pcs, 71))
            ):
                if k == note.key:
                    continue
                backing.append(
                    Event(
                        "piano",
                        note.beat + i * 0.026,
                        k,
                        hold * 0.9,
                        (0.63 if i == 0 else 0.397) if solo else (0.43 if i == 0 else 0.27),
                        "key",
                        "fall",
                    )
                )
            if not solo:
                for desk, k, g in (
                    ("basses", root, 0.53),
                    ("celli", root + 12, 0.46),
                    ("altos", voice(h.pcs, 57), 0.34),
                    ("seconds", voice(h.pcs, 68), 0.29),
                    ("horn2", voice(h.pcs, 61), 0.24),
                ):
                    if desk != note.name:
                        backing.append(Event(desk, note.beat, k, hold * 0.87, g, "leg", "fall"))
                backing.append(
                    Event("susp", note.beat, 57, 1.95, 0.28, "hit", "plain", "percussion")
                )
                backing.append(
                    Event("bassdrum", note.beat, 36, 1.5, 0.81, "hit", "plain", "percussion")
                )


def perform(song, profile, local, choices, events, policy):
    mode = profile.get("phrasing", "section")
    keyboard = mode in KEYBOARD
    melody = [e for e in events if e.role == "theme"]
    cuts = list(phrases(song, choices, profile, local, melody, keyboard))
    if "ensemble" in profile:
        cuts = ensemble.partition(song, cuts, melody, local)
        cuts = ensemble.fit(song, melody, cuts, profile, local, policy)
    line = sing(song, melody, cuts, policy, keyboard)
    boundaries = [round(line[i].beat, 7) for i, *_ in cuts if i < len(line)]
    if "ensemble" in profile:
        lead = 10 ** (profile["ensemble"]["lead_db"] / 20)
        line = [
            e._replace(
                vol=min(2.5, e.vol * lead * song.material.expression.get(round(e.beat, 7), 1))
            )
            for e in line
        ]
    if mode == "duet":
        from .duet import duet

        backing = duet(song, choices, line, pulse, profile, local)
    elif keyboard:
        # One phrase boundary per section. Both hands and the strings hear the
        # same pickup, including a tied note begun before the written barline.
        entries = [
            min(song.clock.bar_beat(s.first), line[i].beat)
            if i < len(line)
            else song.clock.bar_beat(s.first)
            for s, (i, *_) in zip(song.sections, cuts)
        ]
        backing = recital(song, choices, line, pulse, entries, mode == "concerto")
        sustain(song, line, backing, True)
    else:
        backing = (
            relay(song, profile, choices, events, line)
            if mode == "relay"
            else [e for e in events if e.role != "theme"]
        )
        if mode == "relay":
            continuity.shape_winds(song.clock, line, backing)
        if "ensemble" in profile:
            backing = ensemble.balance(song, line, backing, profile)
        sustain(song, line, backing, False)
    # An exposed melody wins over another strike of the same key.
    unique = {}
    for e in backing + line:
        k = e.name, round(e.beat, 6), e.key
        if k not in unique or e.role == "theme" or unique[k].vol < e.vol:
            unique[k] = e
    ordered = sorted(unique.values(), key=lambda e: e.beat)
    if keyboard:
        keys = release_keys(e for e in ordered if e.name == "piano")
        others = [e for e in ordered if e.name != "piano"]
        ordered = sorted(keys + others, key=lambda e: e.beat) if others else keys
    events[:] = ordered
    return boundaries


def relay(song, profile, choices, events, line):
    """Give the stage ensemble room for soloists, responses and a recurring overture."""
    c = song.clock
    spec = profile["concert"]
    rows = {m: (s, r) for s, r in zip(song.sections, choices) for m in range(s.first, s.end)}
    bars = {m: [] for m in rows}
    occupied = {m: set() for m in rows}
    for e in line:
        bar = c.bar_at(e.beat)
        bars[bar].append(e)
        for m in range(bar, c.bar_at(e.beat + e.dur - 1e-7) + 1):
            occupied[m].add(e.name)
    answer = []
    for e in events:
        if e.role in ("theme", "double"):
            continue
        bar = c.bar_at(e.beat)
        s, _ = rows[bar]
        pos = bar - s.first
        bus = group(e)
        if s.kind == "quiet" or (s.kind == "intro" and pos < 2):
            continue
        if e.name in occupied[bar] or (
            bar < c.bars and e.beat + e.dur > c.bar_beat(bar + 1) and e.name in occupied[bar + 1]
        ):
            continue
        if s.kind in ("verse", "bridge", "intro") and bus in ("bells", "mallets", "heavy"):
            continue
        if s.kind == "intro" and e.name in ("harp", "harp2"):
            continue
        if e.role == "counter" and bus in ("wind", "brass"):
            if len(bars[bar]) > 5 or pos % 4 in (0, 2):
                continue
            e = e._replace(vol=e.vol * 0.68)
        if e.name in ("belltree", "swell") and s.kind not in ("finale", "build", "coda"):
            continue
        if (
            bus == "short"
            and c.tempi[round(e.beat * 4)] > 150
            and abs(e.beat * 2 - round(e.beat * 2)) > 0.1
        ):
            continue
        if s.kind == "intro":
            e = e._replace(vol=e.vol * (0.62 if pos < 4 else 0.84))
        elif bus in ("heavy", "wind", "brass", "strings", "mallets"):
            e = e._replace(vol=e.vol * 0.84)
        answer.append(e)

    def add(name, beat, key, d, g, style, role="accomp", lag=0):
        if g < 0.001 or d <= 0 or not 0 <= beat < c.starts[-1] - 1e-7:
            return
        k = place(key, *RANGES[name])
        answer.append(
            Event(
                name,
                beat,
                k,
                min(d, c.starts[-1] - beat),
                g,
                style,
                "fall" if d < 0.95 else "arc",
                role,
                lag,
            )
        )

    for bar, notes in bars.items():
        s, r = rows[bar]
        pos = bar - s.first
        for j, e in enumerate(notes):
            t, k, d = e.beat, e.key, e.dur
            strong = (t - c.bar_beat(bar)) % pulse(c, bar) < 0.01
            if s.kind == "intro" and e.name == "piano":
                add(
                    "harp",
                    t,
                    k,
                    min(d + 0.33, 1.18),
                    0.49 if strong else 0.35,
                    "pluck",
                    "double",
                    -0.009,
                )
                if j % 2 or not j:
                    add(
                        "harp2",
                        t,
                        k,
                        min(d + 0.54, 1.29),
                        0.38 if strong else 0.29,
                        "pluck",
                        "double",
                        0.012,
                    )
                if strong and k >= 50 and j % 3 == 0:
                    add(
                        "celeste",
                        t,
                        k + 12,
                        0.76,
                        0.159 * spec["brilliance"],
                        "pluck",
                        "double",
                        0.008,
                    )
            if s.kind in ("chorus", "finale", "coda") or (s.kind == "build" and pos >= 2):
                twin = (
                    "firsts"
                    if e.name not in ("firsts", "violin1")
                    else "violin1"
                    if e.name == "firsts"
                    else "firsts"
                )
                if twin not in occupied[bar]:
                    add(
                        twin,
                        t,
                        k + 12 if k < 58 else k,
                        d * 0.96,
                        0.49 * spec["polyphony"],
                        "sing",
                        "double",
                        0.006,
                    )
                if pos % 4 in (0, 2) and 56 <= k < 82:
                    add(
                        "flutes",
                        t,
                        k + 12 if k < 68 else k,
                        d * 0.88,
                        0.299 * spec["brilliance"],
                        "sing",
                        "double",
                        -0.009,
                    )
                if (strong or d >= 1) and e.name != "piano":
                    add(
                        "piano",
                        t,
                        k - 12 if k > 68 else k,
                        min(0.64, d),
                        0.318 if s.kind == "finale" else 0.258,
                        "key",
                        "double",
                        -0.011,
                    )
                if d >= 1 and "viola" not in occupied[bar]:
                    add("viola", t, k - 12, d * 0.91, 0.305, "sing", "double", 0.01)
            if s.kind == "verse" and d < 0.81 and j and notes[j - 1].key == k:
                add(
                    "piano" if pos % 4 < 2 else "harp2",
                    t,
                    k,
                    0.36,
                    0.198,
                    "key" if pos % 4 < 2 else "pluck",
                    "double",
                    -0.007,
                )

    opening = bars[1]
    for h in song.harmony:
        bar = h.bar
        s, r = rows[bar]
        pos = bar - s.first
        p = pulse(c, bar)
        n = h.length / p
        a = h.start
        end = a + h.length
        g = r["intensity"]
        root = nearest(h.bass, 40)
        notes = [e for e in bars[bar] if a <= e.beat < end]

        def put(name, t, k, d, v, style, role="accomp", lag=0):
            if 0 <= t < n - 1e-6:
                add(name, a + t * p, k, d * p, v * g, style, role, lag)

        if abs(end - c.starts[-1]) < 1e-6:
            for i, k in enumerate(
                [root, root + 12, voice(h.pcs, 57), voice(h.pcs, 65), voice(h.pcs, 72)]
            ):
                put("piano", 0.032 * i, k, n - 0.032 * i, 0.326, "key")
                put("harp2", 0.042 * i, k, n - 0.042 * i, 0.32, "pluck")
            continue
        if s.kind == "quiet":
            for j, t in enumerate((0, 1.5, 3) if n >= 3.5 else (0, n * 0.6)):
                if j == 2 and bar == s.end - 1:
                    continue
                v = (0.478, 0.355, 0.399)[j]
                for i, (name, k) in enumerate(
                    (
                        ("celloshort", root + 12),
                        ("violashort", voice(h.pcs, 58)),
                        ("vlnshort", voice(h.pcs, 67)),
                    )
                ):
                    put(name, t, k, 0.38, v * (1 - 0.127 * i), "pizz", lag=0.009 * i)
                put("harp", t, root, 0.91, v * 0.82, "pluck")
                if "piano" not in occupied[bar]:
                    put("piano", t, voice(h.pcs, 56), 0.54, v * 0.69, "key")
            if pos >= 2:
                put("viola", 0, voice(h.pcs, 56), 0.8 * n, 0.226, "air")
                put("harp2", 0.5, voice(h.pcs, 69), 1.1, 0.245, "pluck")
            continue
        if s.kind == "intro":
            put("harp", 0, root, 1.33, 0.48, "pluck")
            put("harp2", 0.48, voice(h.pcs, 70), 1.21, 0.29, "pluck")
            if pos >= 1:
                put("celli", 0, root + 12, n * 0.86, 0.27, "air")
                put("seconds", 0, voice(h.pcs, 66), n * 0.82, 0.20, "air")
            if len(notes) < 4 or pos >= 4:
                for i, k in enumerate(
                    [root, root + 12, voice(h.pcs, 57), voice(h.pcs, 65), voice(h.pcs, 70)]
                ):
                    put(
                        "piano" if i % 2 == 0 else "harp2",
                        i * 0.5,
                        k,
                        0.78,
                        0.26,
                        "key" if i % 2 == 0 else "pluck",
                    )
        elif s.kind in ("verse", "bridge", "build"):
            # Answer the pulse with a low sixth or tenth, then leave the upper line open.
            for j, t in enumerate((0, 1.5, 3) if n >= 3.5 else (0, n * 0.5)):
                put(
                    "piano",
                    t,
                    root if not j else voice(h.pcs, 57),
                    0.62,
                    0.316 if not j else 0.243,
                    "key",
                )
                if j and spec["drive"] > 0.48:
                    put("violashort", t, voice(h.pcs, 55), 0.34, 0.211, "spic")
            if pos == 0 and a == c.bar_beat(bar):
                put("bassdrum", 0, 36, 1.7, 0.77 * spec["drama"], "hit", "percussion")
                put(
                    "timpani",
                    0,
                    nearest(h.bass, 46),
                    0.88,
                    0.6 * spec["drama"],
                    "hit",
                    "percussion",
                )
                put("firsts", 0, voice(h.pcs, 71), 0.97, 0.35, "leg")
        elif s.kind in ("chorus", "finale"):
            if n >= 3.5:
                put("celloshort", 1.5, root + 12, 0.34, 0.53 * spec["drive"], "spic")
                put("bassdrum", 2.5, 36, 0.85, 0.64 * spec["drive"], "hit", "percussion")
            for t in (1, 3):
                put("snare", t, 38, 0.55, 0.236 * spec["drive"], "hit", "percussion")
        elif s.kind == "coda" and opening and pos < 4:
            # Recall the first bar's attacks with the current harmony, never quote another song.
            for j, e in enumerate(opening[:8]):
                k = voice(h.pcs, place(e.key, 44, 74))
                t = (e.beat - c.starts[0]) / c.starts[1] * n
                put("piano", t, k, 0.69, 0.364, "key")
                put("harp2" if j % 2 else "harp", t, k, 0.84, 0.258, "pluck")
        if n >= 2 and pos % 2 and (not notes or notes[-1].beat <= end - 1.5 * p):
            player = next(
                (x for x in ("oboe", "clarinet", "flute") if x not in occupied[bar]), None
            )
            if player:
                tones = h.tones(61, 81)
                for j, k in enumerate(tones[-3:][:: 1 if pos % 4 == 1 else -1]):
                    put(
                        player, n - 1.5 + j * 0.5, k, 0.46, 0.385 * spec["color"], "sing", "counter"
                    )
                    put("piano", n - 1.5 + j * 0.5, k - 12, 0.46, 0.227, "key", "counter", 0.009)
    return answer
