"""Editable style packs. Drafts are materialized snapshots, never live parent pointers."""

import json
import re
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory

from .data import digest, dump, fields, identifier, load, number
from .instruments import RANGES, articulations
from .meters import names
from .paths import ROOT
from .techniques import TECHNIQUES

STYLES = ROOT / "styles"
DRAFTS = ROOT / "drafts"
KINDS = ("intro", "verse", "build", "chorus", "bridge", "quiet", "finale", "coda")
DEFAULT = "acg-symphonic"
PHILHARMONIC = "philharmonic"
PIANO_NAME = re.compile(
    r"(?:独奏钢琴|钢琴独奏|钢琴|音乐会钢琴|piano|solo piano|concert[ -]piano)(?:版|风格)?", re.I
)
CONCERTO_NAME = re.compile(r"(?:钢琴协奏曲?|piano[ -]concerto)(?:版|风格)?", re.I)
KEYBOARD = ("recital", "concerto")
DUET_NAME = re.compile(
    r"(?:琴筝和鸣|古风音乐会|国风音乐会|古筝/?古琴混奏|古琴/?古筝合奏|qin[ -]zheng)(?:版|风格)?",
    re.I,
)
PHRASES = re.compile(r"[,，。；;、\n]+")
# Only an explicit style phrase acts as a selector. Keep negations and prose for review.
PHILHARMONIC_NAME = re.compile(
    r"(?:(?:东京)?爱乐(?:交响乐团|乐团|交响)?(?:风格|版)?|(?:tokyo )?philharmonic(?: orchestra)?)",
    re.I,
)
NAMED_STYLES = (
    (PHILHARMONIC, PHILHARMONIC_NAME),
    ("piano-concerto", CONCERTO_NAME),
    ("concert-piano", PIANO_NAME),
    ("qin-zheng", DUET_NAME),
)
CONCERT = "grandeur agility brilliance warmth drama intimacy drive polyphony color contrast choir"
LEADS = {n for n in RANGES if "sing" in articulations(n)}


def validate_part(row, where):
    fields(row, "leads layers intensity freedom", where=where)
    number(row["intensity"], 0.1, 1.5, where + ".intensity")
    number(row["freedom"], 0, 1, where + ".freedom")
    for k, allowed in [("leads", LEADS), ("layers", TECHNIQUES)]:
        seq = row[k]
        if (
            not isinstance(seq, list)
            or (not seq and k == "leads")
            or any(not isinstance(n, str) or n not in allowed for n in seq)
            or len(set(seq)) != len(seq)
        ):
            raise ValueError(
                f"{where}.{k}: invalid or repeated entry {seq!r}, allowed {sorted(allowed)}"
            )


def check_piano(row, where):
    if row["leads"] != ["piano"] or row["layers"]:
        raise ValueError(f"{where}: requires a piano lead without extra layers")


def check_duet(row, where):
    if set(row["leads"]) - {"guqin", "guzheng"} or row["layers"]:
        raise ValueError(f"{where}: duet requires guqin or guzheng without extra layers")


