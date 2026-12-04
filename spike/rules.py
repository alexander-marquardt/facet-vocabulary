"""The rules that turn one name into vocabulary rows. Each rule is stated in spike/README.md.

A row is (value, phrase, row_type, sources, rules): `value` is the name given,
`phrase` what a shopper might type, `row_type` "equivalent" or "narrower".
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from spike.taxonomy import Taxonomy
from spike.wordnet import WordNet

EQUIVALENT = "equivalent"
NARROWER = "narrower"

# N1: a name is split into components at these separators.
_SEPARATORS = re.compile(r"\s*(?:,|&|\||/|\band\b)\s*", re.IGNORECASE)
# N3: after a size or count qualifier (a token holding a digit), these unit words are dropped too.
UNIT_WORDS = frozenset(
    ["x", "-", "to", "or", "more", "plus", "under", "over", "and", "up", "piece", "pieces", "seat", "seats", "shelf", "shelves", "person", "people", "inch", "inches", "in.", "ft.", "ft", "foot", "feet", "year", "years", "old", "quart", "quarts", "gallon", "gallons", "oz", "oz.", "cup", "cups", "drawer", "drawers", "door", "doors", "light", "lights", "tier", "tiers", "burner", "burners", "bulb", "bulbs"]
)
# A2 and G2: a WordNet synset or taxonomy node with more than this many descendants is too general
# to expand ("accessory" has 657 artifact hyponyms); its descendants are not proposed.
DESCENDANT_CAP = 100
# V2: US/UK spelling swaps; a swap is kept only when WordNet lists the new spelling.
_SPELLING_SWAPS = (("our", "or"), ("or", "our"), ("ise", "ize"), ("ize", "ise"),
                   ("yse", "yze"), ("yze", "yse"), ("tre", "ter"), ("ter", "tre"),
                   ("grey", "gray"), ("gray", "grey"))


def tokens(text: str) -> list[str]:
    text = text.lower().replace("’", "'").replace("(", " ").replace(")", " ")
    return [t.strip(".,;:!?\"'") or t for t in text.split()]


def strip_qualifier(toks: list[str]) -> list[str]:
    """N3: drop a leading size or count qualifier ("0 - 2 quart sauce pans" -> "sauce pans")."""
    digit_at = [i for i, t in enumerate(toks) if any(ch.isdigit() for ch in t)]
    if not digit_at:
        return toks
    rest = toks[digit_at[-1] + 1 :]
    while rest and (rest[0] in UNIT_WORDS or not any(ch.isalpha() for ch in rest[0])):
        rest = rest[1:]
    return rest


def components(name: str, wn: WordNet) -> list[list[str]]:
    """N1-N3: the name's components, each a token list with its last word singular."""
    parts = [strip_qualifier(tokens(p)) for p in _SEPARATORS.split(name)]
    parts = [p for p in parts if p]
    if not parts:
        return []
    last = parts[-1]
    out = []
    for part in parts:
        # N2: a one-word component that is not plural shares the last component's final word
        # ("coffee & cocktail tables" -> "coffee tables"); a plural one stands alone.
        if part is not last and len(part) == 1 and len(last) > 1 and wn.singular(part[0]) == part[0]:
            part = part + [last[-1]]
        out.append(part[:-1] + [wn.singular(part[-1])])
    seen, unique = set(), []
    for part in out:
        if tuple(part) not in seen:
            seen.add(tuple(part))
            unique.append(part)
    return unique


def find_head(toks: list[str], wn: WordNet) -> tuple[list[str], str] | None:
    """W1: the longest suffix of `toks` that is a WordNet noun with an artifact sense,
    spaced or (for two words) closed ("night stand" -> "nightstand"). Returns (modifier, lemma)."""
    for start in range(len(toks)):
        suffix = toks[start:]
        candidates = ["_".join(suffix)]
        if len(suffix) == 2:
            candidates.append("".join(suffix))
        for lemma in candidates:
            if wn.artifact_senses(lemma):
                return toks[:start], lemma
    return None


