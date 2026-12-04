# facet-vocabulary

Deterministically generates facet vocabulary (triggers and the synonyms they add to the search) from category and facet value names, as a starting point for a merchandiser to review.

Give it a list of category names (or other facet values, such as colours). It returns, for each one, the phrases a shopper might type for it, each with the row type it belongs in, its source and the rule that produced it:

- **Equivalent**: a true synonym or spelling variant, added to the value's own row (`couch` and `sofa`, `grey` and `gray`). A search for either searches both.
- **Narrower**: a more specific term, on a row of its own that triggers the value and adds the value's word to the search (`azure` searches `blue`; `blue` does not search `azure`).

It reads only the names it is given and pinned snapshots of public sources. It never reads products, queries or relevance judgments, and the same input always gives the same output.

Status: being designed. A spike (issue #1) measures first whether public sources are rich enough: [spike/README.md](spike/README.md), with its numbers in [spike/REPORT.md](spike/REPORT.md). Its recommendation, read against elastic/prism-wands#109's measured run: build only the rows made from the name itself (singular, spelling and compound variants, and the components of a name that lists several things), and leave WordNet and the Google taxonomy out.
