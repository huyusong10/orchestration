"""Acoustic defaults per player, independent of orchestration and bus balance."""

from dataclasses import asdict, dataclass, replace

import numpy as np

from .data import fields, number

QUALITIES = ("classic", "light", "studio")
SPACES = ("close", "chamber", "hall", "airy")


@dataclass(frozen=True)
class Voice:
    family: str
    # Soft and strong dynamic anchors in score units. Neither is a fader.
    soft: float
    strong: float
    attack_ms: float
    release: float
    width: float
    distance: float
    # Frequency above which soft playing progressively loses brilliance.
    edge_hz: int
    # High shelf in dB at a firm attack, before ensemble balance.
    edge_db: float


def _players():
    table = {}

    def add(names, family, *settings):
        for name in names.split():
            if name in table:
                raise ValueError(name)
            table[name] = Voice(family, *settings)

    # Short desks have their own dynamic range, even on the same instruments.
    # First set the dynamic range and distance, then the articulation of the upper partials.
    add("piano", "piano", 0.20, 1.28, 1, 1, 0.78, 0.85, 4450, 1.65)
    add("solo", "bowed", 0.24, 1.14, 21, 0.92, 0.68, 0.78, 5100, -1.25)
    add("cellosolo", "bowed", 0.24, 1.14, 21, 0.92, 0.68, 0.78, 2700, 1.1)
    add(
        "violin1 violin2 firsts seconds section",
        "bowed",
        0.17,
        0.96,
        20,
        1.06,
        0.92,
        0.98,
        5100,
        0.5,
    )
    add("viola altos cello celli", "bowed", 0.14, 0.87, 25, 1.08, 0.87, 1.02, 2900, 1.3)
    add("bass basses", "bowed", 0.12, 0.78, 31, 0.94, 0.48, 1.10, 1800, 1.05)
    add("vlnshort violashort celloshort", "bowed", 0.05, 0.34, 2, 0.90, 0.83, 0.93, 3900, 0.6)
    add("flute flutes", "wind", 0.15, 0.94, 17, 1.08, 0.62, 0.99, 5250, 1.40)
    add("piccolo", "wind", 0.15, 0.94, 17, 1.08, 0.62, 0.99, 5600, -0.5)
    add("oboe oboes coranglais", "wind", 0.18, 0.94, 16, 1.01, 0.56, 0.99, 4150, -0.5)
    add("clarinet clarinets bassclarinet", "wind", 0.12, 1.01, 19, 1.12, 0.61, 0.96, 3950, -0.15)
    add("bassoon bassoons contrabassoon", "wind", 0.14, 0.84, 27, 0.99, 0.59, 1.06, 2350, 1.45)
    add("horn horns horn2 horn4", "brass", 0.22, 1.04, 30, 1.05, 0.71, 1.14, 1900, 2.05)
    add("trumpet trumpets", "brass", 0.18, 1.01, 11, 0.94, 0.62, 1.12, 4350, -0.4)
    add(
        "trombone trombones basstrombone tuba",
        "brass",
        0.14,
        0.89,
        23,
        0.94,
        0.59,
        1.18,
        2150,
        1.25,
    )
    add("choirhigh choirlow", "choir", 0.09, 0.72, 53, 1.17, 0.95, 1.25, 4800, 0.85)
    add("harp harp2", "plucked", 0.08, 0.70, 2, 1.21, 0.82, 0.94, 3100, 1.95)
    add("guitar", "plucked", 0.13, 0.94, 2, 1.03, 0.68, 0.93, 4200, 0.4)
    add("guqin", "zither", 0.19, 1.34, 3, 1.25, 0.68, 0.81, 3150, 0.50)
    add("guzheng", "zither", 0.18, 1.41, 1, 1.37, 0.76, 0.95, 5400, 0.80)
    add("bells tubular", "mallet", 0.08, 0.64, 1, 1.22, 0.83, 1.06, 5300, -0.7)
    add("celeste vibraphone marimba", "mallet", 0.07, 0.64, 1, 1.16, 0.74, 1.00, 3400, 1.80)
    add("xylo", "mallet", 0.07, 0.64, 1, 0.93, 0.70, 1.00, 5400, 0.0)
    add("timpani timproll bassdrum", "drum", 0.20, 1.24, 3, 1.14, 0.53, 1.17, 1650, 1.05)
    add("snare", "drum", 0.06, 0.43, 1, 0.95, 0.65, 1.07, 5700, 0.15)
    add("tambourine", "drum", 0.04, 0.36, 1, 1.12, 0.78, 1.06, 7300, -0.85)
    add("triangle chimes belltree sleigh", "metal", 0.04, 0.36, 1, 1.12, 0.78, 1.06, 7300, -0.85)
    add("cymbal susp swell gong", "metal", 0.11, 0.78, 4, 1.18, 0.90, 1.18, 6300, -0.45)
    return table


