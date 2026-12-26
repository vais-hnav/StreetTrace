"""Only fictional decisions under a fresh temporary directory."""
import asyncio
import json
from hashlib import sha256
from pathlib import Path
from secrets import token_urlsafe
from threading import Event

import httpx
import pytest
from bs4 import BeautifulSoup
from rdflib import Graph
from rdflib.compare import isomorphic

from street_consistency import access, export, review, web
from street_consistency.comparison import membership, Method
from street_consistency.venues import Directory
from test_review import ORIGIN, EVIDENCE, login

pytestmark = pytest.mark.anyio
SOURCE = Path("tests/fixtures/export.ttl").read_bytes()
CREATE = "/admin/exports"
PREVIEW = CREATE + "/preview"


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.fixture
async def client(monkeypatch, tmp_path):
    password = token_urlsafe()
    monkeypatch.setenv("STREETTRACE_ADMIN_PASSWORD", password)
    for name in ("OBSERVATIONS", "REVIEWS", "EXPORTS"):
        monkeypatch.setattr(web, name, tmp_path / name)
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
            await login(client)
            yield client
        assert set(snapshot.graph) == triples and path.read_bytes() == SOURCE


async def decide(client, venue="cafe", action="approve"):
    selection = dict(checksum=sha256(SOURCE).hexdigest(), venue="https://example.org/" + venue)
    observation = dict(EVIDENCE, **selection, address=f"Teststraße {4 if venue == 'cafe' else 9}, 01234 Testdorf",
                       source=selection["venue"])
    assert (await client.post("/admin/observations", json=observation)).status_code == 201
    preview = await client.post("/admin/preview", json=selection)
    form = BeautifulSoup(preview.text, "html.parser").form
    body = dict(selection, action=action, reviewer="Synthetic tester", confirmed=True,
                preview=form["data-preview"], proposal=form["data-proposal"],
                reason="Fictional ex:new uniquely matches Teststraße in ex:city.")
    assert (await client.post("/admin/decisions", json=body)).status_code == 201


async def ticket(client):
    response = await client.post(PREVIEW)
    assert response.status_code == 200, response.text
    return dict(ticket=BeautifulSoup(response.text, "html.parser").select_one("[data-ticket]")["data-ticket"],
                confirmed=True)


@pytest.mark.parametrize("second", [None, "approve", "reject", "defer"])
async def test_batch_and_reverse(client, second):
    await decide(client)
    if second:
        await decide(client, "bakery", second)
    n = 1 + (second == "approve")
    body = await ticket(client)
    result = await client.post(CREATE, json=body)
    assert result.status_code == 200, result.text
    assert (await client.post(CREATE, json=body)).status_code == 409
    ttl, = web.EXPORTS.glob("*.ttl")
    log, = web.EXPORTS.glob("*.json")
    report = json.loads(log.read_bytes())
    assert report["input_sha256"] == sha256(SOURCE).hexdigest()
    assert report["output_sha256"] == sha256(ttl.read_bytes()).hexdigest()
    assert report["added"] == report["removed"] == n and report["unresolved"] == 3 - n
    reopened = Graph().parse(ttl)
    assert b'"0008"' in ttl.read_bytes()

    def hits(graph, street):
        groups = membership(Directory(graph).venues, "Testdorf", street, Method.EXPANDED)
        return groups["both"] | groups["linked_only"], groups["both"] | groups["postal_only"]

    moved = {change["venue"] for change in report["changes"]}
    for street in ("Altweg", "Teststraße", "Other"):
        old, postal = hits(client.graph, street)
        new, still_postal = hits(reopened, street)
        assert postal == still_postal
        assert new == {"Altweg": old - moved, "Teststraße": old | moved, "Other": old}[street]
    assert "https://example.org/neighbour" in hits(reopened, "Altweg")[0]
    for change in report["changes"]:
        old, new = export.links(change)
        reopened.remove(new).add(old)
    assert isomorphic(reopened, client.graph)
    for path in (ttl, log):
        assert (await client.get(CREATE + "/" + path.name)).content == path.read_bytes()
    await client.post("/logout")
    for path in (ttl, log):
        assert (await client.get(CREATE + "/" + path.name)).status_code == 403
    assert (await client.post(PREVIEW)).status_code == 403
    assert (await client.post(CREATE, json=body)).status_code == 403


