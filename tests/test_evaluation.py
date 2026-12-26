"""Blind sheet and scoring rehearsal. All labels and web pages here are synthetic."""
import csv
import json
from pathlib import Path

import pytest

from street_consistency import evaluation as ev
from street_consistency.dataset import DEFAULT_DATA, load_dataset
from street_consistency.venues import Directory


@pytest.fixture
def fictional(tmp_path):
    data = Path("tests/fixtures/export.ttl").read_text()
    for i in range(15):
        url = 's:URL "https://example.org/cafe" ;' if i < 5 else ""
        data += f'''
        ex:synthetic{i:02} a s:FoodEstablishment ; s:name "Synthetic Cafe" ;
            {url} s:containedInPlace ex:city ; s:streetAddress ex:new ;
            s:address [ s:streetAddress "Teststraße 4" ; s:postalCode "01234" ;
                        s:addressLocality "{ev.TOWNS[i // 5]}" ] .
        '''
    source = tmp_path / "synthetic.ttl"
    source.write_text(data)
    snapshot = load_dataset(source)
    directory = Directory(snapshot.graph)
    sheets = ev.samples(directory)
    manifest = ev.fingerprint(snapshot, sheets)
    root = tmp_path / "synthetic"
    ev.prepare(root, manifest, sheets)
    return root, directory, sheets, manifest


def synthetic_labels(root, tables):
    for i, row in enumerate(tables["review"]):
        row.update(label="disagree" if i == 0 else "agree", notes="Synthetic only")
    for i, row in enumerate(tables["websites"]):
        if i >= 5:
            row.update(access="no_url")
        elif i == 4:
            row.update(access="unavailable", date="2025-01-01", notes="Synthetic timeout")
        else:
            row.update(access="saved", date="2025-01-01", source="https://example.org/cafe",
                       branch=["yes", "no", "unclear", "yes"][i],
                       address="Teststraße 4, 01234 Blender" if i in (0, 3) else "")
            html = "<h1>Synthetic Cafe</h1><address>Teststraße 4, 01234 Blender</address>"
            (root / row["page"]).write_text(html if i != 3 else "<p>No address</p>")
    for row, verdict in zip(tables["repairs"], ["supported", "undecidable"], strict=True):
        row.update(address_verdict="supported", target_verdict=verdict,
                   source="Synthetic source", date="2025-01-01", notes="Synthetic only")


def test_synthetic_end_to_end(fictional):
    root, directory, sheets, manifest = fictional
    rows = ev.labels(root, sheets)
    assert len(rows["review"]) == 15
    with pytest.raises(ValueError):
        ev.freeze(root, rows, manifest, "self")
    synthetic_labels(root, rows)
    for name, records in rows.items():
        with (root / f"{name}.csv").open("w", newline="") as stream:
            writer = csv.DictWriter(stream, list(records[0]))
            writer.writeheader()
            writer.writerows(records)
    ev.freeze(root, ev.labels(root, sheets), manifest, "self")
    report = ev.score(root, ev.labels(root, sheets), manifest, directory)
    assert report["regressions"] == ["https://example.org/synthetic00"]
    assert report["detection"]["basic"]["false_flags"] == 14
    assert report["detection"]["expanded"]["missed"] == 1
    assert report["detection"]["expanded"]["precision"]["rate"] == "not measurable"
    website = report["websites"]
    assert website["listed"] == 5 and website["accessible"] == 4
    assert website["wrong_branch"] == website["unverified"] == 1
    assert website["correct"] == ev.ratio(1, 2) and website["usable"] == ev.ratio(1, 15)
    assert website["abstentions"] == {"no_url": 10, "unavailable": 1, "no_address": 1}
    assert report["repairs"]["supported"] == ev.ratio(1, 1)
    assert report["repairs"]["undecidable"] == 1
    assert report["repairs"]["reviewed"] == ev.ratio(2, 2)
    assert json.dumps(report)
    with pytest.raises(FileExistsError):
        ev.freeze(root, rows, manifest, "self")
    (root / "page-01.html").write_text("different content")
    with pytest.raises(ValueError):
        ev.score(root, rows, manifest, directory)


def test_integrity(fictional):
    root, directory, sheets, manifest = fictional
    with pytest.raises(ValueError):
        ev.prepare(root, manifest, sheets)
    rows = ev.labels(root, sheets)
    synthetic_labels(root, rows)
    ev.freeze(root, rows, manifest, "independent")
    with pytest.raises(ValueError):
        ev.score(root, rows, dict(manifest, checksum="changed"), directory)
    rows["review"][0]["label"] = "missing"
    with pytest.raises(ValueError):
        ev.score(root, rows, manifest, directory)
    path = root / "review.csv"
    path.write_text(path.read_text().replace("synthetic01", "synthetic00"))
    with pytest.raises(ValueError):
        ev.labels(root, sheets)


def test_synthetic_abstentions():
    result = ev.detection([dict(label="disagree")] * 3, ["missing", "ambiguous", "disagree"])
    assert result["missed_by_abstention"] == result["missed"] == 2
    assert result["recall"] == ev.ratio(1, 3)
    assert len(result["human_by_prediction"]) == 4
    assert ev.repairs([])["supported"]["rate"] == "not measurable"
    assert ev.repairs([dict(address_verdict="contradicted", target_verdict="undecidable")])["contradicted"] == 1


@pytest.mark.skipif(not DEFAULT_DATA.exists(), reason="Local reference unavailable")
def test_reference_blind_only(tmp_path):
    snapshot = load_dataset()
    sheets = ev.samples(Directory(snapshot.graph))
    ev.prepare(tmp_path, ev.fingerprint(snapshot, sheets), sheets)
    tables = ev.labels(tmp_path, sheets)
    ids = [row["venue"] for row in tables["review"]]
    assert len(set(ids)) == 15 and ids == [row["venue"] for row in tables["websites"]]
    assert all(sum(row["locality"] == town for row in tables["review"]) == 5 for town in ev.TOWNS)
    assert len(tables["repairs"]) == 5
    assert all(r["locality"] not in ev.EXCLUDED for r in tables["repairs"])
    for row in tables["review"]:
        assert set(row) == {"venue", "name", "postal", "linked", "locality", "postcode", "label", "notes"}
        assert not row["label"] and not row["notes"]
    assert not (tmp_path / "scores.json").exists()
