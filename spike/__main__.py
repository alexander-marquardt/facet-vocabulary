"""`python3 -m spike fetch <dir>` downloads and checks the snapshots;
`python3 -m spike all <dir>` also writes spike/data (the WANDS names), spike/out (the rows)
and spike/REPORT.md."""

from __future__ import annotations

import sys
from pathlib import Path

from spike import run
from spike.rules import TaxonomyIndex
from spike.snapshots import fetch, path_of
from spike.taxonomy import Taxonomy
from spike.wordnet import WordNet

HERE = Path(__file__).resolve().parent


def main(argv: list[str]) -> int:
    if len(argv) != 2 or argv[0] not in ("fetch", "all"):
        print(__doc__, file=sys.stderr)
        return 2
    snap_dir = Path(argv[1])
    fetch(snap_dir)
    if argv[0] == "fetch":
        return 0
    classes, categories = run.extract_names(path_of(snap_dir, "wands_product"))
    data, out = HERE / "data", HERE / "out"
    data.mkdir(exist_ok=True)
    out.mkdir(exist_ok=True)
    (data / "wands_classes.txt").write_text("\n".join(classes) + "\n", encoding="utf-8")
    (data / "wands_categories.txt").write_text("\n".join(categories) + "\n", encoding="utf-8")
    wn = WordNet.load(path_of(snap_dir, "wordnet"))
    taxonomy = Taxonomy.load(path_of(snap_dir, "google_taxonomy"))
    tax = TaxonomyIndex.build(taxonomy, wn)
    versions = run.versions_of(taxonomy)
    class_jsonl = run.generate(classes, wn, tax, versions)
    cat_jsonl = run.generate(categories, wn, tax, versions)
    (out / "wands_classes.jsonl").write_text(class_jsonl, encoding="utf-8")
    (out / "wands_categories.jsonl").write_text(cat_jsonl, encoding="utf-8")
    uncapped = (
        run.parse(run.generate(classes, wn, tax, versions, caps=False)),
        run.parse(run.generate(categories, wn, tax, versions, caps=False)),
    )
    text = run.report(run.parse(class_jsonl), classes, run.parse(cat_jsonl), categories, versions, uncapped)
    (HERE / "REPORT.md").write_text(text, encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