async def test_cancel_empty_and_changed_set(client):
    assert (await client.post(CREATE, json=await ticket(client))).status_code == 409
    await decide(client)
    body = await ticket(client)
    assert (await client.post(CREATE, json=body, headers={"Origin": "https://example.org"})).status_code == 403
    assert (await client.post(CREATE, json=dict(body, confirmed=False))).status_code == 204
    assert (await client.post(CREATE, json=body)).status_code == 409
    body = await ticket(client)
    await decide(client, "bakery")
    assert (await client.post(CREATE, json=body)).status_code == 409
    assert not web.EXPORTS.exists()


@pytest.mark.parametrize("problem", ["duplicate", "tamper", "rule", "source", "evidence", "expired", "verify", "collision"])
async def test_fail_closed(client, problem, tmp_path, monkeypatch):
    await decide(client)
    body = await ticket(client)
    record, = web.REVIEWS.glob("*/decision-*.json")
    path = tmp_path / "source.ttl"
    if problem == "duplicate":
        record.with_name("decision-000001.json").write_bytes(record.read_bytes())
    if problem == "tamper":
        record.write_text(record.read_text().replace("Synthetic tester", "Changed"))
    if problem == "rule":
        monkeypatch.setattr(review, "RULE", "expanded-next")
    if problem == "source":
        path.write_bytes(SOURCE + b"\n")
    if problem == "evidence":
        evidence, = web.OBSERVATIONS.glob("*.json")
        evidence.write_text(evidence.read_text().replace("01234", "99999"))
    if problem == "expired":
        monkeypatch.setattr(access, "monotonic", lambda: 10**12)
    if problem == "verify":
        monkeypatch.setattr(export, "isomorphic", lambda *args: False)
    if problem == "collision":
        stage = export.stage

        def collide(*args):
            report, files = stage(*args)
            (web.EXPORTS / list(files)[1]).write_bytes(b"existing")
            return report, files
        monkeypatch.setattr(export, "stage", collide)
    assert (await client.post(CREATE, json=body)).status_code in (403, 409)
    path.write_bytes(SOURCE)
    assert [p.read_bytes() for p in web.EXPORTS.glob("*")] == ([b"existing"] if problem == "collision" else [])


async def test_signout_during_verification(client, monkeypatch):
    await decide(client)
    body = await ticket(client)
    started, resume = Event(), Event()
    stage = export.stage

    def pause(*args):
        result = stage(*args)
        started.set()
        assert resume.wait(5)
        return result

    monkeypatch.setattr(export, "stage", pause)
    task = asyncio.create_task(client.post(CREATE, json=body))
    assert await asyncio.to_thread(started.wait, 5)
    await client.post("/logout")
    resume.set()
    assert (await task).status_code == 403
    assert not list(web.EXPORTS.iterdir())


async def test_duplicate_reading_and_history_integrity(client):
    await decide(client)
    path, = web.OBSERVATIONS.glob("*.json")
    observation = json.loads(path.read_bytes())
    assert (await client.post("/admin/observations", json=observation)).status_code == 200
    assert list(web.OBSERVATIONS.iterdir()) == [path]
    assert (await client.post(PREVIEW)).status_code == 200
    record, = web.REVIEWS.glob("*/decision-*.json")
    record.write_text(record.read_text().replace("Synthetic tester", "Changed"))
    selection = {k: observation[k] for k in ("venue", "checksum")}
    assert (await client.post("/admin/preview", json=selection)).status_code == 409


async def test_offline_export_of_automatic_evidence(client, monkeypatch):
    visits = []

    async def fictional_page(session, url, site):
        visits.append(str(url))
        return url, "<h1>Fictional Café</h1><address>Teststraße 4, 01234 Testdorf</address>"

    monkeypatch.setattr(web.website, "read_page", fictional_page)
    selection = dict(checksum=sha256(SOURCE).hexdigest(), venue="https://example.org/cafe")
    checked = await client.post("/check", json=dict(selection, request_id=1))
    assert checked.json()["status"] == "found"
    preview = await client.post("/admin/preview", json=selection)
    form = BeautifulSoup(preview.text, "html.parser").form
    body = dict(selection, action="approve", reviewer="Synthetic tester", confirmed=True,
                preview=form["data-preview"], proposal=form["data-proposal"],
                reason="Fictional ex:new uniquely matches Teststraße in ex:city.")
    assert (await client.post("/admin/decisions", json=body)).status_code == 201
    assert (await client.post(CREATE, json=await ticket(client))).status_code == 200
    assert visits == ["https://example.org/cafe"]
    report, = web.EXPORTS.glob("*.json")
    assert json.loads(report.read_bytes())["changes"][0]["evidence"][0]["method"] == "Visible text"
    report.write_text("changed after verification")
    assert (await client.get(CREATE + "/" + report.name)).status_code == 409
