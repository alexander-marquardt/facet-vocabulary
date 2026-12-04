"""Slice 2 (issue #1): a stub until the comparison is written."""

from __future__ import annotations

from pathlib import Path


def read_record(path: Path) -> tuple[dict[str, str], list[dict]]:
    return {}, []


def reviewed(docs: list[dict]) -> tuple[dict, dict, set]:
    return {}, {}, set()


def compare(docs: list[dict], wn, tax) -> dict:
    return {}


def write(counts: dict, header: dict[str, str], label: str, versions: dict[str, str], out: Path) -> None:
    out.write_text("{}\n", encoding="utf-8")
