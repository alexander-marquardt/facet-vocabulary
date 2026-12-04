"""Slice 2: the slice-1 rules on R&I's category names, compared with R&I's reviewed rows (issue #1, Asked 9).

elastic/prism-retail-and-industrial is private. Its record of the served terms index
(`config_record/vocab_terms.yaml`) is read from a local checkout when the comparison runs.
Only counts are written (`spike/data/ri_check.json`): no R&I word, row or node name is committed,
and none is an input to the rules, which see only the node names, as they see WANDS's.

The comparison's rules are stated in spike/README.md ("Slice 2: the R&I sanity check").
"""

from __future__ import annotations

import json
from pathlib import Path

from spike.rules import EQUIVALENT, NARROWER, TaxonomyIndex, components, rows_for, tokens
from spike.wordnet import WordNet

PERSONA = "Combined"
MARKER = "CATEGORY"
ENTRIES = "CATEGORY:entries"


def read_record(path: Path) -> tuple[dict[str, str], list[dict]]:
    """The record's header (`index`, `read at`) and its documents, read line by line.

    The record is YAML that v3 writes in one shape: `documents:` maps a quoted id to one level of
    `key: <JSON scalar>` lines. Only that block is read; `mappings:` and `settings:` end it.
    """
    header: dict[str, str] = {}
    docs: list[dict] = []
    current: dict | None = None
    in_docs = False
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("# index: "):
            header["index"] = line[len("# index: "):].strip()
        elif line.startswith("# read at: "):
            header["read_at"] = line[len("# read at: "):].strip()
        elif line == "documents:":
            in_docs = True
        elif in_docs and line and not line.startswith(" "):
            break
        elif in_docs and line.startswith("    ") and current is not None:
            key, _, raw = line.strip().partition(": ")
            current[key.rstrip(":")] = json.loads(raw) if raw else None
        elif in_docs and line.startswith("  ") and line.rstrip().endswith(":"):
            current = {}
            docs.append(current)
    return header, docs


def fold(phrase: str, wn: WordNet) -> str:
    """A phrase compared by its words, each made singular (rule V1's morphy): `Hex Keys` is `hex key`."""
    return " ".join(wn.singular(t) for t in tokens(phrase))


def name_forms(name: str, wn: WordNet) -> set[str]:
    """The name itself: its fold and the fold of each component (rules N1 to N3)."""
    return {fold(name, wn)} | {fold(" ".join(c), wn) for c in components(name, wn)}


def reviewed(docs: list[dict]) -> tuple[dict[str, dict[str, str]], dict[str, set[str]], set[str]]:
    """R&I's reviewed rows by node name (the last segment of `entry_path`).

    Returns the included rows ({name: {phrase: row type}}; row 1 is equivalent, row 2 and on narrower,
    an Other synonyms word is searched and triggers nothing, so it is left out), the excluded rows
    by node name, and the CATEGORY words excluded everywhere.
    """
    included: dict[str, dict[str, str]] = {}
    excluded: dict[str, set[str]] = {}
    excluded_words: set[str] = set()
    for doc in docs:
        if doc.get("persona") != PERSONA:
            continue
        marker, state = doc.get("vocab_marker"), doc.get("curation_state")
        if marker == MARKER and state == "excluded":
            excluded_words.add(doc["value"])
        if marker != ENTRIES or not doc.get("entry_path") or doc.get("entry_column"):
            continue
        name = doc["entry_path"].split("/")[-1]
        if state == "excluded":
            excluded.setdefault(name, set()).add(doc["value"])
        elif state == "included":
            row_type = NARROWER if (doc.get("entry_row") or 1) >= 2 else EQUIVALENT
            rows = included.setdefault(name, {})
            # A phrase on row 1 and on an extra row of the same name counts once, as equivalent.
            if rows.get(doc["value"]) != EQUIVALENT:
                rows[doc["value"]] = row_type
    return included, excluded, excluded_words


