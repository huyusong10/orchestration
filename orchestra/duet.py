"""Two Chinese zithers. The principal line stays intact while the players trade registers."""

from bisect import bisect_left
from collections import Counter
from math import ceil, pi, sin

from .instruments import RANGES
from .model import Event
from .techniques import nearest, voice

Q, Z = "guqin", "guzheng"


def articulate(song, line, rows, pulse):
    """Use the incoming phrase for pickups, and interlock the bass and reply of a prelude."""
    c = song.clock
    for i, e in enumerate(line):
        bar = c.bar_at(e.beat)
        s, _, repeat, upcoming = rows[bar]
        t = e.beat - c.bar_beat(bar)
        k = s.kind
        name = e.name
        loud = k in ("chorus", "finale")
        before = (
            bar == s.end - 1
            and upcoming in ("chorus", "finale")
            and t >= 0.3 * (c.starts[bar] - c.starts[bar - 1])
        )
        prev = line[i - 1] if i else None
        previous = (
            prev is not None and prev.name == name and abs(prev.beat + prev.dur - e.beat) < 0.12
        )
        same = previous and prev.key == e.key
        seconds = c.beat_time(e.beat + e.dur) - c.beat_time(e.beat)
        strength = e.vol
        art = "sing"
        pickup = bar == s.end - 1 and upcoming == "verse" and e.beat >= c.starts[bar] - 2.5
        if k == "intro" and not repeat and not pickup:
            art = "pluck" if (t / pulse(c, bar)) % 1 == 0 else "harmonic" if i % 8 == 3 else "sing"
            strength *= (0.711 if name == Z else 0.566) if t else 0.863
            if bar == s.first and name == Q and t == 0:
                strength *= 1.17
        elif k == "coda" and seconds >= 0.54:
            art = "pluck" if seconds > 2.3 else "sing"
            strength *= 0.875 if not repeat else 0.958
        elif (
            name == Z
            and seconds >= 0.74
            and (loud or before or k == "build" or k == "bridge" and repeat)
        ):
            art = "trem"
        elif (
            not same
            and seconds >= 0.405
            and previous
            and 1 <= e.key - prev.key <= 4
            and not loud
            and not before
            and i % 3
        ):
            art = "slide"
        if loud or before:
            strength *= 1.16 if k == "finale" else 1.09
        elif k == "quiet":
            strength *= 0.713 if bar < s.end - 2 else 0.887
            if previous and seconds > 0.43 and 1 <= e.key - prev.key <= 5:
                art = "slide"
        elif k == "verse" and not repeat:
            strength *= 0.955
        if same:
            strength *= (1.077, 0.871, 0.821, 1.09)[i % 4]
        line[i] = e._replace(name=name, style=art, vol=strength)


