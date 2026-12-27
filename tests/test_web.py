import asyncio
from contextlib import asynccontextmanager
from hashlib import sha256
from pathlib import Path
from unittest.mock import patch

import httpx
import pytest

from street_consistency import __main__ as cli, web
from street_consistency.dataset import REFERENCE_SHA256

TINY = Path(__file__).parent / "fixtures" / "tiny.ttl"
pytestmark = pytest.mark.anyio


@pytest.fixture
def anyio_backend():
    return "asyncio"


@asynccontextmanager
async def client_for(path):
    app = web.create_app(path)
    async with app.router.lifespan_context(app):
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://127.0.0.1:8000"
        ) as client:
            yield client


async def test_page_and_concurrent_reads_share_one_snapshot(tmp_path):
    path = tmp_path / "café <b>.ttl"
    path.write_bytes(TINY.read_bytes())
    with patch.object(web, "load_dataset", wraps=web.load_dataset) as load:
        async with client_for(path) as client:
            home = await client.get("/")
            assert home.status_code == 200
            assert "StreetTrace" in home.text
            first, second = await asyncio.gather(client.get("/dataset"), client.get("/dataset"))
            assert first.status_code == second.status_code == 200
            assert first.text == second.text
            assert "café &lt;b&gt;.ttl" in first.text
            assert str(tmp_path) not in first.text
            assert sha256(TINY.read_bytes()).hexdigest() in first.text
            for label, count in (("venues", 2), ("streets", 1), ("triples", 7)):
                assert f'id="{label}">{count}</dd>' in first.text
            for sample in (REFERENCE_SHA256, "2,604", "138,218", "SAM Urban Baker"):
                assert sample not in first.text
            await client.post("/retry")
            assert (await client.get("/dataset")).text == first.text
        load.assert_called_once()


async def test_missing_file_can_be_restored_and_retried(tmp_path):
    path = tmp_path / "restore.ttl"
    async with client_for(path) as client:
        missing = await client.get("/dataset")
        assert missing.status_code == 200
        assert "File not found" in missing.text
        assert "--data" in missing.text
        assert "/retry" in missing.text
        path.write_bytes(TINY.read_bytes())
        retry = await client.post("/retry")
        assert retry.status_code == 303
        assert httpx.URL(retry.headers["location"]).path == "/"
        restored = await client.get("/dataset")
        assert sha256(TINY.read_bytes()).hexdigest() in restored.text
        assert "File not found" not in restored.text


async def test_invalid_file_hides_partial_results_and_raw_input(tmp_path):
    path = tmp_path / "broken.ttl"
    path.write_bytes(TINY.read_bytes() + b"<do-not-echo> a .")
    async with client_for(path) as client:
        broken = await client.get("/dataset")
        assert broken.status_code == 200
        assert "Invalid Turtle" in broken.text
        assert "do-not-echo" not in broken.text
        assert str(tmp_path) not in broken.text
        for label in ("venues", "streets", "triples"):
            assert f'id="{label}"' not in broken.text


def test_launcher_uses_selected_file_and_loopback(capsys):
    with (
        patch("sys.argv", ["street_consistency", "--data", str(TINY)]),
        patch.object(cli, "create_app") as create_app,
        patch.object(cli.uvicorn, "run") as run,
    ):
        cli.main()
    create_app.assert_called_once_with(TINY, None)
    run.assert_called_once_with(create_app.return_value, host="127.0.0.1", port=8000)
    assert "http://127.0.0.1:8000/" in capsys.readouterr().out


async def test_lookup_html_groups_branches_and_escapes_values():
    async with client_for(TINY.with_name("venues.ttl")) as client:
        assert "/venues" in (await client.get("/dataset")).text
        results = await client.get("/lookup", params={"q": "Café", "town": "Altdorf"})
        assert "1 venue" in results.text
        assert "https://example.org/p1" in results.text
        assert "Example Lane 7" in results.text
        assert "https://example.org/cafe" in results.text
        assert 'href="https://example.org' not in results.text
        escaped = await client.get("/lookup", params={"q": "Tea"})
        assert "&lt;b&gt;Tea&lt;/b&gt;" in escaped.text


async def test_scan_and_audit():
    async with client_for(TINY.with_name("venues.ttl")) as client:
        for path in ["/directory", "/street?street=Beispielstraße&town=Altdorf&group=both"]:
            page = await client.get(path)
            assert "Beispielstraße 5" in page.text
        audit = (await client.get("/audit.json?method=expanded&status=ambiguous")).json()
        assert len(audit) == 1
        assert audit[0]["rule"] == "expanded"
        assert audit[0]["addresses"][0]["postal"] == ["Beispielstraße 5"]
        assert "websites" not in audit[0]


async def test_local_osm_is_reference_only(tmp_path):
    import json
    path = tmp_path / "area.json"
    item = dict(type="node", id=42, tags={"name": "Fictional Café", "addr:postcode": "01234",
                "addr:city": "Testdorf", "addr:street": "<Hill>", "addr:housenumber": "4"})
    for items, expected in [([item], True), ([item, dict(item, id=43)], False),
                            ([dict(item, tags={**item["tags"], "addr:housenumber": "5"})], False)]:
        path.write_text(json.dumps({"elements": items}))
        app = web.create_app(TINY.with_name("review.ttl"), path)
        async with app.router.lifespan_context(app):
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),
                                          base_url="http://127.0.0.1:8000") as client:
                html = (await client.get("/lookup")).text
                assert ("&lt;Hill&gt; 4" in html) == expected
                assert "OpenStreetMap" in html and "Pending" in html
                assert "Hill" not in (await client.get("/audit.json")).text
