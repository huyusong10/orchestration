"""Editorial decisions are observable in rendered parts, not inferred from a style name."""

import unittest
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
import soundfile as sf

from orchestra import song, styles, transcription
from orchestra.data import load
from orchestra.projects import Project, compile_plan, open_project


def score():
    phrase = [["Ab", "Eb5 Ab5 G5:1 F5:1 .:1"], ["Db", "Db5:1 C5:1 Ab4:1 .:1"]]
    return dict(
        version=1,
        meter="4/4",
        bpm=120,
        key="Ab",
        phrases=[0, 8],
        sections=[dict(id="first", kind="verse", bars=phrase + deepcopy(phrase))],
        repeats=[[1, 3, 2, 0]],
        expression=[[0.5, 1.2]],
        voices={"chime": dict(role="motif", notes=[[2, 80, 0.5, 0.6]])},
    )


def project(folder, raw):
    return Project(Path(folder), dict(title="A", style="philharmonic"), raw, song.parse(raw))


class MusicalEvidence(unittest.TestCase):
    def test_spiral_album_keeps_the_line_and_distinct_replies(self):
        album = open_project("spiral-flow")
        original = open_project("spiral-v6")
        self.assertEqual(album.base_id, original.base_id)
        tracks = [row["style"] for row in album.settings["release"]["tracks"]]
        self.assertEqual(tracks, ["stage-grand", "concert-piano", "piano-concerto"])
        parts = {}
        for style in tracks:
            score = compile_plan(album, style).score
            before = compile_plan(original, style).score

            def melody(s):
                return [(e.beat, e.key, e.dur) for e in s.events if e.role == "theme"]

            self.assertEqual(melody(score), melody(before))
            self.assertEqual(score.recording["quality"], "studio")
            self.assertEqual(score.recording["space"], "airy")
            parts[style] = score.events

        # The solo takes the answer that is left to the strings in the concerto.
        for bar in (11, 46):
            start = album.song.clock.bar_beat(bar, 2)
            solo, concerto = [
                [e for e in parts[k] if start <= e.beat < start + 1.5] for k in tracks[1:]
            ]
            self.assertEqual([e.key for e in solo], [55, 58, 60])
            self.assertTrue(any(e.name != "piano" for e in concerto))

        for style in tracks[1:]:
            # Both versions keep the descending answer and the closer register
            # under the repeated B-flat. The high coda still has room to open up.
            piano = [e for e in parts[style] if e.name == "piano"]
            self.assertEqual(
                [max(e.key for e in piano if e.beat == t) for t in (46.5, 47.5, 48, 48.5, 49)],
                [67, 65, 63, 60, 58],
            )
            self.assertEqual([e.key for e in piano if 208 < e.beat < 209], [65, 63, 60])
            self.assertGreater(max(e.key for e in piano if 428 < e.beat < 430), 79)

        # The three repeated notes grow out of the trumpet's sustained note.
        lead = [e for e in parts["stage-grand"] if e.role == "theme"]
        ix = next(i for i, e in enumerate(lead) if e.beat == 265.5)
        trumpet, *strings = lead[ix - 1 : ix + 3]
        self.assertEqual(trumpet.name, "trumpet")
        self.assertTrue(all(e.key == trumpet.key and e.name == "violin1" for e in strings))
        self.assertTrue(all(a.vol < b.vol for a, b in zip(strings, strings[1:])))

    def test_reprise_checks_attacks_rests_and_actual_octaves(self):
        raw = score()
        song.parse(raw)
        for row in ("Eb5 Ab4 G5:1 F5:1 .:1", "Eb5:1 Ab5 G5 F5:1 .:1"):
            raw["sections"][0]["bars"][2][1] = row
            with self.assertRaisesRegex(ValueError, "repeats"):
                song.parse(raw)

    def test_phrases_are_not_sliced_by_desk_ranges_or_script(self):
        with TemporaryDirectory() as folder:
            p = project(folder, score())
            for st in ("philharmonic", "acg-symphonic"):
                plan = compile_plan(p, st)
                notes = [e for e in plan.score.events if e.role == "theme"]
                self.assertEqual([e.key for e in notes], [k for _, k, _ in p.song.melody])
                self.assertTrue(set(plan.report()["review"]["handoffs"]) <= {8})
                self.assertTrue(any(e.beat == 2 and e.key == 80 for e in plan.score.events))
            p.settings["arrangements"] = {"philharmonic": dict(script=True)}
            (p.folder / "arrangement.py").write_text(
                "def arrange(song,events,choices):\n"
                '    i=next(i for i,e in enumerate(events) if e.role=="theme" and e.beat==.5)\n'
                "    events[i]=events[i]._replace(key=events[i].key-12)\n"
            )
            with self.assertRaisesRegex(ValueError, "phrase"):
                compile_plan(p)

    def test_guides_and_invalid_edits(self):
        p = project(".", score())
        self.assertTrue(all(e.role == "theme" for e in p.base("melody").events))
        self.assertFalse(any(e.key == 80 and e.beat == 2 for e in p.base().events))
        self.assertTrue(any(e.key == 80 and e.beat == 2 for e in p.base("reduction").events))
        for bad in [
            dict(phrases=[0, 0.25]),
            dict(expression=[[1, 2]]),
            dict(evidence=dict(source="piano", offset=0, notes=[0.5])),
            dict(voices=dict(v=dict(role="bass", notes=[[15, 40, 2, 0.5]]))),
        ]:
            with self.assertRaises(ValueError):
                song.parse({**score(), **bad})

    def test_a_sparse_style_leaves_the_melody_and_figures_alone(self):
        p = project(".", score())
        original = compile_plan(p)
        p.settings["arrangements"] = {
            "philharmonic": {"overrides": {"ensemble": {"density": 0, "answers": "off"}}}
        }
        sparse = compile_plan(p)
        self.assertLess(len(sparse.score.events), len(original.score.events))
        self.assertEqual(
            [e for e in sparse.score.events if e.role == "theme"],
            [e for e in original.score.events if e.role == "theme"],
        )
        for patch in [
            dict(clearance=15),
            dict(answers="unknown"),
            dict(density=-1),
            dict(register="note"),
        ]:
            with self.assertRaises(ValueError):
                styles.overrides(styles.read("acg-symphonic"), {"ensemble": patch})

    def test_analysis_on_unseen_tones_preserves_octaves_gaps_and_source(self):
        rate = 16000
        with TemporaryDirectory() as folder:
            p = project(folder, score())
            original = deepcopy(p.source)
            y = np.zeros(4 * rate)
            keys = [60, 64, 67, 62]
            for j, key in enumerate(keys):
                start = round((j + 0.25) * rate)
                t = np.arange(rate // 2) / rate
                y[start : start + len(t)] = 0.3 * np.sin(
                    2 * np.pi * 440 * 2 ** ((key - 69) / 12) * t
                )
            path = p.folder / "input.wav"
            sf.write(path, np.tile(y, 2), rate)
            result = transcription.analyze(p, path, "vocal", 0)
            raw = load(result["draft"])
            seq = song.parse(raw).melody
            self.assertEqual([k for t, k, d in seq], keys * 2)
            self.assertTrue(
                all(
                    abs(t - i * 2 - 0.5) <= 0.125 and 0.75 <= d <= 1.25
                    for i, (t, k, d) in enumerate(seq)
                )
            )
            self.assertEqual(p.source, original)
            self.assertNotIn("voices", raw)
            self.assertTrue(load(result["candidates"])["notes"][0]["candidates"])

    def test_repeated_audio_does_not_need_a_perfect_score(self):
        c = open_project("lanterns").song.clock
        a, b, c1 = [round(c.beat_time(t) * 16000) for t in (0, 6, 12)]
        y = np.random.default_rng(20).normal(size=round(c.duration * 16000))
        y[b:c1] = np.resize(y[a:b], c1 - b)
        reps = transcription.repeat_candidates(y, c, 0.24)
        self.assertTrue(
            any(r["first"] == 1 and r["again"] == 3 and r["correlation"] > 0.94 for r in reps)
        )

    def test_strong_second_partial_does_not_lift_repeated_piano_keys_an_octave(self):
        c = project(".", score()).song.clock
        rate = 16000
        y = np.zeros(rate * 9)
        for j, k in enumerate((62, 62, 66, 67)):
            t = np.arange(rate // 2) / rate
            ph = 2 * np.pi * 440 * 2 ** ((k - 69) / 12) * t
            first = round((j * 0.5 + 0.24) * rate)
            y[first : first + len(t)] = np.exp(-t * 4) * (
                0.17 * np.sin(ph) + 0.65 * np.sin(2 * ph) + 0.19 * np.sin(3 * ph)
            )
        notes = transcription.track(c, y, "piano", 0.24)
        self.assertEqual([n["key"] for n in notes], [62, 62, 66, 67])
