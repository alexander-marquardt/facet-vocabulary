"""The name-derived rows in PRISM's row-import format (facet_vocabulary, alexander-marquardt/facet-vocabulary#10)."""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml

from facet_vocabulary import prism_rows, wordnet_subset
from facet_vocabulary.__main__ import CLASS_ROWS, SUBSET, class_rows
from spike.wordnet import WordNet, read_files

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture(scope="module")
def wn() -> WordNet:
    return WordNet.load(FIXTURES / "wordnet")


def by_term(names: list[str], wn: WordNet) -> dict[str, dict]:
    return {e["term"]: e for e in prism_rows.entries(names, wn)}


def test_the_class_rows_file_is_pinned_byte_for_byte():
    assert class_rows(WordNet.load(SUBSET)) == CLASS_ROWS.read_text(encoding="utf-8")


def test_class_entries_have_the_keys_and_nesting_of_prism_wands_blind_phrases():
    fixture = yaml.safe_load((FIXTURES / "prism_wands" / "PRODUCT_CLASS_blind_phrases_entry.yaml").read_text())
    data = yaml.safe_load(CLASS_ROWS.read_text(encoding="utf-8"))
    assert list(data) == list(fixture) == ["entries"]
    (want,) = fixture["entries"]
    for entry in data["entries"]:
        # `row` is the one key PRISM reads as optional: absent, the word joins the value's own
        # row (an equivalent); 2, an extra row (a narrower). PRISM refuses a `row` below 2.
        assert [k for k in want if k in entry] == list(entry), entry
        assert set(want) - set(entry) <= {"row"}, entry
        assert all(type(entry[k]) is type(want[k]) for k in entry), entry
    assert {e.get("row") for e in data["entries"]} == {None, 2}
    assert len(data["entries"]) == CLASS_ROWS.read_text(encoding="utf-8").count("\n  - term: ")


def test_only_the_name_rules_write_rows(wn):
    rows = by_term(["Sofas", "Night Stands"], wn)
    assert rows["sofa"] == {"term": "sofa", "path": "Sofas", "state": "added", "curation_note": 'V1 singular of "Sofas"'}
    assert rows["nightstand"]["curation_note"] == 'V3 compound of "Night Stands"'
    for source_row in ("couch", "loveseat", "futon", "night table"):  # WordNet synonyms and hyponyms
        assert source_row not in rows
    assert all(e["curation_note"][:2] in ("N1", "V1", "V2", "V3") for e in rows.values())


def test_a_component_of_a_several_thing_value_is_on_row_2(wn):
    rows = by_term(["Slicers, Peelers And Graters"], wn)
    assert rows["peeler"]["row"] == 2
    assert rows["peeler"]["curation_note"] == 'N1 component of "Slicers, Peelers And Graters"'
    assert all(e["row"] == 2 for e in rows.values())


def test_written_rows_parse_back_as_written():
    rows = [
        {"term": 'kid\'s "bed"', "path": "10' x 14' Rugs", "state": "added", "row": 2, "curation_note": "N1 it's"},
        {"term": "café", "path": "A\\B", "state": "added", "curation_note": 'V1 singular of "A"'},
    ]
    text = prism_rows.to_yaml(rows, ["a header", ""])
    assert text.startswith("# a header\n#\nentries:\n")
    assert yaml.safe_load(text) == {"entries": rows}


def test_the_wordnet_subset_gives_the_rows_of_the_full_files():
    full = read_files(FIXTURES / "wordnet")
    names = ["Sofas", "Night Stands", "Slicers, Peelers And Graters"]

    def run(wn: WordNet) -> list[dict]:
        return prism_rows.entries(names, wn)

    small = wordnet_subset.build(full, run)
    assert run(WordNet(small)) == run(WordNet(full))
    for name, text in small.items():
        assert set(text.splitlines()) <= set(full.get(name, "").splitlines())
    assert sum(map(len, small.values())) < sum(map(len, full.values()))
