"""Private, process-local admin sessions for the loopback server."""

import os
from math import ceil
from secrets import compare_digest, token_urlsafe
from time import monotonic
from urllib.parse import parse_qs

from fastapi import HTTPException, Request, Response

COOKIE = "streettrace_admin"
SESSION_SECONDS = 30 * 60
MAX_SESSIONS = 16


def require_local_origin(request: Request) -> None:
    # The browser sends Origin on form POSTs. Include the port in the comparison.
    if (
        not request.client
        or request.client.host not in ("127.0.0.1", "::1")
        or request.headers.getlist("origin") != [f"{request.url.scheme}://{request.url.netloc}"]
    ):
        raise HTTPException(403, "Use the form in this StreetTrace window.")


async def read_password(request: Request) -> bytes:
    """Read one bounded native form field, never credentials from the URL."""
    if request.headers.get("content-type", "").split(";")[0] != "application/x-www-form-urlencoded":
        raise HTTPException(415, "Use the sign-in form.")
    body = bytearray()
    async for chunk in request.stream():
        if len(body) + len(chunk) > 8192:
            raise HTTPException(413, "Sign-in form is too large.")
        body.extend(chunk)
    try:
        form = parse_qs(body.decode(), max_num_fields=1, errors="strict")
    except ValueError:
        raise HTTPException(400, "Invalid sign-in form.") from None
    return form.get("password", [""])[0].encode()


class AdminRequired(Exception):
    """The user needs to sign in before trying this action again."""


class AdminAccess:
    def __init__(self) -> None:
        self._password = os.environ.get("STREETTRACE_ADMIN_PASSWORD", "").encode()
        self._sessions: dict[str, float] = {}

    @property
    def enabled(self) -> bool:
        return bool(self._password)

    def seconds_left(self, request: Request) -> int:
        expiry = self._sessions.get(request.cookies.get(COOKIE, ""))
        return max(0, ceil(expiry - monotonic())) if expiry is not None else 0

    def require_admin(self, request: Request) -> None:
        if not self.seconds_left(request):
            raise AdminRequired

    def sign_in(self, request: Request, password: bytes, response: Response) -> bool:
        if not self.enabled or not compare_digest(self._password, password):
            return False
        # Rotate on every login. The earliest session also expires first.
        self._sessions.pop(request.cookies.get(COOKIE, ""), None)
        if len(self._sessions) >= MAX_SESSIONS:
            del self._sessions[next(iter(self._sessions))]
        token = token_urlsafe(32)
        self._sessions[token] = monotonic() + SESSION_SECONDS
        response.set_cookie(
            COOKIE, token, max_age=SESSION_SECONDS, httponly=True, samesite="strict",
            secure=request.url.scheme == "https",
        )
        return True

    def sign_out(self, request: Request, response: Response) -> None:
        self._sessions.pop(request.cookies.get(COOKIE, ""), None)
        response.delete_cookie(COOKIE, httponly=True, samesite="strict")
