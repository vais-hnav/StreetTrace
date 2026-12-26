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


def street_name(value: str, method: Method) -> str:
    name = key(value)
    if method == Method.EXPANDED and name.endswith("str."):
        return name[:-4] + "strasse"
    return name


def postal_name(value: str, method: Method) -> str | None:
    """Return no match for a blank or unsupported postal form. Never strip a linked label."""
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
