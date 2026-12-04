"""Slice 3 (issue #1): stub; the reader of elastic/prism-wands#109's published figures follows."""

from __future__ import annotations

from pathlib import Path

SYSTEMS = ("prism-out-of-the-box", "prism-ri-policies", "prism-llm-vocabulary", "elasticsearch-elser")


class PageError(ValueError):
    """A page lacks a figure the recommendation cites."""


def read_results(text: str) -> dict:
    raise NotImplementedError("slice 3")


def read_comparison(text: str) -> dict:
    raise NotImplementedError("slice 3")


def build(results_text: str, benchmark_text: str, label: str) -> dict:
    raise NotImplementedError("slice 3")


def write(data: dict, path: Path) -> None:
    raise NotImplementedError("slice 3")
