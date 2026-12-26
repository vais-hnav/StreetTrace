import pytest
import rdflib
from rdflib import Graph, Namespace, RDF, Literal

from street_consistency.candidate import inspect_link
from street_consistency.dataset import DEFAULT_DATA, STREET
from street_consistency.venues import Directory
from street_consistency.extract import Evidence, assess

EX = Namespace("https://example.org/")


@pytest.mark.parametrize("extra", [
    (EX.new, rdflib.SDO.containedInPlace, EX.other),
    (EX.new, rdflib.SDO.name, Literal("Another")),
    (EX.wrong, rdflib.SDO.containedInPlace, EX.city),
    (EX.old, rdflib.SDO.containedInPlace, EX.other),
    (EX.cafe, rdflib.SDO.streetAddress, EX.other),
    (EX.cafe, rdflib.SDO.containedInPlace, EX.other),
    (EX.cafe, rdflib.SDO.address, EX.other),
])
def test_ambiguous_or_wrong_city(extra):
    graph = Graph().parse("tests/fixtures/review.ttl")

    def inspect():
        directory = Directory(graph)
        return inspect_link(directory, directory.venues[0])

    assert inspect().target.id == EX.new
    graph.add(extra)
    assert inspect().target is None
    graph.remove(extra)
    graph.remove((EX.new, RDF.type, STREET))
    assert inspect().matches == ()
    graph.remove((EX.old, RDF.type, STREET))
    assert inspect().matches is None


def test_contradiction():
    directory = Directory(Graph().parse("tests/fixtures/review.ttl"))
    v = directory.venues[0]
    evidence = Evidence("Fictional Café", "Altweg 4", "01234", "Testdorf",
                        "https://example.org", "Visible text", False)
    result = assess(v, [evidence])
    assert result["postal_match"] == "differs" and result["linked_match"] == "matches"


@pytest.mark.skipif(not DEFAULT_DATA.exists(), reason="Local reference unavailable")
def test_examples():
    directory = Directory(Graph().parse(DEFAULT_DATA))
    for suffix, count in (("11140", 1), ("09441", 0), ("10298", 5)):
        venue, = directory.search("Gastro_g_1000" + suffix)
        case = inspect_link(directory, venue)
        assert len(case.matches) == count
        if count == 1:
            assert venue.cities[0].endswith("/965609")
            assert venue.streets[0].id.endswith("/815877491")
            assert case.target.id.endswith("/660902475")
            assert len(case.neighbours) == 2
        else:
            assert case.target is None
