"""Pinned, checksummed snapshots of the public sources, fetched once and verified.

Nothing is fetched while rows are generated: `fetch` downloads each file into a
directory and refuses it when its SHA-256 differs from the pinned one, and
`path_of` refuses a file already there that does not match.
"""

from __future__ import annotations

import hashlib
import urllib.request
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Snapshot:
    name: str
    url: str
    filename: str
    sha256: str
    version: str
    licence: str


SNAPSHOTS: dict[str, Snapshot] = {
    "wordnet": Snapshot(
        name="wordnet",
        url="https://wordnetcode.princeton.edu/3.0/WNdb-3.0.tar.gz",
        filename="WNdb-3.0.tar.gz",
        sha256="658b1ba191f5f98c2e9bae3e25c186013158f30ef779f191d2a44e5d25046dc8",
        version="Princeton WordNet 3.0 (database files)",
        licence="WordNet 3.0 licence (Princeton University; BSD-style, keep the notice)",
    ),
    "google_taxonomy": Snapshot(
        name="google_taxonomy",
        url="https://www.google.com/basepages/producttype/taxonomy-with-ids.en-US.txt",
        filename="taxonomy-with-ids.en-US.txt",
        sha256="30039729880ec5ac4851de088ad228a6898aa253f0de5d5ebea5bb1437478fce",
        version="Google_Product_Taxonomy_Version: 2021-09-21",
        licence="Google Merchant Center product taxonomy; no open licence stated",
    ),
    "wands_product": Snapshot(
        name="wands_product",
        url=(
            "https://raw.githubusercontent.com/wayfair/WANDS/"
            "3b74dcf4ba29ab8ff3e6a50b5b09fc627cb882b5/dataset/product.csv"
        ),
        filename="wands_product.csv",
        sha256="d993926254572e6eba96c8fd87cc549a17fb91ad3748308036eee4cf92b10ac6",
        version="wayfair/WANDS@3b74dcf4ba29ab8ff3e6a50b5b09fc627cb882b5",
        licence="MIT (wayfair/WANDS)",
    ),
}


class ChecksumMismatch(RuntimeError):
    pass


def sha256_of(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def verify(path: Path, snap: Snapshot) -> Path:
    actual = sha256_of(path)
    if actual != snap.sha256:
        raise ChecksumMismatch(
            f"{path}: sha256 {actual} is not the pinned {snap.sha256} of {snap.version}"
        )
    return path


def path_of(directory: Path, name: str) -> Path:
    """The verified local copy of snapshot `name` in `directory`."""
    snap = SNAPSHOTS[name]
    path = directory / snap.filename
    if not path.exists():
        raise FileNotFoundError(f"{path} is missing: run `python3 -m spike fetch {directory}`")
    return verify(path, snap)


def fetch(directory: Path, names: list[str] | None = None) -> list[Path]:
    directory.mkdir(parents=True, exist_ok=True)
    out = []
    for name in names or sorted(SNAPSHOTS):
        snap = SNAPSHOTS[name]
        path = directory / snap.filename
        if not path.exists() or sha256_of(path) != snap.sha256:
            partial = path.with_suffix(path.suffix + ".part")
            with urllib.request.urlopen(snap.url, timeout=120) as resp, partial.open("wb") as fh:
                for block in iter(lambda: resp.read(1 << 20), b""):
                    fh.write(block)
            verify(partial, snap)
            partial.replace(path)
        out.append(verify(path, snap))
    return out
