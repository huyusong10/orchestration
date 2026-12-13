"""Compile a lead sheet and style into a checked performance. No sampler required."""

import math
import runpy
from collections import Counter
from copy import deepcopy
from dataclasses import dataclass
from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory

from . import ensemble, metadata, song, styles, voicing
from .data import digest, dump, fields, identifier, load, number
from .instruments import RANGES, articulations
from .model import Event, Score
from .paths import ROOT
from .techniques import TECHNIQUES, Part

PROJECTS = ROOT / "projects"


@dataclass
class Project:
    folder: Path
    settings: dict
    source: dict
    song: song.Song

    @property
    def base_id(self):
        return digest(self.source)[:16]

    @property
    def base_dir(self):
        return self.folder / "outputs" / "base" / self.base_id

    @property
    def backend(self):
        return self.settings.get("backend", "portable")

    @property
    def seed(self):
        return self.settings.get("seed", 2026)

    def score(self, name, events, **kwargs):
        title = self.settings["title"]
        composer = self.settings.get("composer", "")
        if name == "base":
            comment = f"base / {self.base_id}"
            tags = dict(
                title=f"{title} · base",
                artist="Virtual Orchestra",
                album=title,
                genre="Instrumental",
                composer=composer,
                comment=f"Music by {composer}. {comment}" if composer else comment,
            )
        else:
            tags = metadata.release_tags(self.settings, name)
        return Score(
            title,
            self.folder.name if name != "base" else "base",
            tags,
            self.song.clock,
            events,
            credit=composer,
            cover=b"" if name == "base" else metadata.cover_art(self.folder),
            **kwargs,
        )

    def base(self, view="harmony"):
        if view not in ("melody", "harmony", "reduction"):
            raise ValueError(f"unknown guide view: {view}")
        notes = [
            Event(
                "piano",
                t,
                k,
                d,
                (0.72 if d >= 1 else 0.63) * self.song.material.expression.get(round(t, 7), 1),
                "key",
                "arc",
                "theme",
            )
            for t, k, d in self.song.melody
        ]
        present = set()
        if view == "reduction":
            for part in self.song.material.voices.values():
                for t, k, d, g in part["notes"]:
                    present.add((self.song.clock.bar_at(t), part["role"]))
                    notes.append(Event("piano", t, k, d, 0.47 * g, "key", "arc", "counter"))
        for h in self.song.harmony if view != "melody" else []:
            if (h.bar, "bass") not in present:
                notes.append(
                    Event(
                        "piano",
                        h.start,
                        h.bass + 36 if h.bass < 7 else h.bass + 24,
                        h.length * 0.79,
                        0.33,
                        "key",
                    )
                )
            if any((h.bar, role) in present for role in ("inner", "pattern")):
                continue
            for pc in h.pcs[:3]:
                notes.append(Event("piano", h.start, pc + 48, h.length * 0.82, 0.167, "key"))
        notes.sort(key=lambda e: e.beat)
        score = self.score("base", notes, performance=dict(timing=0, gate=1), mix=dict(room=0.29))
        validate_events(score, self.song.melody, "exact", [])
        return score


def new(name, style, brief="", source="lanterns", base=None, melody=None, track=1):
    target = PROJECTS / identifier(name)
    styles.read(style)
    if target.exists():
        raise ValueError(f"project exists: {name}")
    parent = open_project(source, base)
    raw = deepcopy(parent.source)
    if melody:
        from .exchange import import_line

        raw = import_line(melody, track, raw)
    with TemporaryDirectory(dir=PROJECTS) as tmp:
        d = Path(tmp) / name
        d.mkdir()
        config = dict(
            version=1,
            title=name,
            style=style,
            seed=47,
            backend="portable",
            melody="octave",
            recording={"quality": "light"},
        )
        if source != "lanterns" and parent.settings.get("composer"):
            config["composer"] = parent.settings["composer"]
        dump(d / "project.json", config)
        dump(d / "song.json", raw)
        origin = f"Based on {source} ({parent.base_id})."
        (d / "brief.md").write_text(
            "# "
            + name
            + "\n\n"
            + (brief or "Edit the melody and harmony in song.json.")
            + "\n\n"
            + origin
            + "\n"
        )
        draft = Project(d, load(d / "project.json"), raw, song.parse(raw))
        draft.base()
        compile_plan(draft)
        d.rename(target)
    return dict(project=name, path=str(target), template=source, style=style)


