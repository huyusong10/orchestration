"""Paths shared by the command line tools."""

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CACHE = ROOT / ".cache" / "vsco"
BUILD = ROOT / "build"
BUSES = BUILD / "buses"
PREMASTER = BUILD / "premaster.wav"
OUTPUT = ROOT / "outputs"
GARAGEBAND = (
    Path(
        os.environ.get(
            "ORCHESTRA_GARAGEBAND",
            "/Library/Application Support/GarageBand/Instrument Library/Sampler/Sampler Files",
        )
    )
    .expanduser()
    .resolve()
)
SR = 44100