def validate(profile):
    fields(profile, "id version sections performance mix", "concert phrasing ensemble", "profile")
    phrasing = profile.get("phrasing", "section")
    if "ensemble" in profile:
        from . import ensemble

        ensemble.validate(profile["ensemble"])
        if phrasing in KEYBOARD:
            raise ValueError("piano voices use keyboard constraints, not ensemble")
    if phrasing not in ("section", "relay", *KEYBOARD, "duet"):
        raise ValueError("unknown phrasing")
    if phrasing == "relay" and "concert" not in profile:
        raise ValueError("relay needs concert settings")
    if phrasing in KEYBOARD and "concert" in profile:
        raise ValueError("piano styles cannot include an extra orchestra")
    if phrasing == "duet" and "concert" in profile:
        raise ValueError("duet cannot include an orchestra")
    if "concert" in profile:
        fields(profile["concert"], CONCERT, where="concert")
        for k, v in profile["concert"].items():
            number(v, 0, 1, "concert." + k)
    identifier(profile["id"])
    if type(profile["version"]) is not int or profile["version"] != 1:
        raise ValueError("unsupported style version")
    fields(profile["sections"], " ".join(KINDS), where="sections")
    for kind, row in profile["sections"].items():
        validate_part(row, kind)
        if phrasing in KEYBOARD:
            check_piano(row, kind)
        if phrasing == "duet":
            check_duet(row, kind)
    perf = profile["performance"]
    fields(perf, "timing release gate", "piano_width", where="performance")
    number(perf.get("piano_width", 0.108), 0, 1, "performance.piano_width")
    for k, lo, hi in [("timing", 0, 2), ("release", 0.3, 1.4), ("gate", 0.58, 1.04)]:
        number(perf[k], lo, hi, "performance." + k)
    mix = profile["mix"]
    fields(mix, "room air_db gains", "presence_db warmth_db", where="mix")
    for k in ["presence_db", "warmth_db"]:
        number(mix.get(k, 0), -5, 5, k)
    number(mix["room"], 0, 1.5, "mix.room")
    number(mix["air_db"], -4, 5, "mix.air_db")
    fields(mix["gains"], "", " ".join(names), "mix.gains")
    for name, g in mix["gains"].items():
        number(g, -24, 12, "mix.gains." + name)
    return profile


def path_for(name):
    name = identifier(name)
    return (STYLES if (STYLES / name).is_dir() else DRAFTS) / name


def read(name):
    path = path_for(name) / "profile.json"
    if not path.is_file():
        raise ValueError(f"unknown style {name}")
    profile = validate(load(path))
    if profile["id"] != name:
        raise ValueError(f"style id does not match {path}")
    return profile


def show(name):
    folder = path_for(name)
    profile = read(name)
    return dict(
        profile=profile,
        sha256=digest(profile),
        draft=folder.parent == DRAFTS,
        description=(folder / "STYLE.md").read_text(),
        source=load(folder / "source.json") if (folder / "source.json").exists() else None,
    )


def overrides(profile, patch):
    out = deepcopy(profile)
    fields(patch, "", "mix performance sections concert phrasing ensemble", "overrides")

    def merge(obj, delta, where):
        for k, v in delta.items():
            if (
                k not in obj
                and where != "mix.gains"
                and not (where == "mix" and k in ("warmth_db", "presence_db"))
                and not (where == "performance" and k == "piano_width")
            ):
                raise ValueError(f"unknown setting {where}.{k}")
            if isinstance(obj.get(k), dict):
                if not isinstance(v, dict):
                    raise ValueError(f"expected object {where}.{k}")
                merge(obj[k], v, (where + "." + k).strip("."))
            else:
                obj[k] = v

    if "ensemble" in patch and patch["ensemble"] is None:
        # A project with its own scored orchestration may pin the original section engine.
        if patch.get("phrasing") != "section":
            raise ValueError("only an explicit section arrangement can opt out of ensemble")
        out.pop("ensemble", None)
        patch = {k: v for k, v in patch.items() if k != "ensemble"}
    merge(out, patch, "")
    return validate(out)


