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


def extract_category_paths(product_csv: Path) -> list[str]:
    """Every WANDS category node's full path (`A`, `A / B`, `A / B / C`), each prefix of a
    `category hierarchy` value a node of its own: only that column is read. A node's label is the
    part after its last ` / `, split as `extract_names` splits it."""
    csv.field_size_limit(sys.maxsize)
    paths = set()
    with product_csv.open(encoding="utf-8", newline="") as fh:
        for row in csv.DictReader(fh, delimiter="\t"):
            parts = [c.strip() for c in (row["category hierarchy"] or "").split(" / ")]
            if "" in parts:
                continue
            paths.update(" / ".join(parts[: i + 1]) for i in range(len(parts)))
    return sorted(paths)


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


# The rules that read only the name itself (README.md, N1 and V1 to V3): no source, no licence.
NAME_RULES = ("variant:singular", "variant:spelling", "variant:compound", "split:component")


def by_rule(rows: list[dict]) -> dict[str, dict[str, int]]:
    """Per rule: rows it gave, values with such a row, distinct phrases, phrases bound to more than one
    value by that rule's rows alone. A row with two rules counts under each."""
    out: dict[str, dict[str, int]] = {}
    for rule in sorted({r for row in rows for r in row["rules"]}):
        mine = [row for row in rows if rule in row["rules"]]
        bound: dict[str, set[str]] = {}
        for row in mine:
            bound.setdefault(row["phrase"], set()).add(row["value"])
        out[rule] = {
            "rows": len(mine),
            "values": len({row["value"] for row in mine}),
            "phrases": len(bound),
            "multi": sum(len(v) > 1 for v in bound.values()),
        }
    return out


def _pct(n: int, d: int) -> str:
    return f"{100 * n / d:.1f}%" if d else "n/a"


def _signed(x: float) -> str:
    return f"{x:+.4f}"