def open_project(name, base=None):
    folder = PROJECTS / identifier(name)
    config = load(folder / "project.json")
    fields(
        config,
        "version title style",
        "seed composer melody backend exclude arrangements release recording piano_phrases",
        "project",
    )
    if type(config["version"]) is not int or config["version"] != 1:
        raise ValueError("unsupported project version")
    if config.get("backend", "portable") not in ("portable", "hybrid"):
        raise ValueError("choose portable or hybrid")
    if config.get("melody", "octave") not in ("exact", "octave", "free"):
        raise ValueError("melody must be exact, octave or free")
    if not isinstance(config.get("exclude", []), list) or set(config.get("exclude", [])) - set(
        RANGES
    ):
        raise ValueError("unknown excluded instrument")
    identifier(config["style"])
    if (
        not isinstance(config["title"], str)
        or not config["title"].strip()
        or not isinstance(config.get("composer", ""), str)
    ):
        raise ValueError("invalid title or composer")
    if type(config.get("seed", 0)) is not int:
        raise ValueError("seed must be an integer")
    voicing.validate(config.get("recording", {}))
    if "release" in config:
        metadata.validate_release(config["release"])
    if not isinstance(config.get("arrangements", {}), dict):
        raise ValueError("arrangements expects a map of style ids")
    for style, cfg in config.get("arrangements", {}).items():
        identifier(style)
        fields(cfg, "", "sections overrides script recording", style)
        voicing.validate(cfg.get("recording", {}))
        if type(cfg.get("script", False)) is not bool:
            raise ValueError("script expects true or false")
    src = (
        folder / "outputs" / "base" / identifier(base) / "song.json"
        if base
        else folder / "song.json"
    )
    raw = load(src)
    project = Project(folder, config, raw, song.parse(raw))
    project.base()
    if "piano_phrases" in config:
        from .recital import validate_phrases

        validate_phrases(config["piano_phrases"], project)
    if base and project.base_id != base:
        raise ValueError("base checksum mismatch")
    return project


@dataclass
class Plan:
    project: Project
    score: Score
    profile: dict
    choices: list
    policy: str
    review: dict

    @property
    def identity(self):
        return digest(
            dict(
                engine=1
                if not self.score.recording
                else {"renderer": 4, "recording": self.score.recording},
                base=self.project.base_id,
                seed=self.score.seed,
                style=self.profile,
                backend=self.project.backend,
                events=self.score.events,
                curves=self.score.curves,
                tags=metadata.manifest(self.score),
            )
        )

    @property
    def output(self):
        return self.project.folder / "outputs" / self.profile["id"] / self.identity[:16]

    def report(self):
        s = self.score
        detail = []
        for row in self.choices:
            start, stop = s.clock.span(row["id"])
            a, b = map(s.clock.bar_beat, (start, stop))
            events = [e for e in s.events if a <= e.beat < b]
            sustained = [
                e._replace(beat=a, dur=e.beat + e.dur - a)
                for e in s.events
                if e.beat < a < e.beat + e.dur
            ]
            detail.append(
                dict(
                    **row,
                    bars=[start, stop - 1],
                    start_s=round(float(s.clock.bar_time(start)), 3),
                    events=len(events),
                    instruments=dict(Counter(e.name for e in events)),
                    desks=len({e.name for e in events + sustained}),
                    peak_desks=peak_desks(events + sustained),
                    pitch_ranges={
                        name: [min(notes), max(notes)] for name, notes in pitches(events).items()
                    },
                    bpm=[
                        round(float(fn(s.clock.tempi[round(a * 4) : round(b * 4)])), 1)
                        for fn in (min, max)
                    ],
                    roles=dict(Counter(e.role for e in events)),
                    theme_desks=dict(Counter(e.name for e in events if e.role == "theme")),
                    short_attacks=sum(e.style in ("pizz", "spic", "marc") for e in events),
                )
            )
        return dict(
            project=self.project.folder.name,
            style=self.profile["id"],
            profile_sha256=digest(self.profile),
            wordless_choir=any(e.name in ("choirhigh", "choirlow") for e in s.events),
            identity=self.identity,
            metadata=metadata.manifest(s),
            recording=self.score.recording or {"quality": "classic"},
            base=self.project.base_id,
            seed=s.seed,
            backend=self.project.backend,
            bars=s.clock.bars,
            seconds=s.clock.duration,
            melody_policy=self.policy,
            review=self.review,
            source_notes=len(self.project.song.melody),
            theme_notes=sum(e.role == "theme" for e in s.events),
            events=len(s.events),
            desks=len({e.name for e in s.events}),
            peak_desks=peak_desks(s.events),
            sections=detail,
        )