def spelling_variants(toks: list[str], wn: WordNet) -> list[tuple[str, str]]:
    """V2 and V3: attested US/UK swaps of one token, and closed or open compounds."""
    out = []
    for i, tok in enumerate(toks):
        for old, new in _SPELLING_SWAPS:
            if old in tok:
                cand = tok.replace(old, new)
                if cand != tok and cand in wn.lemmas:
                    out.append((" ".join(toks[:i] + [cand] + toks[i + 1 :]), "variant:spelling"))
        for cut in range(3, len(tok) - 2):
            left, right = tok[:cut], tok[cut:]
            if f"{left}_{right}" in wn.noun_index:
                out.append((" ".join(toks[:i] + [left, right] + toks[i + 1 :]), "variant:compound"))
    for i in range(len(toks) - 1):
        joined = toks[i] + toks[i + 1]
        if joined in wn.noun_index:
            out.append((" ".join(toks[:i] + [joined] + toks[i + 2 :]), "variant:compound"))
    return out


@dataclass
class TaxonomyIndex:
    """G1: taxonomy nodes keyed by each of their components (singular, lower case)."""

    taxonomy: Taxonomy
    by_component: dict[str, list[tuple[str, ...]]]

    @classmethod
    def build(cls, taxonomy: Taxonomy, wn: WordNet) -> TaxonomyIndex:
        index: dict[str, list[tuple[str, ...]]] = {}
        for path in taxonomy.paths:
            for comp in components(path[-1], wn):
                index.setdefault(" ".join(comp), []).append(path)
        return cls(taxonomy, index)


def rows_for(
    value: str, wn: WordNet, tax: TaxonomyIndex | None, caps: bool = True, name_only: bool = False
) -> list[dict]:
    """Every row the rules give for `value`, one per phrase, sorted by phrase. With `name_only`,
    only the name rules run (N1 components, V1 to V3 variants: no WordNet synonym or hyponym and
    no taxonomy row), and `tax` is not read."""
    found: dict[str, dict] = {}
    comps = components(value, wn)
    own = " ".join(tokens(value))

    def add(phrase: str, row_type: str, source: str, rule: str) -> None:
        phrase = " ".join(phrase.replace("_", " ").split())
        if not phrase or phrase == own:
            return
        row = found.setdefault(phrase, {"row_type": row_type, "sources": set(), "rules": set()})
        if row_type == EQUIVALENT:
            row["row_type"] = EQUIVALENT
        row["sources"].add(source)
        row["rules"].add(rule)

    whole = len(comps) == 1
    # R1: an alternative for the whole value is equivalent; one for a single component of a
    # value that names several things ("slicers, peelers and graters") only triggers it: narrower.
    alt_type = EQUIVALENT if whole else NARROWER
    for comp in comps:
        phrase = " ".join(comp)
        if not whole:
            add(phrase, NARROWER, "name", "split:component")
        else:
            add(phrase, EQUIVALENT, "name", "variant:singular")
        for variant, rule in spelling_variants(comp, wn):
            add(variant, alt_type, "wordnet", rule)
        head = find_head(comp, wn)
        if head is not None:
            modifier, lemma = head
            prefix = " ".join(modifier)
            if lemma.replace("_", " ") != " ".join(comp[len(modifier) :]):
                add(f"{prefix} {lemma}", alt_type, "wordnet", "variant:compound")
            if name_only:
                continue
            sense = wn.artifact_senses(lemma)[0]  # A1: the most frequent artifact sense only
            for other in sense.lemmas:
                if other != lemma:
                    rule = "wordnet:synonym+modifier" if modifier else "wordnet:synonym"
                    add(f"{prefix} {other}", alt_type, "wordnet", rule)
            if not modifier:
                # R2: hyponyms are narrower; a compound's head's hyponyms are not used.
                closure = wn.hyponym_closure(sense)
                if caps and len(closure) > DESCENDANT_CAP:
                    closure = []
                for child in closure:
                    for child_lemma in child.lemmas:
                        add(child_lemma, NARROWER, "wordnet", "wordnet:hyponym")
        if name_only:
            continue
        # G1: the descendants of a taxonomy node named like this component are narrower.
        paths = tax.by_component.get(phrase, [])
        if caps and len(paths) > 1:
            paths = []  # G2: a name that matches several taxonomy nodes is ambiguous
        for path in paths:
            below = tax.taxonomy.descendants(path)
            if caps and len(below) > DESCENDANT_CAP:
                continue
            for name in below:
                for sub in components(name, wn):
                    add(" ".join(sub), NARROWER, "google_taxonomy", "taxonomy:descendant")
    return [
        {
            "value": value,
            "phrase": phrase,
            "row_type": row["row_type"],
            "sources": sorted(row["sources"]),
            "rules": sorted(row["rules"]),
        }
        for phrase, row in sorted(found.items())
    ]
