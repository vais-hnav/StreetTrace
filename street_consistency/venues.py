"""Read the two street paths from an in-memory graph without merging branches."""

from collections import defaultdict
from dataclasses import dataclass
from unicodedata import normalize

from rdflib import Graph, RDF, SDO
from rdflib.term import Identifier

from .dataset import STREET

# Only join node IDs here. Read each node's literal values separately to avoid
# multiplying rows for names, languages, cities or competing postal values.
PATHS = """
PREFIX schema: <https://schema.org/>
SELECT ?venue ?address ?street WHERE {
    ?venue a schema:FoodEstablishment .
    OPTIONAL { ?venue schema:address ?address }
    OPTIONAL { ?venue schema:streetAddress ?street }
}
"""
Terms = tuple[Identifier, ...]


def key(value: str) -> str:
    return " ".join(normalize("NFC", value).casefold().split())


@dataclass(frozen=True)
class Address:
    id: Identifier
    postal: Terms
    towns: Terms
    postcodes: Terms


@dataclass(frozen=True)
class Street:
    id: Identifier
    names: Terms
    cities: Terms


@dataclass(frozen=True)
class Venue:
    id: Identifier
    names: Terms
    cities: Terms
    websites: Terms
    addresses: tuple[Address, ...]
    streets: tuple[Street, ...]

    @property
    def title(self) -> str:
        return " · ".join(self.names) or "Unnamed venue"

    @property
    def short_id(self) -> str:
        return str(self.id).rsplit("/", 1)[-1]


class Directory:
    def __init__(self, graph: Graph):
        def values(node, predicate):
            return tuple(sorted(graph.objects(node, predicate)))

        def read_street(node):
            return Street(node, values(node, SDO.name), values(node, SDO.containedInPlace))

        def read_address(node):
            return Address(node, values(node, SDO.streetAddress),
                           values(node, SDO.addressLocality), values(node, SDO.postalCode))

        streets = {node: read_street(node) for node in graph.subjects(RDF.type, STREET)}
        from .comparison import Method, street_name

        self.streets = streets
        self.street_index = defaultdict(set)
        for street in streets.values():
            for city in street.cities:
                for name in street.names:
                    if key(name):
                        self.street_index[city, street_name(name, Method.EXPANDED)].add(street.id)

        paths = defaultdict(lambda: (set(), set()))
        for venue, address, street in graph.query(PATHS):
            addresses, links = paths[venue]
            if address is not None:
                addresses.add(address)
            if street is not None:
                links.add(street)

        records = [
            Venue(node, values(node, SDO.name), values(node, SDO.containedInPlace),
                  values(node, SDO.URL),
                  tuple(read_address(a) for a in sorted(addresses)),
                  tuple(streets.get(s) or read_street(s) for s in sorted(links)))
            for node, (addresses, links) in paths.items()
        ]
        self.venues = sorted(records, key=lambda v: (key(v.title), str(v.id)))
        self._search = [
            (v, key(v.title), tuple(key(t) for a in v.addresses for t in a.towns))
            for v in self.venues
        ]

    def search(self, query="", town="") -> list[Venue]:
        """Match partial names and towns, or an exact full or short ID."""
        term, locality = key(query), key(town)
        return [
            v for v, names, towns in self._search
            if (not locality or any(locality in t for t in towns))
            and (query.strip() in (str(v.id), v.short_id) or term in names
                 or any(term in t for t in towns))
        ]
