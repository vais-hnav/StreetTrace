"""Serve a single snapshot to all tabs, including while RDFLib is parsing it."""

import asyncio
import json
from datetime import date
from uuid import uuid4

from pydantic import Field, HttpUrl, ConfigDict
from collections import Counter
from contextlib import asynccontextmanager
from hashlib import file_digest
from pathlib import Path

from fastapi import HTTPException, APIRouter, Depends, FastAPI, Query, Request
from fastapi.responses import Response, HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.middleware.trustedhost import TrustedHostMiddleware

from . import website, exports_web
from .review import Selection, Decision, review
from .access import COOKIE, AdminAccess, AdminRequired, read_password, require_local_origin
from .comparison import LABELS, Method, compare
from . import osm
from .dataset import DEFAULT_DATA, Dataset, DatasetError, load_dataset
from .candidate import inspect_link
from .venues import Directory
from .scan import GROUPS, audit, scan

PACKAGE = Path(__file__).resolve().parent
templates = Jinja2Templates(directory=PACKAGE / "templates")


OBSERVATIONS = PACKAGE.parent / "outputs" / "observations"
REVIEWS = PACKAGE.parent / "outputs" / "reviews"
EXPORTS = PACKAGE.parent / "outputs" / "exports"


class Check(Selection):
    request_id: int
    choice: str | None = None


class Observation(Selection):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    address: str = Field(min_length=1, max_length=500)
    source: HttpUrl
    observed: date
    method: str = Field(min_length=1, max_length=100)


SOURCE_OK = "The source file matches the loaded dataset."


def check_source(path: Path, dataset: Dataset) -> str:
    """Compare the configured file with the snapshot without replacing the graph."""
    try:
        source = path.expanduser().resolve(strict=True)
        if source != dataset.path or not source.is_file():
            return "The source path changed. Restart StreetTrace to load the new file."
        with source.open("rb") as stream:
            digest = file_digest(stream, "sha256").hexdigest()
    except (OSError, RuntimeError):
        return "The source file is unavailable. Check the file and try again."
    if digest != dataset.sha256:
        return "The source file changed. Restart StreetTrace to load the new file."
    return SOURCE_OK


