"""Slice 3 (issue #1): elastic/prism-wands#109's measured run, read from the two pages that repo
publishes it on, and kept as numbers in spike/data/wands_run.json for REPORT.md's recommendation.

Only published per-group figures are read: nDCG@10 by system and query group from
`docs/wands-benchmark-results.md`, and the query-by-query comparison of the LLM vocabulary with the
R&I-ported policies from `docs/wands-benchmark.md`. No WANDS query or judgment is read."""

from __future__ import annotations

import json
import re
from pathlib import Path

SYSTEMS = ("prism-out-of-the-box", "prism-ri-policies", "prism-llm-vocabulary", "elasticsearch-elser")
GROUPS = ("all groups", "category")
COMPARISON_HEADING = "## The LLM vocabulary against the R&I-ported policies"

_RUN_SHA = re.compile(r"^- Run (\S+): sha256 `([0-9a-f]{64})`")
_TREC_SHA = re.compile(r"^- trec_eval output of (\S+): sha256 `([0-9a-f]{64})`")
_QUERIES = re.compile(r"^- Queries: (.+)$")


class PageError(ValueError):
    """A page lacks a figure the recommendation cites."""


def _cells(line: str) -> list[str]:
    return [c.strip() for c in line.strip().strip("|").split("|")]


def _number(cell: str) -> float | None:
    return None if cell == "baseline" else float(cell)


def read_results(text: str) -> dict:
    """nDCG@10 by group and system, the query split and the run files' sha256, from the results page."""
    out: dict = {"queries": None, "run_sha256": {}, "trec_eval_sha256": {}, "ndcg10": {}}
    for line in text.splitlines():
        if m := _QUERIES.match(line):
            out["queries"] = m.group(1)
        elif (m := _RUN_SHA.match(line)) and m.group(1) in SYSTEMS:
            out["run_sha256"][m.group(1)] = m.group(2)
        elif (m := _TREC_SHA.match(line)) and m.group(1) in SYSTEMS:
            out["trec_eval_sha256"][m.group(1)] = m.group(2)
        elif line.startswith("|"):
            c = _cells(line)
            if len(c) == 9 and c[0] in GROUPS and c[1] in SYSTEMS:
                out["ndcg10"].setdefault(c[0], {})[c[1]] = {
                    "scored": int(c[2]), "ndcg10": float(c[3]), "change": _number(c[7]), "p": _number(c[8]),
                }
    missing = [f"{g} / {s}" for g in GROUPS for s in SYSTEMS if s not in out["ndcg10"].get(g, {})]
    missing += [f"run sha256 of {s}" for s in SYSTEMS if s not in out["run_sha256"]]
    if out["queries"] is None:
        missing.append("the Queries line")
    if missing:
        raise PageError("results page lacks: " + "; ".join(missing))
    return out


def read_comparison(text: str) -> dict:
    """The query-by-query table under COMPARISON_HEADING: LLM vocabulary less the R&I-ported set."""
    lines = text.splitlines()
    start = next((i for i, line in enumerate(lines) if line.startswith(COMPARISON_HEADING)), None)
    if start is None:
        raise PageError(f"benchmark page lacks the heading {COMPARISON_HEADING!r}")
    out: dict = {}
    for line in lines[start + 1:]:
        if line.startswith("## "):
            break
        c = _cells(line) if line.startswith("|") else []
        if len(c) == 6 and c[0] in GROUPS:
            out[c[0]] = {
                "queries": int(c[1]), "llm_higher": int(c[2]), "ri_higher": int(c[3]),
                "same": int(c[4]), "mean_change": float(c[5]),
            }
    missing = [g for g in GROUPS if g not in out]
    if missing:
        raise PageError("comparison table lacks the groups: " + ", ".join(missing))
    return out


def build(results_text: str, benchmark_text: str, label: str) -> dict:
    return {
        "about": (
            "elastic/prism-wands#109's measured run, as that repo publishes it (issue #1 slice 3): "
            "per-group figures only, no WANDS query or judgment."
        ),
        "source": label,
        "results": read_results(results_text),
        "llm_vocabulary_against_ri_policies": read_comparison(benchmark_text),
    }


def write(data: dict, path: Path) -> None:
    path.write_text(json.dumps(data, indent=2, sort_keys=True, ensure_ascii=False) + "\n", encoding="utf-8")
