"""Generate rows for a list of names, and the report the spike asks for (issue #1)."""

from __future__ import annotations

import csv
import json
import random
import statistics
import sys
from pathlib import Path

from spike.rules import EQUIVALENT, NARROWER, TaxonomyIndex, rows_for
from spike.snapshots import SNAPSHOTS
from spike.taxonomy import Taxonomy
from spike.wordnet import WordNet

SAMPLE_SEED = 1
SAMPLE_SIZE = 50
SAMPLE_NARROWER_SHOWN = 20


def extract_names(product_csv: Path) -> tuple[list[str], list[str]]:
    """The WANDS class and category names: only the `product_class` column (split at `|`) and
    the `category hierarchy` column (split at ` / `) are read; no product text, query or judgment."""
    csv.field_size_limit(sys.maxsize)
    classes, categories = set(), set()
    with product_csv.open(encoding="utf-8", newline="") as fh:
        for row in csv.DictReader(fh, delimiter="\t"):
            classes.update(c.strip() for c in (row["product_class"] or "").split("|"))
            categories.update(c.strip() for c in (row["category hierarchy"] or "").split(" / "))
    return sorted(classes - {""}), sorted(categories - {""})


def generate(
    names: list[str], wn: WordNet, tax: TaxonomyIndex, versions: dict[str, str], caps: bool = True
) -> str:
    """JSONL: a first line naming the snapshot versions, then every row, sorted."""
    lines = [json.dumps({"snapshots": versions}, sort_keys=True)]
    for name in sorted(set(names)):
        rows = rows_for(name, wn, tax, caps)
        lines.extend(json.dumps(row, sort_keys=True, ensure_ascii=False) for row in rows)
    return "\n".join(lines) + "\n"


def parse(jsonl: str) -> list[dict]:
    return [r for r in map(json.loads, jsonl.splitlines()[1:])]


def stats(rows: list[dict], names: list[str]) -> dict:
    by_value: dict[str, list[dict]] = {n: [] for n in names}
    bound: dict[str, set[str]] = {}
    for row in rows:
        by_value[row["value"]].append(row)
        bound.setdefault(row["phrase"], set()).add(row["value"])
    narrower = sorted(sum(r["row_type"] == NARROWER for r in rs) for rs in by_value.values())
    multi = {p for p, vs in bound.items() if len(vs) > 1}
    by_source: dict[str, int] = {}
    for rs in by_value.values():
        for src in sorted({s for r in rs for s in r["sources"]}):
            by_source[src] = by_source.get(src, 0) + 1
    return {
        "values": len(names),
        "with_any": sum(bool(rs) for rs in by_value.values()),
        "with_equivalent": sum(any(r["row_type"] == EQUIVALENT for r in rs) for rs in by_value.values()),
        "with_narrower": sum(any(r["row_type"] == NARROWER for r in rs) for rs in by_value.values()),
        "with_beyond_name": sum(
            any(s != "name" for r in rs for s in r["sources"]) for rs in by_value.values()
        ),
        "rows": len(rows),
        "phrases": len(bound),
        "multi_bound_phrases": len(multi),
        "multi_bound_rows": sum(r["phrase"] in multi for r in rows),
        "narrower_median": statistics.median(narrower) if narrower else 0,
        "narrower_max": narrower[-1] if narrower else 0,
        "by_source": by_source,
        "top_narrower": sorted(
            ((sum(r["row_type"] == NARROWER for r in rs), v) for v, rs in by_value.items()),
            key=lambda t: (-t[0], t[1]),
        )[:10],
        "top_multi": sorted(((len(bound[p]), p) for p in multi), key=lambda t: (-t[0], t[1]))[:15],
    }


def _stats_table(label: str, s: dict) -> list[str]:
    pct = lambda n: f"{n} ({100 * n / s['values']:.0f}%)" if s["values"] else "0"
    row = (
        f"| {label} | {s['values']} | {pct(s['with_any'])} | {pct(s['with_beyond_name'])} "
        f"| {pct(s['with_equivalent'])} | {pct(s['with_narrower'])} | {s['narrower_median']:g} "
        f"| {s['narrower_max']} | {s['rows']} | {s['multi_bound_phrases']} of {s['phrases']} "
        f"| {s['multi_bound_rows']} |"
    )
    return [row]


def _sample_block(value: str, rows: list[dict]) -> list[str]:
    eq = [r for r in rows if r["row_type"] == EQUIVALENT]
    nar = [r for r in rows if r["row_type"] == NARROWER]
    fmt = lambda r: f"{r['phrase']} [{','.join(r['rules'])}]"
    out = [f"- **{value}**"]
    out.append("  - equivalent: " + ("; ".join(map(fmt, eq)) if eq else "none"))
    shown = "; ".join(map(fmt, nar[:SAMPLE_NARROWER_SHOWN])) if nar else "none"
    more = f" (+{len(nar) - SAMPLE_NARROWER_SHOWN} more)" if len(nar) > SAMPLE_NARROWER_SHOWN else ""
    out.append(f"  - narrower ({len(nar)}): {shown}{more}")
    return out


