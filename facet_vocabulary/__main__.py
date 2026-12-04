"""`python3 -m facet_vocabulary wands-rows` writes the name-derived rows of the WANDS product class
names (spike/data/wands_classes.txt) to rows/wands/PRODUCT_CLASS_name_rows.yaml, the file
`prism-engine import-value-row-entries --marker PRODUCT_CLASS` loads. It reads WordNet from the
committed subset in facet_vocabulary/data/wordnet, so it needs no download;
`python3 -m facet_vocabulary wordnet-subset <dir>` rebuilds that subset from the pinned WordNet 3.0
snapshot in <dir> (fetched by `python3 -m spike fetch <dir>`), after a change to the names or the
rules."""

from __future__ import annotations

import sys
from pathlib import Path

from facet_vocabulary import prism_rows, wordnet_subset
from spike.snapshots import SNAPSHOTS, path_of
from spike.wordnet import WordNet, read_files

ROOT = Path(__file__).resolve().parent.parent
CLASSES = ROOT / "spike" / "data" / "wands_classes.txt"
SUBSET = ROOT / "facet_vocabulary" / "data" / "wordnet"
CLASS_ROWS = ROOT / "rows" / "wands" / "PRODUCT_CLASS_name_rows.yaml"

CLASS_HEADER = [
    "The PRODUCT_CLASS vocabulary's name-derived rows (alexander-marquardt/facet-vocabulary#10).",
    "GENERATED: do not edit by hand; run",
    "  python3 -m facet_vocabulary wands-rows",
    "which builds it from the WANDS product class names in spike/data/wands_classes.txt",
    f"(the `product_class` column of {SNAPSHOTS['wands_product'].version} product.csv)",
    f"and {SNAPSHOTS['wordnet'].version}, read from the subset in facet_vocabulary/data/wordnet,",
    "and nothing else: no product text, query or relevance label is read. Only the name rules run",
    "(spike/README.md): N1 components, V1 singular, V2 spelling, V3 compounds. An equivalent row",
    "has no `row` and joins the class's own row; a narrower one (each component of a class that",
    "names several things) is on row 2. Each `curation_note` names its rules and the class.",
    "Loaded by",
    "  prism-engine import-value-row-entries --marker PRODUCT_CLASS --file <this file>",
]


def read_names(path: Path) -> list[str]:
    return [line for line in path.read_text(encoding="utf-8").splitlines() if line]


def class_rows(wn: WordNet) -> str:
    return prism_rows.to_yaml(prism_rows.entries(read_names(CLASSES), wn), CLASS_HEADER)


def main(argv: list[str]) -> int:
    if argv == ["wands-rows"]:
        CLASS_ROWS.parent.mkdir(parents=True, exist_ok=True)
        CLASS_ROWS.write_text(class_rows(WordNet.load(SUBSET)), encoding="utf-8")
        return 0
    if len(argv) == 2 and argv[0] == "wordnet-subset":
        full = read_files(path_of(Path(argv[1]), "wordnet"))
        small = wordnet_subset.build(full, class_rows)
        (SUBSET / "dict").mkdir(parents=True, exist_ok=True)
        for name, text in small.items():
            (SUBSET / "dict" / name).write_text(text, encoding="latin-1")
        return 0
    print(__doc__, file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
