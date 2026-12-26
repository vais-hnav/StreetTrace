"""Access checks use a synthetic graph and an ephemeral local password."""

from hashlib import sha256
from pathlib import Path
from secrets import token_urlsafe

import httpx
import pytest

from street_consistency import access
from street_consistency.web import create_app

TINY = Path(__file__).parent / "fixtures" / "tiny.ttl"
ORIGIN = "http://127.0.0.1:8000"
ACTION = "/admin/check-source"
pytestmark = pytest.mark.anyio


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.fixture
def password(monkeypatch):
    value = token_urlsafe() + " ä+&="
    monkeypatch.setenv("STREETTRACE_ADMIN_PASSWORD", value)
    return value


@pytest.fixture
async def client(tmp_path, password):
    source = tmp_path / "source.ttl"
    source.write_bytes(TINY.read_bytes())
    app = create_app(source)
    async with app.router.lifespan_context(app):
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url=ORIGIN, headers={"Origin": ORIGIN}
        ) as browser:
            yield browser


@pytest.mark.parametrize("configured", [None, ""])
async def test_user_only_without_password(monkeypatch, configured):
    if configured is None:
        monkeypatch.delenv("STREETTRACE_ADMIN_PASSWORD", raising=False)
    else:
        monkeypatch.setenv("STREETTRACE_ADMIN_PASSWORD", configured)
    app = create_app(TINY)
    async with app.router.lifespan_context(app):
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url=ORIGIN, headers={"Origin": ORIGIN}
        ) as browser:
            home = await browser.get("/")
            assert "/login" not in home.text and ACTION not in home.text
            assert (await browser.get("/login")).status_code == 303
            assert (await browser.post("/login", data={"password": ""})).status_code == 403
            assert (await browser.post(ACTION)).status_code == 403


async def test_credentials_and_mode_are_checked_by_the_server(client, password):
    home = await client.get("/?mode=admin")
    assert "/login" in home.text and ACTION not in home.text
    form = await client.get("/login")
    assert 'name="password"' in form.text and password not in form.text
    wrong = await client.post("/login", data={"password": "do-not-echo"})
    assert wrong.status_code == 401 and "Incorrect password" in wrong.text
    assert "do-not-echo" not in wrong.text
    assert access.COOKIE not in client.cookies
    assert (await client.post("/login", json={"password": password})).status_code == 415
    assert (await client.post("/login", data={"password": "a" * 8193})).status_code == 413
    client.cookies.set(access.COOKIE, "admin")
    assert (await client.post(ACTION, data={"role": "admin"})).status_code == 403


async def test_admin_can_check_but_never_reload_the_snapshot(client, password, tmp_path):
    source = tmp_path / "source.ttl"
    original = source.read_bytes()
    digest = sha256(original).hexdigest()
    login = await client.post("/login", data={"password": password})
    assert login.status_code == 303 and login.headers["location"] == "/"
    cookie = login.headers["set-cookie"].lower()
    assert "httponly" in cookie and "samesite=strict" in cookie
    assert str(access.SESSION_SECONDS) in cookie
    saved = client.cookies[access.COOKIE]
    assert password not in saved
    # Wait for the shared read just as the browser does on a slow launch.
    assert ACTION in (await client.get("/dataset")).text
    assert ACTION in (await client.get("/")).text
    ok = await client.post(ACTION, data={"path": "ignored.ttl"})
    assert "matches the loaded dataset" in ok.text
    assert source.read_bytes() == original
    source.write_bytes(original + b"\n")
    changed = await client.post(ACTION)
    assert "source file changed" in changed.text and digest in changed.text
    source.rename(tmp_path / "moved.ttl")
    missing = await client.post(ACTION)
    assert "source file is unavailable" in missing.text and digest in missing.text
    assert str(tmp_path) not in missing.text
    assert (await client.post("/logout")).status_code == 303
    assert access.COOKIE not in client.cookies
    client.cookies.set(access.COOKIE, saved)
    assert ACTION not in (await client.get("/")).text
    assert (await client.post(ACTION)).status_code == 403


async def test_expired_session_denied_even_if_client_keeps_cookie(client, password, monkeypatch):
    now = access.monotonic()
    monkeypatch.setattr(access, "monotonic", lambda: now)
    await client.post("/login", data={"password": password})
    now += access.SESSION_SECONDS - 35
    response = await client.post(ACTION)
    assert response.status_code == 200 and 'data-session-seconds="35"' in response.text
    now += 35
    denied = await client.post(ACTION)
    assert denied.status_code == 403 and "Sign in to Admin mode" in denied.text
    assert 'href="/"' in denied.text
    user = await client.get("/")
    assert ACTION not in user.text and "data-session-seconds" not in user.text


async def test_only_same_origin_forms_can_change_mode_or_act(client, password):
    form = {"password": password}
    foreign = {"Origin": "http://127.0.0.1:8001"}
    assert (await client.post("/login", data=form, headers=foreign)).status_code == 403
    assert (await client.post("/login", data=form)).status_code == 303
    assert (await client.post("/logout", headers=foreign)).status_code == 403
    assert (await client.post(ACTION, headers=foreign)).status_code == 403
    assert (await client.post(ACTION)).status_code == 200
    del client.headers["origin"]
    assert (await client.post(ACTION)).status_code == 403
    assert (await client.get("/", headers={"host": "foreign.example"})).status_code == 400


async def test_manual_observations_require_active_admin(client, password, tmp_path, monkeypatch):
    import json
    from street_consistency import web
    from street_consistency.dataset import load_dataset

    target = tmp_path / "private"
    monkeypatch.setattr(web, "OBSERVATIONS", target)
    data = load_dataset(tmp_path / "source.ttl")
    venue = (tmp_path / "cafe-a").as_uri()
    selection = dict(venue=venue, checksum=data.sha256)
    checked = await client.post("/check", json=dict(selection, request_id=1))
    assert checked.json()["status"] == "no_url"
    record = dict(selection, address="Birkenweg 4, 12345 Dorf", source="https://example.org/",
                  observed="2025-01-01", method="Manual")
    path = "/admin/observations"
    assert (await client.post(path, json=record)).status_code == 403
    assert not target.exists()
    await client.post("/login", data={"password": password})
    assert (await client.post(path, json=record, headers={"Origin": "https://example.org"})).status_code == 403
    assert (await client.post(path, json=dict(record, checksum="old"))).status_code == 409
    assert (await client.post(path, json=record)).status_code == 201
    saved, = target.iterdir()
    assert json.loads(saved.read_text()) == record
    await client.post("/logout")
    assert (await client.post(path, json=record)).status_code == 403
    assert data.sha256 == sha256(data.path.read_bytes()).hexdigest()