# A short bilingual vocabulary is deterministic. Other feedback remains in the brief for an agent.
RULES = [
    (
        r"轻盈|灵动|轻快|nimble|playful|lighter",
        {
            "performance.gate": 0.85,
            "performance.release": 0.58,
            "mix.gains.short": 2.8,
            "mix.room": 0.76,
        },
    ),
    (
        r"减少铜管|弱化铜管|铜管少|less brass|softer brass",
        {"mix.gains.brass": -6, "mix.gains.fanfare": -3},
    ),
    (r"突出铜管|更多铜管|more brass", {"mix.gains.brass": 2.5}),
    (
        r"突出木管|木管回应|木管更突出|more winds|woodwind answers",
        {"mix.gains.wind": 3, "mix.gains.reed": 1.6},
    ),
    (r"突出竖琴|更多竖琴|more harp", {"mix.gains.harp": 3.5}),
    (r"温暖|柔和|温柔|warm|gentle", {"mix.air_db": -1.5, "performance.gate": 0.98}),
    (r"明亮|通透|bright", {"mix.air_db": 1.65}),
    (r"近场|更干|少混响|dry|intimate", {"mix.room": 0.42}),
    (r"宽广|大空间|长混响|spacious", {"mix.room": 1.18}),
    (r"紧凑|整齐|tight", {"performance.timing": 0.48}),
    (
        r"弱化打击|少打击|less percussion",
        {"mix.gains.drums": -7, "mix.gains.metal": -5, "mix.gains.timp": -5, "mix.gains.snare": -6},
    ),
    (
        r"拨弦主歌|主歌用拨弦|plucked verse",
        {"sections.verse.layers": ["pizzicato", "harp", "answer"]},
    ),
    (r"木管主奏|woodwind lead", {"sections.verse.leads": ["oboe", "clarinet", "flute"]}),
]


def calibrate(names):
    """Index verified renders of the same source so an explicit profile can be compared fairly."""
    from . import projects, studio
    from .reference import measure

    project = projects.open_project("lanterns")
    path = STYLES / "auditions.json"
    index = load(path) if path.exists() else {}
    for name in names:
        if not (STYLES / identifier(name)).is_dir():
            raise ValueError("calibrate a published style")
        plan = projects.compile_plan(project, name)
        studio.verify(plan)
        obs = measure(plan.output / (plan.score.basename + ".wav"))
        index[name] = dict(
            profile=digest(read(name)),
            base=project.base_id,
            recording=obs["sha256"],
            measures=obs["measures"],
        )
    with TemporaryDirectory(dir=STYLES) as folder:
        tmp = Path(folder) / path.name
        dump(tmp, index)
        tmp.replace(path)
    return dict(indexed=names, base=project.base_id)


def candidates(measures):
    # Relative feature scales, not probabilities. Ignore stereo width for mono recordings.
    scales = dict(
        low_pct=13.0,
        presence_pct=5.0,
        air_pct=0.23,
        contrast_db=5.0,
        onsets_per_s=2.0,
        side_mid_db=5.0,
    )
    table = STYLES / "auditions.json"
    if not table.is_file():
        return []
    src = digest(load(ROOT / "projects" / "lanterns" / "song.json"))[:16]
    ranked = []
    for name, row in load(table).items():
        if row["base"] != src or not (STYLES / identifier(name) / "profile.json").is_file():
            continue
        if row["profile"] != digest(read(name)):
            continue
        terms = {
            key: ((measures[key] - row["measures"][key]) / scale) ** 2
            for key, scale in scales.items()
            if key in measures
        }
        ranked.append(
            dict(
                id=name,
                distance=round((sum(terms.values()) / len(terms)) ** 0.5, 4),
                measures=row["measures"],
            )
        )
    return sorted(ranked, key=lambda r: (r["distance"], r["id"]))[:3]


def default_for_brief(brief):
    parts = [p.strip() for p in PHRASES.split(brief)]
    for name, pattern in NAMED_STYLES:
        if any(pattern.fullmatch(p) for p in parts):
            return name
    return DEFAULT


