# Spike: are WordNet and the Google product taxonomy rich enough? (issue #1)

A throwaway script, not the tool: it measures whether two public lexical sources produce useful facet vocabulary from the WANDS product class and category names alone. The numbers and 50 sampled classes are in [REPORT.md](REPORT.md). Slice 1 is the generator and its numbers; slice 2, the check against elastic/prism-retail-and-industrial's reviewed rows, is [below](#slice-2-the-ri-sanity-check); the recommendation (slice 3, after elastic/prism-wands#109 is measured) comes next.

## Run it

```
python3 -m spike all .snapshots
```

It needs Python 3.11 or later and nothing outside the standard library. It downloads each snapshot into `.snapshots/` once and refuses any file whose SHA-256 is not the pinned one ([snapshots.py](snapshots.py)), then writes `spike/data/` (the name lists), `spike/out/` (every row, JSONL, not committed) and `REPORT.md`, which also carries slice 2's counts from `spike/data/ri_check.json`. Nothing is fetched while rows are generated. Two runs give byte-identical files; `tests/test_spike.py` checks that and each rule below on small fixture fragments.

## Inputs

| Source | Snapshot | What is read | Licence | What it means for publishing output |
|---|---|---|---|---|
| WANDS (wayfair/WANDS) | `dataset/product.csv` at commit `3b74dcf4`, SHA-256 pinned | the `product_class` column (split at `|`) and the `category hierarchy` column (split at ` / `) only: 601 class names and 1,922 category names, in `spike/data/`. No product name, description, feature, query or judgment. | MIT | the name lists may be published with the MIT notice |
| WordNet | Princeton WordNet 3.0 database files (`WNdb-3.0.tar.gz`), SHA-256 pinned | `index.noun`, `index.verb`, `index.adj`, `index.adv`, `data.noun` | WordNet 3.0 licence: use, copy, modify and distribute for any purpose without fee, keeping Princeton's copyright notice | derived rows may be published; the notice goes with them |
| Google product taxonomy | `taxonomy-with-ids.en-US.txt`, version 2021-09-21, SHA-256 pinned | node paths | published by Google for Merchant Center feeds; no open licence is stated on the file | the spike fetches it and does not redistribute it. Publishing rows derived from it needs a licence answer before any build |

The repository's own licence is a question for the build (issue #1, Asked 6), not this spike.

## Rules

Every row is `(value, phrase, row_type, sources, rules)`: `value` is the name given, `phrase` what a shopper might type for it.

**Names**
- **N1 Components.** A name is split into components at `,`, `&`, `|`, `/` and the word `and`, any case.
- **N2 Shared head.** A one-word component that is not plural takes the last component's final word when the last component has two or more words (`Coffee & Cocktail Tables` gives `coffee table`, `cocktail table`); a plural one stands alone (`Slicers, Peelers And Graters`).
- **N3 Size and count qualifiers.** Everything up to the last token holding a digit is dropped, then any leading unit word from a fixed list (`x`, `piece`, `seat`, `inch`, `quart`, ...; `UNIT_WORDS` in [rules.py](rules.py)): `0 - 2 Quart Sauce Pans` gives `sauce pan`.
- **V1 Singular.** The last word of each component is made singular by morphy's suffix rules, kept only when WordNet lists the result; a stripped form WordNet lists wins over the word itself (`rings` gives `ring`). The singular form of a one-component name is an equivalent row (`variant:singular`).

**WordNet**
- **W1 Head.** A component's head is its longest final word sequence that is a WordNet noun with an artifact sense, spaced (`coffee_table`) or, for two words, closed (`night stand` finds `nightstand`, a `variant:compound` row). The words before it are the modifier.
- **A1 Product senses only.** Only synsets in the lexicographer file `noun.artifact` count, and only the most frequent one (WordNet orders senses by frequency in its tagged corpus). Food, people, places and abstractions are never a head (`coffee` is not).
- **A2 Too general to expand.** A synset with more than 100 artifact hyponyms below it is not expanded (`accessory` has 657). `DESCENDANT_CAP` in [rules.py](rules.py).
- **Synonyms.** Each other lemma of the head's synset is a row: alone when there is no modifier (`wordnet:synonym`), after the modifier otherwise (`wordnet:synonym+modifier`: `kitchen gadget` gives `kitchen gizmo`).
- **Hyponyms.** Every artifact hyponym below the head's synset, at any depth, is a narrower row (`wordnet:hyponym`), but only when the component has no modifier: a head's hyponyms are narrower than the head, not than the compound (`floor lamp` is not a kind of `wall light`).
- **V2 Spelling.** A US/UK swap in one word (`our`/`or`, `ise`/`ize`, `yse`/`yze`, `tre`/`ter`, `grey`/`gray`) is an equivalent row only when WordNet lists the new spelling, in any part of speech.
- **V3 Compounds.** Two adjacent words whose joined form WordNet lists as a noun, or one word that splits into a two-word WordNet noun, give a `variant:compound` row.

**Google product taxonomy**
- **G1 Descendants.** A component that equals a component of a taxonomy node's name (after N1 to V1) takes the names of every node below that node as narrower rows (`taxonomy:descendant`).
- **G2 Ambiguous or too general.** A component matching more than one taxonomy node gives nothing (`Accessories` names many); nor does a node with more than 100 nodes below it.

