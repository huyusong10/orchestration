"""Concert-pitch desk assignments and supported articulations."""

# (stage position, gain, group)
assign = {
    "piano": (-0.05, 1.04, "piano"),
    "tambourine": (0.38, 0.78, "metal"),
    "chimes": (-0.29, 0.75, "metal"),
    "solo": (-0.16, 0.84, "strings"),
    "piccolo": (-0.24, 0.801, "wind"),
    "bassoon": (0.21, 0.92, "wind"),
    "triangle": (0.32, 0.842, "metal"),
    "violin1": (-0.35, 0.92, "strings"),
    "section": (0.04, 0.9, "strings"),
    "violin2": (0.32, 0.88, "strings"),
    "viola": (0.12, 1, "strings"),
    "cello": (0.29, 1.05, "cello"),
    "bass": (0.16, 1.24, "bass"),
    "vlnshort": (-0.41, 1.11, "short"),
    "violashort": (0.14, 0.87, "short"),
    "celloshort": (0.26, 0.99, "short"),
    "flute": (-0.18, 0.90, "wind"),
    "clarinet": (-0.084, 1, "wind"),
    "oboe": (0.128, 0.82, "wind"),
    "horn": (-0.13, 1, "brass"),
    "horns": (-0.233, 1.01, "brass"),
    "trombone": (0.23, 0.89, "brass"),
    "tuba": (0.31, 1.18, "brass"),
    "trumpet": (0.091, 0.79, "brass"),
    "guitar": (-0.75, 1.0, "harp"),
    "harp": (-0.37, 0.9, "harp"),
    "bells": (-0.08, 0.851, "bells"),
    "susp": (-0.33, 0.71, "metal"),
    "cymbal": (0.255, 0.76, "metal"),
    "swell": (0.055, 0.72, "metal"),
    "timpani": (-0.095, 1.16, "timp"),
    "timproll": (-0.092, 0.89, "timp"),
    "snare": (0.205, 1.003, "snare"),
    "bassdrum": (0.042, 1.48, "drums"),
}


def group(e):
    bus = assign[e.name][-1]
    if e.role == "theme":
        if bus in ("strings", "cello", "short"):
            return "melody"
        if bus in ("wind", "lowwind"):
            return "reed"
        if bus in ("brass", "heavy"):
            return "fanfare"
    if e.style == "pizz":
        return "short"
    return bus


# Supported sounding ranges, including a few semitones of transposition from the nearest sample.
RANGES = dict(
    piano=(21, 108),
    violin1=(55, 94),
    violin2=(55, 94),
    solo=(55, 91),
    section=(29, 93),
    viola=(48, 86),
    cello=(36, 79),
    bass=(28, 52),
    vlnshort=(55, 91),
    violashort=(48, 86),
    celloshort=(36, 77),
    flute=(60, 96),
    clarinet=(50, 91),
    oboe=(58, 89),
    piccolo=(74, 103),
    bassoon=(34, 69),
    horn=(35, 77),
    horns=(40, 77),
    trumpet=(54, 84),
    trombone=(40, 72),
    tuba=(24, 58),
    guitar=(40, 84),
    harp=(28, 101),
    bells=(76, 108),
    timpani=(36, 58),
    timproll=(36, 58),
)
FIXED = dict(
    bassdrum=36, snare=38, cymbal=49, susp=57, swell=55, triangle=81, tambourine=54, chimes=84
)
RANGES.update({name: (p, p) for name, p in FIXED.items()})


def articulations(name):
    if name in ("guqin", "guzheng"):
        return ["pluck", "sing", "slide", "harmonic", "mute"] + (
            ["trem"] if name == "guzheng" else []
        )
    if name == "piano":
        return ["key", "sing"]
    if name in FIXED or name == "timpani":
        return ["hit"]
    if name == "timproll":
        return ["roll"]
    if name in ("choirhigh", "choirlow"):
        return ["air"]
    if name in (
        "guitar",
        "harp",
        "harp2",
        "bells",
        "celeste",
        "tubular",
        "vibraphone",
        "marimba",
        "xylo",
    ):
        return ["pluck"]
    if name.endswith("short"):
        return ["spic", "pizz"]
    common = ["leg", "air", "sing"]
    if name in ("violin1", "violin2"):
        return common + ["spic", "pizz", "trem"]
    if name in ("viola", "cello"):
        return common + ["spic", "pizz"]
    if name in ("horn", "horns", "trumpet", "trombone", "tuba", "flute", "clarinet"):
        return common + ["marc"]
    return common