def draft(name, base=None, brief="", reference=None, region=None, settings=()):
    identifier(name)
    if path_for(name).exists():
        raise ValueError("id already exists, choose another id to fork")
    if not (brief.strip() or reference or settings):
        raise ValueError("supply --brief, --reference or --set")
    if region and not reference:
        raise ValueError("--region requires --reference")
    obs = None
    ranked = []
    if reference:
        from .reference import measure

        obs = measure(reference, *(region or ()))
        ranked = candidates(obs["measures"])
    automatic = base is None
    base = base or (ranked[0]["id"] if ranked else default_for_brief(brief))
    parent = read(base)
    source = dict(parent=base, parent_sha256=digest(parent), brief=brief, changes=[], unresolved=[])
    current = deepcopy(parent)
    current["id"] = name

    def adjust(key, value, reason):
        nonlocal current
        sub = value
        for k in reversed(key.split(".")):
            sub = {k: sub}
        current = overrides(current, sub)
        source["changes"].append(dict(path=key, value=value, reason=reason))

    if obs:
        source.update(reference=obs, candidates=ranked, automatic_parent=automatic)
        m = obs["measures"]

        def clamp(x, lo, hi):
            return round(float(min(hi, max(lo, x))), 2)

        # Bounded starting points. A mastered mix cannot identify an ensemble or an RT60.
        adjust("mix.air_db", clamp((m["air_pct"] - 0.22) * 3, -1.5, 2.5), "air_pct")
        adjust("mix.gains.bass", clamp((m["low_pct"] - 28) * 0.09, -2.5, 2.5), "low_pct")
        adjust(
            "performance.release",
            clamp(1.26 - m["onsets_per_s"] * 0.094, 0.48, 1.08),
            "onsets_per_s",
        )
        adjust("mix.gains.short", clamp((m["onsets_per_s"] - 5) * 1.1, -2, 3), "onsets_per_s")
        if m["contrast_db"] >= 6:
            adjust(
                "sections.quiet.intensity",
                max(0.1, round(parent["sections"]["quiet"]["intensity"] * 0.9, 3)),
                "contrast_db",
            )
    for phrase in filter(None, PHRASES.split(brief)):
        remainder = phrase.strip()
        if any(base == name and pattern.fullmatch(remainder) for name, pattern in NAMED_STYLES):
            continue
        if not re.search(r"不|别|避免|减少明亮|\b(no|not|avoid|without)\b", phrase, re.I):
            rules = RULES
            if "concert" in current:
                rules = [
                    (r"灵动|nimble", {"concert.agility": 0.97}),
                    (r"明快|brisk", {"concert.drive": 0.96, "performance.gate": 0.91}),
                    (r"史诗|恢宏|epic", {"concert.grandeur": 0.96, "concert.drama": 0.93}),
                    (r"华丽|brilliant", {"concert.brilliance": 0.96, "concert.color": 0.96}),
                    (r"多层次|层次丰富|polyphonic", {"concert.polyphony": 0.94}),
                    (r"无词合唱|wordless choir", {"concert.choir": 0.82}),
                    (r"纯器乐|instrumental", {"concert.choir": 0}),
                    *RULES,
                ]
            for pattern, changes in rules:
                match = re.search(pattern, phrase, re.I)
                if not match:
                    continue
                for k, v in changes.items():
                    adjust(k, v, match[0])
                remainder = re.sub(pattern, "", remainder, flags=re.I).strip()
        if remainder:
            source["unresolved"].append(remainder)
    for setting in settings:
        k, sep, v = setting.partition("=")
        if not sep:
            raise ValueError("use path=JSON")
        adjust(k, json.loads(v), "explicit")
    DRAFTS.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=DRAFTS) as tmp:
        folder = Path(tmp) / name
        folder.mkdir()
        dump(folder / "profile.json", validate(current))
        dump(folder / "source.json", source)
        (folder / "STYLE.md").write_text(
            f"# {name}\n\n{brief or '听辨指定参考片段，核对起音与段落对比。'}\n\n基于 {base}。参考测量提供试听起点，配器判断由听辨补足。\n"
        )
        folder.rename(DRAFTS / name)
    return show(name)


def publish(name, review):
    profile = read(name)
    src = DRAFTS / name
    if not src.is_dir() or (STYLES / name).exists():
        raise ValueError("only a new draft can be published")
    if not review.strip():
        raise ValueError("provide a listening note via --review")
    source = load(src / "source.json")
    source.update(review=review, approved_sha256=digest(profile))
    dump(src / "source.json", source)
    src.rename(STYLES / name)
    return show(name)