def duet(song, choices, line, pulse, profile, local):
    c = song.clock
    counts = Counter()
    rows = {}
    shared = set()
    for i, (s, row) in enumerate(zip(song.sections, choices)):
        upcoming = song.sections[i + 1].kind if i + 1 < len(song.sections) else None
        if len(local.get(s.id, {}).get("leads", profile["sections"][s.kind]["leads"])) == 2:
            shared.add(s.id)
        for bar in range(s.first, s.end):
            rows[bar] = (s, row, counts[s.kind], upcoming)
        counts[s.kind] += 1
    articulate(song, line, rows, pulse)
    spec = profile.get("ensemble", {})
    density = spec.get("density", 0.6)
    times = [e.beat for e in line]
    result = []
    for index, h in enumerate(song.harmony):
        s, row, repeat, upcoming = rows[h.bar]
        kind = s.kind
        pos = h.bar - s.first
        last = h.bar == s.end - 1
        gain = row["intensity"] * (0.992 + 0.048 * sin(pi * (pos % 4) / 3) - 0.026 * (pos % 2))
        p = pulse(c, h.bar)
        a = h.start
        n = h.length / p
        end = a + h.length
        first = bisect_left(times, a)
        if first and line[first - 1].beat + line[first - 1].dur > a + 0.12:
            first -= 1
        phrase = line[first : bisect_left(times, end)]
        solo = phrase[0].name if phrase else row["lead"]
        other = Q if solo == Z else Z
        distance = pos / max(1, s.end - s.first - 1)
        root = nearest(h.bass, 43)
        fifth = voice(h.pcs, root + 7)
        third = voice(h.pcs, root + 16)
        mid = voice(h.pcs, 58)
        high = voice(h.pcs, 71)
        variant = (pos + repeat + row["variant"]) % 4
        cadence = abs(end - c.starts[-1]) < 1e-6
        fast = c.tempi[round(a * 4)] / p > 151
        lift = (
            last
            and upcoming in ("chorus", "finale")
            and kind in ("build", "quiet", "bridge")
            and abs(end - c.starts[h.bar]) < 0.00001
        )

        def put(player, t, key, d, v, art="pluck", role="accomp", lag=0):
            if not 0 <= t < n - 1e-6 or not RANGES[player][0] <= key <= RANGES[player][1]:
                return
            beat = a + t * p
            stop = min(end, beat + d * p)
            if role == "counter" and spec.get("answers") == "off":
                return
            if role == "counter" and art == "slide":
                art = "sing"
            if (
                role == "counter"
                and spec.get("answers") == "space"
                and any(beat - 0.29 * p < note.beat < beat + 0.18 * p for note in phrase)
            ):
                return
            if not cadence and end < c.starts[-1] and key % 12 not in song.harmony[index + 1].pcs:
                stop = min(stop, end - 0.18 * p)
            if role != "double":
                v *= 0.88 if role == "accomp" else 0.73
                if art == "pluck" and key >= 60:
                    v *= 0.87
            elif any(
                e.style in ("slide", "trem") and e.beat <= beat < e.beat + e.dur for e in phrase
            ):
                return
            # Keep sustained voices clear of a same-string attack or adjacent semitone.
            for e in phrase:
                if e.beat >= stop or e.beat + e.dur <= beat + 1e-6:
                    continue
                if (
                    abs(e.key - key) < spec.get("clearance", 3)
                    or abs(e.key - key) % 12 in (1, 11)
                    and role != "double"
                    or e.name == player
                    and abs(e.beat - beat) < 0.04
                    and role == "counter"
                ):
                    stop = min(stop, e.beat)
            if stop - beat > 0.048:
                result.append(
                    Event(player, beat, key, stop - beat, v * gain, art, "fall", role, lag)
                )

        def fan(t, width, lo, hi, level, reverse=False):
            # Use only the local harmony in a rapid sweep.
            palette = set(h.pcs)
            pitches = [j for j in range(lo, hi + 1) if j % 12 in palette]
            if reverse:
                pitches.reverse()
            size = min(len(pitches), max(3, round(width * p * 7)))
            for j in range(size):
                u = j / max(1, size - 1)
                key = pitches[round(u * (len(pitches) - 1))]
                put(
                    Z,
                    t + width * (0.8 * u + 0.155 * u * u),
                    key,
                    0.72,
                    level * (0.63 + 0.43 * u),
                    "pluck",
                    "counter",
                )

        def answer(level):
            # Echo the last interval in the widest space left by a singer.
            starts = [(e.beat - a) / p for e in phrase if e.beat >= a]
            left, right = max(zip([0, *starts], [*starts, n]), key=lambda ab: ab[1] - ab[0])
            left += 0.43 if left in starts else 0.12
            if right - left < 0.59:
                return
            heard = [e for e in phrase if e.beat <= a + left * p]
            target = 70 if other == Z else 56
            if len(heard) >= 2:
                contour = heard[-2].key - heard[-1].key
            else:
                contour = 3 if variant % 2 else -4
            notes = [voice(h.pcs, target + max(-6, min(6, contour))), voice(h.pcs, target)]
            if notes[0] == notes[1]:
                notes[0] = voice(h.pcs, target + (5 if variant % 2 else -5))
            step = min(0.5, (right - left) / 2)
            for j, key in enumerate(notes):
                put(
                    other,
                    right - step * (2 - j),
                    key,
                    step * 1.24,
                    level * (1 - 0.18 * j),
                    "slide" if not j else "pluck",
                    "counter",
                    0.012,
                )

        # Ring once on a held coda chord. A new harmony or a new phrase may still speak.
        sustained = (
            kind == "coda"
            and phrase
            and phrase[0].beat <= a
            and phrase[0].dur >= 1.6 * (c.starts[h.bar] - c.starts[h.bar - 1])
        )
        if cadence or sustained:
            if index and phrase and phrase[0].beat < a:
                prev = song.harmony[index - 1]
                if (prev.bass, prev.pcs) == (h.bass, h.pcs):
                    continue
            for j, key in enumerate(
                dict.fromkeys([root, fifth, root + 12, mid, high, voice(h.pcs, 79)])
            ):
                t = 0.064 * j if j < 4 else (0.22 + 0.17 * (j - 4)) * n
                put(
                    Q if j < 2 else Z,
                    t,
                    key,
                    n,
                    0.6 if not j else 0.327,
                    "pluck" if j < 4 else "harmonic",
                )
            continue

        if lift:
            # Breathe, begin the pickup, then sweep through the last part of the dominant.
            put(Q, 0, root, 1.22, 0.54)
            put(Q, 0, mid, 0.98, 0.22, "harmonic", lag=0.021)
            if n >= 1.25:
                put(Q, n * 0.5, fifth, 0.41, 0.31, "mute")
                width = min(1.1, n * 0.44)
                fan(n - width, width, 43, 82, 0.345 if kind == "quiet" else 0.28)
            continue

        if kind == "quiet":
            # Leave a complete phrase to the qin, without a zheng pad behind it.
            if pos % 2 == 0 or pos >= 4:
                put(Q, 0, root, min(1.84, n), 0.413, lag=-0.013)
            if pos % 4 == 3:
                put(Q, n * 0.68, voice(h.pcs, 72), 0.89, 0.234, "harmonic", "counter", 0.011)
            continue

        if kind == "intro" and not repeat:
            if s.id in shared:
                for note in phrase:
                    if note.name == Q and (note.beat - a) % p > 0.4 * p and note.key >= 52:
                        put(
                            Z,
                            (note.beat - a) / p,
                            note.key + 12,
                            0.65,
                            0.243,
                            "harmonic",
                            "double",
                            0.013,
                        )
            if pos == 0 or pos >= 2:
                put(Q, 0, root, n * 0.73, 0.396, lag=-0.018)
            if pos % 2 == 1:
                put(Z, 0, voice(h.pcs, 78), n * 0.63, 0.377, "harmonic", "counter", 0.023)
            if last and n >= 2:
                fan(0.02, n * 0.36, 55, 79, 0.206, True)
            elif not phrase:
                for j in range(1, ceil(n * 2)):
                    put(Z if j % 2 else Q, j / 2, [root, mid, root + 12, high][j % 4], 0.74, 0.254)
            continue

        if kind in ("intro", "verse", "build", "bridge"):
            moving = kind == "build" or kind == "bridge" and repeat
            if kind == "verse" and pos == 0 and a == c.bar_beat(h.bar):
                # A single, brief open chord when the vocal line first arrives.
                for j, k in enumerate([root, fifth, third, high, voice(h.pcs, 79)]):
                    put(
                        Q if j < 2 else Z,
                        0,
                        k,
                        n * 0.46,
                        0.643 if not j else 0.321,
                        "pluck" if j < 4 else "harmonic",
                        lag=(j - 1) * 0.013,
                    )
            if kind == "verse" and repeat and variant == 2:
                fan(max(0, n - 0.77), min(n, 0.735), 55, 80, 0.198, True)
            if moving:
                gain *= 0.84 + 0.246 * distance
            if (last and upcoming == "quiet") or (
                h.bar == s.end - 2 and upcoming == "chorus" and moving
            ):
                if last and a > c.starts[h.bar] - 2.5:
                    continue
                put(Q, 0, root, min(n, 1.46), 0.467, lag=-0.012)
                if not last:
                    put(Z, 0.055, high, 0.92, 0.302, "harmonic")
                continue
            # A low open string followed by syncopated touches. Reverse direction on return.
            put(Q, 0, root, min(n, 2.09), 0.569 if moving else 0.455, lag=-0.012)
            if moving or repeat or pos % 4 == 0:
                put(Z, 0.028, root + 12, 1.17, 0.302)
            if kind == "intro":
                fan(0.05, min(n, 0.87), 54, 79, 0.277, True)
            pattern = (
                [fifth, third, mid, root + 12],
                [third, mid, root + 12, fifth],
                [root + 12, fifth, third, mid],
                [mid, third, fifth, root + 12],
            )[variant]
            div = 3 if p == 1.5 else 2
            for j in range(1, ceil(n * div)):
                u = j / div
                if not moving and (j + variant) % 3 != 1 and (not repeat or j % 2 == 0):
                    continue
                if moving and j % div == 0 and distance < 0.41:
                    continue
                key = pattern[(j - 1) % 4]
                put(
                    Z if j % 4 != 3 else Q,
                    u,
                    key,
                    1.36 / div,
                    0.241 if moving else 0.206,
                    "pluck" if j % 4 != 3 else "mute",
                    lag=0.004,
                )
            if moving and n >= 1.95 and (pos % 2 or density > 0.7):
                put(Q, n * 0.5, root if pos % 2 else fifth, 0.52, 0.407, "mute")
                if distance > 0.56 and not fast and not phrase:
                    for j, key in enumerate(h.tones(50, 76)[-4:]):
                        put(Z, n - 1 + j / 4, key, 0.48, 0.21 + 0.027 * j, "pluck", "counter")
            if kind == "bridge" and repeat:
                # Short, delayed imitation in the other register.
                for e in phrase[:3]:
                    t = (e.beat - a) / p + 0.5
                    put(
                        other,
                        t,
                        nearest(e.key % 12, 54 if other == Q else 73),
                        min(0.5, e.dur / p),
                        0.364,
                        "pluck",
                        "counter",
                    )
            elif pos % 2 or not phrase:
                answer(0.34 if moving else 0.295)
            elif not moving:
                put(
                    other,
                    n * 0.72,
                    voice(h.pcs, 74 if other == Z else 65),
                    n * 0.28,
                    0.254,
                    "harmonic",
                    "counter",
                )
            continue

        final = kind == "finale"
        coda = kind == "coda"
        full = final or repeat >= 2 and not coda
        if coda:
            gain *= 1.03 - 0.48 * distance
        else:
            gain *= 1.065 if final else 0.961 + 0.028 * min(repeat, 3)
        # Opening eighth notes return underneath the final lyric, then recede.
        if coda and pos < 4:
            put(Q, 0, root, n * 0.67, 0.56, lag=-0.016)
            for j in range(ceil(n * 2)):
                key = root + 12 if j % 2 == 0 else voice(h.pcs, 58 if j % 4 == 1 else 63)
                put(Q if j % 2 == 0 else Z, j * 0.5, key, 0.78, 0.394 if j % 2 == 0 else 0.29)
            if not pos % 2:
                fan(0, min(n, 0.74), 67, 87, 0.286, True)
                put(Z, n * 0.48, voice(h.pcs, 81), 0.96, 0.345, "harmonic", "counter")
            continue
        put(Q, 0, root, 1.97, 0.741 if not coda else 0.52, lag=-0.013)
        if final or pos % 4 == 0:
            put(Z, 0, root + 12, 1.17, 0.413, lag=-0.004)
        if not phrase or pos % 2 == 1:
            put(Z, 0, third, 0.92, 0.295, lag=0.014)
        if n > 1.5 and not coda:
            put(Q, n * 0.5, root if variant % 2 else fifth, 1.22, 0.516)
            for u in (1.5, 3.5) if final else (3.5,):
                put(Q, u, fifth if u < 2 else root + 12, 0.26, 0.314, "mute", lag=0.006)
        if coda and pos >= 4:
            if pos % 2 == 0:
                answer(0.337)
            put(Q, n * 0.5, mid, 1.14, 0.328, "slide", "counter")
            put(Z, 0.15, voice(h.pcs, 79), n * 0.56, 0.334, "harmonic")
            if last and abs(end - c.starts[h.bar]) < 1e-6:
                fan(n * 0.54, n * 0.44, 53, 78, 0.203, True)
            continue
        # On the second statement a separate voice descends through the harmony.
        # It follows the contour of each chord, not the rhythm of the principal line.
        answering = kind == "chorus" and repeat >= 2
        if answering and n >= 1.45:
            guide = (62, 58, 55, 51) if solo == Z else (78, 74, 70, 67)
            if pos % 4 in (1, 2):
                guide = guide[::-1]
            volume = 0.44 if other == Q else 0.322
            for j, (t, key) in enumerate(zip((0.08, 0.314, 0.563, 0.819), guide)):
                put(
                    other,
                    t * n,
                    voice(h.pcs, key),
                    n * 0.23,
                    volume * (1 - 0.08 * j),
                    "slide" if j == 1 else "sing",
                    "counter",
                    0.009,
                )
        # Stagger the changing voicings under the melody. Open attacks in octaves are
        # reserved for the head of a line and for the highest-energy register changes.
        for j, e in enumerate(phrase):
            t = max(0, (e.beat - a) / p)
            d = min((e.beat + e.dur - a) / p - t, n - t)
            if d < 0.21:
                continue
            if (
                t == 0
                and (full or pos % 2 == 0)
                or not answering
                and (d >= 1.24 or final and d >= 0.95)
            ):
                name = Q if e.name == Z else Z
                k = e.key + (-12 if name == Q else 12)
                put(name, t, k, min(1.36, d), 0.433 if final else 0.39, "sing", "double", -0.006)
                if t == 0 or final and d >= 0.85:
                    put(Z, t, voice(h.pcs, e.key - 5), min(d, 1.13), 0.342, lag=0.015)
        high_run = (
            final and pos % 4 in (1, 3) and len(phrase) < 6 or density > 0.8 and not answering
        )
        div = (3 if p == 1.5 else 2) if fast or not high_run else (6 if p == 1.5 else 4)
        path = h.tones(46, 69)
        for j in range(1, ceil(n * div)):
            t = j / div
            if density < 0.75 and (answering or not final and phrase) and j % div == 0:
                continue
            if density < 0.4 and j % 3:
                continue
            if (j == 1 and div >= 4) or (j % div == 0 and variant == 3):
                continue
            order = (0, 1, 2, 3, 4, 3, 2, 1) if variant % 2 == 0 else (1, 3, 2, 4, 3, 4, 2, 0)
            i = order[(j + variant * 2) % 8]
            if t >= n * 0.5 and variant in (0, 3):
                i = 4 - i
            key = path[min(len(path) - 1, i)]
            put(
                Z,
                t,
                key,
                2.09 / div,
                0.245 + 0.069 * (j % div == 0) + 0.051 * final,
                "pluck",
                lag=0.003,
            )
        if (pos % 4 == 3 and not answering) or (final and pos % 2 == 1):
            answer(0.418)
        if final and pos == 5 and n > 1.5:
            fan(n - 0.74, 0.727, 60, 87, 0.252 if not final else 0.334, pos % 4 == 1)
        elif pos % 2 == 0:
            put(Z, 0.03, voice(h.pcs, 82), min(n, 1.89), 0.305, "harmonic", "counter")
    if spec.get("motifs"):
        for part in song.material.voices.values():
            for t, k, d, g in part["notes"]:
                name = Q if k < 58 else Z
                if RANGES[name][0] <= k <= RANGES[name][1]:
                    result.append(Event(name, t, k, d, 0.36 * g, "pluck", "fall"))
    return result