def catalog():
    from .bank import FOLDERS
    from .voicing import describe

    def source(name):
        if name == "guqin":
            return "RafaelCaro / Freesound 176266 + modelled sustain"
        if name == "guzheng":
            return "Pufermufin / Freesound 396868 + modelled sustain"
        if name == "guitar":
            return "Modelled steel string + VSCO CE harp"
        if name in DESKS and name not in {
            "belltree",
            "gong",
            "sleigh",
            "marimba",
            "xylo",
            "tubular",
        }:
            return "Sonatina Symphonic Orchestra"
        return "VSCO CE"

    return {
        name: dict(
            pitch=RANGES[name],
            articulations=articulations(name),
            bus=assign[name][2],
            voice=describe(name),
            studio_source="Salamander Grand Piano v3" if name == "piano" else source(name),
            sources=dict(portable=source(name), hybrid=FOLDERS.get(name, source(name))),
        )
        for name in assign
    }


# Each additional desk owns its stage position, concert range and GM reduction channel.
# SSO is sampled independently of the VSCO players on the original stands.
DESKS = {
    # pan, gain, bus, first key, last key, MIDI family
    "guqin": (-0.205, 1.0, "guqin", 36, 78, 6),
    "guzheng": (0.222, 0.965, "guzheng", 38, 89, 7),
    "firsts": (-0.49, 0.96, "strings", 55, 94, 10),
    "seconds": (0.47, 0.98, "strings", 55, 93, 11),
    "altos": (-0.05, 0.93, "strings", 48, 83, 12),
    "celli": (0.37, 1.06, "cello", 36, 75, 13),
    "basses": (0.26, 1.1, "bass", 27, 55, 14),
    "cellosolo": (0.09, 0.93, "cello", 36, 77, 13),
    "flutes": (-0.32, 0.90, "wind", 60, 96, 0),
    "oboes": (0.24, 0.80, "wind", 58, 87, 1),
    "coranglais": (0.18, 0.89, "wind", 52, 79, 1),
    "clarinets": (-0.18, 0.98, "wind", 50, 86, 2),
    "bassclarinet": (-0.075, 1.0, "lowwind", 36, 72, 2),
    "bassoons": (0.32, 0.96, "lowwind", 34, 69, 2),
    "contrabassoon": (0.29, 1.04, "lowwind", 24, 56, 2),
    "horn2": (-0.34, 1, "brass", 39, 76, 3),
    "horn4": (-0.43, 1, "brass", 38, 73, 3),
    "trumpets": (0.24, 0.8, "brass", 55, 84, 4),
    "trombones": (0.32, 0.87, "brass", 40, 71, 5),
    "basstrombone": (0.38, 0.96, "heavy", 29, 63, 5),
    "harp2": (0.44, 0.93, "harp", 33, 96, 6),
    "celeste": (0.23, 0.91, "mallets", 60, 96, 7),
    "vibraphone": (-0.2, 0.78, "mallets", 53, 89, 7),
    "choirhigh": (-0.28, 0.98, "choir", 64, 84, 12),
    "choirlow": (0.29, 1.0, "choir", 43, 66, 12),
    "marimba": (0.35, 0.87, "mallets", 42, 89, 7),
    "xylo": (-0.42, 0.71, "mallets", 66, 99, 7),
    "tubular": (-0.09, 0.88, "mallets", 60, 78, 7),
    "belltree": (0.41, 0.74, "metal", 85, 85, 9),
    "sleigh": (-0.33, 0.62, "metal", 83, 83, 9),
    "gong": (0.15, 0.84, "heavy", 52, 52, 9),
}
for _name, (_pan, _gain, _bus, _lo, _hi, _channel) in DESKS.items():
    assign[_name] = (_pan, _gain, _bus)
    RANGES[_name] = (_lo, _hi)
    if _lo == _hi:
        FIXED[_name] = _lo
