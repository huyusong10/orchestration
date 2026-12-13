"""Executable examples of lead preservation, profile boundaries and interchange."""

import tempfile
import unittest
from contextlib import redirect_stdout
from copy import deepcopy
from io import StringIO
from pathlib import Path
from unittest.mock import patch

import mido
import numpy as np
import soundfile as sf

from orchestra import exchange, master, metadata, projects, song, studio, styles, transitions
from orchestra.data import dump, load
from orchestra.midi import write_midi
from orchestra.paths import SR
from orchestra.projects import Project, compile_plan, open_project


def template():
    return dict(
        version=1,
        key="Dm",
        meter="3/4",
        bpm=102,
        sections=[
            dict(id="one", kind="verse", bars=[["Dm", "D4:1 F4 A4:1.5"], ["Bb", "_:1 .:1 C5:1"]]),
            dict(
                id="two",
                kind="chorus",
                meter="6/8",
                key="F",
                bpm=133,
                bars=[["C7/E F", "D5 E5 F5:1 C5:1"]],
            ),
            dict(id="three", kind="finale", meter="5/4", bars=[["Gm7 C7", "D5:2 Bb4:1 C5:2"]]),
        ],
    )


class Projects(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.silence = redirect_stdout(StringIO())
        self.silence.__enter__()
        self.addCleanup(self.silence.__exit__, None, None, None)

    def project(self):
        p = open_project("lanterns")
        p.folder = self.root / "score"
        p.folder.mkdir(exist_ok=True)
        return p

    def test_master_review_follows_the_clock_and_checks_release_files(self):
        p = self.project()
        with self.assertRaises(ValueError):
            studio.album(p)
        p.settings["release"] = dict(
            album="舟 · Boat",
            tracks=[
                dict(style="philharmonic", title="舟"),
                dict(style="concert-piano", title="船"),
            ],
        )
        # High decoration while A4 is held, then a turn from A4 to G4-F4-G4
        # during the rest before D5. Only the latter is part of the fill.
        p.settings["piano_phrases"] = dict(
            base=p.base_id,
            passages=[
                dict(
                    start=10.6,
                    end=12,
                    notes=[
                        [11, 86, 0.2, 0.2],
                        [11.5, 67, 0.1, 0.2],
                        [11.65, 65, 0.1, 0.2],
                        [11.8, 67, 0.1, 0.2],
                    ],
                )
            ],
        )
        plans = [compile_plan(p, t["style"]) for t in p.settings["release"]["tracks"]]
        turns = plans[0].report()["review"]["wind_handoffs"]
        after_rest = next(i for i, row in enumerate(turns) if row["rest_beats"] > 0)
        entry = turns[after_rest]["at_s"]

        def render_tone(score, folder):
            t = np.arange(score.frames) / SR
            # Step up 6 dB after a rest, then change colour without a gain step.
            level = np.where(t < entry, 0.08, 0.16) * np.clip(score.clock.duration - t - 1, 0, 1)
            hz = np.where(t < turns[after_rest + 1]["at_s"], 400, 1600)
            x = level * np.sin(2 * np.pi * hz * t)
            path = folder / "tone.wav"
            sf.write(path, np.column_stack((x, -x)), SR, subtype="FLOAT")
            return master.master(folder, score, path)

        with patch.object(studio, "run", side_effect=render_tone):
            for plan in reversed(plans):
                studio.build(plan)
        album = studio.album(p)
        self.assertEqual([t["style"] for t in album["tracks"]], ["philharmonic", "concert-piano"])
        review = transitions.review(plans[0])
        self.assertEqual(review["total"], len(p.song.melody) - 1)
        self.assertEqual(review["wav_sha256"], album["tracks"][0]["wav_sha256"])
        winds = transitions.review(plans[0], "wind")["rows"]
        self.assertEqual(winds, [r for r in review["rows"] if r["wind_change"]])
        self.assertEqual([round(r["time_s"], 3) for r in winds], [r["at_s"] for r in turns])
        for ms in (90, 155, 220):
            for metric in ("head", "edge"):
                self.assertAlmostEqual(winds[after_rest][f"{metric}_{ms}_dB"], 6, delta=0.2)
        self.assertGreater(winds[after_rest + 1]["spectrum_distance"], 0.95)
        self.assertGreater(winds[after_rest]["rest_ms"], 0)
        self.assertIn(winds[after_rest], transitions.review(plans[0], "extremes")["rows"])
        self.assertEqual(transitions.review(plans[1], "wind")["selected"], 0)
        paired = transitions.review(plans[0], "wind", plans[1])
        self.assertEqual(paired["selected"], len(winds))
        self.assertTrue(all(not row["prior_wind_change"] for row in paired["rows"]))
        self.assertEqual(paired["median_abs_db"], paired["against"]["median_abs_db"])
        turn = paired["rows"][after_rest]
        self.assertEqual(turn["prior_piano_above"], 12)
        self.assertEqual(turn["prior_piano_fill_midi"], [67, 65, 67])
        self.assertEqual(turn["prior_backtrack"], 4)
        self.assertEqual(turn["prior_return_interval"], 7)
        with self.assertRaises(ValueError):
            transitions.review(plans[0], against=compile_plan(open_project("spiral-flow")))
        # Neither a changed file nor an unrelated earlier version may stand in for this master.
        Path(album["tracks"][0]["wav"]).write_bytes(b"corrupt")
        with self.assertRaises(ValueError):
            transitions.review(plans[0])
        with self.assertRaises(ValueError):
            studio.album(p)
        with self.assertRaises(FileNotFoundError):
            transitions.review(compile_plan(p, "philharmonic", seed=p.seed + 1))

    def test_release_tracks_are_ordered_and_isolated_from_other_arrangements(self):
        project = open_project("spiral-v6")
        tracks = project.settings["release"]["tracks"]
        for n, track in enumerate(tracks, 1):
            tags = compile_plan(project, track["style"]).report()["metadata"]
            self.assertEqual(tags["track"], f"{n}/{len(tracks)}")
            self.assertEqual(tags["title"], track["title"])
            self.assertEqual(tags["album"], project.settings["release"]["album"])
            self.assertEqual(tags["composer"], project.settings["composer"])
        extra = compile_plan(project, "qin-zheng").report()["metadata"]
        self.assertNotIn("track", extra)
        self.assertIn("credits", extra)
        self.assertEqual(extra["comment"], metadata.COMMENT)
        self.assertNotIn("track", project.base().tags)

    def test_release_validation_and_project_cover_override(self):
        p = self.project()
        original = compile_plan(p)
        self.assertEqual(original.score.cover, metadata.DEFAULT_COVER.read_bytes())
        cover = p.folder / "cover.png"
        cover.write_bytes((metadata.DEFAULT_COVER.parent / "avatar.png").read_bytes())
        changed = compile_plan(p)
        self.assertEqual(changed.score.cover, cover.read_bytes())
        self.assertNotEqual(changed.identity, original.identity)
        self.assertEqual(changed.score.events, original.score.events)
        track = dict(style=p.settings["style"], title="灯舟 / Lanterns")
        with patch.object(projects, "PROJECTS", self.root):
            for tracks in ([], [track, track], [dict(track, title="")]):
                p.settings["release"] = dict(album="灯舟", tracks=tracks)
                dump(p.folder / "project.json", p.settings)
                with self.assertRaises(ValueError):
                    open_project(p.folder.name)

    def test_all_styles_keep_the_same_source_in_two_meters(self):
        styles_on_disk = sorted(f.parent.name for f in styles.STYLES.glob("*/profile.json"))
        self.assertTrue(
            {"stage-light", "epic-cinematic", "intimate-chamber"} <= set(styles_on_disk)
        )
        for name in ("lanterns", "spiral-v3"):
            project = open_project(name)
            original = deepcopy(project.source)
            base = project.base_id
            variants = set()
            for style in styles_on_disk:
                with self.subTest(project=name, style=style):
                    plan = compile_plan(project, style)
                    events = plan.score.events
                    melody = [(e.beat, e.key % 12, e.dur) for e in events if e.role == "theme"]
                    self.assertEqual(melody, [(t, k % 12, d) for t, k, d in project.song.melody])
                    self.assertEqual(plan.project.base_id, base)
                    self.assertEqual(plan.score.clock.duration, project.base().clock.duration)
                    variants.add(
                        tuple((e.name, e.beat, e.key, e.style) for e in events if e.role != "theme")
                    )
            self.assertEqual(project.source, original)
            self.assertEqual(len(variants), len(styles_on_disk))

    def test_clock_ties_and_midi_signature_changes(self):
        raw = template()
        src = song.parse(raw)
        self.assertEqual(src.melody[2][2], 2.5)
        self.assertEqual(src.clock.bar_beat(5), 14)
        p = Project(self.root, dict(title="试奏 · Étude", style="intimate-chamber"), raw, src)
        s = compile_plan(p).score
        out = self.root / "mix.mid"
        write_midi(out, s)
        seq = mido.MidiFile(out, charset="utf8")
        self.assertAlmostEqual(seq.length + s.clock.lead_in, s.clock.duration, places=2)
        self.assertEqual(
            [(m.numerator, m.denominator) for m in seq if m.type == "time_signature"],
            [(3, 4), (6, 8), (5, 4)],
        )
        self.assertEqual([m.key for m in seq if m.type == "key_signature"], ["Dm", "F"])
        self.assertLess(len(seq.tracks), 17)
        for bad in ["_:3", "C4:2", ".:2 _:1", "D4:0 .:3", "D4:1/0", "Q4:3"]:
            raw["sections"][0]["bars"][0][1] = bad
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                song.parse(raw)

    def test_fixed_and_bounded_variants(self):
        p = self.project()
        a = compile_plan(p, seed=12)
        self.assertEqual(a.identity, compile_plan(p, seed=12).identity)
        p.settings["arrangements"] = {
            "acg-symphonic": dict(
                sections={
                    sec.id: dict(freedom=0, leads=["solo", "clarinet"]) for sec in p.song.sections
                }
            )
        }
        a, b = [compile_plan(p, seed=seed) for seed in (3, 93)]
        self.assertEqual(a.score.events, b.score.events)
        self.assertEqual({e.name for e in a.score.events if e.role == "theme"}, {"solo"})
        p.settings["arrangements"]["acg-symphonic"]["sections"]["river"]["freedom"] = 1
        c = compile_plan(p, seed=3)
        end = p.song.clock.bar_beat(5)
        self.assertEqual(
            {e.name for e in c.score.events if e.role == "theme" and e.beat < end}, {"clarinet"}
        )
        self.assertEqual(
            [e for e in a.score.events if e.beat >= end],
            [e for e in c.score.events if e.beat >= end],
        )
        self.assertNotEqual(a.output, c.output)
        self.assertEqual(a.project.base_dir, c.project.base_dir)

    def test_horn_line_keeps_its_intervals_when_a_whole_phrase_fits(self):
        raw = dict(
            version=1,
            key="C",
            bpm=118,
            meter="4/4",
            sections=[dict(id="line", kind="verse", bars=[["C", "C5 G5 C6 G5 E5 G5 E5 C5"]])],
        )
        cfg = dict(
            title="octaves",
            style="epic-cinematic",
            arrangements={"epic-cinematic": dict(sections={"line": dict(leads=["horn"])})},
        )
        p = Project(self.root, cfg, raw, song.parse(raw))
        lead = [e.key for e in compile_plan(p).score.events if e.role == "theme"]
        self.assertEqual(np.diff(lead).tolist(), np.diff([k for _, k, _ in p.song.melody]).tolist())
        p.settings["melody"] = "exact"
        with self.assertRaisesRegex(ValueError, "horn"):
            compile_plan(p)

    def test_score_constraints_after_custom_arrangement(self):
        p = self.project()
        p.settings["arrangements"] = {"acg-symphonic": dict(script=True)}
        script = p.folder / "arrangement.py"
        script.write_text(
            'def arrange(song,events,choices):\n    events[:]=[e for e in events if e.role!="theme"]\n'
        )
        with self.assertRaisesRegex(ValueError, "melody"):
            compile_plan(p)
        p.settings["melody"] = "free"
        self.assertTrue(compile_plan(p).score.events)
        script.write_text(
            'def arrange(song,events,choices):\n    events.append(events[0]._replace(name="flute",style="pizz"))\n'
        )
        with self.assertRaisesRegex(ValueError, "flute"):
            compile_plan(p)
        p.settings["exclude"] = ["violin1"]
        with self.assertRaises(ValueError):
            compile_plan(p, "romantic-strings")

    def test_style_draft_reference_feedback_precedence_and_no_overwrite(self):
        src = self.root / "reference.wav"
        t = np.arange(44100 * 3) / 44100
        sf.write(src, 0.38 * np.sin(2 * np.pi * 440 * t) * (np.sin(t * np.pi * 4) ** 6), 44100)
        with patch.multiple(styles, STYLES=self.root / "packs", DRAFTS=self.root / "drafts"):
            import shutil

            shutil.copytree(
                projects.ROOT / "styles" / "acg-symphonic", styles.STYLES / "acg-symphonic"
            )
            original = styles.read("acg-symphonic")
            a = styles.draft(
                "test",
                brief="灵动，less brass，拨弦主歌，慢慢升温",
                reference=src,
                region=(0, 2.5),
                settings=["mix.room=0.41"],
            )
            self.assertEqual(a["profile"]["mix"]["room"], 0.41)
            self.assertIn("慢慢升温", a["source"]["unresolved"])
            self.assertIn("pizzicato", a["profile"]["sections"]["verse"]["layers"])
            self.assertEqual(a["source"]["reference"]["region_s"], [0, 2.5])
            self.assertNotIn(str(src), str(a))
            self.assertEqual(original, styles.read("acg-symphonic"))
            styles.publish("test", "OK")
            b = styles.draft("fork", base="test", brief="不要明亮", settings=["mix.gains.bells=-2"])
            self.assertEqual(b["profile"]["mix"]["air_db"], a["profile"]["mix"]["air_db"])
            self.assertEqual(styles.read("test"), a["profile"])
            with self.assertRaises(ValueError):
                styles.draft("test", brief="bright")
            with self.assertRaises(ValueError):
                styles.draft("../unsafe", brief="bright")
            for setting in [
                "mix.rom=0",
                'sections.build.layers=["typo"]',
                "performance.timing=42",
                'sections.verse.leads=["bells"]',
            ]:
                with self.subTest(setting=setting), self.assertRaises(ValueError):
                    styles.draft("bad", settings=[setting])
            self.assertFalse((styles.DRAFTS / "bad").exists())

    def test_melody_round_trip_preserves_ties_and_harmony(self):
        p = self.project()
        p.source = template()
        p.song = song.parse(p.source)
        for fmt in ["midi", "musicxml"]:
            export = exchange.sheet(p, fmt)
            raw = exchange.import_line(Path(export["file"]), export["track"], deepcopy(p.source))
            parsed = song.parse(raw)
            self.assertEqual(parsed.melody, p.song.melody)
            self.assertEqual(parsed.harmony, p.song.harmony)
        overlap = self.root / "p.mid"
        seq = mido.MidiFile()
        seq.add_track().extend([mido.Message("note_on", note=k) for k in [60, 64]])
        seq.save(overlap)
        with self.assertRaises(ValueError):
            exchange.import_line(overlap, 1, p.source)

    def test_saved_base_restore_checksum_and_failed_build(self):
        p = self.project()
        dump(p.folder / "project.json", p.settings)
        dump(p.folder / "song.json", p.source)

        def render_fixture(score, dest):
            sf.write(
                dest / (score.basename + ".wav"),
                np.zeros((score.frames, 2), "f"),
                44100,
                subtype="PCM_24",
            )
            return {}

        with (
            patch.object(studio, "run", side_effect=render_fixture),
            patch.object(studio, "section_levels", return_value=[]),
        ):
            published = studio.build(compile_plan(p))
            second = studio.build(compile_plan(p, "piano-nocturne"))
            self.assertEqual(published["guide"], second["guide"])
            self.assertNotEqual(published["wav"], second["wav"])
            old = load(p.folder / "song.json")
            old["bpm"] += 10
            dump(p.folder / "song.json", old)
            with patch.object(projects, "PROJECTS", self.root):
                self.assertEqual(open_project("score", p.base_id).source, p.source)
                self.assertNotEqual(open_project("score").base_id, p.base_id)
        path = Path(published["wav"])
        previous = studio.checksum(path)
        with (
            patch.object(studio, "run", side_effect=ValueError("bad master")),
            self.assertRaises(ValueError),
        ):
            studio.build(compile_plan(p))
        self.assertEqual(previous, studio.checksum(path))
        Path(published["guide"]).write_bytes(b"corrupt")
        with self.assertRaises(ValueError):
            studio.base(p)

    def test_agent_commands_and_fork(self):
        import json
        import sys

        from orchestra import __main__ as app

        def cli(*args):
            data = StringIO()
            with patch.object(sys, "argv", ["orchestrate", *args, "--json"]), redirect_stdout(data):
                app.cli()
            return json.loads(data.getvalue())

        actions = cli("capabilities")
        self.assertTrue(set(actions["styles"]) >= set(["epic-cinematic", "stage-light"]))
        original = open_project("lanterns")
        demo = self.root / "lanterns"
        demo.mkdir()
        dump(demo / "project.json", original.settings)
        dump(demo / "song.json", original.source)
        with patch.object(projects, "PROJECTS", self.root):
            cli("new", "concert", "--brief", "Tokyo Philharmonic, brisk")
            self.assertEqual(cli("check", "concert")["style"], "philharmonic")
            cli("new", "river", "--from", "lanterns", "--style", "stage-light", "--brief", "爱乐")
            self.assertEqual(cli("check", "river")["style"], "stage-light")
            with self.assertRaises(ValueError):
                cli("new", "river")
            a = cli("check", "river")
            b = cli("check", "river", "--style", "clockwork", "--backend", "hybrid")
            self.assertEqual(a["base"], b["base"])
            self.assertNotEqual(a["identity"], b["identity"])
            self.assertEqual(b["backend"], "hybrid")
            line = cli("sheet", "river", "--format", "midi")
            cli(
                "new",
                "variant",
                "--melody",
                line["file"],
                "--track",
                str(line["track"]),
                "--from",
                "river",
            )
            self.assertEqual(open_project("variant").song.melody, original.song.melody)
            self.assertFalse((self.root / "river" / "outputs" / "base").exists())

    def test_comparison_aligns_the_same_pickup_and_volume(self):
        p = self.project()
        plans = [compile_plan(p, s) for s in ("clockwork", "stage-light")]
        sr = 44100
        for plan, vol in zip(plans, [0.05, 0.25]):
            directory = plan.output
            directory.mkdir(parents=True)
            wav = directory / "score.wav"
            t = np.arange(plan.score.frames) / sr
            tone = vol * np.sin(2 * np.pi * 440 * t)
            sf.write(wav, np.column_stack([tone, tone]), sr, subtype="PCM_24")
            dump(directory / "report.json", dict(wav_sha256=studio.checksum(wav)))
        result = studio.compare(plans, "lights", pickup=1, beats=3)
        y, rate = sf.read(result["file"])
        start = round(result["markers"][1]["start_s"] * rate)
        self.assertGreater(start, rate)
        self.assertAlmostEqual(np.std(y[:rate]), np.std(y[start : start + rate]), places=3)
        self.assertEqual([m["style"] for m in result["markers"]], ["clockwork", "stage-light"])
        self.assertEqual(result["base"], p.base_id)

    def test_measured_style_candidates_are_ranked_and_versioned(self):
        library = load(styles.STYLES / "auditions.json")
        for name, ref in library.items():
            ranked = styles.candidates(ref["measures"])
            self.assertEqual(ranked[0]["id"], name)
            self.assertEqual(ranked[0]["distance"], 0)
        with (
            patch.object(styles, "DRAFTS", self.root / "pending"),
            patch(
                "orchestra.reference.measure",
                return_value={"measures": library["romantic-strings"]["measures"]},
            ),
        ):
            auto = styles.draft("string-copy", reference="fixture")
            custom = styles.draft("picked", base="intimate-chamber", reference="fixture")
            self.assertEqual(auto["source"]["parent"], "romantic-strings")
            self.assertEqual(custom["source"]["parent"], "intimate-chamber")
            self.assertEqual(
                custom["profile"]["sections"]["verse"]["layers"],
                styles.read("intimate-chamber")["sections"]["verse"]["layers"],
            )

    def test_concert_phrasing_is_reusable_and_does_not_retime_the_source(self):
        from orchestra.instruments import group

        for name in ("lanterns", "spiral-v4"):
            p = open_project(name)
            a = compile_plan(p, "stage-grand")
            b = compile_plan(p, "stage-grand", choir=True)
            self.assertEqual(a.project.base_id, b.project.base_id)
            self.assertNotEqual(a.output, b.output)
            self.assertEqual([e for e in b.score.events if group(e) != "choir"], a.score.events)
            self.assertTrue(any(group(e) == "choir" for e in b.score.events))
            self.assertEqual(a.score.clock.duration, p.base().clock.duration)
            self.assertEqual(
                [(e.beat, e.key % 12, e.dur) for e in a.score.events if e.role == "theme"],
                [(t, k % 12, d) for t, k, d in p.song.melody],
            )
            self.assertEqual(a.identity, compile_plan(p, "stage-grand").identity)
        with self.assertRaises(ValueError):
            compile_plan(p, "stage-light", choir=True)

    def test_concert_dimensions_and_composite_meters(self):
        p = self.project()
        p.source = template()
        p.song = song.parse(p.source)
        a = compile_plan(p, "stage-grand")
        for option in ("agility", "grandeur", "drive", "brilliance", "color", "polyphony"):
            with self.subTest(option=option):
                p.settings["arrangements"] = {
                    "stage-grand": {"overrides": {"concert": {option: 0.0}}}
                }
                b = compile_plan(p, "stage-grand")
                self.assertEqual(a.project.base_id, b.project.base_id)
                self.assertNotEqual(a.score.events, b.score.events)
        for bad in ({"drive": 2}, {"drive": False}, {"fake": 0.4}):
            with self.assertRaises(ValueError):
                styles.overrides(a.profile, {"concert": bad})
        report = a.report()
        self.assertLessEqual(report["peak_desks"], report["desks"])
        self.assertEqual(report["desks"], len(set(e.name for e in a.score.events)))
        self.assertEqual(sum(r["events"] for r in report["sections"]), len(a.score.events))

    def test_philharmonic_passes_the_theme_between_instrument_families(self):
        from orchestra.instruments import group

        for name in ("lanterns", "spiral-v3"):
            p = open_project(name)
            for seed in (1, 29, 1227):
                plan = compile_plan(p, "philharmonic", seed)
                theme = [e for e in plan.score.events if e.role == "theme"]
                families = {group(e) for e in theme}
                self.assertTrue({"melody", "reed"} <= families)
                if name == "spiral-v3":
                    self.assertTrue({"piano", "fanfare"} <= families)
                self.assertTrue({"piano", "harp", "harp2"} <= {e.name for e in plan.score.events})
                self.assertFalse(any(group(e) == "choir" for e in plan.score.events))
                self.assertEqual(plan.score.clock.duration, p.song.clock.duration)
        with patch.object(styles, "DRAFTS", self.root / "drafts"):
            result = styles.draft("stage", brief="爱乐乐团，明快")
            self.assertEqual(result["source"]["parent"], "philharmonic")
            self.assertEqual(result["source"]["unresolved"], [])
            self.assertEqual(
                styles.draft("other", brief="not philharmonic")["source"]["parent"], "acg-symphonic"
            )
            self.assertEqual(
                styles.draft("light", base="stage-light", brief="philharmonic")["source"]["parent"],
                "stage-light",
            )

    def test_authored_piano_passages_preserve_theme_and_strings(self):
        p = open_project("spiral-v6")
        for style in ("concert-piano", "piano-concerto"):
            before = deepcopy(p)
            del before.settings["piano_phrases"]
            old = compile_plan(before, style).score.events
            current = compile_plan(p, style).score.events

            def keep(events):
                return [
                    (e.name, e.key, e.beat, e.dur)
                    for e in events
                    if e.role == "theme" or e.name != "piano"
                ]

            self.assertEqual(keep(old), keep(current))
            # Approved descending answer under the first breath.
            self.assertEqual(
                [
                    max(e.key for e in current if e.beat == t and e.name == "piano")
                    for t in (46.5, 47.5, 48, 48.5, 49)
                ],
                [67, 65, 63, 60, 58],
            )
            self.assertNotEqual(old, current)
            stale = deepcopy(p)
            stale.settings["piano_phrases"]["base"] = "0" * 16
            self.assertEqual(compile_plan(stale, style).score.events, old)
        p.settings["piano_phrases"]["passages"][0]["notes"].append([51, 72, 0.5, 0.25])
        with self.assertRaises(ValueError):
            compile_plan(p, "concert-piano")

    def test_wind_handoffs_keep_a_playable_line_and_room_for_the_entry(self):
        p = open_project("spiral-v6")
        for style in ("stage-grand", "philharmonic"):
            plan = compile_plan(p, style)
            transfers = plan.report()["review"]["wind_handoffs"]
            self.assertTrue(transfers)
            # An octave leap written in the song must not become two octaves.
            for t in transfers:
                self.assertLessEqual(abs(t["interval"]), max(12, abs(t["source_interval"])))
            events = plan.score.events
            for lead in events:
                if lead.role != "theme" or lead.name not in (
                    "oboe",
                    "flute",
                    "horn",
                    "clarinet",
                    "trumpet",
                ):
                    continue
                self.assertFalse(
                    any(
                        e.name == lead.name
                        and e.role != "theme"
                        and e.beat < lead.beat + lead.dur - 1e-6
                        and e.beat + e.dur > lead.beat + 1e-6
                        for e in events
                    )
                )
        turns = compile_plan(p).report()["review"]["wind_handoffs"]
        for t in turns:
            if t["rest_beats"] < 1 and t["source_interval"] in (-5, -4, 1):
                self.assertEqual(t["interval"], t["source_interval"])

    def test_concert_piano_keeps_the_exposed_pickup_and_supports_other_meters(self):
        reference = open_project("spiral-v6")
        quiet = reference.song.clock.bar_beat(reference.song.clock.span("hush")[0])

        def pickup(score):
            return [
                (e.beat, e.key, e.dur)
                for e in score.events
                if e.role == "theme" and e.name == "piano" and quiet - 2.5 <= e.beat < quiet + 4
            ]

        expected = pickup(compile_plan(reference).score)
        self.assertTrue(expected and expected[0][0] < quiet)
        for style in ("concert-piano", "piano-concerto", "philharmonic"):
            self.assertEqual(pickup(compile_plan(reference, style).score), expected)
        for p in (reference, open_project("lanterns"), open_project("south-province")):
            a = compile_plan(p, "concert-piano")
            self.assertEqual({e.name for e in a.score.events}, {"piano"})
            self.assertNotEqual(a.score.events, p.base().events)
            self.assertTrue(any(e.role == "accomp" and e.key < 53 for e in a.score.events))
            self.assertEqual(a.identity, compile_plan(p, "concert-piano").identity)
            self.assertEqual(a.score.clock.duration, p.song.clock.duration)
            with self.assertRaises(ValueError):
                compile_plan(p, "concert-piano", choir=True)
        with patch.object(styles, "DRAFTS", self.root / "piano-drafts"):
            derived = styles.draft("recital-copy", brief="钢琴独奏")
            self.assertEqual(derived["source"]["parent"], "concert-piano")
            self.assertFalse(derived["source"]["unresolved"])
            self.assertEqual(
                compile_plan(reference, "recital-copy").score.events,
                compile_plan(reference, "concert-piano").score.events,
            )
            self.assertNotEqual(styles.default_for_brief("不需要钢琴独奏"), "concert-piano")

    def test_concerto_keeps_the_piano_in_front_and_gives_strings_independent_lines(self):
        p = open_project("spiral-v6")
        c = p.song.clock
        score = compile_plan(p, "piano-concerto").score
        self.assertEqual({e.name for e in score.events if e.role == "theme"}, {"piano"})
        strings = [e for e in score.events if e.name != "piano"]
        self.assertEqual(
            {e.name for e in strings},
            {"solo", "cellosolo", "firsts", "seconds", "altos", "celli", "basses"},
        )

        def entry(section):
            return c.bar_beat(c.span(section)[0])

        for a, b in (
            (0, entry("verse-1")),
            (entry("hush") - 2.5, entry("final")),
            (entry("resolve"), c.starts[-1]),
        ):
            self.assertFalse(any(e.beat < b and e.beat + e.dur > a for e in strings))
        for start, end in (("refrain-1", "turn"), ("refrain-2", "bridge"), ("final", "coda")):
            family = {e.name for e in strings if entry(start) <= e.beat < entry(end)}
            self.assertTrue({"firsts", "seconds", "altos", "celli", "basses"} <= family)
        bass_bars = {c.bar_at(e.beat) for e in strings if e.name == "basses"}
        allowed = {
            m
            for part in p.song.sections
            if part.kind in ("chorus", "finale")
            for m in range(part.first, part.end)
        }
        self.assertLessEqual(bass_bars, allowed)
        attacks = {e.beat for e in score.events if e.role == "theme"}
        answers = {
            e.name
            for e in strings
            if entry("bridge") <= e.beat < entry("hush") - 2.5
            and e.role == "counter"
            and e.beat not in attacks
        }
        self.assertTrue({"cellosolo", "solo"} <= answers)

    def test_concerto_pickup_replaces_an_existing_violin_reply_on_short_repeats(self):
        raw = dict(
            version=1,
            bpm=122,
            key="C",
            meter="4/4",
            sections=[
                dict(id="call", kind="chorus", bars=[["C", "C5:2 G4:1 A4:1"]]),
                dict(id="grow", kind="build", bars=[["G", "D4 E4 F4 G4 A4:1 B4:1"]]),
                dict(id="repeat", kind="chorus", bars=[["C", "C5:1 . G4 A4 B4 C5:1"]]),
                dict(id="answer", kind="chorus", bars=[["Am", "_:1 C5 G4 A4:1 B4:1"]]),
                dict(id="end", kind="coda", bars=[["C", "C5:4"]]),
            ],
        )
        p = Project(
            self.root,
            dict(title="回旋", style="piano-concerto", melody="exact"),
            raw,
            song.parse(raw),
        )
        s = compile_plan(p).score
        boundary = s.clock.bar_beat(s.clock.span("answer")[0])
        violin = [e for e in s.events if e.name == "solo"]
        self.assertTrue(any(boundary - 2.5 <= e.beat < boundary for e in violin))
        self.assertTrue(all(a.beat + a.dur <= b.beat + 1e-7 for a, b in zip(violin, violin[1:])))

    def test_concerto_is_an_independent_reusable_profile(self):
        with patch.object(styles, "DRAFTS", self.root / "draft"):
            d = styles.draft("keys-and-strings", brief="钢琴协奏")
            self.assertEqual(d["source"]["parent"], "piano-concerto")
            self.assertFalse(d["source"]["unresolved"])
            self.assertEqual(styles.default_for_brief("Piano Concerto"), "piano-concerto")
            self.assertNotEqual(styles.default_for_brief("避免钢琴协奏"), "piano-concerto")
            p = self.project()
            score = compile_plan(p, "keys-and-strings").score
            self.assertEqual(score.events, compile_plan(p, "piano-concerto").score.events)
            self.assertEqual({e.name for e in score.events if e.role == "theme"}, {"piano"})
            self.assertTrue(any(e.name == "cellosolo" for e in score.events))

    def test_concert_styles_respect_project_choices_and_fail_on_conflicts(self):
        p = self.project()
        p.settings["arrangements"] = {"philharmonic": {"sections": {"river": {"leads": ["flute"]}}}}
        a = compile_plan(p, "philharmonic")
        stop = a.score.clock.bar_beat(a.score.clock.span("river")[1])
        self.assertEqual(
            {e.name for e in a.score.events if e.role == "theme" and e.beat < stop}, {"flute"}
        )
        for style in ("concert-piano", "piano-concerto"):
            for conflict in (dict(leads=["flute"]), dict(layers=["canopy"])):
                p.settings["arrangements"] = {style: {"sections": {"river": conflict}}}
                with self.assertRaises(ValueError):
                    compile_plan(p, style)
            with self.assertRaises(ValueError):
                compile_plan(self.project(), style, choir=True)
        with self.assertRaises(ValueError):
            styles.overrides(styles.read("philharmonic"), {"phrasing": "unknown"})
        with self.assertRaises(ValueError):
            styles.overrides(
                styles.read("concert-piano"), {"sections": {"verse": {"layers": ["canopy"]}}}
            )
        p = open_project("kimi-no-shiranai-monogatari")
        t, k, d = max(p.song.melody, key=lambda n: n[2])
        for style in ("concert-piano", "piano-concerto", "philharmonic", "qin-zheng"):
            plan = compile_plan(p, style)
            self.assertFalse(any(t + 1 <= e.beat < t + d for e in plan.score.events))
            self.assertTrue(any(e.role == "theme" and e.beat >= t + d for e in plan.score.events))

    def test_qin_zheng_exchanges_the_line_without_changing_the_pickups(self):
        p = open_project("spiral-v6")
        plan = compile_plan(p, "qin-zheng")
        clock = p.song.clock
        events = plan.score.events
        self.assertEqual(plan.identity, compile_plan(p, "qin-zheng").identity)
        self.assertEqual({e.name for e in events}, {"guqin", "guzheng"})
        self.assertEqual(
            [(e.beat, e.key % 12, e.dur) for e in events if e.role == "theme"],
            [(b, k % 12, d) for b, k, d in p.song.melody],
        )

        def phrase(start, end):
            a, b = (clock.bar_beat(clock.span(mark)[0], -2.5) for mark in (start, end))
            return [e for e in events if a <= e.beat < b]

        first = phrase("refrain-1", "response-1")
        second = phrase("response-1", "turn")
        self.assertEqual({e.name for e in first if e.role == "theme"}, {"guzheng"})
        self.assertEqual({e.name for e in second if e.role == "theme"}, {"guqin"})
        self.assertEqual({e.name for e in phrase("hush", "final")}, {"guqin"})
        self.assertTrue(
            any(
                e.role == "counter" and e.name == "guqin" for e in phrase("refrain-2", "response-2")
            )
        )
        self.assertTrue({"trem", "slide", "harmonic"} <= {e.style for e in events})
        self.assertTrue(any(e.role == "double" for e in phrase("final", "coda")))
        path = self.root / "duet.mid"
        write_midi(path, plan.score)
        self.assertEqual(
            len({m.channel for m in mido.MidiFile(path, charset="utf8") if m.type == "note_on"}), 2
        )

    def test_duet_is_reusable_and_rejects_other_instruments(self):
        with patch.object(styles, "DRAFTS", self.root / "drafts"):
            fork = styles.draft("duo", brief="qin-zheng")
            self.assertEqual(fork["source"]["parent"], "qin-zheng")
            self.assertNotEqual(styles.default_for_brief("不用古风音乐会"), "qin-zheng")
            p = self.project()
            q = compile_plan(p, "duo")
            self.assertEqual(
                {e.name for e in q.score.events if e.role == "theme"}, {"guqin", "guzheng"}
            )
            self.assertEqual(q.project.base_id, p.base_id)
            with self.assertRaises(ValueError):
                compile_plan(p, "duo", choir=True)
            for section in (dict(leads=["piano"]), dict(layers=["canopy"])):
                p.settings["arrangements"] = {"duo": {"sections": {"river": section}}}
                with self.assertRaises(ValueError):
                    compile_plan(p, "duo")
            p.settings["arrangements"] = {"duo": {"sections": {"river": {"leads": ["guzheng"]}}}}
            fixed = compile_plan(p, "duo")
            boundary = p.song.clock.bar_beat(p.song.clock.span("river")[1])
            self.assertEqual(
                {e.name for e in fixed.score.events if e.role == "theme" and e.beat < boundary},
                {"guzheng"},
            )

    def test_recital_opens_out_across_the_keyboard_without_another_instrument(self):
        # Even on an identical repeated subject the finale should add depth, not only gain.
        raw = dict(
            version=1,
            key="Eb",
            meter="4/4",
            bpm=122,
            sections=[
                dict(
                    id=kind,
                    kind=kind,
                    bars=[["Eb", "Eb4:1 G4:1 F4 Eb4 G4:1"], ["Ab", "Ab4:2 G4:1 F4:1"]],
                )
                for kind in ("quiet", "chorus", "finale", "coda")
            ],
        )
        p = Project(self.root, dict(title="鍵盤", style="concert-piano"), raw, song.parse(raw))
        score = compile_plan(p).score

        def texture(kind):
            a, b = map(score.clock.bar_beat, score.clock.span(kind))
            return [e for e in score.events if a <= e.beat < b and e.role != "theme"]

        quiet = texture("quiet")
        for strong in (texture("chorus"), texture("finale")):
            self.assertGreater(len(strong), len(quiet))
            self.assertLess(min(e.key for e in strong), min(e.key for e in quiet))
            self.assertTrue(any(e.role == "double" for e in strong))
            self.assertTrue(any(e.role == "counter" for e in strong))
        for item in (p, open_project("spiral-v6"), open_project("snowy-village")):
            keys = {}
            attacks = {}
            for e in compile_plan(item, "concert-piano").score.events:
                self.assertLessEqual(keys.get(e.key, 0), e.beat + 1e-7)
                keys[e.key] = e.beat + e.dur
                attacks.setdefault(round(e.beat, 6), []).append(e.key)
            for notes in attacks.values():
                notes.sort()
                if len(notes) > 2:
                    self.assertTrue(
                        any(
                            notes[j - 1] - notes[0] <= 12 and notes[-1] - notes[j] <= 12
                            for j in range(1, len(notes))
                        )
                    )
        with self.assertRaises(ValueError):
            styles.overrides(styles.read("concert-piano"), {"performance": {"piano_width": 1.5}})

    def test_spiral_recording_form_and_string_entries(self):
        from orchestra.instruments import group

        p = open_project("spiral-v5")
        score = compile_plan(p).score
        c = score.clock
        theme = [e for e in score.events if e.role == "theme"]
        self.assertEqual([(e.beat, e.key, e.dur) for e in theme], p.song.melody)
        # The picked ostinato alternates a descending bass with upper notes.
        pickup = 13.5
        intro = [e for e in theme if e.beat < pickup]
        self.assertEqual([e.beat for e in intro], [i / 2 for i in range(27)])
        self.assertEqual(
            [e.key for e in intro if e.beat % 4 == 0],
            [song.pitch(n) for n in ("Eb3", "D3", "C3", "Ab2")],
        )
        self.assertTrue(all(e.style == "pluck" for e in intro))
        self.assertEqual(min(e.beat for e in theme if group(e) == "melody"), pickup)
        self.assertTrue(all(group(e) == "melody" for e in theme if e.beat >= pickup))
        # Measure from the first pluck, independently of encoder padding and reverb.
        for section, bars in (
            ("refrain-1", 21),
            ("verse-2", 39),
            ("refrain-2", 56),
            ("bridge", 72),
            ("hush", 88),
            ("final", 96),
            ("resolve", 112),
        ):
            t = c.bar_time(c.span(section)[0]) - c.bar_time(1)
            self.assertAlmostEqual(t, bars * 240 / 122)
        self.assertTrue(np.allclose(c.tempi, 122))
        path = self.root / "strings.mid"
        write_midi(path, score)
        self.assertAlmostEqual(
            mido.MidiFile(path, charset="utf8").length + c.lead_in, c.duration, places=2
        )

    def test_concert_overture_keeps_the_recording_form_between_soloists(self):
        from orchestra.instruments import group

        recording = open_project("spiral-v5")
        concert = open_project("spiral-v6")
        self.assertEqual(concert.base_id, recording.base_id)
        score = compile_plan(concert).score
        theme = [e for e in score.events if e.role == "theme"]
        self.assertEqual(
            [(e.beat, e.key % 12, e.dur) for e in theme],
            [(t, k % 12, d) for t, k, d in recording.song.melody],
        )
        self.assertTrue({"piano", "reed", "melody", "fanfare"} <= {group(e) for e in theme})
        intro_end = score.clock.bar_beat(score.clock.span("verse-1")[0])
        opening = {group(e) for e in score.events if e.beat < intro_end}
        self.assertTrue({"harp", "piano"} <= opening)

    def test_spiral_vocal_phrases_survive_the_extended_concert_form(self):
        old, new = open_project("spiral-v3"), open_project("spiral-v4")

        def excerpt(p, first, after):
            clock = p.song.clock
            begin = clock.bar_beat(clock.span(first)[0], -2.5)
            end = clock.bar_beat(clock.span(after)[0])
            return [(t - begin, k, d) for t, k, d in p.song.melody if begin <= t < end]

        self.assertEqual(excerpt(old, "verse-1", "turn"), excerpt(new, "verse-1", "turn"))
        self.assertEqual(excerpt(old, "verse-2", "coda"), excerpt(new, "verse-2", "reprise"))
        plan = compile_plan(new)
        self.assertEqual(
            [(e.beat, e.key, e.dur) for e in plan.score.events if e.role == "theme"],
            new.song.melody,
        )
        path = self.root / "v4.mid"
        write_midi(path, compile_plan(new, choir=True).score)
        self.assertAlmostEqual(
            mido.MidiFile(path, charset="utf8").length + new.song.clock.lead_in,
            new.song.clock.duration,
            places=2,
        )

    def test_additional_desks_are_optional_and_pinned(self):
        from orchestra import bank, samples
        from orchestra.instruments import DESKS

        rows = list(samples.concert_manifest())
        self.assertEqual(len(rows), len({(b, r[0]) for _, _, b, r in rows}))
        for _, _, origin, (path, size, sha) in rows:
            self.assertIn(origin, samples.GRAND_URLS)
            self.assertTrue(size > 0 and not path.is_absolute())
            self.assertRegex(sha, "^[0-9a-f]{40}$")
        bank.index_bank("portable")
        self.assertTrue(all(bank.library[k] for k in DESKS))
        with patch.object(samples, "CACHE", self.root / "vsco"):
            samples.prepare_desks({"violin1"})
            with self.assertRaises(RuntimeError):
                samples.prepare_desks({"celeste"})


if __name__ == "__main__":
    unittest.main()
