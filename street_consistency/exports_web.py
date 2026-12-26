"""Private, single-use confirmation and verified downloads for this server run."""
import asyncio
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

from fastapi import Depends, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict, StrictBool

from . import export
from .access import COOKIE, AdminRequired
from .venues import Directory


class Confirmation(BaseModel):
    model_config = ConfigDict(extra="forbid")
    ticket: str
    confirmed: StrictBool


def install(app, admin, access, render, directory, source_check, paths, automatic, checking):
    tickets = {}
    downloads = {}

    async def current(request, rebuild=False):
        cached = await directory()
        export.require(isinstance(cached, Directory), "Reload the dataset.")
        snapshot = app.state.snapshot.result()
        index = await asyncio.to_thread(Directory, snapshot.graph) if rebuild else cached
        reviews, observations, _ = paths()
        export.require(await asyncio.to_thread(source_check, snapshot), "Source changed or unavailable. Restart and review.")
        try:
            result = export.batch(snapshot, index, reviews, observations, automatic)
        except (ValueError, KeyError, TypeError, OSError, AttributeError):
            raise HTTPException(409, "Invalid decision or evidence file. Check the private records.") from None
        export.require(not any(checking.values()), "Wait for website checks to finish.")
        access.require_admin(request)
        return snapshot, result

    @admin.post("/exports/preview")
    async def preview(request: Request):
        _, result = await current(request)
        token = uuid4().hex
        tickets[request.cookies[COOKIE]] = (token, result)
        return render(request, "export.html", batch=result, ticket=token)

    @admin.post("/exports")
    async def create(request: Request, confirmation: Confirmation):
        pending = tickets.pop(request.cookies[COOKIE], None)
        export.require(pending and pending[0] == confirmation.ticket, "Expired preview. Review the set again.")
        if not confirmation.confirmed:
            return Response(status_code=204)
        snapshot, result = await current(request, rebuild=True)
        export.require(result == pending[1] and result["changes"], "Empty or changed approval set. Preview again.")
        root = paths()[2]
        try:
            root.mkdir(mode=0o700, parents=True, exist_ok=True)
            export.require(not root.is_symlink(), "Invalid export directory.")
            with TemporaryDirectory(dir=root) as work:
                temp = Path(work)
                report, files = await asyncio.to_thread(export.stage, snapshot, result, temp)
                _, final = await current(request)
                export.require(result == final, "Review records changed during verification.")
                access.require_admin(request)
                export.publish(temp, files)
        except FileExistsError:
            raise HTTPException(409, "Version already exists. Nothing was overwritten.") from None
        except (HTTPException, AdminRequired):
            raise
        except Exception:
            raise HTTPException(500, "Could not write or verify the copy. Check local storage.") from None
        downloads.update(files)
        return render(request, "export.html", batch=result, report=report, files=files)

    @app.get("/admin/exports/{name}", dependencies=[Depends(access.require_admin)])
    async def download(request: Request, name: str):
        if name not in downloads:
            raise HTTPException(404)
        path = paths()[2] / name
        try:
            data = await asyncio.to_thread(path.read_bytes)
        except OSError:
            raise HTTPException(404) from None
        export.require(sha256(data).hexdigest() == downloads[name], "File changed since verification.")
        access.require_admin(request)
        return Response(data, media_type="application/octet-stream", headers={
            "Content-Disposition": f'attachment; filename="{name}"', "Cache-Control": "no-store"})
