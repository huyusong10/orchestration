"""Compatibility entry for the original concert score and its automation."""

from orchestra.metadata import DEFAULT_COVER
from orchestra.model import Score, Timeline


def score():
    from . import spiral as s
    from .arrange import events

    clock = Timeline(
        s.markers,
        {1: (4, 4)},
        {1: s.KEY},
        tuple(range(0, 4 * (s.LAST_BAR + 1), 4)),
        s.grid,
        s.seconds,
        s.tempi,
        s.DURATION,
        s.LEAD_IN,
    )
    curves = dict.fromkeys(
        ("melody", "reed", "fanfare"),
        [
            (1, 0.18),
            (8, 0),
            (13, 0.44),
            (17, 0.42),
            (25, 0),
            (42, 0),
            (43, 0.6),
            (51, 0.4),
            (52, 0.42),
            (60, 0),
            (76, 0),
            (77, 0.68),
            (81, 0.4),
            (85, 0.8),
            (92, 0.45),
            (93, 0.94),
            (99, 0.5),
            (100, 0.25),
            (109, 0),
        ],
    )
    curves.update(
        dict.fromkeys(
            ("brass", "wind"),
            [
                (1, 0),
                (42, 0),
                (44, -0.72),
                (51, 0),
                (61, -0.58),
                (76, -0.42),
                (77, 0),
                (100, 0),
                (101, -0.66),
                (109, 0),
            ],
        )
    )
    curves["master"] = [
        (1, 0.26),
        (5, 0.63),
        (7, -0.24),
        (8.25, -0.36),
        (8.55, 0.56),
        (12, 0.29),
        (16, 0),
        (17, -0.15),
        (24, 0),
        (25, -0.23),
        (26, 0.12),
        (33, -0.34),
        (34, 0.12),
        (40, 0),
        (42, -0.32),
        (43, 0.06),
        (44, 0.29),
        (51, 0.22),
        (52, -0.83),
        (59, 0),
        (60, -0.24),
        (61, 0.19),
        (68, -0.11),
        (69, 0.36),
        (76, 0.08),
        (77, -0.74),
        (80, -0.61),
        (81, -0.19),
        (84, 0),
        (85, 0.27),
        (89, 0.22),
        (92, -0.25),
        (92.47, -1.8),
        (96, -1.17),
        (99, 0.21),
        (100, -0.63),
        (100.85, 0.21),
        (101, 0.74),
        (105, 0.65),
        (108, 0.7),
        (109, 0.25),
        (112, 0.21),
        (114, 0),
        (116, -0.69),
        (117, -0.13),
        (118, -1.48),
    ]
    return Score(
        s.MIDI_TITLE,
        s.BASENAME,
        s.TAGS,
        clock,
        events,
        curves=curves,
        credit=s.MIDI_CREDIT,
        legacy=True,
        cover=DEFAULT_COVER.read_bytes(),
    )
