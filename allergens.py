"""Allergen name normalisation, used by search and checkout."""
import re

SYNONYMS = {
    "peanut": "peanuts", "peanuts": "peanuts", "groundnut": "peanuts", "groundnuts": "peanuts",
    "milk": "milk", "dairy": "milk", "lactose": "milk",
    "gluten": "gluten", "wheat": "gluten",
    "egg": "eggs", "eggs": "eggs",
    "soy": "soy", "soya": "soy",
    "sesame": "sesame", "mustard": "mustard", "fish": "fish",
    "shellfish": "shellfish", "prawn": "shellfish", "prawns": "shellfish",
    "tree nut": "tree nuts", "tree nuts": "tree nuts", "cashew": "tree nuts", "cashews": "tree nuts",
    "almond": "tree nuts", "almonds": "tree nuts", "walnut": "tree nuts", "walnuts": "tree nuts",
}
# "nuts" is ambiguous, so be cautious and exclude both kinds.
GROUPS = {"nut": {"peanuts", "tree nuts"}, "nuts": {"peanuts", "tree nuts"}}


def canonical(name):
    name = name.strip().lower()
    if not name:
        return set()
    return set(GROUPS.get(name) or {SYNONYMS.get(name, name)})


def canonical_set(names):
    result = set()
    for name in names or []:
        result |= canonical(name)
    return result


def is_known(name):
    name = name.strip().lower()
    return name in SYNONYMS or name in GROUPS


def conflicts(item, allergies):
    """Return the requested allergens found in the item's tags, name or description."""
    wanted = canonical_set(allergies)
    tags = canonical_set(re.split(r"[;,|]", item.get("allergens") or ""))
    text = f"{item.get('name', '')} {item.get('description', '')}".lower()
    hits = wanted & tags
    for allergen in wanted:
        words = {allergen} | {k for k, v in SYNONYMS.items() if v == allergen}
        if any(re.search(rf"\b{re.escape(w)}\b", text) for w in words):
            hits.add(allergen)
    return sorted(hits)
