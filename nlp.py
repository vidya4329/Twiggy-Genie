"""Rule-based parsing of natural-language food requests (no external AI service)."""
import re

from .allergens import GROUPS, SYNONYMS, canonical_set, is_known

CITY_ALIASES = {"bangalore": "bengaluru", "madras": "chennai", "bombay": "mumbai"}
OTHER_CITIES = {"hyderabad", "bengaluru", "chennai", "pune", "mumbai", "delhi", "kolkata",
                "warangal", "adilabad", "nizamabad", "karimnagar", "vizag", "mysuru", "kochi"}
COMMON_DISHES = {"biryani", "pizza", "dosa", "idli", "burger", "noodles", "pasta", "paneer",
                 "chicken", "mutton", "chaat", "khichdi", "sandwich", "salad", "soup", "rice"}
# Words from menu names or categories that are too vague to filter on.
GENERIC = {"veg", "non", "food", "meal", "bowl", "dish", "and", "with", "the", "hot", "spicy", "dum"}
NOT_ALLERGENS = {"veg", "vegetarian", "vegan", "spicy", "food", "something", "nothing", "it"}
BREAK = r"\b(?:in|near|under|below|within|but|with|budget|please|so|i|want|need|and want)\b"


def _singular(word):
    return word[:-1] if len(word) > 3 and word.endswith("s") else word


def _allergies(text):
    found = []
    terms = sorted(list(SYNONYMS) + list(GROUPS), key=len, reverse=True)
    any_term = "|".join(map(re.escape, terms))
    # "allergic to X, Y and Z" / "allergy to X" (also keeps allergens we do not know about)
    for m in re.finditer(r"allerg(?:ic|y|ies)\s+(?:to|of)\s+([^.;!?]+)", text):
        segment = re.split(BREAK, m.group(1))[0]
        parts = re.split(r"(,|&|/|\band\b|\bor\b)", segment)
        for i in range(0, len(parts), 2):
            word = re.sub(r"^(?:all|any)\s+", "", parts[i].strip())
            joiner = parts[i - 1] if i else ""
            if not word or word in NOT_ALLERGENS or len(word.split()) > 2:
                continue
            if is_known(word) or i == 0 or joiner != ",":
                found.append(word)
    # "peanut allergy", "I have allergies: milk"
    for clause in re.split(r"[.;!?]", text):
        if "allerg" in clause:
            found += re.findall(rf"\b({any_term})\b", clause)
    # "no peanuts", "without milk", "gluten-free"
    found += re.findall(rf"\b(?:no|without|avoid)\s+({any_term})\b", text)
    found += re.findall(rf"\b({any_term})[\s-]free\b", text)
    return sorted(canonical_set(found))


def parse(message, cities=(), menu_words=()):
    t = " ".join(message.lower().replace("’", "'").split())
    notes = []
    allergies = _allergies(t)

    diet = None
    if re.search(r"\bnon[\s-]?veg(?:etarian)?\b", t):
        diet = "non-vegetarian"
    elif re.search(r"\b(?:veg|vegetarian|vegan)\b", t):
        diet = "vegetarian"
    if re.search(r"\bvegan\b", t):
        allergies = sorted(set(allergies) | {"milk", "eggs"})
        notes.append("The menu does not record 'vegan'. I showed vegetarian dishes without recorded "
                     "milk or egg; please confirm with the restaurant.")

    spicy = None
    if re.search(r"\b(?:not|non|less|no|without)[\s-]+(?:too\s+)?(?:spicy|spice|hot)\b|\bmild\b", t):
        spicy = False
    elif re.search(r"\b(?:spicy|hot)\b", t):
        spicy = True

    money = r"(?:₹|rs\.?|inr)"
    number = r"(\d[\d,]*)(?![\d,]|\s*(?:min|km|people|person))"
    m = (re.search(rf"(?:under|below|within|less than|up ?to|max(?:imum)?|budget(?:\s+(?:of|is))?)\s*:?\s*{money}?\s*{number}", t)
         or re.search(rf"{money}\s*{number}", t)
         or re.search(r"(\d+)\s*(?:rupees|rs\b|budget)", t))
    max_price = float(m.group(1).replace(",", "")) if m else None

    known_cities = {c.lower() for c in cities} | OTHER_CITIES
    city = next((CITY_ALIASES.get(w, w) for w in re.findall(r"[a-z]+", t)
                 if CITY_ALIASES.get(w, w) in known_cities), None)

    vocabulary = COMMON_DISHES | {_singular(w.lower()) for w in menu_words}
    vocabulary = {w for w in vocabulary if len(w) > 2 and w not in GENERIC and not is_known(w)}
    keywords, excluded = [], []
    for match in re.finditer(r"\b(?:(no|without|not|avoid)\s+)?([a-z]+)", t):
        word = _singular(match.group(2))
        if word in vocabulary:
            (excluded if match.group(1) else keywords).append(word)

    return {"vegetarian": diet == "vegetarian", "diet": diet, "spicy": spicy,
            "max_price": max_price, "allergies": allergies, "city": city,
            "keywords": sorted(set(keywords)), "excluded": sorted(set(excluded)), "notes": notes}