**Row type**
- **R1.** A synonym or variant of a one-component name is *equivalent*: a spelling on the value's own row. When a name lists several things (`Slicers, Peelers And Graters`), each component and each alternative for a component is *narrower*: it triggers the value but is not a synonym of the whole.
- **R2.** A hyponym or a taxonomy descendant is *narrower*: its own row, which triggers the value.
- **R3.** A phrase produced for several values binds them all; REPORT.md counts those phrases.

REPORT.md gives the numbers with A2 and G2 on and, for comparison, off.

## What slice 1 shows

The numbers are in REPORT.md; this is what they say about the two sources, not yet a recommendation (slice 3).

- **Most of the coverage is the name itself.** 94% of the 601 classes get a row, but 37% get only their singular form or their components. 63% get anything from WordNet or the taxonomy; the median class gets no narrower row.
- **The Google taxonomy adds little.** With G2 on, 20 of 601 classes get a taxonomy row; its node names are as generic as WANDS's (`Accessories`, `Parts`) or match nothing.
- **WordNet's most frequent artifact sense is often the wrong product.** In the 50 samples: `set` is a stage set (`knife stage set`), `cushion` a shock absorber (`furniture shock absorber`), `blanket` a cover, `storage` a depot (`log entrepot`). A1 removes food and people, not these.
- **Generic heads make phrases that fire many classes.** 364 of 2,983 class phrases fire more than one class even with the caps; `accessory` and the phrases WordNet puts under it (`belt`, `holster`, `bandolier`) top the list. Without A2 and G2 it is 1,410 of 4,680.
- **What does look usable:** the singular, spelling and closed-compound variants (`nightstand`, `organiser`), the components of multi-thing names, and synonyms of single-word heads where WordNet's sense is the product (`couch`, `garden chair` for lawn chair, `air conditioning`). Those are the rows a "build only part" option would keep.

## Slice 2: the R&I sanity check

```
python3 -m spike ri .snapshots <record> "<repo>@<commit> config_record/vocab_terms.yaml"
python3 -m spike all .snapshots
```

elastic/prism-retail-and-industrial (R&I) is private. `<record>` is its `config_record/vocab_terms.yaml`, the record v3 commits of the served terms index, read from a local checkout. The first command writes the counts and nothing else to `spike/data/ri_check.json`, with the label, the record's index and read time, and the snapshot versions. The second command puts those counts into REPORT.md. No R&I word, row or node name is committed or is an input to the rules (issue #1, Asked 8 and 9), and `tests/test_spike.py` checks that the counts file holds none. The tests use an invented record of the same shape (`tests/fixtures/ri_record.yaml`).

The rules are slice 1's, unchanged. The comparison is taken as follows:

- **C1 Rows read.** Only persona `Combined`. A `CATEGORY:entries` document is a reviewed row of the node named by the last segment of its `entry_path`. With no `entry_row` it is on row 1 (*equivalent*); on row 2 or later it is on an extra row (*narrower*). A word in a row's `other_synonyms` column is searched but triggers nothing, so it is left out. An excluded `CATEGORY:entries` row is an exclusion on its node. An excluded `CATEGORY` document is a word excluded everywhere.
- **C2 Names run.** Every segment of every `entry_path`, deduplicated: the tree's node names. Each is run through the slice-1 rules as a WANDS name is.
- **C3 Folding.** Phrases are compared by their words, lower-cased and each made singular by V1 (`Hex Keys` is `hex key`).
- **C4 The name itself.** A reviewed row or proposal whose fold equals the name's, or one of its components' (N1 to N3), is the name. It is counted apart and is in neither recall nor proposals.
- **C5 Counts.** *Recall*: reviewed rows beyond the name that the rules propose for the same name. *Row-type agreement*: on those rows, R&I's row type against the rules' type. *Excluded*: rows the rules give a name, the name's own forms included, that equal an exclusion on that name or a word excluded everywhere. A word excluded everywhere is counted once for each name it is proposed for.

No rule was changed after reading the numbers (2026-12-04).

## What slice 2 shows

The numbers are in REPORT.md (R&I record of 2026-12-03).

- **The sources almost never find what R&I's merchandisers added.** 261 reviewed rows go beyond the name, on 159 of 1,315 node names. The rules propose 10 of them (4%), on 10 names. Meanwhile they propose 6,502 phrases beyond the name, on 692 names: R&I holds 10, so 0.15% of the proposals are rows a reviewer kept.
- **The issue's three true synonyms show why.** WordNet's most frequent artifact sense of `trainer` is a flight simulator (`flight simulator`, `link trainer`), not a shoe, so `sneaker` is not proposed. `Duvets` gives `continental quilt` and `eiderdown` but not `comforter`. WordNet files `comforter` under `quilt`, the broader term above `duvet`, and the rules walk down to hyponyms, never up. (Its most frequent sense of `comforter` is also a baby's pacifier.) `Hex keys` gives nothing beyond its name, because WordNet has no `hex key` and no `allen key`. Retail synonyms are regional and trade words, and WordNet's general-English senses miss them.
- **Row type agrees on 2 of the 10 recalled rows.** On 7, R&I keeps the word on an extra row (it triggers the category but is not a spelling of it) and the rules make it equivalent. WordNet's "same synset" is looser than a merchandiser's "same thing".
- **Few proposals hit an exclusion.** 2 proposals equal an exclusion on their own name (R&I excludes 7 rows on these names), and 16 hit a word R&I excludes everywhere. With so few exclusions recorded, this measures little.
