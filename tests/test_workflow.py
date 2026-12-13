"""Fast score, export and sample integrity checks. No sample downloads required."""

import tempfile
import unittest
from contextlib import redirect_stdout
from dataclasses import replace
from io import StringIO
from pathlib import Path
from unittest.mock import patch

import mido
import mutagen
import numpy as np
import soundfile as sf

from orchestra.midi import verify_midi, write_midi
from orchestra.samples import manifest, matches
from scores.arrange import events
from scores.spiral import (
    BASENAME,
    DURATION,
    LEAD_IN,
    bar_time,
    beat_time,
    markers,
    parse,
)


class Workflow(unittest.TestCase):
    def test_bar_durations_and_ties(self):
        phrase = parse("12 2 3 14 | _2 .6")
        self.assertEqual(phrase[-1][0], 2.0)
        self.assertEqual(phrase[-1][2], 3.0)
        for invalid in ("1 2 3", "_8", "18 | .2 _6", "10 .8", "Z8"):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                parse(invalid)

    def test_score_fits_the_audio_timeline(self):
        self.assertTrue(events)
        starts = np.array([event.beat for event in events])
        ends = np.array([event.beat + event.dur for event in events])
        self.assertTrue(np.all(np.diff(starts) >= 0))
        self.assertTrue(np.all(beat_time(ends) > beat_time(starts)))
        self.assertGreaterEqual(beat_time(starts).min(), 0)
        self.assertLess(beat_time(ends).max(), DURATION)
        self.assertTrue(all(0 <= e.key <= 127 and np.isfinite(e.vol) for e in events))

    def test_midi_round_trip_and_missing_note_off(self):
        with tempfile.TemporaryDirectory() as directory, redirect_stdout(StringIO()):
            path = Path(directory) / "test.mid"
            write_midi(path)
            seq = mido.MidiFile(path)
            self.assertEqual(seq.type, 1)
            self.assertEqual(len(seq.tracks), 17)
            self.assertAlmostEqual(seq.length + LEAD_IN, DURATION, places=2)
            self.assertTrue(
                all(
                    any(m.type == "note_on" and m.velocity > 0 for m in tr) for tr in seq.tracks[1:]
                )
            )
            t = 0
            cues = []
            for msg in seq:
                t += msg.time
                if msg.type == "marker":
                    cues.append(t + LEAD_IN)
            np.testing.assert_allclose(cues, [bar_time(bar) for bar in markers], atol=0.005)
            channel = seq.tracks[1]
            off = next(m for m in reversed(channel) if m.type == "note_off")
            idx = channel.index(off)
            channel[idx + 1].time += off.time
            del channel[idx]
            seq.save(path)
            with self.assertRaises(ValueError):
                verify_midi(path)

    def test_default_commands_only_publish_and_read_wav(self):
        """Exercise the real master, validator and excerpt writer with a short stereo fixture."""
        from orchestra import __main__ as app
        from orchestra import master

        def run(*args):
            with patch("sys.argv", ["orchestrate", *args]):
                app.cli()

        with tempfile.TemporaryDirectory() as temp, redirect_stdout(StringIO()):
            base = Path(temp)
            output = base / "outputs"
            source = base / "input.wav"
            build = base / "build"
            sr = master.SR
            t = np.arange(2 * sr) / sr
            tone = 0.2 * np.sin(2 * np.pi * 440 * t) * np.clip((1.7 - t) * 5, 0, 1)
            sf.write(source, np.column_stack((tone, tone)), sr, subtype="FLOAT")
            with (
                patch.multiple(app, OUTPUT=output, BUILD=build, PREMASTER=source),
                patch("scores.spiral.DURATION", len(t) / sr),
                patch.object(app, "prepare"),
                patch("orchestra.render.render"),
                patch("orchestra.mix.mix"),
                patch("orchestra.diagnostics.doctor"),
            ):
                run("all")
                wav = output / f"{BASENAME}.wav"
                self.assertEqual(list(output.iterdir()), [wav])
                self.assertEqual(sf.info(wav).subtype, "PCM_24")
                run("verify")
                run("preview", "0.2,0.8")
                self.assertEqual(list(build.iterdir()), [build / "preview.wav"])
                for ext in ("mid", "mp3"):
                    (output / f"{BASENAME}.{ext}").write_bytes(b"previous export")
                run("master")
                run("verify")
                for ext in ("mid", "mp3"):
                    self.assertEqual(
                        (output / f"{BASENAME}.{ext}").read_bytes(), b"previous export"
                    )
                # A failed re-render must leave the published file intact.
                saved = wav.read_bytes()
                sf.write(source, np.zeros((len(t), 2)), sr)
                with self.assertRaises(ValueError):
                    run("master")
                self.assertEqual(wav.read_bytes(), saved)

    def test_release_metadata_round_trip(self):
        from orchestra import master, metadata, projects

        plan = projects.compile_plan(projects.open_project("spiral-v6"), "concert-piano")
        score = replace(plan.score, clock=replace(plan.score.clock, duration=3.0))
        with tempfile.TemporaryDirectory() as temp, redirect_stdout(StringIO()):
            folder = Path(temp)
            t = np.arange(score.frames) / master.SR
            tone = 0.2 * np.sin(2 * np.pi * 440 * t) * np.clip((2.7 - t) * 5, 0, 1)
            source = folder / "tone.wav"
            sf.write(source, np.column_stack((tone, tone)), master.SR, subtype="FLOAT")
            master.master(folder, score, source)
            master.export_mp3(folder, score, folder)
            for ext in ("wav", "mp3"):
                path = folder / f"{score.basename}.{ext}"
                tags = mutagen.File(path).tags
                self.assertEqual(str(tags["TPE1"]), metadata.ARTIST)
                self.assertEqual(str(tags["TPE2"]), metadata.ARTIST)
                self.assertEqual(str(tags["TCOM"]), score.credit)
                self.assertEqual(str(tags["TIT2"]), score.tags["title"])
                self.assertEqual(str(tags["TALB"]), score.tags["album"])
                self.assertEqual(str(tags["TRCK"]), score.tags["track"])
                self.assertEqual([str(c) for c in tags.getall("COMM")], [metadata.COMMENT])
                self.assertEqual([p.data for p in tags.getall("APIC")], [score.cover])
            with sf.SoundFile(folder / f"{score.basename}.wav") as stream:
                self.assertEqual(stream.artist, metadata.ARTIST)
                self.assertEqual(stream.comment, metadata.COMMENT)

    def test_sample_manifest_and_corruption(self):
        paths = [name for name, _, _ in manifest()]
        self.assertTrue(paths)
        self.assertEqual(len(paths), len(set(paths)))
        digest = "ce013625030ba8dba906f756967f9e9ca394464a"
        self.assertTrue(matches(b"hello\n", 6, digest))
        self.assertFalse(matches(b"hallo\n", 6, digest))
        self.assertFalse(matches(b"hello", 6, digest))


if __name__ == "__main__":
    unittest.main()