def create_app(data: Path = DEFAULT_DATA, osm_path: Path | None = None) -> FastAPI:
    osm_index = osm.load_osm(osm_path) if osm_path else None
    live_osm = osm.LiveOSM()

    async def read_file() -> Dataset | str:
        try:
            return await asyncio.to_thread(load_dataset, data)
        except DatasetError as error:
            return str(error)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.snapshot = asyncio.create_task(read_file())
        app.state.directory = None
        yield
        await app.state.snapshot

    app = FastAPI(lifespan=lifespan, openapi_url=None)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost"])
    app.mount("/static", StaticFiles(directory=PACKAGE / "static"), name="static")
    access = AdminAccess()
    automatic = {}
    checking = Counter()

    def render(
        request: Request, template: str, result: Dataset | str | None = None,
        *, status_code: int = 200, source_check: str | None = None, **extra,
    ):
        seconds_left = access.seconds_left(request)
        return templates.TemplateResponse(
            request=request,
            name=template,
            status_code=status_code,
            context={
                "filename": data.name,
                "dataset": result if isinstance(result, Dataset) else None,
                "error": result if isinstance(result, str) else None,
                "admin_enabled": access.enabled,
                "is_admin": seconds_left > 0,
                "admin_seconds_left": seconds_left,
                "source_check": source_check,
                **extra,
            },
            headers={
                "Cache-Control": "no-store",
                "Content-Security-Policy": "default-src 'self'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'",
            },
        )

    @app.get("/", response_class=HTMLResponse)
    async def overview(request: Request):
        task = app.state.snapshot
        return render(request, "index.html", task.result() if task.done() else None)

    @app.get("/dataset", response_class=HTMLResponse)
    async def dataset(request: Request):
        # A tab closing mid-load must not cancel the shared parse.
        result = await asyncio.shield(app.state.snapshot)
        return render(request, "dataset.html", result)

    @app.get("/venues", response_class=HTMLResponse)
    async def venue_page(request: Request):
        return render(request, "venues.html", labels=LABELS, live_osm=osm_index is None)

    async def get_directory():
        snapshot = await asyncio.shield(app.state.snapshot)
        if isinstance(snapshot, str):
            return snapshot
        if app.state.directory is None:
            app.state.directory = asyncio.create_task(asyncio.to_thread(Directory, snapshot.graph))
        return await asyncio.shield(app.state.directory)

    @app.get("/street")
    @app.get("/directory")
    @app.get("/audit.json")
    async def browse(request: Request, method: Method = Method.EXPANDED, town: str = "",
                     street: str = "", q: str = "", group: str = "", status: str = "",
                     page: int = Query(1, ge=1)):
        directory = await get_directory()
        if isinstance(directory, str):
            return render(request, "index.html", directory)
        is_street = request.url.path == "/street"
        ready = not is_street or bool(town.strip() and street.strip())
        rows, counts, groups = scan(directory, method, town, street if is_street else None,
                                    group if is_street else "", status, "" if is_street else q)
        if request.url.path == "/audit.json":
            return Response(json.dumps(audit(rows, method), ensure_ascii=False),
                            media_type="application/json", headers={
                                "Content-Disposition": "attachment; filename=streettrace-audit.json",
                                "Cache-Control": "no-store"})
        size = 25
        start = (min(page, max(1, (len(rows)+size-1)//size))-1)*size
        return render(request, "browse.html", rows=rows[start:start+size], total=len(rows),
                      start=start, size=size, labels=LABELS, method=method, status=status,
                      counts=counts, groups=groups, group=group, titles=GROUPS, ready=ready,
                      town=town, street=street, q=q, is_street=is_street,
                      link=request.url.include_query_params)

    @app.get("/lookup", response_class=HTMLResponse)
    async def lookup(request: Request, q: str = "", town: str = "", selected: str = "",
                     limit: int = Query(40, ge=1), method: Method = Method.EXPANDED,
                     status: str = "all"):
        directory = await get_directory()
        if isinstance(directory, str):
            return render(request, "dataset.html", directory)
        matches = directory.search(q, town)
        statuses = {v.id: compare(v, method).status for v in matches}
        counts = Counter(statuses.values())
        counts["all"] = len(matches)
        if status != "all":
            matches = [v for v in matches if statuses[v.id] == status]
        shown = matches[:limit]
        current = next((v for v in shown if str(v.id) == selected), shown[0] if shown else None)
        comparisons = {rule: compare(current, rule) for rule in Method} if current else {}
        return render(request, "matches.html", matches=shown, total=len(matches),
                      checksum=app.state.snapshot.result().sha256, current=current, labels=LABELS, method=method, comparisons=comparisons,
                      proposal=inspect_link(directory, current) if current else None,
                      osm_enabled=osm_index is not None,
                      osm_match=osm.lookup(osm_index, current) if osm_index is not None and current else None,
                      statuses=statuses, counts=counts)

    @app.post("/retry")
    async def retry():
        # The browser can retry a failed load, never select a path or replace a loaded graph.
        task = app.state.snapshot
        if task.done() and isinstance(task.result(), str):
            app.state.snapshot = asyncio.create_task(read_file())
        return RedirectResponse("/", status_code=303)

    @app.exception_handler(AdminRequired)
    async def need_login(request: Request, error: AdminRequired):
        message = (
            "Sign in to Admin mode and try the action again."
            if access.enabled else "Admin mode is unavailable on this server."
        )
        return render(request, "login.html", message, status_code=403)

    @app.get("/login", response_class=HTMLResponse)
    async def login_form(request: Request):
        if not access.enabled or access.seconds_left(request):
            return RedirectResponse("/", status_code=303)
        return render(request, "login.html")

    @app.post("/login", dependencies=[Depends(require_local_origin)])
    async def login(request: Request):
        if not access.enabled:
            raise AdminRequired
        response = RedirectResponse("/", status_code=303)
        if access.sign_in(request, await read_password(request), response):
            return response
        return render(request, "login.html", "Incorrect password. Try again.", status_code=401)

    @app.post("/logout", dependencies=[Depends(require_local_origin)])
    async def logout(request: Request):
        response = RedirectResponse("/?signed_out=1", status_code=303)
        access.sign_out(request, response)
        return response

    admin = APIRouter(
        prefix="/admin", dependencies=[Depends(require_local_origin), Depends(access.require_admin)]
    )

    @admin.post("/check-source", response_class=HTMLResponse)
    async def verify_source(request: Request):
        result = await asyncio.shield(app.state.snapshot)
        if isinstance(result, str):
            return render(request, "index.html", result)
        message = await asyncio.to_thread(check_source, data, result)
        return render(request, "index.html", result, source_check=message)

    async def resolve(selection: Selection):
        directory = await get_directory()
        if isinstance(directory, str) or selection.checksum != app.state.snapshot.result().sha256:
            raise HTTPException(409, "Reload the current dataset.")
        venue = next((v for v in directory.venues if str(v.id) == selection.venue), None)
        if venue is None:
            raise HTTPException(404, "Unknown venue")
        return venue

    @app.post("/osm/check", dependencies=[Depends(require_local_origin)])
    async def check_map(selection: Selection):
        venue = await resolve(selection)
        if osm_index is not None:
            raise HTTPException(409, "This server uses a local OpenStreetMap extract.")
        result = await live_osm.check(app.state.snapshot.result().graph, venue)
        return dict(result, venue=str(venue.id))

    @app.post("/check", dependencies=[Depends(require_local_origin)])
    async def check_site(request: Request, selection: Check):
        venue = await resolve(selection)
        private = access.seconds_left(request) > 0
        if private:
            checking[venue.id] += 1
        try:
            result = await website.check(venue, selection.choice)
            if private and access.seconds_left(request) and result["status"] in (
                    "found", "conflict", "ambiguous", "unconfirmed"):
                previous = automatic.get(venue.id, {})
                if previous.get("status") != "conflict" and previous.get("postal_match") != "differs":
                    automatic[venue.id] = result
        finally:
            if private:
                checking[venue.id] -= 1
        return dict(result, request_id=selection.request_id)

    @admin.post("/observations", status_code=201)
    async def record(request: Request, observation: Observation):
        await resolve(observation)
        if observation.observed > date.today() or observation.source.username or observation.source.password:
            raise HTTPException(422, "Check the date and source URL.")
        access.require_admin(request)
        try:
            OBSERVATIONS.mkdir(parents=True, exist_ok=True, mode=0o700)
            for path in OBSERVATIONS.glob("*.json"):
                if json.loads(path.read_bytes()) == observation.model_dump(mode="json"):
                    return Response(status_code=200)
            with (OBSERVATIONS / f"{uuid4()}.json").open("x", encoding="utf-8") as file:
                file.write(observation.model_dump_json())
        except (ValueError, OSError):
            raise HTTPException(500, "Could not save observation.") from None
        return {"saved": True}

    async def review_context(request, selection):
        venue = await resolve(selection)
        snapshot = app.state.snapshot.result()
        directory = await get_directory()
        if isinstance(selection, Decision):
            # Rebuild from the loaded graph, independently of the lookup cache.
            directory = await asyncio.to_thread(Directory, snapshot.graph)
            fresh = next((v for v in directory.venues if v.id == venue.id), None)
            if fresh != venue:
                raise HTTPException(409, "Venue or current link changed. Reload the dataset.")
        message = await asyncio.to_thread(check_source, data, snapshot)
        if message != SOURCE_OK:
            raise HTTPException(409, message)
        access.require_admin(request)
        if checking[venue.id]:
            raise HTTPException(409, "Wait for the website check to finish.")
        try:
            context = review(directory, venue, selection, request.cookies[COOKIE],
                             REVIEWS, OBSERVATIONS, automatic.get(venue.id))
        except FileExistsError:
            raise HTTPException(409, "Review changed. Open a new preview.") from None
        except (OSError, ValueError, KeyError, TypeError):
            raise HTTPException(500, "Check the private review files and permissions.") from None
        return dict(context, venue=venue)

    @admin.post("/preview")
    async def preview(request: Request, selection: Selection):
        context = await review_context(request, selection)
        return render(request, "review.html", **context)

    @admin.post("/decisions", status_code=201)
    async def decide(request: Request, decision: Decision):
        await review_context(request, decision)
        return Response(status_code=201, headers={"Cache-Control": "no-store"})

    exports_web.install(app, admin, access, render, get_directory,
                        lambda snapshot: check_source(data, snapshot) == SOURCE_OK,
                        lambda: (REVIEWS, OBSERVATIONS, EXPORTS), automatic, checking)
    app.include_router(admin)
    return app
