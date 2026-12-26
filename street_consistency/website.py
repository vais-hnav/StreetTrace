"""One bounded read of a selected venue's public website. No ambient credentials."""
import asyncio
import ipaddress
import re
import socket
from datetime import datetime, timezone

import aiohttp
from yarl import URL

from .extract import assess, extract

LIMIT = 2 * 1024 * 1024
TIMEOUT = 10
CONTACT = re.compile("kontakt|contact|filial|anfragen|standort|location|impressum", re.I)


class Blocked(ValueError):
    pass


def public(address):
    ip = ipaddress.ip_address(address)
    if (not ip.is_global or ip.is_multicast or ip.is_reserved or
            getattr(ip, "ipv4_mapped", None) or getattr(ip, "sixtofour", None)):
        raise Blocked("Not a public destination.")


def checked_url(raw, site=None):
    url = URL(raw).with_fragment(None)
    host = url.raw_host
    if (url.scheme not in ("http", "https") or not host or url.raw_user is not None
            or url.port not in (80, 443) or "%" in host or "\\" in str(raw)):
        raise Blocked("Unsupported website address.")
    if site and host.removeprefix("www.") != site.removeprefix("www."):
        raise Blocked("Outside the listed site.")
    if ":" in host or re.fullmatch(r"[\d.]+", host):
        public(host)
    elif "." not in host or host.rstrip(".").endswith((".localhost", ".local", ".internal")):
        raise Blocked("Local hostname.")
    return url


def public_socket(info):
    # Check the numeric endpoint actually used by the connector, including after DNS changes.
    family, kind, proto, _, address = info
    public(address[0])
    return socket.socket(family, kind, proto)


async def read_page(session, url, site):
    for _ in range(4):
        url = checked_url(url, site)
        async with session.get(url, allow_redirects=False) as response:
            if response.status in (301, 302, 303, 307, 308):
                url = url.join(URL(response.headers["Location"]))
                continue
            if response.status in (401, 403, 429, 451):
                raise Blocked("Access denied.")
            response.raise_for_status()
            if (response.status != 200 or response.content_type not in ("text/html", "application/xhtml+xml")
                    or response.headers.get("Content-Encoding", "identity").lower() != "identity"):
                raise Blocked("Only uncompressed HTML is supported.")
            data = bytearray()
            async for block in response.content.iter_chunked(65536):
                if len(data) + len(block) > LIMIT:
                    raise Blocked("Page exceeds 2 MiB.")
                data.extend(block)
            return url, data.decode(response.charset or "utf-8", errors="replace")
    raise Blocked("Redirect limit reached.")


async def check(venue, choice=None):
    urls = sorted({str(v) for v in venue.websites if str(v).strip()})
    result = {"venue": str(venue.id), "checked": datetime.now(timezone.utc).isoformat(timespec="seconds"),
              "source": "", "method": "No extraction", "address": ""}
    if not urls:
        return dict(result, status="no_url", reason="No listed website.")
    if choice is None and len(urls) > 1:
        return dict(result, status="choose", reason="Choose the listed website for this branch.", choices=urls)
    if choice is not None and choice not in urls:
        return dict(result, status="blocked", reason="Choose a URL listed for this venue.")
    try:
        start = checked_url(choice or urls[0])
        result["source"] = str(start)
        async with asyncio.timeout(TIMEOUT), aiohttp.ClientSession(
            connector=aiohttp.TCPConnector(socket_factory=public_socket),
            cookie_jar=aiohttp.DummyCookieJar(), auto_decompress=False, trust_env=False,
            headers={"Accept-Encoding": "identity", "User-Agent": "StreetTrace/1.0"}
        ) as session:
            queue, seen, evidence = [start], set(), []
            for _ in range(3):
                if not queue:
                    break
                url = queue.pop(0)
                final, html = await read_page(session, url, start.raw_host)
                seen.update((url, final))
                result.update(source=str(final), method="JSON-LD and visible text")
                found, links = await asyncio.to_thread(extract, html, str(final))
                evidence.extend(found)
                for href, label in links:
                    if not CONTACT.search(label + " " + href):
                        continue
                    try:
                        target = checked_url(final.join(URL(href)), start.raw_host)
                    except (ValueError, UnicodeError):
                        continue
                    if target not in seen and target not in queue:
                        queue.append(target)
                    if len(queue) >= 2:
                        break
            return dict(result, **assess(venue, evidence))
    except (ValueError, LookupError, RecursionError):
        return dict(result, status="blocked", reason="Blocked or unsupported site, redirect or page.")
    except (TimeoutError, aiohttp.ClientError, OSError):
        return dict(result, status="unreachable", reason="Site did not respond or a page could not be read.")