PLAYERS = _players()


def describe(name):
    return asdict(PLAYERS[name])


def validate(options):
    fields(options, "", "quality space pedal resonance players", "recording")
    for k, allowed in (("quality", QUALITIES), ("space", SPACES)):
        if k in options and options[k] not in allowed:
            raise ValueError(f"recording.{k} must be one of {allowed}")
    for k in ("pedal", "resonance"):
        if k in options:
            number(options[k], 0, 1, "recording." + k)
    players = options.get("players", {})
    fields(players, "", " ".join(PLAYERS), "recording.players")
    bounds = dict(touch=(0.35, 1.6), release=(0.3, 1.8), width=(0, 1.3), gain_db=(-18, 9))
    for name, settings in players.items():
        fields(settings, "", " ".join(bounds), name)
        for k, v in settings.items():
            number(v, *bounds[k], f"recording.players.{name}.{k}")


def resolve(phrasing, *sources):
    data, players = {}, {}
    for patch in sources:
        validate(patch)
        data.update(patch)
        for name, opts in patch.get("players", {}).items():
            players.setdefault(name, {}).update(opts)
    if not data or data.get("quality") == "classic":
        return {}
    space = {"recital": "airy", "concerto": "hall", "duet": "chamber"}.get(phrasing, "hall")
    return dict(
        quality=data.get("quality", "light"),
        space=data.get("space", space),
        pedal=data.get("pedal", 0.84 if phrasing in ("recital", "concerto") else 0.50),
        resonance=data.get("resonance", 0.60),
        players=players,
    )


def player(name, recording):
    source = PLAYERS[name]
    settings = recording["players"].get(name, {})
    if not settings:
        return source
    return replace(
        source,
        width=settings.get("width", source.width),
        release=source.release * settings.get("release", 1),
    )


def velocity(e, recording, ordinal):
    """Map notated strength to a physical strike. Repeats alternate within their dynamic."""
    voice = PLAYERS[e.name]
    touch = recording["players"].get(e.name, {}).get("touch", 1.0)
    energy = e.vol * touch
    if e.name == "piano":
        # Put the singing voice on a brighter hammer attack without raising the fader.
        if recording["quality"] == "studio":
            line = e.role == "theme"
            layers = (
                (1, 3.2, 6.6, 8.9, 11.0, 13.0, 14.6, 16.1)
                if line
                else (1, 2.7, 4.9, 6.5, 8.0, 10.0, 12.8, 15.6)
            )
            value = np.interp(energy, (0, 0.22, 0.5, 0.7, 0.85, 1, 1.18, 1.42), layers)
            if e.key < 52:
                value = max(1, value - 0.5)
        else:
            value = 1.10 + 5.4 * energy + 8.4 * max(0, energy - 0.73)
        strength = (value - 0.5) / 16
    else:
        strength = 0.10 + 0.83 * (energy - voice.soft) / (voice.strong - voice.soft)
        if e.role == "theme" and voice.family in ("bowed", "wind", "brass", "plucked"):
            strength += 0.05
    delta = (0.0, -0.022, 0.027, -0.010)[ordinal % 4]
    return max(1, min(127, round(128 * (strength + delta))))


def grand(score):
    return score.recording.get("quality") == "studio" and any(
        e.name == "piano" for e in score.events
    )
