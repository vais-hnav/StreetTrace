"""Street name evidence and street search membership are separate decisions."""

import re
from dataclasses import dataclass
from enum import StrEnum

from .venues import Venue, key


class Method(StrEnum):
    BASIC = "basic"
    EXPANDED = "expanded"


LABELS = {
    "agree": "Names agree",
    "disagree": "Streets differ",
    "missing": "Missing data",
    "ambiguous": "Ambiguous",
}

# Reject compound endings before trying to remove a single house number.
COMPOUND = re.compile(r"[,;/|&+\n\r]|\d\s*[a-z]?\s*[-–—]\s*\d")
HOUSE = re.compile(r"(?:\s+|(?<=str\.))\d+\s*[a-z]?$")
# A number still present after removing the suffix may be another address.
# Preserve ordinal street names such as "1. Südwieke" and "Straße des 17. Juni".
UNCLEAR = re.compile(r"\d+[a-z]?(?:\s|$)|[()]|\bnr\.")


# Keep the entire suffix for branch verification, including both ends of a range.
DASH = re.compile(r"[‐‑‒–—−]")
HOUSE_TOKEN = r"\d{1,5}(?:\s?[a-z](?:\s*[-/]\s*[a-z])?)?(?:\s*[-/]\s*\d{1,5}(?:\s?[a-z])?)?"
ENDING = re.compile(
    rf"(?:,\s*|\s+|(?<=str\.)|(?<=strasse)|(?<=markt)|(?<=platz)|(?<=weg))"
    rf"(?:nr\.?\s*)?({HOUSE_TOKEN})$"
)
DISTRICT = r"ot\.?\s+[^,;\d/]+"
NOTE = re.compile(r"\s+\((?:eingang|im|auf dem|anleger) [^()\d;,/]+\)$")


def split_postal(value: str) -> tuple[str, str]:
    """Split only explicit qualifiers and one terminal house expression."""
    text = DASH.sub("-", key(value)).rstrip(",").strip()
    text = re.sub(rf"^{DISTRICT},\s*|,\s*{DISTRICT}$", "", text)
    text = re.sub(r"^[^,\d]+ gmbh,\s*|,\s*gebäude [a-z]$", "", text)
    text = NOTE.sub("", text)
    text = re.sub(r"(\ba\d+), (ost|west|nord|süd)\b", r"\1 \2", text)
    if re.fullmatch(r"[abkl] \d+", text):
        return text, ""
    match = ENDING.search(text)
    if not match:
        return text, ""
    return text[:match.start()].strip(), match[1].replace(" ", "")


# Exact, whole-name spelling variants seen in the reference input. Avoid
# general edit distance: Waldweg and Wallweg can be different streets.
SPELLINGS = {
    "haupstrasse": "hauptstrasse",
    "hauptsrasse": "hauptstrasse",
    "fluplatzstrasse": "flugplatzstrasse",
    "schleuenstrasse": "schleusenstrasse",
    "komissstrasse": "kommissstrasse",
    "hinter d. exter": "hinter der exter",
}


def street_name(value: str, method: Method) -> str:
    name = key(value)
    if method == Method.BASIC:
        return name
    name = re.sub(r"str\.?$", "strasse", name)
    name = re.sub(r"pl\.$", "platz", name)
    name = re.sub(r"\b(dr|prof|st)\.(?=[ -])", r"\1", name)
    name = re.sub(r"\s*-\s*", " ", DASH.sub("-", name))
    name = re.sub(r"(?<=\w)['’´](?=\w)", "", name)
    # Use the same key for joined, hyphenated and spaced street suffixes.
    name = re.sub(r"(?<=\w) (strasse|platz|allee|weg|ring|promenade)$", r"\1", name)
    name = SPELLINGS.get(name, name)
    return name.translate(str.maketrans({"ä": "ae", "ö": "oe", "ü": "ue"}))


