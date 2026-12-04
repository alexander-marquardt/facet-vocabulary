"""`.agent-ops.yaml`'s `lanes:` states only lanes of agentops' active lane table, at its weights (issue #7).

CI installs no YAML parser, so the test reads the block by hand: the indented `lane:<name>: <weight>` lines under
`lanes:`, a trailing `#` comment dropped.
"""

from __future__ import annotations

from pathlib import Path

AGENT_OPS_YAML = Path(__file__).resolve().parent.parent / ".agent-ops.yaml"

# Lanes agentops' active lane table no longer has (agentops#3044): no repo's file may state them.
RETIRED = {"lane:developer-efficiency", "lane:search-quality", "lane:sister-repos"}


def lanes() -> dict[str, int]:
    out: dict[str, int] = {}
    inside = False
    for raw in AGENT_OPS_YAML.read_text(encoding="utf-8").splitlines():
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


def test_lanes_block_is_read() -> None:
    assert lanes()["lane:facet-vocabulary"] == 20


def test_no_retired_lane_is_stated() -> None:
    assert sorted(RETIRED & set(lanes())) == []


def test_security_lane_is_at_the_active_tables_weight() -> None:
    assert lanes()["lane:security"] == 20