def node_names(docs: list[dict]) -> list[str]:
    """Every segment of every Combined `entry_path`: the tree's node names, sorted."""
    names = set()
    for doc in docs:
        if doc.get("persona") == PERSONA and doc.get("vocab_marker") == ENTRIES and doc.get("entry_path"):
            names.update(seg for seg in doc["entry_path"].split("/") if seg)
    return sorted(names)


def compare(docs: list[dict], wn: WordNet, tax: TaxonomyIndex) -> dict:
    """The counts slice 2 reports; every phrase is compared by `fold`."""
    names = node_names(docs)
    included, excluded, excluded_words = reviewed(docs)
    excluded_folds = {fold(w, wn) for w in excluded_words}
    on_tree = set(names)
    c = {
        "names": len(names),
        "names_with_reviewed_rows": 0,
        "reviewed_rows": {EQUIVALENT: 0, NARROWER: 0},
        "reviewed_rows_that_are_the_name": 0,
        "recalled": {EQUIVALENT: 0, NARROWER: 0},
        "names_with_a_recalled_row": 0,
        "row_type_agreement": {f"{r}->{s}": 0 for r in (EQUIVALENT, NARROWER) for s in (EQUIVALENT, NARROWER)},
        "proposed_beyond_name": 0,
        "names_with_a_proposal_beyond_name": 0,
        "proposed_that_r_and_i_holds": 0,
        "excluded_rows_on_names": sum(len(v) for k, v in excluded.items() if k in on_tree),
        "excluded_words": len(excluded_words),
        "proposed_excluded_on_the_name": 0,
        "proposed_excluded_everywhere": 0,
    }
    for name in names:
        forms = name_forms(name, wn)
        rows = rows_for(name, wn, tax)
        proposed: dict[str, str] = {}
        for row in rows:
            f = fold(row["phrase"], wn)
            if f not in forms and proposed.get(f) != EQUIVALENT:
                proposed[f] = row["row_type"]
        theirs: dict[str, str] = {}
        for phrase, row_type in included.get(name, {}).items():
            f = fold(phrase, wn)
            if f in forms:
                c["reviewed_rows_that_are_the_name"] += 1
            elif theirs.get(f) != EQUIVALENT:
                theirs[f] = row_type
        if theirs:
            c["names_with_reviewed_rows"] += 1
        hit = False
        for f, row_type in theirs.items():
            c["reviewed_rows"][row_type] += 1
            if f in proposed:
                hit = True
                c["recalled"][row_type] += 1
                c["row_type_agreement"][f"{row_type}->{proposed[f]}"] += 1
        c["names_with_a_recalled_row"] += hit
        c["proposed_beyond_name"] += len(proposed)
        c["names_with_a_proposal_beyond_name"] += bool(proposed)
        c["proposed_that_r_and_i_holds"] += sum(f in theirs for f in proposed)
        mine_excluded = {fold(w, wn) for w in excluded.get(name, ())}
        # A proposal is compared with what R&I excluded, the name's own forms included: a row the
        # rules add for the name (a singular, a component) is still a proposal a merchandiser turned down.
        every = {fold(r["phrase"], wn) for r in rows}
        c["proposed_excluded_on_the_name"] += len(every & mine_excluded)
        c["proposed_excluded_everywhere"] += len(every & excluded_folds)
    return c


def write(counts: dict, header: dict[str, str], label: str, versions: dict[str, str], out: Path) -> None:
    doc = {
        "about": (
            "Counts only (issue #1 slice 2): the slice-1 rules on R&I's category node names, compared with "
            "R&I's reviewed CATEGORY rows. No R&I word, row or node name is kept here."
        ),
        "source": label,
        "record_index": header.get("index", ""),
        "record_read_at": header.get("read_at", ""),
        "snapshots": versions,
        "counts": counts,
    }
    out.write_text(json.dumps(doc, indent=2, sort_keys=True) + "\n", encoding="utf-8")