def _ri_section(ri: dict) -> list[str]:
    """Slice 2's numbers, read from spike/data/ri_check.json (written by `python3 -m spike ri`)."""
    c = ri["counts"]
    eq, nar = c["reviewed_rows"]["equivalent"], c["reviewed_rows"]["narrower"]
    req, rnar = c["recalled"]["equivalent"], c["recalled"]["narrower"]
    pct = lambda n, d: f"{100 * n / d:.0f}%" if d else "n/a"
    agree = c["row_type_agreement"]
    same = agree["equivalent->equivalent"] + agree["narrower->narrower"]
    return [
        "",
        "## Sanity check against R&I's reviewed rows (slice 2)",
        "",
        (
            f"The slice-1 rules, unchanged, on the category node names of {ri['source']} "
            f"(record of `{ri['record_index']}`, read {ri['record_read_at']}), compared with its reviewed "
            "CATEGORY rows. Numbers only: no R&I word is an input or kept. How each count is taken is in "
            "[README.md](README.md#slice-2-the-ri-sanity-check)."
        ),
        "",
        "| Count | Value |",
        "|---|---|",
        f"| Node names run | {c['names']} |",
        f"| Names with a reviewed row beyond the name | {c['names_with_reviewed_rows']} |",
        f"| Reviewed rows beyond the name (R&I row 1 / extra rows) | {eq} / {nar} |",
        f"| Reviewed rows that are the name itself (not counted above) | {c['reviewed_rows_that_are_the_name']} |",
        (
            f"| Recalled (R&I row 1 / extra rows / all) | {req} / {rnar} / {req + rnar} of {eq + nar} "
            f"({pct(req + rnar, eq + nar)}) |"
        ),
        f"| Names with a recalled row | {c['names_with_a_recalled_row']} of {c['names_with_reviewed_rows']} |",
        (
            f"| Row type on recalled rows, R&I -> rules (eq->eq / eq->nar / nar->eq / nar->nar) "
            f"| {agree['equivalent->equivalent']} / {agree['equivalent->narrower']} / "
            f"{agree['narrower->equivalent']} / {agree['narrower->narrower']} "
            f"(agree on {same} of {req + rnar}) |"
        ),
        (
            f"| Proposed beyond the name | {c['proposed_beyond_name']}, on "
            f"{c['names_with_a_proposal_beyond_name']} names; R&I holds {c['proposed_that_r_and_i_holds']} of them |"
        ),
        (
            f"| Proposals R&I excluded on that name | {c['proposed_excluded_on_the_name']} "
            f"(R&I excludes {c['excluded_rows_on_names']} rows on these names) |"
        ),
        (
            f"| Proposals equal to a CATEGORY word R&I excluded everywhere | {c['proposed_excluded_everywhere']} "
            f"(name, phrase) pairs ({c['excluded_words']} such words) |"
        ),
    ]


def by_rule(rows: list[dict]) -> dict[str, dict[str, int]]:
    raise NotImplementedError("slice 3")


def sample(names: list[str]) -> list[str]:
    ordered = sorted(names)
    return sorted(random.Random(SAMPLE_SEED).sample(ordered, min(SAMPLE_SIZE, len(ordered))))


def report(
    class_rows: list[dict], classes: list[str], cat_rows: list[dict], categories: list[str],
    versions: dict[str, str], uncapped: tuple[list[dict], list[dict]] | None = None,
    ri: dict | None = None, wands: dict | None = None,
) -> str:
    cs, gs = stats(class_rows, classes), stats(cat_rows, categories)
    lines = [
        "# Spike report: WordNet and the Google product taxonomy on WANDS names (issue #1, slices 1 and 2)",
        "",
        (
            "Generated by `python3 -m spike all <snapshot dir>`; do not edit by hand. The rules are in "
            "[README.md](README.md)."
        ),
        "",
        "## Inputs",
        "",
    ]
    lines += [f"- `{k}`: {v}" for k, v in sorted(versions.items())]
    lines += [
        "",
        "## Numbers",
        "",
        (
            "An *alternative* is any row; *beyond the name* counts values with a row from WordNet or the "
            "taxonomy, not only the singular form or a component of the name itself. A phrase *bound to "
            "more than one value* triggers each of them."
        ),
        "",
        (
            "| Names | Values | With an alternative | Beyond the name | With an equivalent | With a narrower "
            "| Narrower per value, median | Narrower, max | Rows | Phrases bound to >1 value "
            "| Rows on those phrases |"
        ),
        "|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    lines += _stats_table("WANDS product classes", cs) + _stats_table("WANDS category names", gs)
    if uncapped is not None:
        lines += _stats_table("Product classes, caps A2 and G2 off", stats(uncapped[0], classes))
        lines += _stats_table("Category names, caps A2 and G2 off", stats(uncapped[1], categories))
    for label, s in (("product classes", cs), ("category names", gs)):
        lines += ["", f"### {label.capitalize()}", ""]
        lines.append("Values with a row from each source: " + ", ".join(
            f"{k} {v}" for k, v in sorted(s["by_source"].items())) + ".")
        lines.append("")
        lines.append("Most narrower rows: " + "; ".join(f"{v} ({n})" for n, v in s["top_narrower"]) + ".")
        lines.append("")
        lines.append("Phrases bound to the most values: " + "; ".join(
            f"`{p}` ({n})" for n, p in s["top_multi"]) + ".")
    if ri is not None:
        lines += _ri_section(ri)
    lines += [
        "",
        f"## {SAMPLE_SIZE} product classes, random seed {SAMPLE_SEED}",
        "",
        (
            f"Each with its rows (rules in brackets); narrower rows past the first {SAMPLE_NARROWER_SHOWN} "
            "are counted, not listed."
        ),
        "",
    ]
    by_value: dict[str, list[dict]] = {}
    for row in class_rows:
        by_value.setdefault(row["value"], []).append(row)
    for value in sample(classes):
        lines += _sample_block(value, by_value.get(value, []))
    return "\n".join(lines) + "\n"


def versions_of(taxonomy: Taxonomy) -> dict[str, str]:
    out = {name: f"{s.version} sha256:{s.sha256}" for name, s in SNAPSHOTS.items()}
    out["google_taxonomy"] = f"{taxonomy.version or SNAPSHOTS['google_taxonomy'].version} " \
        f"sha256:{SNAPSHOTS['google_taxonomy'].sha256}"
    return out
