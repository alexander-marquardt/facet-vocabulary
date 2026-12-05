"""The name-derived rows in PRISM's row-import format (facet_vocabulary, alexander-marquardt/facet-vocabulary#10)."""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml

from facet_vocabulary import prism_rows, wordnet_subset
from facet_vocabulary.__main__ import (
    CATEGORY_PATHS,
    CATEGORY_ROWS,
    CLASS_ROWS,
    SUBSET,
    category_rows,
    class_rows,
    label_paths,
    read_names,
)
from spike.wordnet import WordNet, read_files

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture(scope="module")
def wn() -> WordNet:
    return WordNet.load(FIXTURES / "wordnet")


def by_term(names: list[str], wn: WordNet) -> dict[str, dict]:
    return {e["term"]: e for e in prism_rows.entries(names, wn)}


def test_the_class_rows_file_is_pinned_byte_for_byte():
    assert class_rows(WordNet.load(SUBSET)) == CLASS_ROWS.read_text(encoding="utf-8")


def test_the_category_rows_file_is_pinned_byte_for_byte():
    assert category_rows(WordNet.load(SUBSET)) == CATEGORY_ROWS.read_text(encoding="utf-8")


def assert_shape_of(rows_file: Path, fixture_file: Path) -> list[dict]:
    """`rows_file`'s entries have the keys, key order and value types of the fixture's entry.
    `row` is the one key both PRISM importers read as optional: absent, the word joins the
    value's or node's own row (an equivalent); 2, an extra row (a narrower). PRISM refuses a `row`
    below 2. The category fixture has no narrower entry, so `row`, when present, follows `state`."""
    fixture = yaml.safe_load(fixture_file.read_text(encoding="utf-8"))
    data = yaml.safe_load(rows_file.read_text(encoding="utf-8"))
    assert list(data) == list(fixture) == ["entries"]
    (want,) = fixture["entries"]
    keys = [k for k in want if k != "row"]
    for entry in data["entries"]:
        assert [k for k in entry if k != "row"] == keys, entry
        assert all(type(entry[k]) is type(want[k]) for k in keys), entry
        if "row" in entry:
            assert list(entry).index("row") == list(entry).index("state") + 1, entry
            assert type(entry["row"]) is int and entry["row"] == 2, entry
    assert {e.get("row") for e in data["entries"]} == {None, 2}
    assert len(data["entries"]) == rows_file.read_text(encoding="utf-8").count("\n  - term: ")
    return data["entries"]


def test_class_entries_have_the_keys_and_nesting_of_prism_wands_blind_phrases():
    assert_shape_of(CLASS_ROWS, FIXTURES / "prism_wands" / "PRODUCT_CLASS_blind_phrases_entry.yaml")


def test_category_entries_have_the_keys_and_nesting_of_prism_wands_blind_phrases():
    entries = assert_shape_of(CATEGORY_ROWS, FIXTURES / "prism_wands" / "CATEGORY_blind_phrases_entry.yaml")
    paths = set(read_names(CATEGORY_PATHS))
    assert {e["path"] for e in entries} <= paths
    assert len({(e["term"], e["path"]) for e in entries}) == len(entries)


def test_each_category_label_names_its_nodes():
    by_label = label_paths(read_names(CATEGORY_PATHS))
    assert sorted(by_label) == read_names(Path(CATEGORY_PATHS).with_name("wands_categories.txt"))
    assert by_label["Floor Vases, Urns, Jars & Bottles"] == [
        "Décor & Pillows / Home Accessories / Vases, Urns, Jars & Bottles / Floor Vases, Urns, Jars & Bottles"
    ]
    assert len(by_label["Bath Rugs & Mats"]) == 3


def test_a_category_labels_rows_are_on_every_node_it_names(wn):
    by_label = {"Sofas": ["Furniture / Sofas", "Kids / Sofas"], "Night Stands": ["Furniture / Night Stands"]}
    rows = prism_rows.entries(list(by_label), wn, by_label)
    assert [e for e in rows if e["term"] == "sofa"] == [
        {"term": "sofa", "path": path, "state": "added", "curation_note": 'V1 singular of "Sofas"'}
        for path in ("Furniture / Sofas", "Kids / Sofas")
    ]
    assert {e["path"] for e in rows if e["term"] == "nightstand"} == {"Furniture / Night Stands"}
    assert not {"Sofas", "Night Stands"} & {e["path"] for e in rows}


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
