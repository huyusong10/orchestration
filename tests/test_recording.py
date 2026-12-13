"""Acoustic controls are audible, repeatable and independent of notation."""

import unittest
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import numpy as np
import soundfile as sf

from orchestra import bank, grand, instruments, mix, render, samples, voicing
from orchestra.model import Event
from orchestra.paths import SR
from orchestra.projects import compile_plan, open_project


class Recording(unittest.TestCase):
    def test_every_instrument_declares_a_response(self):
        catalog = instruments.catalog()
        self.assertEqual(set(catalog), set(instruments.RANGES))
        for desk in catalog.values():
            self.assertTrue(desk["articulations"])
            voice = desk["voice"]
            self.assertLess(voice["soft"], voice["strong"])
            self.assertGreater(voice["release"], 0)
            self.assertGreater(voice["width"], 0)

    def test_recording_changes_neither_notation_nor_archive(self):
        p = open_project("spiral-v6")
        for style in ("stage-grand", "concert-piano", "piano-concerto"):
            a = compile_plan(p, style, recording={"quality": "classic"})
            b = compile_plan(p, style, recording={"quality": "studio", "space": "airy"})
            self.assertEqual(a.score.events, b.score.events)
            self.assertEqual(a.project.base_id, b.project.base_id)
            self.assertNotEqual(a.identity, b.identity)
            self.assertEqual(a.score.tags["comment"], b.score.tags["comment"])
            self.assertIn("credits", b.score.tags)
            self.assertEqual(a.score.cover, b.score.cover)
        for options in (
            {"space": "cave"},
            {"players": {"mist": {}}},
            {"players": {"flute": {"touch": 4}}},
            {"quality": "auto"},
            {"pedal": True},
        ):
            with self.assertRaises(ValueError):
                compile_plan(p, recording=options)

    def test_piano_range_and_ancillary_samples_are_pinned(self):
        files = {
            samples.SALAMANDER / path
            for path, _, _ in samples.read_table(
                samples.MANIFEST.with_name("salamander.tsv"), ".flac"
            )
        }
        for key in range(21, 109):
            strikes = set()
            for vel in range(1, 128):
                path, root, _ = grand.key_sample(key, vel)
                self.assertIn(path, files)
                self.assertLessEqual(abs(root - key), 1)
                strikes.add(path)
                extra = grand.resonance(key, vel)
                if extra:
                    self.assertIn(extra[0], files)
            self.assertEqual(len(strikes), 16)
            self.assertIn(grand.hammer(key), files)

    def test_fold_down_protection_keeps_stereo_piano_attacks(self):
        t = np.arange(SR // 3) / SR
        left = np.sin(2 * np.pi * 523 * t)
        stable = np.column_stack([left, 0.77 * left]).astype("f")
        good = stable.copy()
        grand.align_attack(good)
        np.testing.assert_array_equal(stable, good)
        delayed = np.column_stack([left, np.roll(left, 32)]).astype("f")
        before = np.linalg.norm(delayed.mean(axis=1))
        grand.align_attack(delayed)
        self.assertGreater(np.linalg.norm(delayed.mean(axis=1)), 1.7 * before)
        self.assertGreater(np.linalg.norm(delayed[:, 0] - delayed[:, 1]), 1)

    def test_cross_bus_breath_respects_a_written_rest(self):
        from orchestra import performance

        score = open_project("lanterns").base()
        a = Event("oboe", 0, 67, 1, 0.63, "sing", "arc", "theme")
        b = Event("violin1", 1, 65, 0.75, 0.65, "sing", "arc", "theme")
        for gap in (0, 0.5):
            s = replace(
                score,
                events=[a, b._replace(beat=1 + gap)],
                recording=voicing.resolve("relay", {"quality": "studio"}),
            )
            # Render the departing desk in isolation; its release must still
            # account for the next soloist, who is on a different bus.
            import random

            stroke = performance.strokes(s, [a])[0]
            t = np.arange(SR * 2) / SR
            x = np.repeat(np.sin(2 * np.pi * 392 * t)[:, None], 2, axis=1).astype("f")
            with (
                patch.object(render, "selection", return_value=(Path("test.wav"), 67, "oboe")),
                patch.object(render, "read", return_value=(x, 67, 0.01, 0.026)),
            ):
                start, y = render.sample(a, 0, None, s, random.Random(1), stroke)
            k = round(s.clock.beat_time(1) * SR) - start
            level = np.linalg.norm(y[k : k + round(0.05 * SR)])
            if gap == 0:
                joined = level
            else:
                self.assertGreater(joined, level)

    def test_touch_pedal_gain_and_room_on_actual_pcm(self):
        p = open_project("lanterns")
        with TemporaryDirectory() as root, patch.dict(bank.library, clear=True):
            folder = Path(root)
            # Two different partial structures at the same pitch. No external samples needed.
            t = np.arange(SR * 2) / SR
            for layer in (0, 1):
                path = folder / ("soft.wav" if not layer else "strike_mf_1.wav")
                x = 0.42 * np.sin(2 * np.pi * 262 * t) + layer * 0.22 * np.sin(2 * np.pi * 2096 * t)
                sf.write(path, x, SR)
                bank.library["piano"].append((60, layer, 0, path))

            def play(touch=1, gain=0, pedal=0.82, space="airy"):
                profile = voicing.resolve(
                    "recital",
                    dict(
                        quality="light",
                        space=space,
                        pedal=pedal,
                        players={"piano": {"touch": touch, "gain_db": gain}},
                    ),
                )
                s = replace(
                    p.base(),
                    events=[Event("piano", 0, 60, 0.32, 0.66, "key", "arc", "theme")],
                    recording=profile,
                    harmony=tuple(p.song.harmony),
                )
                log = {}
                render.render(s, dest=folder, audit=log)
                mix.mix(s, {"piano": folder / "piano.npz"}, folder / "x.wav")
                return sf.read(folder / "x.wav", frames=SR * 2)[0]

            a = play()
            np.testing.assert_array_equal(a, play())
            quieter = play(gain=-6)
            self.assertAlmostEqual(
                20 * np.log10(np.linalg.norm(quieter) / np.linalg.norm(a)), -6, places=2
            )
            self.assertGreater(np.corrcoef(a.ravel(), quieter.ravel())[0, 1], 0.9999)

            def brightness(x):
                return np.std(np.diff(x, axis=0)) / np.std(x)

            self.assertGreater(brightness(play(touch=1.6)), brightness(a) * 1.6)
            self.assertGreater(
                np.linalg.norm(a[int(0.72 * SR) :]), np.linalg.norm(play(pedal=0)[int(0.72 * SR) :])
            )
            self.assertGreater(np.linalg.norm(a[SR:]), np.linalg.norm(play(space="close")[SR:]))
            bank.read.cache_clear()

    def test_pitched_playback_retains_detail_without_folding_overtones(self):
        # Two independent stereo components, one beyond Nyquist after an octave lift.
        t = np.arange(SR) / SR
        x = np.stack([np.sin(2 * np.pi * h * t) for h in (6400, 16300)], axis=1).astype("f")
        y = render.take(x, 0, 0.4, 2, acoustic=True)[100:-100]
        self.assertAlmostEqual(np.std(y[:, 0]), 2**-0.5, places=2)
        self.assertLess(np.std(y[:, 1]), 0.005)
        # A fractional shift must also preserve the stereo pair.
        z = render.take(x[:, [0, 0]], 0, 0.6, 1.029, acoustic=True)
        np.testing.assert_array_equal(z[:, 0], z[:, 1])
        self.assertAlmostEqual(np.std(z[100:-100, 0]), 2**-0.5, places=2)

    def test_grand_retains_soft_and_accent_layers_independent_of_mix_gain(self):
        cfg = voicing.resolve("recital", {"quality": "studio"})
        lead = Event("piano", 0, 75, 0.5, 0.9, "key", role="theme")
        backing = lead._replace(role="accomp")
        self.assertGreater(voicing.velocity(lead, cfg, 0), voicing.velocity(backing, cfg, 0))
        sequence = [lead._replace(vol=v) for v in (0.2, 0.5, 0.9, 1.2, 1.45)]
        for i in range(4):
            velocities = [voicing.velocity(e, cfg, i) for e in sequence]
            self.assertTrue(np.all(np.diff(velocities) > 0))
            louder = voicing.resolve("recital", cfg, {"players": {"piano": {"gain_db": 6}}})
            self.assertEqual(velocities, [voicing.velocity(e, louder, i) for e in sequence])

    def test_accompaniment_leaves_room_during_a_phrase_and_recovers(self):
        base = open_project("lanterns").base()
        phrase = Event("piano", 2, 70, 3, 0.72, "key", role="theme")
        backing = Event("violin2", 0, 67, 8, 0.42)
        start, end = base.clock.beat_time([2, 5])
        t = np.arange(round(7 * SR)) / SR
        mid = np.sin(2 * np.pi * 450 * t)
        high = np.sin(2 * np.pi * 8500 * t)
        with TemporaryDirectory() as root:
            p = Path(root)
            np.savez(p / "strings.npz", audio=np.column_stack([mid, high]).astype("f"), start=0)

            def listen(events):
                score = replace(
                    base,
                    clock=replace(base.clock, duration=7.0),
                    events=events,
                    recording=voicing.resolve("section", {"quality": "light"}),
                    mix={"room": 0},
                )
                mix.mix(score, {"strings": p / "strings.npz"}, p / "out.wav")
                return sf.read(p / "out.wav")[0]

            baseline = listen([backing])
            with_lead = listen([backing, phrase])

            def delta(a, b):
                clip = slice(round(a * SR), round(b * SR))
                return 20 * np.log10(
                    np.std(with_lead[clip], axis=0) / np.std(baseline[clip], axis=0)
                )

            during = delta(start + 0.25, end - 0.25)
            self.assertLess(during[0], -1)
            self.assertLess(abs(during[1]), 0.5)
            np.testing.assert_allclose(delta(end + 0.65, end + 1.1), 0, atol=0.05)

    def test_level_matched_reference_uses_stereo_and_only_available_bands(self):
        from orchestra.reference import compare_recordings

        def write(path, rate, level, edge=0.05):
            t = np.arange(4 * rate) / rate
            low = 0.35 * np.sin(2 * np.pi * 440 * t)
            top = edge * np.sin(2 * np.pi * 5400 * t)
            sf.write(path, np.column_stack([low + top, low - top]) * level, rate, subtype="FLOAT")

        with TemporaryDirectory() as root:
            a, b, c = (Path(root) / f"{name}.wav" for name in "abc")
            write(a, SR, 1)
            write(b, SR, 0.25)
            write(c, 16000, 1, 0.01)
            matched = compare_recordings(a, b, (0, 2), (2, 4))
            self.assertAlmostEqual(matched["delta_bands_db"]["4000-8000"], 0, delta=0.01)
            dim = compare_recordings(a, c)
            self.assertGreater(dim["delta_bands_db"]["4000-8000"], 10)
            self.assertNotIn("8000-12000", dim["delta_bands_db"])
            with self.assertRaises(ValueError):
                compare_recordings(a, c, None, (0, 5))

    def test_doctor_checks_the_takes_played_across_lead_handoffs(self):
        from orchestra.diagnostics import selected_samples

        # The two groups play independently. Neither should require a second take
        # until it repeats the same pitch within its own part.
        a, b = Path("first.wav"), Path("repeat.wav")
        cfg = voicing.resolve("relay", {"quality": "studio"})
        theme = Event("violin1", 1, 67, 0.5, 0.67, role="theme")
        backing = theme._replace(role="accomp", beat=2)
        rows = [(67, 0, 0, a), (67, 0, 1, b)]
        with patch.dict(bank.library, {"violin_long": rows}, clear=True):
            passage = [theme, backing]
            self.assertEqual({take[0] for take in selected_samples(passage, cfg)}, {a})
            passage.append(theme._replace(beat=3))
            self.assertEqual({take[0] for take in selected_samples(passage, cfg)}, {a, b})
