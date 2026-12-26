from pathlib import Path

import pytest
from rdflib import Literal, URIRef

from street_consistency.dataset import DEFAULT_DATA, load_dataset
from street_consistency.venues import Directory

ANY_URI = URIRef("http://www.w3.org/2001/XMLSchema#anyURI")
FIXTURE = Path(__file__).parent / "fixtures" / "venues.ttl"


def test_identical_names_and_competing_nodes():
    directory = Directory(load_dataset(FIXTURE).graph)
    a, b = sorted(directory.search("DORF café"), key=lambda v: v.id)
    assert directory.search("village", "Altd") == directory.search(str(a.id)) == [a]
    assert directory.search("Dorf", "NEUDORF") == [b]
    assert directory.search('") } UNION { ?s ?p ?o } #') == []
    assert {name.language for name in a.names} == {"de", "en"}
    assert a.websites[0].datatype == ANY_URI and not b.websites
    assert b.addresses[0].postal == (Literal(""),) and not b.streets
    assert [(str(p.towns[0]), str(p.postcodes[0]), str(p.postal[0])) for p in a.addresses] == [
        ("Altdorf", "01234", "Beispielstraße 5"), ("Newtown", "12345", "Example Lane 7")
    ]
    assert a.addresses[0].postal[0].language == "de"
    first, other = a.streets
    assert first.cities == a.cities != other.cities
    assert str(other.names[0]) == "Example Lane"
    assert directory.street_index[a.cities[0], "beispielstrasse"] == {
        first.id, URIRef("https://example.org/r3")
    }


@pytest.fixture(scope="module")
def reference():
    if not DEFAULT_DATA.exists():
        pytest.skip("Local snapshot absent")
    snapshot = load_dataset()
    if not snapshot.is_reference:
        pytest.skip("Different snapshot")
    return Directory(snapshot.graph)


def test_reference_coverage(reference):
    venues = reference.venues
    assert len({v.id for v in venues}) == len(venues) == 2604
    assert sum(len(v.names) == 2 for v in venues) == 86
    assert sum(not v.streets for v in venues) == 27
    assert sum(not str(p).strip() for v in venues for a in v.addresses for p in a.postal) == 1
    assert sum(bool(v.websites) for v in venues) == 2273
    assert sum(not v.websites for v in venues) == 331
    assert len({url for v in venues for url in v.websites}) == 2106
    assert all(url.datatype == ANY_URI for v in venues for url in v.websites)
    sam, = reference.search("SAM Urban Baker", "Tarmstedt")
    assert str(sam.addresses[0].postal[0]) == "Poststraße 1"
    assert str(sam.streets[0].names[0]) == "Hauptstraße"
    ali, = reference.search("Ali Baba", "Wiesmoor")
    assert not ali.websites
