"""Fictional OSM objects and a local graph. No public calls in tests."""
import asyncio
from pathlib import Path
from unittest.mock import AsyncMock

import httpx
import pytest

from street_consistency import osm, web
from street_consistency.dataset import load_dataset
from street_consistency.venues import Directory

POINT = (52.12345, 9.34567)
OBJECT = {"type": "node", "id": 42, "lat": POINT[0], "lon": POINT[1],
          "tags": {"name": "Fictional Café", "addr:postcode": "01234", "addr:city": "Testdorf",
                   "addr:street": "Teststr.", "addr:housenumber": "4"}}


@pytest.fixture
def sample(tmp_path):
    path = tmp_path / "example.ttl"
    path.write_text(Path("tests/fixtures/review.ttl").read_text() + """
        @prefix geo: <http://www.opengis.net/ont/geosparql#> .
        ex:cafe geo:hasGeometry [ geo:asWKT "POINT(9.34567 52.12345)"^^geo:wktLiteral ] .
    """)
    snapshot = load_dataset(path)
    venue, = Directory(snapshot.graph).venues
    return path, snapshot, venue


def test_street_is_not_a_selection_criterion(sample):
    _, snapshot, venue = sample
    assert osm.coordinates(snapshot.graph, venue) == POINT
    found = osm.assess(venue, POINT, [OBJECT])
    assert found["source"] == "https://www.openstreetmap.org/node/42"
    assert found["address"] == "Teststr. 4, 01234 Testdorf"
    assert found["reason"] == "Postal street matches. Linked street differs."
    other = dict(OBJECT, id=43, tags={**OBJECT["tags"], "addr:street": "Altweg"})
    assert osm.assess(venue, POINT, [other])["reason"] == "Postal street differs. Linked street matches."
    assert osm.assess(venue, POINT, [OBJECT, other])["status"] == "ambiguous"
    assert osm.assess(venue, POINT, [OBJECT]*201)["status"] == "ambiguous"


def test_reject_wrong_branch_and_incomplete_objects(sample):
    _, _, venue = sample
    for field, value in [("name", "Another Café"), ("name", "Fictional Café 2"), ("addr:city", "Elsewhere"),
                         ("addr:postcode", "98888"), ("addr:housenumber", "5")]:
        obj = dict(OBJECT, tags={**OBJECT["tags"], field: value})
        assert osm.assess(venue, POINT, [obj])["status"] == "no_match"
    for obj in [None, {}, dict(OBJECT, lat=53), dict(OBJECT, id=-1), dict(OBJECT, type="bad")]:
        assert osm.assess(venue, POINT, [obj])["status"] == "no_match"
    tags = {"name": "Fictional Café", "addr:housenumber": "4"}
    way = dict(type="way", id=1, center={"lat": POINT[0], "lon": POINT[1]}, tags=tags)
    assert osm.assess(venue, POINT, [way])["status"] == "incomplete"
    tags["addr:street"] = "Dorfplatz"
    assert osm.assess(venue, POINT, [way])["address"] == "Dorfplatz 4"


def test_endpoint_is_selected_only_and_cached(sample, monkeypatch):
    path, snapshot, venue = sample
    fetch = AsyncMock(return_value=[OBJECT])
    monkeypatch.setattr(osm, "nearby", fetch)

    async def verify():
        app = web.create_app(path)
        origin = "http://127.0.0.1:8000"
        selection = dict(venue=str(venue.id), checksum=snapshot.sha256)
        async with app.router.lifespan_context(app):
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url=origin) as client:
                for url in ("/venues", "/lookup", "/directory", "/street", "/audit.json"):
                    assert (await client.get(url)).status_code == 200
                assert (await client.post("/osm/check", json=selection)).status_code == 403
                client.headers["origin"] = origin
                for extra, code in [({"venue": "unknown"}, 404), ({"checksum": "stale"}, 409),
                                    ({"lat": 99}, 422)]:
                    assert (await client.post("/osm/check", json=selection | extra)).status_code == code
                fetch.assert_not_called()
                first = (await client.post("/osm/check", json=selection)).json()
                assert first["venue"] == str(venue.id) and first["status"] == "found"
                cached = (await client.post("/osm/check", json=selection)).json()
                assert cached == dict(first, cached=True)
                fetch.assert_awaited_once_with(POINT)
    asyncio.run(verify())


def test_unavailable_and_missing_geometry(sample, monkeypatch):
    _, snapshot, venue = sample
    fetch = AsyncMock(side_effect=TimeoutError())
    monkeypatch.setattr(osm, "nearby", fetch)
    client = osm.LiveOSM()
    assert asyncio.run(client.check(snapshot.graph, venue))["status"] == "unavailable"
    assert asyncio.run(client.check(snapshot.graph, venue))["status"] == "busy"
    snapshot.graph.remove((venue.id, osm.GEO.hasGeometry, None))
    assert asyncio.run(client.check(snapshot.graph, venue))["status"] == "missing"
    fetch.assert_awaited_once()


def test_overpass_request_and_limits(monkeypatch):
    from unittest.mock import MagicMock

    session = MagicMock()
    session.__aenter__.return_value = session
    response = session.get.return_value.__aenter__.return_value
    response.content = MagicMock()
    response.status = 200
    monkeypatch.setattr(osm.aiohttp, "ClientSession", lambda **kwargs: session)
    monkeypatch.setattr(osm.aiohttp, "TCPConnector", lambda **kwargs: None)

    async def verify():
        response.content.iter_chunked.return_value.__aiter__.return_value = [b'{"elements":[]}']
        assert await osm.nearby(POINT) == []
        query = "[out:json][timeout:7];nwr(around:180,52.123,9.346)[name];out center 201;"
        session.get.assert_called_once_with("https://overpass-api.de/api/interpreter",
                                            params={"data": query}, allow_redirects=False)
        for body in [b'{"remark":"timeout","elements":[]}', b'{}', b'bad',
                     b'{"elements":[]}' + b' ' * 1048576]:
            response.content.iter_chunked.return_value.__aiter__.return_value = [body]
            with pytest.raises(ValueError):
                await osm.nearby(POINT)
    asyncio.run(verify())
