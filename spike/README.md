# Spike: are WordNet and the Google product taxonomy rich enough? (issue #1)

A throwaway script, not the tool: it measures whether two public lexical sources produce useful facet vocabulary from the WANDS product class and category names alone. The numbers and 50 sampled classes are in [REPORT.md](REPORT.md). This is slice 1 of the spike; the check against elastic/prism-retail-and-industrial's reviewed rows (slice 2) and the recommendation (slice 3, after elastic/prism-wands#109 is measured) come next.

## Run it

```
python3 -m spike all .snapshots
```

It needs Python 3.11 or later and nothing outside the standard library. It downloads each snapshot into `.snapshots/` once and refuses any file whose SHA-256 is not the pinned one ([snapshots.py](snapshots.py)), then writes `spike/data/` (the name lists), `spike/out/` (every row, JSONL, not committed) and `REPORT.md`. Nothing is fetched while rows are generated. Two runs give byte-identical files; `tests/test_spike.py` checks that and each rule below on small fixture fragments.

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
