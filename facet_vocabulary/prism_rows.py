"""The name-derived rows of a list of values, written as the YAML file PRISM's row-import commands read.

Only the name rules run (spike/README.md: N1 components, V1 singular, V2 spelling, V3 compounds);
WordNet is read only to make a word singular and to attest a spelling or a compound. Each row is an
`added` entry tied to the value it came from (`path`: a class's name, or each full node path a
category label names, as `import-category-node-entries` keys a node): an equivalent row carries no `row`, so the
word joins the value's own row; a narrower row carries `row: 2`, an extra row that triggers the
value (elastic/prism `import-value-row-entries`, which refuses a `row` below 2). Its
`curation_note` names the rules that made it and the value. The same names and WordNet files give
the same bytes.
"""

from __future__ import annotations

import json

from spike.rules import EQUIVALENT, rows_for
from spike.wordnet import WordNet

# The spike's rule tags and the ids spike/README.md gives them.
RULE_IDS = {
    "split:component": ("N1", "component"),
    "variant:singular": ("V1", "singular"),
    "variant:spelling": ("V2", "spelling"),
    "variant:compound": ("V3", "compound"),
}
NARROWER_ROW = 2


def entries(names: list[str], wn: WordNet, paths_of: dict[str, list[str]] | None = None) -> list[dict]:
    """One entry per (phrase, path), sorted by phrase then path. A value's path is its name, unless
    `paths_of` gives the paths it names (a category label's nodes, each keyed by its full path):
    then each of the name's rows is on every one of them."""
    out = []
    for name in sorted(set(names)):
        paths = paths_of[name] if paths_of is not None else [name]
        for row in rows_for(name, wn, None, name_only=True):
            ids = sorted(RULE_IDS[r] for r in row["rules"])  # name_only gives no other tag
            note = " + ".join(f"{i} {word}" for i, word in ids) + f' of "{name}"'
            for path in paths:
                entry = {"term": row["phrase"], "path": path, "state": "added"}
                if row["row_type"] != EQUIVALENT:
                    entry["row"] = NARROWER_ROW
                entry["curation_note"] = note
                out.append(entry)
    return sorted(out, key=lambda e: (e["term"], e["path"]))


def _single_quoted(text: str) -> str:
    return "'" + text.replace("'", "''") + "'"


def to_yaml(rows: list[dict], header: list[str]) -> str:
    """`header` as comment lines, then an `entries:` list in the layout elastic/prism-wands'
    vocab_rows files use: `term` and `path` double-quoted, `curation_note` single-quoted."""
    lines = [f"# {h}".rstrip() for h in header] + ["entries:"]
    for e in rows:
        lines.append(f"  - term: {json.dumps(e['term'], ensure_ascii=False)}")
        lines.append(f"    path: {json.dumps(e['path'], ensure_ascii=False)}")
        lines.append(f"    state: {e['state']}")
        if "row" in e:
            lines.append(f"    row: {e['row']}")
        lines.append(f"    curation_note: {_single_quoted(e['curation_note'])}")
    return "\n".join(lines) + "\n"
