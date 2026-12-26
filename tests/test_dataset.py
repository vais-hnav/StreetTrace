from hashlib import sha256
from pathlib import Path

import pytest
from rdflib import Literal, URIRef

from street_consistency.dataset import DEFAULT_DATA, DatasetError, load_dataset

TINY = Path(__file__).parent / "fixtures" / "tiny.ttl"


def test_tiny_graph_counts_ids_not_names_or_repeated_statements(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    path = Path(DEFAULT_DATA.name)
    original = TINY.read_bytes()
    path.write_bytes(original)
    dataset = load_dataset(path)
    assert dataset.path == path.resolve()
    assert dataset.sha256 == sha256(original).hexdigest()
    assert dataset.size_bytes == len(original)
    assert not dataset.is_reference
    assert (dataset.venue_count, dataset.street_count, dataset.triple_count) == (2, 1, 7)
    cafe = URIRef((tmp_path / "cafe-a").as_uri())
    name = URIRef("https://schema.org/name")
    assert (cafe, name, Literal("Café am Platz", lang="de")) in dataset.graph
    assert path.read_bytes() == original


def test_missing_or_non_file(tmp_path):
    with pytest.raises(DatasetError, match="File not found"):
        load_dataset(tmp_path / "missing.ttl")
    with pytest.raises(DatasetError, match="regular Turtle file"):
        load_dataset(tmp_path)


@pytest.mark.parametrize("suffix, reason", [(b"<bad> a .", "Invalid Turtle"), (b"\xff", "UTF-8")])
def test_malformed_input_yields_no_partial_result(tmp_path, suffix, reason):
    path = tmp_path / "broken.ttl"
    path.write_bytes(TINY.read_bytes() + suffix)
    with pytest.raises(DatasetError, match=reason):
        load_dataset(path)


def test_valid_turtle_without_venues(tmp_path):
    path = tmp_path / "other.ttl"
    path.write_text("<a> <b> <c> .", encoding="utf-8")
    dataset = load_dataset(path)
    assert (dataset.venue_count, dataset.street_count, dataset.triple_count) == (0, 0, 1)


@pytest.mark.skipif(not DEFAULT_DATA.exists(), reason="Bundled graph is absent")
def test_bundled_snapshot_from_another_directory(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    if sha256(DEFAULT_DATA.read_bytes()).hexdigest() != (
        "0eb8c75ff065e7f8c002e2f8bf6db899b4681fb53c3d47212761828f3acd780c"
    ):
        pytest.skip("Different snapshot needs its own baseline")
    dataset = load_dataset()
    assert dataset.is_reference
    assert dataset.size_bytes == 10_038_628
    assert (dataset.venue_count, dataset.street_count, dataset.triple_count) == (2604, 2261, 138218)
