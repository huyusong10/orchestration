"""Fit entire phrases before writing supporting parts. Audit again after project edits."""

from bisect import bisect_left, bisect_right
from collections import Counter
from statistics import median

from . import continuity
from .data import fields, number
from .instruments import FIXED, RANGES, group
from .model import Event
from .techniques import place

PARAMS = "register handoff density answers clearance motifs lead_db"


def validate(rule):
    fields(rule, PARAMS, "fallback", where="ensemble")
    if rule.get("fallback") not in (None, "section", "piano"):
        raise ValueError("ensemble.fallback: invalid desk")
    if rule["register"] not in ("source", "phrase") or rule["handoff"] not in ("phrase", "section"):
        raise ValueError("ensemble: invalid register or handoff policy")
    if rule["answers"] not in ("space", "off", "open") or type(rule["motifs"]) is not bool:
        raise ValueError("ensemble: invalid answers or motifs")
    number(rule["clearance"], 0, 12, "ensemble.clearance")
    number(rule["density"], 0, 1, "ensemble.density")
    number(rule["lead_db"], -6, 6, "ensemble.lead_db")


def partition(song, proposals, line, local):
    """Snap a proposed transfer to a notated breath, including pickups before a barline."""
    times = [e.beat for e in line]
    starts = [bisect_left(times, t - 1e-7) for t in song.material.phrases]
    locks = set()
    for s in song.sections:
        if "leads" in local.get(s.id, {}):
            locks.update(bisect_left(times, song.clock.bar_beat(b)) for b in (s.first, s.end))
    if starts and any(i < len(line) and i not in starts for i in locks):
        raise ValueError("explicit lead boundary cuts a written phrase")
    cuts = {}
    for i, *rest in proposals:
        if i >= len(times):
            continue
        if starts and i not in starts:
            # A short phrase just before the section often begins on its pickup.
            pos = bisect_left(starts, i)
            if pos and times[i] - times[starts[pos - 1]] <= 2.51 and starts[pos - 1] not in cuts:
                i = starts[pos - 1]
            elif pos < len(starts) and times[starts[pos]] - times[i] <= 4.01:
                i = starts[pos]
            else:
                continue
        cuts[i] = rest
    return [(i, *cuts[i]) for i in sorted(cuts)]


def fit(song, line, cuts, profile, local, policy):
    """Minimize register movement across complete lines, with no note-by-note folding."""
    rule = profile["ensemble"]
    fixed = policy == "exact" or rule["register"] == "source"
    paths = {0: (0, [])}
    for n, (i, preferred, kind, level) in enumerate(cuts):
        j = cuts[n + 1][0] if n + 1 < len(cuts) else len(line)
        keys = [e.key for e in line[i:j]]
        section = next(
            s for s in song.sections if s.first <= song.clock.bar_at(line[i].beat) < s.end
        )
        pool = local.get(section.id, {}).get("leads", profile["sections"][kind]["leads"])
        pool = list(dict.fromkeys([preferred, *pool]))
        if len(pool) > 1 and rule.get("fallback") and "leads" not in local.get(section.id, {}):
            pool.append(rule["fallback"])
        # Preserve a high, exposed piano line in a soft passage when transposition is allowed.
        target = (
            12
            if (kind == "quiet" and preferred == "piano" and median(keys) < 70 and not fixed)
            else 0
        )
        gap = line[i].beat - line[i - 1].beat - line[i - 1].dur if i else 0
        options = {}
        shifts = [0] if fixed else range(-96, 97, 12)
        if target and profile.get("phrasing") == "relay":
            lo, hi = RANGES[preferred]
            if lo <= min(keys) + target and max(keys) + target <= hi:
                shifts = [target]
        for shift in shifts:
            playable = [
                a
                for a in pool
                if RANGES[a][0] <= min(keys) + shift and max(keys) + shift <= RANGES[a][1]
            ]
            if not playable:
                continue
            desk = playable[0]
            local_cost = abs(shift - target) / 12 * (10 if target else 6) + (desk != preferred) * 2

            def cost(previous):
                if not n:
                    return 0
                change = abs(previous - shift) / 12
                base = paths[previous][0] + change * (0.8 if gap >= 0.35 or target else 4)
                if profile.get("phrasing") == "relay":
                    base += continuity.register_cost(
                        keys[0] - line[i - 1].key, shift - previous, gap
                    )
                return base

            prev = min(paths, key=cost)
            options[shift] = (
                cost(prev) + local_cost,
                paths[prev][1] + [(i, desk, kind, level, shift)],
            )
        if not options:
            raise ValueError(
                f"bar {song.clock.bar_at(line[i].beat)}: no whole-phrase register in {pool} for {min(keys)}..{max(keys)}"
            )
        paths = options
    return min(paths.values(), key=lambda p: p[0])[1]


