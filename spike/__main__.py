"""`python3 -m spike fetch <dir>` downloads and checks the snapshots;
`python3 -m spike all <dir>` also writes spike/data (the WANDS names), spike/out (the rows)
and spike/REPORT.md, with slice 2's numbers from spike/data/ri_check.json when it is there;
`python3 -m spike ri <dir> <record> <label>` runs the rules on the category node names of R&I's
vocabulary record (`config_record/vocab_terms.yaml` of a local elastic/prism-retail-and-industrial
checkout) and writes the counts alone to spike/data/ri_check.json; <label> names the record's
repo and commit."""

from __future__ import annotations

import json
import sys
from pathlib import Path

from spike import ri_check, run
from spike.rules import TaxonomyIndex
from spike.snapshots import fetch, path_of
from spike.taxonomy import Taxonomy
from spike.wordnet import WordNet

HERE = Path(__file__).resolve().parent


def main(argv: list[str]) -> int:
    if not ((len(argv) == 2 and argv[0] in ("fetch", "all")) or (len(argv) == 4 and argv[0] == "ri")):
        print(__doc__, file=sys.stderr)
        return 2
    snap_dir = Path(argv[1])
    fetch(snap_dir)
    if argv[0] == "fetch":
        return 0
    if argv[0] == "ri":
        return ri(snap_dir, Path(argv[2]), argv[3])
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
    ri_path = data / "ri_check.json"
    ri_counts = json.loads(ri_path.read_text(encoding="utf-8")) if ri_path.exists() else None
    text = run.report(
        run.parse(class_jsonl), classes, run.parse(cat_jsonl), categories, versions, uncapped, ri_counts
    )
    (HERE / "REPORT.md").write_text(text, encoding="utf-8")
    return 0


def ri(snap_dir: Path, record: Path, label: str) -> int:
    """Slice 2: compare with R&I's reviewed rows and write the counts only."""
    wn = WordNet.load(path_of(snap_dir, "wordnet"))
    taxonomy = Taxonomy.load(path_of(snap_dir, "google_taxonomy"))
    header, docs = ri_check.read_record(record)
    counts = ri_check.compare(docs, wn, TaxonomyIndex.build(taxonomy, wn))
    (HERE / "data").mkdir(exist_ok=True)
    ri_check.write(counts, header, label, run.versions_of(taxonomy), HERE / "data" / "ri_check.json")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