def pitches(events):
    from .instruments import FIXED

    by_name = {}
    for e in events:
        if e.name not in FIXED:
            by_name.setdefault(e.name, []).append(e.key)
    return by_name


def peak_desks(events):
    """Count overlapping notated lines once per desk. Ends precede attacks."""
    changes = []
    for e in events:
        changes.extend([(round(e.beat, 7), 1, e.name), (round(e.beat + e.dur, 7), -1, e.name)])
    active = Counter()
    peak = 0
    for _, delta, name in sorted(changes):
        active[name] += delta
        if not active[name]:
            del active[name]
        peak = max(peak, len(active))
    return peak


def validate_events(score, melody, policy, excluded):
    if not score.events:
        raise ValueError("empty performance")
    for e in score.events:
        if not isinstance(e, Event):
            raise ValueError(f"expected Event: {e!r}")
        c = score.clock
        where = f"bar {c.bar_at(e.beat)} / {e.name}"
        if e.name not in RANGES or e.name in excluded:
            raise ValueError(f"{where}: unknown or excluded instrument")
        lo, hi = RANGES[e.name]
        if type(e.key) is not int or not lo <= e.key <= hi:
            raise ValueError(f"{where}: pitch {e.key} outside {lo}..{hi}, change octave or desk")
        if e.style not in articulations(e.name):
            raise ValueError(f"{where}: {e.style} not in {articulations(e.name)}")
        if e.shape not in ("arc", "fall", "dissolve", "plain", "swell", "rise") or e.role not in (
            "theme",
            "accomp",
            "double",
            "percussion",
            "counter",
        ):
            raise ValueError(f"{where}: unknown role or envelope")
        if not all(math.isfinite(x) for x in (e.vol, e.dur, e.beat, e.lag)) or not (
            0 < e.vol <= 2.6 and 0 < e.dur and abs(e.lag) <= 0.08
        ):
            raise ValueError(f"{where}: invalid volume, duration or lag")
        if not 0 <= e.beat < c.starts[-1] or c.beat_time(e.beat + e.dur) > c.duration - 0.9:
            raise ValueError(f"{where}: event outside available time {e}")
    if policy != "free":
        theme = [(e.beat, e.key, e.dur) for e in score.events if e.role == "theme"]

        def norm(seq):
            return [
                (round(t, 7), k if policy == "exact" else k % 12, round(d, 7)) for t, k, d in seq
            ]

        if norm(theme) != norm(melody):
            raise ValueError(f"melody policy {policy}: altered notes, rhythm or attacks")


def melodic_register(events):
    """Minimize octave changes globally, preferring breaks and the ends of long notes."""
    melody = [(i, e) for i, e in enumerate(events) if e.role == "theme"]
    if not melody:
        return
    parents = []
    costs = {0: 0.0}
    prev = None
    for _, e in melody:
        lo, hi = RANGES[e.name]
        choices = range(math.ceil((lo - e.key) / 12), math.floor((hi - e.key) / 12) + 1)
        # One change within a connected phrase costs more than an octave for 80 notes.
        penalty = 120 if prev else 0
        if prev:
            rest = e.beat - prev.beat - prev.dur
            if rest > 0.15:
                penalty = 3
            elif prev.dur >= 1.3:
                penalty = 8
            elif prev.name != e.name:
                penalty = 32
        best = {}
        parent = {}
        for step in choices:
            price, old = min(
                (score + penalty * abs(step - last), last) for last, score in costs.items()
            )
            best[step] = price + abs(step) * min(1, e.dur)
            parent[step] = old
        parents.append(parent)
        costs = best
        prev = e
    step = min(costs, key=costs.get)
    for (i, e), parent in zip(reversed(melody), reversed(parents)):
        events[i] = e._replace(key=e.key + 12 * step)
        step = parent[step]