def inspect(song, events, boundaries=(), rule=None, policy="octave"):
    """Only changes to a protected line are errors. Other observations locate review points."""
    line = [e for e in events if e.role == "theme"]
    starts = set(song.material.phrases or boundaries)
    offsets = [e.key - k for e, (_, k, _) in zip(line, song.melody)]
    turns = []
    jumps = []
    reverse = []
    splits = []
    for i, (a, b) in enumerate(zip(line, line[1:]), 1):
        t = round(b.beat, 7)
        if a.name != b.name:
            turns.append(t)
        if i < len(offsets) and offsets[i] != offsets[i - 1]:
            jumps.append(t)
            if (b.key - a.key) * (song.melody[i][1] - song.melody[i - 1][1]) < 0:
                reverse.append(t)
        if (turns and turns[-1] == t or jumps and jumps[-1] == t) and t not in starts:
            splits.append(t)
    if policy != "free" and rule:
        if rule["register"] == "source" and any(offsets):
            raise ValueError("melody: source register required")
        if splits:
            raise ValueError(f"melody: handoff or octave change inside phrase at beat {splits[0]}")
    onsets = [e.beat for e in line]
    competing = set()
    for e in events:
        if e.role not in ("counter", "accomp") or e.name in FIXED:
            continue
        j = bisect_right(onsets, e.beat) - 1
        if j >= 0 and line[j].beat + line[j].dur > e.beat and abs(e.key - line[j].key) <= 2:
            competing.add(round(e.beat, 4))
    ev = song.material.evidence

    def uncertain(label, beats):
        return [
            round(float(song.clock.beat_time(b) - song.clock.lead_in + ev["offset"]), 3)
            for b, conf in zip(beats, ev.get(label, []))
            if conf is not None and conf < 0.55
        ]

    return dict(
        phrase_starts=sorted(starts),
        handoffs=turns,
        wind_handoffs=continuity.handoffs(song, line),
        interval_changes=jumps,
        reversals=reverse,
        mid_phrase_changes=splits if starts else None,
        rest_fraction=round(1 - sum(e.dur for e in line) / song.clock.starts[-1], 4),
        competing_attacks=sorted(competing),
        checked_repeats=len(song.material.repeats),
        uncertain_notes_s=uncertain("notes", (t for t, k, d in song.melody)),
        uncertain_chords_s=uncertain("chords", (h.start for h in song.harmony)),
    )


def parts(song, relay):
    """Carry the actual rhythm and pitches of each authored figure over to the new players."""
    for part in song.material.voices.values():
        role = part["role"]
        for t, k, d, g in part["notes"]:
            if role == "bass":
                desk = "basses" if k <= 55 else "celli"
                art = "leg" if d >= 0.9 else "pizz"
                if art == "pizz" and k >= 36:
                    desk = "celloshort"
                else:
                    art = "leg"
            elif role == "inner":
                desk = "altos" if 48 <= k <= 83 else "celli" if k < 48 else "seconds"
                art = "air"
            elif role == "reply":
                desk = "celeste" if k >= 78 and relay else "flute" if k >= 60 else "clarinet"
                art = "pluck" if desk == "celeste" else "sing"
            elif role == "motif" and relay:
                desk, art = "piano", "key"
            else:
                desk, art = ("harp2" if relay and k >= 60 else "harp"), "pluck"
            yield (
                role,
                Event(
                    desk,
                    t,
                    place(k, *RANGES[desk]),
                    d,
                    g * (0.58 if role in ("motif", "bass") else 0.44),
                    "key" if desk == "piano" else art,
                    "fall" if d < 1 else "arc",
                    "counter" if role == "reply" else "accomp",
                ),
            )


