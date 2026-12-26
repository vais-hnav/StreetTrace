"""Graph identity is independent of the selected spelling filter and website."""
from dataclasses import dataclass

from rdflib import Literal, URIRef

from .comparison import Method, compare, postal_name
from .venues import Directory, Street, Venue


@dataclass(frozen=True)
class Proposal:
    reason: str
    matches: tuple[Street, ...] | None = None
    target: Street | None = None
    neighbours: tuple[Venue, ...] = ()


def inspect_link(directory: Directory, venue: Venue) -> Proposal:
    result = compare(venue, Method.EXPANDED)
    if result.status != "disagree":
        return Proposal("Expanded comparison · " + result.reason)
    if len(venue.addresses) != 1 or len(set(map(str, venue.addresses[0].postal))) != 1:
        return Proposal("Resolve competing postal addresses first.")
    if len(venue.cities) != 1 or not isinstance(venue.cities[0], URIRef):
        return Proposal("The venue needs one explicit city ID.")
    if len(venue.streets) != 1:
        return Proposal("The venue has multiple street links, even if their names agree.")
    old = venue.streets[0]
    if old.id not in directory.streets or not all(isinstance(i, URIRef) for i in (venue.id, old.id)):
        return Proposal("A venue ID and one existing typed street ID are required.")
    if old.cities != venue.cities:
        return Proposal("The current street must belong to the venue’s city alone.")
    address = venue.addresses[0]
    if not all(isinstance(t, Literal) for t in (*old.names, *address.postal)):
        return Proposal("Street names must be literal text.")
    ids = directory.street_index.get((venue.cities[0], result.postal[0]), ())
    matches = tuple(directory.streets[i] for i in sorted(ids))
    if not matches:
        return Proposal("No typed street in this city matches the expanded postal name.", matches)
    if len(matches) > 1:
        return Proposal("Several street IDs match. The name cannot distinguish them.", matches)
    target = matches[0]
    if (target.cities != venue.cities or not isinstance(target.id, URIRef)
            or len(set(map(str, target.names))) != 1 or not all(isinstance(n, Literal) for n in target.names)):
        return Proposal("The matching street needs one clear ID, name and city.", matches)
    neighbours = tuple(
        v for v in directory.venues
        if v.id != venue.id and v.streets == (target,) and v.cities == venue.cities
        and len(v.addresses) == 1 and len(address.postcodes) == 1 and address.postcodes[0].strip()
        and v.addresses[0].postcodes == address.postcodes
        and {postal_name(p, Method.EXPANDED) for p in v.addresses[0].postal} == set(result.postal)
    )
    return Proposal("The names still differ after expansion. Only one street in this city "
                    "matches the postal name.", matches, target, neighbours)
