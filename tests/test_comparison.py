from dataclasses import replace

import pytest
from rdflib import Literal, URIRef

from street_consistency.comparison import Method, compare, membership, postal_name, street_name
from street_consistency.venues import Address, Street, Venue

BASIC = Method.BASIC
EXPANDED = Method.EXPANDED


def venue(postal, linked):
    address = Address(URIRef("urn:address"), (Literal(postal),), (Literal("Dorf"),), ())
    street = Street(URIRef("urn:street"), (Literal(linked),), ())
    return Venue(URIRef("urn:venue"), (), (), (), (address,), (street,))


@pytest.mark.parametrize("value, basic, expanded", [
    ("  Rathausstr.  4 a ", "rathausstr.", "rathausstrasse"),
    ("1. Südwieke 243", "1. südwieke", "1. suedwieke"),
    ("Straße des 17. Juni 3", "strasse des 17. juni", "strasse des 17. juni"),
    ("Lange Str. 8B", "lange str.", "langestrasse"),
    ("Hauptstr.2", "hauptstr.", "hauptstrasse"),
    ("Mu\u0308hlenstraße 21", "mühlenstrasse", "muehlenstrasse"),
    ("Am Str. Platz 1", "am str. platz", "am str. platz"),
])
def test_normalization(value, basic, expanded):
    assert postal_name(value, BASIC) == basic
    assert postal_name(value, EXPANDED) == expanded
    assert street_name("Lange Str. 8B", EXPANDED) == "lange str. 8b"


@pytest.mark.parametrize("value", [
    "Weg 3-5-7", "Weg 2, Allee 4", "Weg 3/Platz 2",
    "Weg 1; Platz 2", "Weg 1 und Platz 2", "Weg 2\nPlatz 3", "Weg 1 / Platz 3",
    "Weg 1a und Platz 2b",
])
def test_unclear_postal_forms(value):
    for method in Method:
        result = compare(venue(value, "Weg"), method)
        assert not result.postal and result.status == "ambiguous"


def test_originals_and_both_labels():
    v = venue("Lange Str. 4 a", "Lange Straße")
    assert compare(v, BASIC).status == "disagree"
    assert compare(v, EXPANDED).status == "agree"
    assert str(v.addresses[0].postal[0]) == "Lange Str. 4 a"
    assert compare(venue("Lange Straße 2", "Lange Str."), EXPANDED).status == "agree"
    assert compare(venue("Lange Straße 2", "Lange Straße 2"), BASIC).status == "disagree"


def test_missing_competing_and_shared_names():
    v = venue("Ring 9", "Ring")
    for incomplete in [venue("", "Ring"), venue("Ring", " "), replace(v, streets=()),
                       replace(v, addresses=()), replace(v, streets=(replace(v.streets[0], names=()),))]:
        assert compare(incomplete, BASIC).status == "missing"
    another = Street(URIRef("urn:second"), (Literal("Ring"),), ())
    same = replace(v, streets=(*v.streets, another))
    assert compare(same, BASIC).status == "agree" and len(same.streets) == 2
    competing = replace(v, streets=(*v.streets, replace(another, names=(Literal("Allee"),))))
    assert compare(competing, BASIC).status == "ambiguous"
    assert compare(replace(v, addresses=(*v.addresses, *venue("Allee", "Ring").addresses)), BASIC).status == "ambiguous"


def test_search_hits_and_unresolved_are_independent():
    v = venue("Ring 5-6", "Ring")
    groups = membership([v], "dorf", "Ring", BASIC)
    assert groups["linked_only"] == groups["ambiguous"] == {"urn:venue"}
    assert membership([v], "Dorf", "Allee", BASIC)["neither"] == {"urn:venue"}
    partial = replace(venue("Lange Straße 2", "Ring"), streets=())
    groups = membership([partial], "Dorf", "Lange Str.", EXPANDED)
    assert groups["postal_only"] == groups["missing"] == {"urn:venue"}
    other = replace(partial.addresses[0], towns=(Literal("Other"),))
    different_town = replace(v, addresses=(*v.addresses, other))
    assert not membership([different_town], "Dorf", "Lange Str.", EXPANDED)["postal_only"]


@pytest.mark.parametrize("postal, linked", [
    ("Weg 50-52", "Weg"), ("Weg 5 – 6", "Weg"), ("Weg 37/38", "Weg"),
    ("Kanalstraße II, 153", "Kanalstraße II"), ("Markt4-6", "Markt"),
    ("Deich 5 g-h", "Deich"), ("Deich 32 a - 34", "Deich"),
    ("An der Packhalle IV, Nr. 11", "An der Packhalle IV"),
    ("Ring 8, OT Dorf", "Ring"), ("OT. Dorf, Ring 8", "Ring"),
    ("Am Markt 8 (im Center)", "Am Markt"),
])
def test_expanded_suffixes(postal, linked):
    v = venue(postal, linked)
    assert compare(v, BASIC).status == "ambiguous"
    assert compare(v, EXPANDED).status == "agree"
    assert membership([v], "Dorf", linked, EXPANDED)["both"] == {"urn:venue"}


@pytest.mark.parametrize("postal, linked", [
    ("Dr. Heinrich-Jasper-Straße 65", "Dr.-Heinrich-Jasper-Straße"),
    ("Dr.- Heinrich-Jasper-Str 2", "Dr.-Heinrich-Jasper-Straße"),
    ("Norder Straße 13", "Norderstraße"), ("Am Marktpl. 9", "Am Marktplatz"),
    ("An der Muehle 33", "An der Mühle"), ("Goetheallee 8", "Goethe-Allee"),
])
def test_expanded_spelling(postal, linked):
    assert compare(venue(postal, linked), BASIC).status == "disagree"
    assert compare(venue(postal, linked), EXPANDED).status == "agree"


def test_range_does_not_hide_real_difference():
    result = compare(venue("Lange Straße 6 - 10", "Ziegenplatz"), EXPANDED)
    assert result.status == "disagree" and result.postal == ("langestrasse",)
    assert compare(venue("Markt 4", "Am Markt"), EXPANDED).status == "disagree"
