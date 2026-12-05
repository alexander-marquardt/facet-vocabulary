"""The part of WordNet 3.0 the name rules read for a list of names, committed so CI needs no download.

The rules are run once on the full snapshot with every lookup recorded; the subset keeps each
file's licence header and every index or data line whose key was looked up. A lookup of a key the
subset holds gives the same answer as the full files, and a key it lacks is one the rules never
asked for, so the rows from the subset are the rows from the snapshot (`build` checks that).
"""

from __future__ import annotations

from collections.abc import Callable

from spike.wordnet import FILES, WordNet


class _Recorded(dict):
    """A dict that records every key it is asked about."""

    def __init__(self, data: dict, seen: set[str]):
        super().__init__(data)
        self.seen = seen

    def __contains__(self, key: object) -> bool:
        self.seen.add(key)
        return super().__contains__(key)

    def __getitem__(self, key: str):
        self.seen.add(key)
        return super().__getitem__(key)

    def get(self, key: str, default=None):
        self.seen.add(key)
        return super().get(key, default)


class _RecordedSet(set):
    def __init__(self, data: set, seen: set[str]):
        super().__init__(data)
        self.seen = seen

    def __contains__(self, key: object) -> bool:
        self.seen.add(key)
        return super().__contains__(key)


def subset(files: dict[str, str], run: Callable[[WordNet], object]) -> dict[str, str]:
    """The lines of `files` that `run(wordnet)` looks up, each file's header lines kept."""
    wn = WordNet(files)
    words: set[str] = set()
    offsets: set[str] = set()
    wn.noun_index = _Recorded(wn.noun_index, words)
    wn.lemmas = _RecordedSet(wn.lemmas, words)
    wn.synsets = _Recorded(wn.synsets, offsets)
    run(wn)
    out = {}
    for name in FILES:
        if name not in files:
            continue
        keep = offsets if name == "data.noun" else words
        lines = [
            line
            for line in files[name].splitlines()
            if line and (line.startswith(" ") or line.split(" ", 1)[0] in keep)
        ]
        out[name] = "".join(f"{line}\n" for line in lines)
    return out


def build(files: dict[str, str], run: Callable[[WordNet], object]) -> dict[str, str]:
    """`subset`, refused when `run` gives anything different on it than on the full files."""
    small = subset(files, run)
    if run(WordNet(small)) != run(WordNet(files)):
        raise RuntimeError("the WordNet subset gives other rows than the full snapshot")
    return small
