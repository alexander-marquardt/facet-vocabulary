# facet-vocabulary

Deterministically generates facet vocabulary (triggers and the synonyms they add to the search) from category and facet value names, as a starting point for a merchandiser to review.

Give it a list of category names (or other facet values, such as colours). It returns, for each one, the phrases a shopper might type for it, each with the row type it belongs in, its source and the rule that produced it:

- **Equivalent**: a true synonym or spelling variant, added to the value's own row (`couch` and `sofa`, `grey` and `gray`). A search for either searches both.
- **Narrower**: a more specific term, on a row of its own that triggers the value and adds the value's word to the search (`azure` searches `blue`; `blue` does not search `azure`).

It reads only the names it is given and pinned snapshots of public sources. It never reads products, queries or relevance judgments, and the same input always gives the same output.

Status: the name rules write rows (below); the rest is being designed. A spike (issue #1) measures first whether public sources are rich enough: [spike/README.md](spike/README.md), with its numbers in [spike/REPORT.md](spike/REPORT.md). Its recommendation, read against elastic/prism-wands#109's measured run: build only the rows made from the name itself (singular, spelling and compound variants, and the components of a name that lists several things), and leave WordNet and the Google taxonomy out.

## The WANDS product class and category rows

`python3 -m facet_vocabulary wands-rows` writes [rows/wands/PRODUCT_CLASS_name_rows.yaml](rows/wands/PRODUCT_CLASS_name_rows.yaml) from the WANDS product class names in [spike/data/wands_classes.txt](spike/data/wands_classes.txt). Only the name rules run, the part the spike recommends building ([spike/README.md](spike/README.md), "What slice 3 shows"): N1 components, V1 singular, V2 spelling and V3 compounds. WordNet is read only to make a word singular and to attest a spelling or a compound, from the subset committed in `facet_vocabulary/data/wordnet`, so the command needs no download and the same names give the same bytes. `python3 -m facet_vocabulary wordnet-subset <dir>` rebuilds that subset from the pinned WordNet 3.0 snapshot (`python3 -m spike fetch <dir>`) and refuses one that gives other rows than the full files.

The file is in the format `prism-engine import-value-row-entries` reads, as elastic/prism-wands' `data/wands/vocab_rows/*_blind_phrases.yaml` are: each entry is `added` to the class it came from (`path`), an equivalent with no `row` (the word joins the class's own row) and a narrower one, each component of a class that names several things, on `row: 2`; its `curation_note` names the rules (N1, V1, V2, V3) and the class.

elastic/prism-wands#107 imports it by copying the file into its `data/wands/vocab_rows/` and running, once PRODUCT_CLASS is populated:

    prism-engine import-value-row-entries --marker PRODUCT_CLASS --file data/wands/vocab_rows/PRODUCT_CLASS_name_rows.yaml

The same command writes [rows/wands/CATEGORY_name_rows.yaml](rows/wands/CATEGORY_name_rows.yaml) from the WANDS category node paths in [spike/data/wands_category_paths.txt](spike/data/wands_category_paths.txt) (every prefix of product.csv's `category hierarchy` column, written by `python3 -m spike all <dir>`). The name rules run on each node's label, the part after its last ` / ` (the labels of [spike/data/wands_categories.txt](spike/data/wands_categories.txt)), and a label's rows are on every node it names, each entry keyed by the node's full path as `prism-engine import-category-node-entries` keys a node: `Floor Vases, Urns, Jars & Bottles` gives `urn`, `jar` and `bottle` on row 2 of `Décor & Pillows / Home Accessories / Vases, Urns, Jars & Bottles / Floor Vases, Urns, Jars & Bottles`. An equivalent has no `row` and joins the node's own row; a narrower one is on `row: 2`. elastic/prism-wands#107 imports it by copying the file into its `data/wands/vocab_rows/` and running, once CATEGORY is populated:

    prism-engine import-category-node-entries --marker CATEGORY --file data/wands/vocab_rows/CATEGORY_name_rows.yaml
