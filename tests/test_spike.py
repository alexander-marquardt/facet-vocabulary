"""The spike's rules (spike/README.md) on in-repo fixture fragments of WordNet and the taxonomy."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from spike import ri_check, rules, run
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


# Slice 2: the R&I sanity check, on an invented record in R&I's shape (tests/fixtures/ri_record.yaml).
RI_RECORD = FIXTURES / "ri_record.yaml"


def test_record_reader_reads_the_documents_block_only():
    header, docs = ri_check.read_record(RI_RECORD)
    assert header == {"index": "test_vocab_terms_fixture", "read_at": "2026-12-04T00:00:00Z"}
    assert len(docs) == 11
    assert docs[2]["entry_row"] == 2 and docs[10]["value_canonical"] == 2.5
    assert all("type" not in d for d in docs)


def test_reviewed_rows_by_row_type_leave_out_other_synonyms_and_other_personas():
    included, excluded, excluded_words = ri_check.reviewed(ri_check.read_record(RI_RECORD)[1])
    assert (included, excluded, excluded_words) == (
        {
            "Furniture": {"Furniture": "equivalent"},
            "Sofas": {
                "Sofas": "equivalent", "Couch": "equivalent", "Futons": "narrower",
                "Lounges": "narrower", "Sitting thing": "narrower",
            },
        },
        {"Sofas": {"sofa"}},
        {"couch"},
    )


def test_comparison_counts(wn, tax):
    counts = ri_check.compare(ri_check.read_record(RI_RECORD)[1], wn, tax)
    assert counts == {
        "names": 3,
        "names_with_reviewed_rows": 1,
        "reviewed_rows": {"equivalent": 1, "narrower": 3},
        "reviewed_rows_that_are_the_name": 2,
        "recalled": {"equivalent": 1, "narrower": 2},
        "names_with_a_recalled_row": 1,
        "row_type_agreement": {
            "equivalent->equivalent": 1, "equivalent->narrower": 0,
            "narrower->equivalent": 1, "narrower->narrower": 1,
        },
        "proposed_beyond_name": 13,
        "names_with_a_proposal_beyond_name": 2,
        "proposed_that_r_and_i_holds": 3,
        "excluded_rows_on_names": 1,
        "excluded_words": 1,
        "proposed_excluded_on_the_name": 1,
        "proposed_excluded_everywhere": 1,
    }


def test_counts_file_holds_no_r_and_i_word_and_is_byte_identical(wn, tax, tmp_path):
    header, docs = ri_check.read_record(RI_RECORD)
    out = []
    for i in range(2):
        path = tmp_path / f"ri_check_{i}.json"
        ri_check.write(ri_check.compare(docs, wn, tax), header, "fixture", {"wordnet": "fixture"}, path)
        out.append(path.read_bytes())
    assert out[0] == out[1]
    text = out[0].decode().lower()
    for doc in docs:
        assert doc["value"].lower() not in text, doc["value"]
        assert all(seg.lower() not in text for seg in doc.get("entry_path", "").split("/") if seg)


def test_report_carries_the_r_and_i_numbers(wn, tax, tmp_path):
    header, docs = ri_check.read_record(RI_RECORD)
    path = tmp_path / "ri_check.json"
    ri_check.write(ri_check.compare(docs, wn, tax), header, "fixture", {"wordnet": "fixture"}, path)
    rows = run.parse(run.generate(["Sofas"], wn, tax, {"wordnet": "fixture"}))
    text = run.report(rows, ["Sofas"], rows, ["Sofas"], {"wordnet": "fixture"}, ri=json.loads(path.read_text()))
    assert "## Sanity check against R&I's reviewed rows (slice 2)" in text
    assert "| Recalled (R&I row 1 / extra rows / all) | 1 / 2 / 3 of 4 (75%) |" in text
    assert "| Proposed beyond the name | 13, on 2 names; R&I holds 3 of them |" in text