def expanded_postal(value: str) -> str | None:
    if re.search(r"[\r\n]", value.strip()):
        return None
    name, _ = split_postal(value)
    # Keep route numbers, numbered landmarks and ordinals in the street.
    check = re.sub(r"\b[abkl] ?\d+\b|^bei den \d+ (?=\w)", "", name)
    if (not name or not any(c.isalpha() for c in name) or COMPOUND.search(name)
            or UNCLEAR.search(check) or re.search(r"\d(?![\d.])|-$|\bgmbh$", check)):
        return None
    return street_name(name, Method.EXPANDED)


def postal_name(value: str, method: Method) -> str | None:
    """Return no match for a blank or unsupported postal form. Never strip a linked label."""
    if method == Method.EXPANDED:
        return expanded_postal(value)
    if COMPOUND.search(value.strip().casefold()):
        return None
    name = HOUSE.sub("", key(value)).strip()
    if not name or UNCLEAR.search(name):
        return None
    return street_name(name, method)


@dataclass(frozen=True)
class Comparison:
    postal: tuple[str, ...]
    linked: tuple[str, ...]
    status: str
    reason: str


def compare(venue: Venue, method: Method) -> Comparison:
    raw_postal = [p for a in venue.addresses for p in a.postal]
    raw_linked = [s for street in venue.streets for s in street.names]
    parsed = [postal_name(p, method) for p in raw_postal]
    postal = tuple(sorted({p for p in parsed if p}))
    linked = tuple(sorted({street_name(s, method) for s in raw_linked if s.strip()}))

    missing = []
    if not venue.addresses or any(not a.postal for a in venue.addresses):
        missing.append("The postal street is missing.")
    if any(not p.strip() for p in raw_postal):
        missing.append("The postal street is blank.")
    if not venue.streets:
        missing.append("The venue has no street link.")
    elif any(not s.names for s in venue.streets) or any(not s.strip() for s in raw_linked):
        missing.append("A linked street has no usable name.")
    if missing:
        return Comparison(postal, linked, "missing", " ".join(missing))
    if None in parsed:
        if any("," in p for p in raw_postal):
            return Comparison(postal, linked, "ambiguous",
                              "A comma separates parts of the postal text. The rule leaves this address intact.")
        return Comparison(postal, linked, "ambiguous",
                          "The postal text cannot be split safely into a street and house number.")
    if len(postal) > 1 or len(linked) > 1:
        return Comparison(postal, linked, "ambiguous",
                          "The record has competing street names. No single name was chosen.")
    if method == Method.EXPANDED:
        house = split_postal(raw_postal[0])[1]
        notes = []
        if "-" in house or "/" in house:
            notes.append(f"Compared the street without the house numbers {house}.")
        if postal == linked and postal_name(raw_postal[0], Method.BASIC) != key(raw_linked[0]):
            notes.append("The spelling variants resolve to the same street name.")
        if notes:
            return Comparison(postal, linked, "agree" if postal == linked else "disagree", " ".join(notes))
    if postal == linked:
        return Comparison(postal, linked, "agree", "The two street names match under this rule.")
    return Comparison(postal, linked, "disagree", "The two street names differ under this rule.")


def membership(venues: list[Venue], town: str, street: str, method: Method) -> dict[str, set[str]]:
    """Partition by positive matches, with missing and ambiguous IDs as separate overlays."""
    target = street_name(street, method)
    locality = key(town)
    population, postal, linked = set(), set(), set()
    unresolved = {"missing": set(), "ambiguous": set()}
    for venue in venues:
        addresses = [a for a in venue.addresses if any(key(t) == locality for t in a.towns)]
        if not addresses:
            continue
        identifier = str(venue.id)
        population.add(identifier)
        result = compare(venue, method)
        if any(postal_name(p, method) == target for a in addresses for p in a.postal):
            postal.add(identifier)
        if target in result.linked:
            linked.add(identifier)
        if result.status in unresolved:
            unresolved[result.status].add(identifier)
    return {
        "both": postal & linked,
        "postal_only": postal - linked,
        "linked_only": linked - postal,
        "neither": population - (postal | linked),
        **unresolved,
    }
