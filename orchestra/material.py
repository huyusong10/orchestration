"""Optional, checked editorial information on the shared quarter-note timeline."""

from dataclasses import dataclass

from .data import fields, identifier, number


@dataclass(frozen=True)
class Material:
    phrases: tuple
    voices: dict
    expression: dict
    repeats: list
    evidence: dict


def sequence(rows, width, name):
    if not isinstance(rows, list):
        raise ValueError(f"{name}: expected a list")
    for i, row in enumerate(rows):
        if not isinstance(row, list) or len(row) != width:
            raise ValueError(f"{name}[{i}]: expected {width} values")
        yield row


def passage(melody, start, end, transpose=0):
    return [
        (round(max(t - start, 0), 7), k + transpose, round(min(t + d, end) - max(t, start), 7))
        for t, k, d in melody
        if t < end - 1e-7 and t + d > start + 1e-7
    ]


def read(raw, clock, melody, harmony):
    end = clock.starts[-1]
    attacks = {round(t, 7) for t, _, _ in melody}

    def onset(t, where):
        t = round(number(t, 0, end, where), 7)
        if t not in attacks:
            raise ValueError(f"{where}: {t} must be a melody attack")
        return t

    starts = raw.get("phrases", [])
    if not isinstance(starts, list):
        raise ValueError("phrases: expected a list of starting beats")
    phrases = tuple(onset(t, "phrases") for t in starts)
    if phrases and (phrases[0] != min(attacks) or sorted(set(phrases)) != list(phrases)):
        raise ValueError("phrases must ascend from the first attack")
    expression = {}
    for t, gain in sequence(raw.get("expression", []), 2, "expression"):
        t = onset(t, "expression")
        if t in expression:
            raise ValueError(f"expression: duplicate attack {t}")
        expression[t] = number(gain, 0.5, 1.4, "expression")
    voices = raw.get("voices", {})
    if not isinstance(voices, dict):
        raise ValueError("voices: expected a name to part map")
    for name, part in voices.items():
        identifier(name)
        fields(part, "role notes", where=name)
        if part["role"] not in ("motif", "pattern", "bass", "reply", "inner") or not part["notes"]:
            raise ValueError(f"{name}: expected a role and non-empty part")
        last = -1
        for t, k, d, g in sequence(part["notes"], 4, name):
            number(t, 0, end, name)
            number(d, 1e-6, end, name)
            number(k, 21, 108, name)
            number(g, 0.01, 1, name)
            if type(k) is not int or t < last or t + d > end + 1e-7:
                raise ValueError(f"{name}: invalid note at beat {t}")
            last = t
    repeats = raw.get("repeats", [])
    for a, b, count, step in sequence(repeats, 4, "repeats"):
        if not all(type(n) is int for n in (a, b, count, step)) or not (
            0 < count and 1 <= a <= b - count and b + count <= clock.bars + 1 and abs(step) <= 48
        ):
            raise ValueError(
                "repeats: expected source bar, return bar, length in bars and transpose"
            )
        u, v, x, y = [clock.bar_beat(n) for n in (a, a + count, b, b + count)]
        if abs((v - u) - (y - x)) > 1e-7 or passage(melody, u, v, step) != passage(melody, x, y):
            raise ValueError(f"repeats: check melody at bars {a} and {b}")
    evidence = raw.get("evidence", {})
    if "evidence" in raw:
        fields(evidence, "source offset", "notes chords", "evidence")
        identifier(evidence["source"])
        number(evidence["offset"], -3600, 3600, "evidence.offset")
        for name, size in [("notes", len(melody)), ("chords", len(harmony))]:
            if name in evidence:
                vals = evidence[name]
                if not isinstance(vals, list) or len(vals) != size:
                    raise ValueError(f"evidence.{name}: expected {size} confidence values")
                for val in vals:
                    if val is not None:
                        number(val, 0, 1, f"evidence.{name}")
    return Material(phrases, voices, expression, repeats, evidence)