def _recommendation_section(
    class_rows: list[dict], cat_rows: list[dict], ri: dict | None, wands: dict
) -> list[str]:
    """Slice 3: the recommendation, read against elastic/prism-wands#109's run (spike/data/wands_run.json,
    written by `python3 -m spike wands`). How it is read is in README.md, slice 3."""
    res, cmp_ = wands["results"], wands["llm_vocabulary_against_ri_policies"]
    nd = res["ndcg10"]
    ootb, ported = "prism-out-of-the-box", "prism-ri-policies"
    lines = [
        "",
        "## Recommendation (slice 3)",
        "",
        (
            f"Read against elastic/prism-wands#109's run, from {wands['source']} "
            "(`docs/wands-benchmark-results.md` and `docs/wands-benchmark.md`; queries: "
            f"{res['queries']}). Per-group figures only; no WANDS query or judgment is read. How each "
            "figure is read is in [README.md](README.md#slice-3-the-recommendation)."
        ),
        "",
        "### What #109 measured",
        "",
        "| Queries of | System | Scored | nDCG@10 | Change against out of the box | p |",
        "|---|---|---|---|---|---|",
    ]
    for group in sorted(nd):
        for system in sorted(nd[group]):
            f = nd[group][system]
            change = "baseline" if f["change"] is None else _signed(f["change"])
            p = "baseline" if f["p"] is None else f"{f['p']:.4f}"
            lines.append(f"| {group} | {system} | {f['scored']} | {f['ndcg10']:.4f} | {change} | {p} |")
    lines += [
        "",
        "Run files (sha256): " + "; ".join(f"`{s}` `{h[:12]}`" for s, h in sorted(res["run_sha256"].items())) + ".",
        "",
        "The LLM vocabulary (catalogue names only, no query) on top of the R&I-ported set, query by query:",
        "",
        "| Queries of | Queries | Vocabulary higher | Ported set higher | Same | Mean change |",
        "|---|---|---|---|---|---|",
    ]
    for group in sorted(cmp_):
        c = cmp_[group]
        lines.append(
            f"| {group} | {c['queries']} | {c['llm_higher']} | {c['ri_higher']} | {c['same']} "
            f"| {_signed(c['mean_change'])} |"
        )
    lines += [
        "",
        "### The spike's rows by rule",
        "",
        (
            "Phrases bound to more than one value count only that rule's rows. *Name* rules read the name "
            "alone (N1, V1 to V3); the rest read WordNet or the taxonomy."
        ),
        "",
        "| Names | Rule | Reads | Rows | Values | Phrases | Bound to >1 value |",
        "|---|---|---|---|---|---|---|",
    ]
    tables = {"WANDS product classes": by_rule(class_rows), "WANDS category names": by_rule(cat_rows)}
    for label, table in tables.items():
        for rule, t in table.items():
            reads = "name" if rule in NAME_RULES else rule.split(":")[0]
            lines.append(
                f"| {label} | `{rule}` | {reads} | {t['rows']} | {t['values']} | {t['phrases']} "
                f"| {t['multi']} ({_pct(t['multi'], t['phrases'])}) |"
            )

    def share(table: dict, name_rules: bool) -> tuple[int, int]:
        pick = [t for r, t in table.items() if (r in NAME_RULES) == name_rules]
        return sum(t["multi"] for t in pick), sum(t["phrases"] for t in pick)

    cls = tables["WANDS product classes"]
    name_multi, name_phrases = share(cls, True)
    src_multi, src_phrases = share(cls, False)
    cat_name_multi, cat_name_phrases = share(tables["WANDS category names"], True)
    cat_src_multi, cat_src_phrases = share(tables["WANDS category names"], False)
    hyp = cls.get("wordnet:hyponym", {"rows": 0, "values": 0, "multi": 0, "phrases": 0})
    gain_all = nd["all groups"][ported]["ndcg10"] - nd["all groups"][ootb]["ndcg10"]
    gain_cat = nd["category"][ported]["ndcg10"] - nd["category"][ootb]["ndcg10"]
    vocab_all, vocab_cat = cmp_["all groups"], cmp_["category"]
    lines += [
        "",
        "### Recommendation: build only part",
        "",
        (
            "**Build the rows made from the name itself** (singular, spelling and compound variants as "
            "equivalent rows, components of a name that lists several things as narrower rows), and import "
            "them into elastic/prism-wands#107's blind row on top of the R&I-ported set. **Leave WordNet and "
            "the Google taxonomy out of the build.** Why:"
        ),
        "",
        (
            f"1. **A vocabulary is not where the WANDS gap is.** On #109's run the R&I-ported set moves "
            f"nDCG@10 by {_signed(gain_all)} over out of the box (p {nd['all groups'][ported]['p']:.4f}), "
            f"{_signed(gain_cat)} on the category queries (p {nd['category'][ported]['p']:.4f}). A vocabulary "
            f"written from the catalogue names alone, on top of that set, moves it by "
            f"{_signed(vocab_all['mean_change'])}, and by {_signed(vocab_cat['mean_change'])} on the category "
            f"queries, where its rows act: it lowers {vocab_cat['ri_higher']} of them and raises "
            f"{vocab_cat['llm_higher']}. More phrases bound to categories took nDCG@10 down, not up."
        ),
    ]
    if ri is not None:
        c = ri["counts"]
        reviewed = c["reviewed_rows"]["equivalent"] + c["reviewed_rows"]["narrower"]
        recalled = c["recalled"]["equivalent"] + c["recalled"]["narrower"]
        lines.append(
            f"2. **The sources do not find a merchandiser's synonyms.** On R&I's names (slice 2) the rules "
            f"propose {recalled} of its {reviewed} reviewed rows beyond the name "
            f"({_pct(recalled, reviewed)}), while proposing {c['proposed_beyond_name']} phrases beyond the "
            f"name; {c['proposed_that_r_and_i_holds']} of those are rows R&I kept."
        )
    lines += [
        (
            f"{3 if ri is not None else 2}. **The source rows misfire; the name rows rarely do.** On the "
            f"product classes, {src_multi} of {src_phrases} WordNet and taxonomy phrases "
            f"({_pct(src_multi, src_phrases)}) bind more than one class, against {name_multi} of "
            f"{name_phrases} name phrases ({_pct(name_multi, name_phrases)}); on the category names, "
            f"{_pct(cat_src_multi, cat_src_phrases)} against {_pct(cat_name_multi, cat_name_phrases)} "
            "(phrases summed over the rules of the table above). WordNet hyponyms are most of "
            f"the source rows ({hyp['rows']} rows on {hyp['values']} classes) and the 50 samples show WordNet's "
            "wrong senses (`bomb rack` for spice racks, `pda` for toy organizers)."
        ),
        (
            f"{4 if ri is not None else 3}. **What the name rows give is cheap and safe, not large.** They are "
            "deterministic, read no source with a licence question, and are the spellings a retailer's "
            "starter vocabulary needs on day one. Their gain on WANDS is unmeasured: #107's blind row "
            "measures it, and a source is added only if a later run shows the name rows leave a gap it closes."
        ),
        "",
        (
            "For a retailer's starter tool, WordNet synonyms could be offered as proposals a person reviews, "
            "never imported unreviewed. Stopping is the alternative if #107's blind row shows the name rows "
            "move nothing either."
        ),
    ]
    return lines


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
        "# Spike report: WordNet and the Google product taxonomy on WANDS names (issue #1, slices 1 to 3)",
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
    if wands is not None:
        lines += _recommendation_section(class_rows, cat_rows, ri, wands)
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
