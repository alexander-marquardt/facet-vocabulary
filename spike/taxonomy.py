"""The Google product taxonomy (taxonomy-with-ids.en-US.txt): paths of node names."""

from __future__ import annotations

from pathlib import Path


class Taxonomy:
    def __init__(self, text: str):
        self.version = ""
        self.paths: list[tuple[str, ...]] = []
        for line in text.splitlines():
            if line.startswith("#"):
                self.version = line.lstrip("# ").strip()
                continue
            if " - " not in line:
                continue
            _, path = line.split(" - ", 1)
            self.paths.append(tuple(p.strip() for p in path.split(" > ")))
        self.below: dict[tuple[str, ...], list[str]] = {}
        for path in self.paths:
            for depth in range(1, len(path)):
                self.below.setdefault(path[:depth], []).append(path[-1])

    @classmethod
    def load(cls, path: Path) -> Taxonomy:
        return cls(path.read_text(encoding="utf-8"))

    def descendants(self, path: tuple[str, ...]) -> list[str]:
        """The names of every node below `path`, in file order."""
        return self.below.get(path, [])