def balance(song, line, backing, profile):
    """Choose coherent desks per phrase. Reserve space for figures, then secondary material."""
    rule = profile["ensemble"]
    clock = song.clock
    times = [e.beat for e in line]

    def active(t, d):
        j = max(0, bisect_right(times, t) - 1)
        while j < len(line) and line[j].beat < t + d - 1e-6:
            if line[j].beat + line[j].dur > t + 1e-6:
                yield line[j]
            j += 1

    def before_entry(e):
        j = bisect_right(times, e.beat + 0.001)
        prev = line[j - 1] if j else None
        if j < len(times) and times[j] - e.beat < 0.32:
            return False
        return (
            not prev
            or e.beat >= prev.beat + prev.dur - 1e-6
            or (e.beat - prev.beat >= 0.47 and prev.dur >= 1.10)
        )

    relay = profile.get("phrasing") == "relay"
    groups = {m: [] for m in range(1, clock.bars + 1)}
    featured = {m: set() for m in groups}
    answer = []
    if rule["motifs"]:
        for role, e in parts(song, relay):
            featured[clock.bar_at(e.beat)].add(role)
            if any(a.key == e.key and abs(a.beat - e.beat) < 0.01 for a in active(e.beat, e.dur)):
                continue
            answer.append(e)
    for e in backing:
        groups[clock.bar_at(e.beat)].append(e)
    density = rule["density"]
    for section in song.sections:
        kind = section.kind
        forte = kind in ("chorus", "finale")
        for m in range(section.first, section.end):
            a, b = clock.starts[m - 1 : m + 1]
            bar = list(active(a, b - a))
            busy = sum(e.beat >= a for e in bar) / (b - a)
            energy = {
                "intro": 0.24,
                "quiet": 0.09,
                "verse": 0.34,
                "build": 0.65,
                "bridge": 0.46,
                "chorus": 0.83,
                "finale": 1,
                "coda": 0.51,
            }[kind]
            if kind == "build":
                energy *= 0.7 + 0.52 * (m - section.first + 1) / (section.end - section.first)
            if not bar or busy > 1.95:
                energy *= 0.84
            if kind == "intro" and m == section.first:
                energy = 0
            # Use the source figures instead of stacking a second automatic ostinato.
            known = featured[m]
            budget = round((3 + energy * (17 if relay else 14)) * density)
            if known:
                budget = max(0, budget - (2 if "pattern" in known else 1))
            if kind == "quiet" and m == section.first:
                budget = 0
            if kind == "intro" and m == 1 and relay:
                budget = max(2, budget)
            desks = set()
            doubles = Counter()
            hits = Counter()
            # Alternate which family supplies motion every two bars, keeping a stable bass.
            family = ("short", "harp")[(m - section.first) // 2 % 2]
            priority = [
                "bass",
                "cello",
                "strings",
                family,
                "harp",
                "short",
                "drums",
                "timp",
                "brass",
                "wind",
                "snare",
                "metal",
                "lowwind",
                "piano",
                "heavy",
                "mallets",
                "bells",
            ]

            def rank(e):
                bus = group(e)
                if kind == "intro" and e.name in ("harp", "harp2"):
                    return (0, 0)
                if e.role == "double":
                    return (1 if forte else 6, -e.vol)
                if e.role == "counter":
                    return (5, -e.vol)
                return (priority.index(bus) + 2 if bus in priority else 18, -e.vol)

            allowed = {}
            for e in groups[m]:
                if group(e) == "choir":
                    answer.append(e)
                    continue
                if e.name in FIXED and density < 0.5 and (kind != "finale" or e.beat > a + 0.05):
                    continue
                if "bass" in known and group(e) == "bass":
                    continue
                if (
                    known.intersection(("pattern", "motif"))
                    and group(e) in ("harp", "piano", "short")
                    and e.role == "accomp"
                ):
                    continue
                if e.role == "counter" and (
                    rule["answers"] == "off" or (rule["answers"] == "space" and not before_entry(e))
                ):
                    continue
                if e.role == "double":
                    if not forte and kind not in ("intro", "build", "coda"):
                        continue
                    if density < 0.5 and kind != "intro" and e.dur < 0.84:
                        continue
                if e.name not in FIXED and e.role != "percussion":
                    overlap = list(active(e.beat, e.dur))
                    if any(u.name == e.name for u in overlap):
                        continue
                    if e.role != "double" and any(
                        abs(e.key - u.key) < rule["clearance"] for u in overlap
                    ):
                        continue
                    if e.role == "counter" and any(abs(e.key - u.key) < 7 for u in overlap):
                        continue
                allowed.setdefault(e.name, []).append(e)
            # Grant a desk for a whole bar to avoid random note holes in a pattern.
            for name, seq in sorted(
                allowed.items(), key=lambda pair: min(rank(e) for e in pair[1])
            ):
                if len(desks) >= budget:
                    break
                for e in seq:
                    bus = group(e)
                    t = round(e.beat, 3)
                    if e.role == "double":
                        if doubles[t] >= (2 if kind in ("intro", "finale") else 1):
                            continue
                        doubles[t] += 1
                    if bus in ("metal", "timp", "drums", "snare") and (
                        energy < 0.5 or hits[t] >= (2 if forte else 1)
                    ):
                        continue
                    if bus in ("metal", "timp", "drums", "snare"):
                        hits[t] += 1
                    if bus in ("short", "harp", "piano") and e.role == "accomp":
                        if density < 0.54 and abs(2 * t - round(2 * t)) > 0.05 and (b - a) % 1.5:
                            continue
                        if busy > 1.6 and t % 1 and e.key >= 68:
                            continue
                    desks.add(name)
                    weight = (
                        0.8
                        if e.role == "double"
                        else 0.75
                        if bus in ("short", "drums", "heavy", "timp", "brass")
                        else 0.87
                    )
                    if not bar:
                        weight *= 1.18
                    answer.append(e._replace(vol=e.vol * weight))
    return answer
