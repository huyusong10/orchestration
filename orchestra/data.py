"""Strict, readable interchange files and filesystem-safe project identifiers."""

import hashlib
import json
import re
from math import isfinite
from pathlib import Path


def identifier(s):
    if not isinstance(s, str) or not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,62}", s):
        raise ValueError(f"invalid id {s!r}: use lowercase a-z, 0-9, _ or -")
    return s


def fields(d, required, optional="", where="object"):
    if not isinstance(d, dict):
        raise ValueError(f"{where}: expected object")
    missing = set(required.split()) - set(d)
    unknown = set(d) - set((required + " " + optional).split())
    if missing or unknown:
        raise ValueError(f"{where}: missing {sorted(missing)}, unknown {sorted(unknown)}")


def number(x, lo, hi, key):
    if type(x) not in (int, float) or not isfinite(x) or not lo <= x <= hi:
        raise ValueError(f"{key}: expected {lo}..{hi}, got {x!r}")
    return x


def unique(rows):
    result = {}
    for k, v in rows:
        if k in result:
            raise ValueError(f"duplicate key: {k}")
        result[k] = v
    return result


def load(path):
    return json.loads(
        Path(path).read_text(encoding="utf-8"),
        object_pairs_hook=unique,
        parse_constant=lambda x: number(x, 0, 1, "nonfinite"),
    )


def dump(path, obj):
    Path(path).write_text(
        json.dumps(obj, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8"
    )


def digest(obj):
    return hashlib.sha256(
        json.dumps(
            obj, sort_keys=True, ensure_ascii=False, allow_nan=False, separators=(",", ":")
        ).encode()
    ).hexdigest()
