"""Fetch only the orchestral samples required for a given sampler backend."""

import csv
import hashlib
import os
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.parse import quote

import requests

from .paths import CACHE

REVISION = "440300901dfe9275fd84e0b7763af1f8443ae62e"
URL = f"https://raw.githubusercontent.com/sgossner/VSCO-2-CE/{REVISION}/"
MANIFEST = Path(__file__).with_name("vsco.tsv")
_local = threading.local()


def manifest(backend="legacy"):
    yield from read_table(MANIFEST)
    if backend != "legacy":
        for row in read_table(MANIFEST.with_name("extended.tsv")):
            if (
                backend == "portable"
                or row[0].parts[0].endswith("Percussion")
                or row[0].parts[0] == "Keys"
            ):
                yield row


def read_table(path, suffix=".wav"):
    with path.open(encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f, delimiter="\t"):
            name = Path(row["path"])
            if name.is_absolute() or ".." in name.parts or name.suffix != suffix:
                raise ValueError(f"Invalid sample path: {name}")
            yield name, int(row["bytes"]), row["git_blob"]


def matches(data, size, digest):
    if len(data) != size:
        return False
    blob = hashlib.sha1(f"blob {size}\0".encode())
    blob.update(data)
    return blob.hexdigest() == digest


def missing(cache=CACHE, backend="legacy"):
    for entry in manifest(backend):
        name, size, digest = entry
        dest = cache / name
        if (
            not dest.is_file()
            or dest.stat().st_size != size
            or not matches(dest.read_bytes(), size, digest)
        ):
            yield entry


def fetch_one(entry, cache, url=URL):
    name, size, digest = entry
    dest = cache / name
    if not hasattr(_local, "session"):
        _local.session = requests.Session()
    for attempt in range(4):
        try:
            with _local.session.get(url + quote(name.as_posix()), timeout=(10, 45)) as resp:
                resp.raise_for_status()
                data = resp.content
            if not matches(data, size, digest):
                raise ValueError(f"Bad length or checksum for {name}")
            break
        except (requests.RequestException, ValueError):
            if attempt == 3:
                raise
            time.sleep(2**attempt)
    dest.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=dest.parent, delete=False) as temp:
        temp.write(data)
    try:
        os.replace(temp.name, dest)
    finally:
        Path(temp.name).unlink(missing_ok=True)


def fetch(cache=CACHE, backend="legacy"):
    entries = list(missing(cache, backend))
    total = len(entries)
    if not entries:
        print("VSCO sample checksums OK.")
        return
    print(f"VSCO: {total} files to fetch ({sum(e[1] for e in entries) / 1e6:.1f} MB).", flush=True)
    errors = []
    with ThreadPoolExecutor(max_workers=10) as pool:
        futures = {pool.submit(fetch_one, entry, cache): entry for entry in entries}
        for i, future in enumerate(as_completed(futures), 1):
            try:
                future.result()
            except (requests.RequestException, ValueError, OSError) as exc:
                errors.append(f"{futures[future][0]}: {exc}")
            if i % 20 == 0 or i == total:
                print(f"VSCO: {i}/{total} checked, {len(errors)} failed.", flush=True)
    if errors:
        raise RuntimeError(
            f"{len(errors)} download(s) failed. Retry ./orchestrate fetch.\n"
            + "\n".join(errors[:4])
        )


def require_samples(backend="legacy"):
    invalid = list(missing(backend=backend))
    if invalid:
        raise RuntimeError(
            f"{len(invalid)} missing or corrupt VSCO samples "
            f"(first: {invalid[0][0]}). Run ./orchestrate fetch."
        )


SSO_REVISION = "32bbdb169aef636b8216029a2e056424ba7c2abb"
GRAND_URLS = {
    "freesound": "https://cdn.freesound.org/previews/",
    "vsco": URL,
    "sso": f"https://raw.githubusercontent.com/peastman/sso/{SSO_REVISION}/Sonatina%20Symphonic%20Orchestra/Samples/",
}


def concert_manifest():
    """Fixed additional recordings. Never accept URLs or local paths from project data."""
    with MANIFEST.with_name("grand.tsv").open(encoding="utf-8", newline="") as stream:
        for row in csv.DictReader(stream, delimiter="\t"):
            path = Path(row["path"])
            if (
                path.is_absolute()
                or ".." in path.parts
                or path.suffix not in (".wav", ".flac", ".mp3")
            ):
                raise ValueError(f"Invalid desk sample {path}")
            yield (
                row["desk"],
                float(row["key"]),
                row["bank"],
                (path, int(row["bytes"]), row["git_blob"]),
            )


def prepare_desks(names=None, download=False):
    """Fetch only the optional sections used by this score."""
    from .instruments import DESKS

    targets = set(DESKS) if names is None else set(names).intersection(DESKS)
    if "horn4" in targets:
        targets.add("horn2")
    if not targets:
        return
    pending = []
    for desk, _, bank, entry in concert_manifest():
        if desk not in targets:
            continue
        root = CACHE.parent / bank
        path = root / entry[0]
        if (
            not path.is_file()
            or path.stat().st_size != entry[1]
            or not matches(path.read_bytes(), *entry[1:])
        ):
            pending.append((entry, root, GRAND_URLS[bank]))
    _prepare(pending, download, "fetch --grand")


def _prepare(pending, download, command):
    if not pending:
        return
    if not download:
        raise RuntimeError(f"{len(pending)} missing or corrupt desk samples. Run {command}.")
    print(
        f"Additional desks: {len(pending)} files ({sum(e[1] for e, _, _ in pending) / 1e6:.1f} MB).",
        flush=True,
    )
    with ThreadPoolExecutor(max_workers=8) as pool:
        jobs = [pool.submit(fetch_one, *args) for args in pending]
        for job in jobs:
            try:
                job.result()
            except requests.RequestException as exc:
                raise RuntimeError(f"Desk download failed. Retry {command}. {exc}") from exc


SALAMANDER_REVISION = "3382bf9496bba2486f5ab0de55a264d1dfc38404"
SALAMANDER = CACHE.parent / "salamander"


def prepare_piano(download=False):
    url = f"https://raw.githubusercontent.com/sfzinstruments/SalamanderGrandPiano/{SALAMANDER_REVISION}/"
    pending = []
    for name, size, digest in read_table(MANIFEST.with_name("salamander.tsv"), ".flac"):
        path = SALAMANDER / name
        if (
            not path.is_file()
            or path.stat().st_size != size
            or not matches(path.read_bytes(), size, digest)
        ):
            pending.append(((name, size, digest), SALAMANDER, url))
    _prepare(pending, download, "fetch --salamander")
