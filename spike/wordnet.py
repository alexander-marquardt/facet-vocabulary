"""A minimal reader of the WordNet 3.0 database files (index.*, data.noun).

It reads a directory holding `dict/` or the WNdb tarball itself, keeps the noun
synsets with their lexicographer file and hyponym pointers, and the lemma sets of
every part of speech (for checking that a spelling variant is attested).
"""

from __future__ import annotations

import tarfile
from dataclasses import dataclass
from pathlib import Path

# Lexicographer file 06 is noun.artifact: man-made objects. The spike's only
# "product sense" (README, rule A1).
ARTIFACT_LEXFILE = 6
POS_FILES = ("noun", "verb", "adj", "adv")


@dataclass(frozen=True)
class Synset:
    offset: str
    lexfile: int
    lemmas: tuple[str, ...]
    hyponyms: tuple[str, ...]


class WordNet:
    def __init__(self, files: dict[str, str]):
        self.synsets: dict[str, Synset] = {}
        self.noun_index: dict[str, tuple[str, ...]] = {}
        self.lemmas: set[str] = set()
        for pos in POS_FILES:
            for line in files.get(f"index.{pos}", "").splitlines():
                if not line or line.startswith(" "):
                    continue
                fields = line.split()
                self.lemmas.add(fields[0])
                if pos == "noun":
                    synset_cnt = int(fields[2])
                    self.noun_index[fields[0]] = tuple(fields[-synset_cnt:])
        for line in files.get("data.noun", "").splitlines():
            if not line or line.startswith(" "):
                continue
            head = line.split(" | ", 1)[0].split()
            offset, lexfile, w_cnt = head[0], int(head[1]), int(head[3], 16)
            words = tuple(head[4 + 2 * i].lower() for i in range(w_cnt))
            rest = 4 + 2 * w_cnt
            p_cnt = int(head[rest])
            hypo = []
            for i in range(p_cnt):
                symbol, target, pos = head[rest + 1 + 4 * i : rest + 4 + 4 * i]
                if symbol == "~" and pos == "n":
                    hypo.append(target)
            self.synsets[offset] = Synset(offset, lexfile, words, tuple(hypo))

    @classmethod
    def load(cls, path: Path) -> WordNet:
        return cls(read_files(path))

    def artifact_senses(self, lemma: str) -> list[Synset]:
        """The noun.artifact synsets of `lemma`, most frequent sense first."""
        return [
            self.synsets[o]
            for o in self.noun_index.get(lemma, ())
            if o in self.synsets and self.synsets[o].lexfile == ARTIFACT_LEXFILE
        ]

    def hyponym_closure(self, synset: Synset) -> list[Synset]:
        """Every artifact hyponym below `synset`, breadth first, each once."""
        seen = {synset.offset}
        queue = list(synset.hyponyms)
        out = []
        while queue:
            offset = queue.pop(0)
            if offset in seen or offset not in self.synsets:
                continue
            seen.add(offset)
            child = self.synsets[offset]
            if child.lexfile != ARTIFACT_LEXFILE:
                continue
            out.append(child)
            queue.extend(child.hyponyms)
        return out

    def singular(self, word: str) -> str:
        """WordNet-attested singular of a noun (suffix rules of morphy, no exception list), the first
        listed form in the order below. A stripped form WordNet lists wins over the word itself
        ("rings" -> "ring", though WordNet lists "rings"). `s -> ""` comes before `ses -> s`, so a
        `-ses` plural whose `-se` form is a noun keeps it ("vases" -> "vase", not the duct "vas";
        "glasses" -> "glass", as WordNet has no "glasse") (#12)."""
        for suffix, repl in (
            ("ies", "y"), ("ves", "f"), ("ves", "fe"), ("ches", "ch"), ("shes", "sh"),
            ("xes", "x"), ("zes", "z"), ("s", ""), ("ses", "s"), ("men", "man"),
        ):
            if word.endswith(suffix):
                cand = word[: -len(suffix)] + repl
                if cand in self.noun_index:
                    return cand
        return word


FILES = tuple(f"index.{p}" for p in POS_FILES) + ("data.noun",)


def read_files(path: Path) -> dict[str, str]:
    """The text of each of FILES in `path`: a directory holding `dict/`, or the WNdb tarball."""
    files: dict[str, str] = {}
    if path.is_dir():
        for name in FILES:
            f = path / "dict" / name
            if f.exists():
                files[name] = f.read_text(encoding="latin-1")
    else:
        with tarfile.open(path) as tar:
            for member in tar.getmembers():
                base = member.name.rsplit("/", 1)[-1]
                if base in FILES and member.isfile():
                    files[base] = tar.extractfile(member).read().decode("latin-1")
    return files
