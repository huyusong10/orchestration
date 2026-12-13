"""Voice leading and breathing room at concert solo entrances."""

from bisect import bisect_left, bisect_right

from .instruments import FIXED, assign


def wind(name):
    return assign[name][-1] in ("wind", "lowwind", "brass", "heavy")


def wind_change(a, b):
    return a.name != b.name and (wind(a.name) or wind(b.name))


def register_cost(interval, added, gap):
    """Charge only for jumps introduced by orchestration, never for the composer's leap."""
    if not added:
        return 0
    sounding = interval + added
    penalty = max(0, abs(sounding) - abs(interval))
    penalty += 2 * max(0, abs(sounding) - 9)
    if interval * sounding < 0:
        penalty += 16
    return (penalty + abs(added) / 4) * (0.34 if gap >= 1.5 else 1)


def shape_winds(clock, line, backing):
    """Taper the outgoing breath. Let a new soloist grow in before brighter replies."""
    starts = [e.beat for e in line]
    turns = []
    gains = [1.0] * len(line)
    for i, (a, b) in enumerate(zip(line, line[1:])):
        if not wind_change(a, b):
            continue
        turns.append(b.beat)
        if wind(a.name):
            gains[i] *= 0.86
        if wind(b.name):
            gains[i + 1] *= 0.8 if b.dur < 1.2 else 0.89
            if i + 2 < len(line) and line[i + 2].name == b.name:
                gains[i + 2] *= 0.94
    if not turns:
        return
    line[:] = [e._replace(vol=e.vol * g) if g != 1 else e for e, g in zip(line, gains)]
    result = []
    for e in backing:
        i = max(0, bisect_right(starts, e.beat) - 1)
        lead = line[i]
        if (
            e.role in ("counter", "accomp")
            and e.name not in FIXED
            and wind(lead.name)
            and lead.beat <= e.beat < lead.beat + lead.dur
            and abs(lead.key - e.key) <= 2
        ):
            # Keep the rhythm of a figure, but let the solo speak above it.
            e = e._replace(vol=e.vol * 0.55)
        if not wind(e.name):
            result.append(e)
            continue
        stop = e.beat + e.dur
        # A solo player cannot simultaneously perform a background line.
        for lead in line[i : bisect_left(starts, stop)]:
            if lead.name == e.name and lead.beat + lead.dur > e.beat + 1e-6:
                stop = min(stop, lead.beat)
        if stop < e.beat + e.dur - 1e-6:
            if stop - e.beat < 0.24:
                continue
            e = e._replace(dur=stop - e.beat - 0.05)
        if e.role in ("counter", "double", "accomp"):
            j = bisect_left(turns, e.beat)
            dt = min(
                abs(clock.beat_time(t) - clock.beat_time(e.beat))
                for t in turns[max(0, j - 1) : j + 1]
            )
            if dt < 0.46:
                depth = {"counter": 0.6, "double": 0.34, "accomp": 0.21}[e.role]
                e = e._replace(vol=e.vol * (1 - depth * (1 - dt / 0.46)))
        result.append(e)
    backing[:] = result


def handoffs(song, line):
    """Review actual sounding intervals after scripts, including explicit octave decisions."""
    result = []
    for i, (a, b) in enumerate(zip(line, line[1:])):
        if not wind_change(a, b):
            continue
        source = (
            song.melody[i + 1][1] - song.melody[i][1] if len(line) == len(song.melody) else None
        )
        result.append(
            dict(
                at_s=round(float(song.clock.beat_time(b.beat)), 3),
                outgoing=a.name,
                incoming=b.name,
                interval=b.key - a.key,
                source_interval=source,
                rest_beats=round(b.beat - a.beat - a.dur, 4),
            )
        )
    return result