def compile_plan(project, style=None, seed=None, *, choir=False, recording=None):
    cfg = project.settings
    style = style or cfg["style"]
    settings = cfg.get("arrangements", {}).get(style, {})
    profile = styles.overrides(styles.read(style), settings.get("overrides", {}))
    if choir:
        if "concert" not in profile:
            raise ValueError("choose a concert profile to enable wordless choir")
        profile["concert"]["choir"] = profile["concert"]["choir"] or 0.82
    local = settings.get("sections", {})
    src = project.song
    unknown = set(local) - set(src.clock.markers.values())
    if unknown:
        raise ValueError(f"unknown sections {sorted(unknown)}")
    seed = project.seed if seed is None else seed
    if type(seed) is not int:
        raise ValueError("expected integer seed")
    policy = cfg.get("melody", "octave")
    events = []
    choices = []

    def choose(rng, freedom, values):
        return rng.choice(values[1:]) if len(values) > 1 and rng.random() < freedom else values[0]

    for section in src.sections:
        if section.kind not in profile["sections"]:
            raise ValueError(f"{section.id}: unknown section kind {section.kind}")
        row = {**profile["sections"][section.kind], **local.get(section.id, {})}
        styles.validate_part(row, section.id)
        rng = Random(f"{seed}/{section.id}")
        lead = choose(rng, row["freedom"], row["leads"])
        variation = choose(rng, row["freedom"], [0, 1, 2])
        choices.append(
            dict(
                id=section.id,
                kind=section.kind,
                lead=lead,
                variant=variation,
                layers=row["layers"],
                freedom=row["freedom"],
                intensity=row["intensity"],
            )
        )
        begin, finish = map(src.clock.bar_beat, (section.first, section.end))
        melody = [n for n in src.melody if begin <= n[0] < finish]
        for i, (t, key, d) in enumerate(melody):
            next_t = melody[i + 1][0] if i + 1 < len(melody) else finish
            vol = (
                0.76
                * (0.47 + 0.55 * row["intensity"])
                * (0.94 if t % 1 else 1.025)
                * (0.905 if d < 0.45 else 1)
            )
            events.append(
                Event(
                    lead,
                    t,
                    key,
                    d,
                    vol,
                    "sing",
                    "fall" if next_t - t - d > 0.16 else "arc",
                    "theme",
                )
            )
        spans = [h for h in src.harmony if section.first <= h.bar < section.end]
        for i, h in enumerate(spans):
            n, d = next(v for k, v in reversed(list(src.clock.meters.items())) if k <= h.bar)
            pulse = 12 / d if n > 3 and n % 3 == 0 and d == 8 else 4 / d
            shape = 1.045 if i % 4 == 0 else 0.916 if i % 2 else 0.99
            part = Part(
                h,
                row["intensity"] * shape,
                variation,
                i,
                i + 1 == len(spans),
                events,
                melody,
                pulse,
            )
            for name in row["layers"]:
                TECHNIQUES[name](part)
        if "concert" in profile:
            from .concert import play

            play(src, section, choices[-1], profile["concert"], events)
    boundaries = []
    if profile.get("phrasing", "section") != "section" or "ensemble" in profile:
        from .phrasing import perform

        boundaries = perform(src, profile, local, choices, events, policy)
    if policy != "exact" and "ensemble" not in profile:
        melodic_register(events)
    score = project.score(
        style, events, seed=seed, performance=profile["performance"], mix=profile["mix"]
    )
    if profile.get("phrasing") in styles.KEYBOARD and "piano_phrases" in cfg:
        from .recital import apply_phrases

        apply_phrases(project, events)
    # Trusted local project scripts only. A style pack contains no executable code.
    if settings.get("script"):
        arrange = runpy.run_path(str(project.folder / "arrangement.py")).get("arrange")
        if not callable(arrange):
            raise ValueError("arrangement.py must define arrange(song, events, choices)")
        extra = arrange(deepcopy(src), events, deepcopy(choices))
        if extra is not None:
            for bus, curve in extra.items():
                if bus not in (*styles.names, "master") or not curve:
                    raise ValueError(f"invalid automation bus {bus}")
                prev = 0
                for bar, db in curve:
                    number(bar, 1, score.clock.bars + 1, "bar")
                    if bar <= prev:
                        raise ValueError(f"unordered gain curve {bus}")
                    number(db, -48, 12, "dB")
                    prev = bar
            score.curves = extra
    events.sort(key=lambda e: e.beat)
    validate_events(score, src.melody, policy, cfg.get("exclude", []))
    from .zithers import credits

    score.recording = voicing.resolve(
        profile.get("phrasing"),
        cfg.get("recording", {}),
        settings.get("recording", {}),
        recording or {},
    )
    score.harmony = tuple(src.harmony)
    sources = credits(events)
    if voicing.grand(score):
        from .grand import CREDIT

        sources = " / ".join(filter(None, (sources, CREDIT)))
    if sources:
        score.tags["credits"] = sources
    review = ensemble.inspect(src, events, boundaries, profile.get("ensemble"), policy)
    return Plan(project, score, profile, choices, policy, review)
