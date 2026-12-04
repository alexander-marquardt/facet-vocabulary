"""The spike's rules (spike/README.md) on in-repo fixture fragments of WordNet and the taxonomy."""

from __future__ import annotations

from pathlib import Path

import pytest

from spike import rules, run
from spike.rules import TaxonomyIndex, components, rows_for
from spike.snapshots import SNAPSHOTS, ChecksumMismatch, verify
from spike.taxonomy import Taxonomy
from spike.wordnet import WordNet

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture(scope="module")
def wn() -> WordNet:
    return WordNet.load(FIXTURES / "wordnet")


@pytest.fixture(scope="module")
def tax(wn: WordNet) -> TaxonomyIndex:
    return TaxonomyIndex.build(Taxonomy.load(FIXTURES / "taxonomy.txt"), wn)


def by_phrase(value: str, wn: WordNet, tax: TaxonomyIndex) -> dict[str, dict]:
    return {r["phrase"]: r for r in rows_for(value, wn, tax)}


def test_wordnet_synonym_of_a_whole_value_is_equivalent(wn, tax):
    rows = by_phrase("Sofas", wn, tax)
    assert rows["couch"]["row_type"] == "equivalent"
    assert rows["couch"]["rules"] == ["wordnet:synonym"]
    assert rows["sofa"]["rules"] == ["variant:singular"]


def test_hyponyms_are_narrower_transitively_and_artifact_only(wn, tax):
    rows = by_phrase("Sofas", wn, tax)
    for phrase in ("convertible", "sofa bed", "loveseat", "futon"):
        assert rows[phrase]["row_type"] == "narrower", phrase
    assert "sofa spirit" not in rows


def test_taxonomy_descendants_are_narrower(wn, tax):
    rows = by_phrase("Sofas", wn, tax)
    assert rows["sectional sofa"]["sources"] == ["google_taxonomy"]
    assert rows["futon"]["sources"] == ["google_taxonomy", "wordnet"]


def test_a_one_word_singular_component_shares_the_last_head(wn):
    assert components("Coffee & Cocktail Tables", wn) == [["coffee", "table"], ["cocktail", "table"]]
    assert components("Slicers, Peelers And Graters", wn) == [["slicer"], ["peeler"], ["grater"]]


def test_components_of_a_several_thing_value_only_trigger_it(wn, tax):
    rows = by_phrase("Slicers, Peelers And Graters", wn, tax)
    assert {p for p, r in rows.items() if r["row_type"] == "equivalent"} == set()
    assert rows["peeler"]["rules"] == ["split:component"]


def test_modifier_keeps_head_synonyms_but_not_head_hyponyms(wn, tax):
    rows = by_phrase("Outdoor Lights", wn, tax)
    assert rows["outdoor light source"]["rules"] == ["wordnet:synonym+modifier"]
    assert rows["outdoor light source"]["row_type"] == "equivalent"
    assert all(r["row_type"] != "narrower" for r in rows.values())


def test_non_artifact_word_is_no_head(wn, tax):
    rows = by_phrase("Bread Pans", wn, tax)
    assert rows["bread cooking pan"]["rules"] == ["wordnet:synonym+modifier"]
    assert "bread" not in rows


def test_closed_compound_is_a_variant(wn, tax):
    rows = by_phrase("Night Stands", wn, tax)
    assert rows["nightstand"]["rules"] == ["variant:compound"]
    assert rows["night table"]["rules"] == ["wordnet:synonym"]


def test_size_qualifier_is_dropped(wn):
    assert components("3 Seat Sofas", wn) == [["sofa"]]
    assert components("0 - 2 Quart Bread Pans", wn) == [["bread", "pan"]]


def test_attested_spelling_variant_is_equivalent(wn, tax):
    rows = by_phrase("Grey Sofas", wn, tax)
    assert rows["gray sofa"]["rules"] == ["variant:spelling"]
    assert rows["gray sofa"]["row_type"] == "equivalent"


def test_a_phrase_fitting_several_values_binds_them_all(wn, tax):
    names = ["Couches", "Sofas"]
    rows = run.parse(run.generate(names, wn, tax, {"wordnet": "fixture"}))
    assert {r["value"] for r in rows if r["phrase"] == "lounge"} == {"Couches", "Sofas"}
    assert run.stats(rows, names)["multi_bound_phrases"] >= 1


def test_output_is_byte_identical_on_two_runs_and_records_versions(wn, tax):
    names = ["Sofas", "Coffee & Cocktail Tables", "Night Stands", "Outdoor Lights"]
    first = run.generate(names, wn, tax, {"wordnet": "fixture-1"})
    second = run.generate(list(reversed(names)), WordNet.load(FIXTURES / "wordnet"), tax, {"wordnet": "fixture-1"})
    assert first.encode() == second.encode()
    assert first.splitlines()[0] == '{"snapshots": {"wordnet": "fixture-1"}}'


def test_report_samples_by_fixed_seed(wn, tax):
    names = [f"Class {i}" for i in range(80)]
    assert run.sample(names) == run.sample(list(reversed(names)))
    assert len(run.sample(names)) == 50


def test_snapshot_with_wrong_checksum_is_refused(tmp_path):
    bad = tmp_path / "taxonomy-with-ids.en-US.txt"
    bad.write_text("not the pinned file\n", encoding="utf-8")
    with pytest.raises(ChecksumMismatch):
        verify(bad, SNAPSHOTS["google_taxonomy"])


def test_names_come_from_the_class_and_category_columns_only(tmp_path):
    product = tmp_path / "product.csv"
    product.write_text(
        "product_id\tproduct_name\tproduct_class\tcategory hierarchy\tproduct_description\n"
        "0\tsolid wood bed\tBeds|Sofas\tFurniture / Bedroom Furniture / Beds\tA nice bed\n"
        "1\tgrey couch\t\tFurniture / Living Room Furniture\tSofas & more\n",
        encoding="utf-8",
    )
    classes, categories = run.extract_names(product)
    assert classes == ["Beds", "Sofas"]
    assert categories == ["Bedroom Furniture", "Beds", "Furniture", "Living Room Furniture"]


def test_a_synset_with_too_many_hyponyms_is_not_expanded(wn, tax, monkeypatch):
    monkeypatch.setattr(rules, "DESCENDANT_CAP", 2)
    capped = by_phrase("Sofas", wn, tax)
    assert "loveseat" not in capped and capped["couch"]["row_type"] == "equivalent"
    assert {r["phrase"] for r in rows_for("Sofas", wn, tax, caps=False)} >= {"loveseat", "futon"}


def test_a_name_matching_several_taxonomy_nodes_is_ambiguous(wn):
    text = (FIXTURES / "taxonomy.txt").read_text(encoding="utf-8") + "7 - Toys\n8 - Toys > Sofas\n9 - Toys > Sofas > Doll Sofas\n"
    tax = TaxonomyIndex.build(Taxonomy(text), wn)
    rows = by_phrase("Sofas", wn, tax)
    assert "sectional sofa" not in rows and "doll sofa" not in rows
    assert rows["futon"]["sources"] == ["wordnet"]
