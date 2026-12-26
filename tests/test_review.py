"""Synthetic reviews only. All writes are confined to pytest temporary paths."""
from hashlib import sha256
from pathlib import Path
from secrets import token_urlsafe

import httpx
import pytest
from bs4 import BeautifulSoup

from street_consistency import access, review, web

ORIGIN = "http://127.0.0.1:8000"
SOURCE = Path("tests/fixtures/review.ttl").read_bytes()
SELECT = dict(checksum=sha256(SOURCE).hexdigest(), venue="https://example.org/cafe")
EVIDENCE = dict(SELECT, source="https://example.org/cafe", method="Manual",
                address="Teststraße 4, 01234 Testdorf", observed="2025-01-01")
SAVE = "/admin/decisions"
PREVIEW = "/admin/preview"
pytestmark = pytest.mark.anyio


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.fixture
async def client(monkeypatch, tmp_path):
    password = token_urlsafe()
    monkeypatch.setenv("STREETTRACE_ADMIN_PASSWORD", password)
    monkeypatch.setattr(web, "OBSERVATIONS", tmp_path / "observations")
    monkeypatch.setattr(web, "REVIEWS", tmp_path / "reviews")
    path = tmp_path / "source.ttl"
    path.write_bytes(SOURCE)
    app = web.create_app(path)
    async with app.router.lifespan_context(app):
        snapshot = await app.state.snapshot
        triples = set(snapshot.graph)
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url=ORIGIN,
                                     headers={"Origin": ORIGIN}) as client:
            client.password = password
            client.graph = snapshot.graph
            yield client
        assert set(snapshot.graph) == triples
        assert list(tmp_path.rglob("*.ttl")) == [path]
        assert path.read_bytes() == SOURCE


async def login(client):
    assert (await client.post("/login", data={"password": client.password})).status_code == 303


async def synthetic(client):
    response = await client.post(PREVIEW, json=SELECT)
    assert response.status_code == 200
    form = BeautifulSoup(response.text, "html.parser").form
    return dict(SELECT, proposal=form["data-proposal"], preview=form["data-preview"],
                reviewer="Synthetic tester", reason="Only ex:new serves Teststraße in ex:city.",
                confirmed=True, action="approve")


async def test_private_and_bound_to_login(client, monkeypatch):
    for path in (PREVIEW, SAVE):
        assert (await client.post(path, json=SELECT)).status_code == 403
    await login(client)
    await client.post("/admin/observations", json=EVIDENCE)
    payload = await synthetic(client)
    assert (await client.post(SAVE, json=payload, headers={"Origin": "https://example.org"})).status_code == 403
    await client.post("/logout")
    assert (await client.post(SAVE, json=payload)).status_code == 403
    await login(client)
    assert (await client.post(SAVE, json=payload)).status_code == 409
    payload = await synthetic(client)
    monkeypatch.setattr(access, "monotonic", lambda: 10**12)
    assert (await client.post(SAVE, json=payload)).status_code == 403
    assert not list(web.REVIEWS.rglob("decision-*.json"))


async def test_synthetic_approval_only_once(client, tmp_path, monkeypatch):
    await login(client)
    assert (await client.post(SAVE, json=await synthetic(client))).status_code == 409
    assert (await client.post("/admin/observations", json=EVIDENCE)).status_code == 201
    payload = await synthetic(client)
    for change in (dict(confirmed=False), dict(checksum="old"), dict(venue="wrong"),
                   dict(reviewer=" "), dict(reason=""), dict(old="other"), dict(proposal="stale")):
        assert (await client.post(SAVE, json=dict(payload, **change))).status_code in (404, 409, 422)
    with monkeypatch.context() as patch:
        patch.setattr(review, "RULE", "expanded-next")
        assert (await client.post(SAVE, json=payload)).status_code == 409
    path = tmp_path / "source.ttl"
    path.write_bytes(SOURCE + b"\n")
    assert (await client.post(SAVE, json=payload)).status_code == 409
    path.write_bytes(SOURCE)
    assert (await client.post(SAVE, json=payload)).status_code == 201
    assert (await client.post(SAVE, json=payload)).status_code == 409
    assert (await client.post(SAVE, json=dict(payload, action="reject"))).status_code == 409
    assert len(list(web.REVIEWS.rglob("decision-*.json"))) == 1
    assert "Synthetic tester" in (await client.post(PREVIEW, json=SELECT)).text
    await client.post("/logout")
    for url in ("/venues", "/lookup", "/audit.json", "/outputs/reviews"):
        assert "Synthetic tester" not in (await client.get(url)).text


@pytest.mark.parametrize("change", [
    dict(address="Altweg 4, 01234 Testdorf"), dict(address="Teststraße 5, 01234 Testdorf"),
    dict(address="Teststraße 4, 01234 Other"), dict(source="https://other.example/"),
])
async def test_conflicting_manual_reading(client, change):
    await login(client)
    await client.post("/admin/observations", json=EVIDENCE)
    payload = await synthetic(client)
    await client.post("/admin/observations", json=dict(EVIDENCE, **change))
    assert (await client.post(SAVE, json=payload)).status_code == 409
    assert (await client.post(SAVE, json=await synthetic(client))).status_code == 409


async def test_automatic_conflict(client, monkeypatch):
    async def conflict(venue, choice):
        return dict(status="conflict", reason="Conflicting branch addresses.")

    monkeypatch.setattr(web.website, "check", conflict)
    await login(client)
    await client.post("/admin/observations", json=EVIDENCE)
    await client.post("/check", json=dict(SELECT, request_id=1))
    assert (await client.post(SAVE, json=await synthetic(client))).status_code == 409


async def test_recheck_graph_before_save(client):
    from rdflib import Namespace, SDO
    ex = Namespace("https://example.org/")
    await login(client)
    await client.post("/admin/observations", json=EVIDENCE)
    payload = await synthetic(client)
    for triple in [(ex.wrong, SDO.containedInPlace, ex.city), (ex.cafe, SDO.streetAddress, ex.new)]:
        client.graph.add(triple)
        assert (await client.post(SAVE, json=payload)).status_code == 409
        client.graph.remove(triple)
    assert not list(web.REVIEWS.rglob("decision-*.json"))
