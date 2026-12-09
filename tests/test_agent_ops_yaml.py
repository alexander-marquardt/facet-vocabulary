"""`.agentops.yaml`'s `lanes:` states only lanes of agentops' active lane table, at its weights (issues #7, #16).

agentops reads only `.agentops.yaml` (agentops#3711), so the repo root holds that file and not the old
`.agent-ops.yaml`. CI installs no YAML parser, so the test reads the block by hand: the indented
`lane:<name>: <weight>` lines under `lanes:`, a trailing `#` comment dropped.
"""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
AGENTOPS_YAML = ROOT / ".agentops.yaml"

# Lanes agentops' active lane table no longer has (agentops#3044): no repo's file may state them.
RETIRED = {"lane:developer-efficiency", "lane:search-quality", "lane:sister-repos"}

# The weights of the lanes this file states, as elastic/prism main's `scripts/lane_weights.json` held them on
# 2026-12-07, plus the two lanes of the 2026-12-09 ruling (`gh api repos/elastic/prism/contents/scripts/lane_weights.json`). A change to the table changes
# this copy and the file in the same PR.
ACTIVE_TABLE = {
    "lane:integrator": 25,
    "lane:core-prism": 40,
    "lane:runtime-performance": 25,
    "lane:ci-throughput": 15,
    "lane:code-cleanliness": 15,
    "lane:benchmarks-articles": 25,
    "lane:security": 20,
    "lane:merchandiser-experience": 3,
    "lane:reliability": 15,
    "lane:facet-vocabulary": 0,
    "lane:cache-validity": 350,
    "lane:policy-simplification": 350,
}


def lanes() -> dict[str, int]:
    out: dict[str, int] = {}
    inside = False
    for raw in AGENTOPS_YAML.read_text(encoding="utf-8").splitlines():
        line = raw.split("#", 1)[0].rstrip()
        if not line:
            continue
        if not raw.startswith((" ", "\t")):
            inside = line == "lanes:"
            continue
        if inside:
            name, _, weight = line.strip().rpartition(":")
            out[name] = int(weight)
    return out


def test_root_holds_agentops_yaml_and_not_the_old_name() -> None:
    assert AGENTOPS_YAML.is_file()
    assert not (ROOT / ".agent-ops.yaml").exists()


def test_lanes_block_is_read() -> None:
    assert lanes()["lane:facet-vocabulary"] == 0


def test_no_retired_lane_is_stated() -> None:
    assert sorted(RETIRED & set(lanes())) == []


def test_each_stated_lane_is_at_the_active_tables_weight() -> None:
    stated = lanes()
    assert {name: ACTIVE_TABLE.get(name) for name in stated} == stated
