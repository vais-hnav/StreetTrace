"""Read-only OSM evidence. Neither source can authorize a graph change."""
import asyncio
import json
import math
import re
import time
from collections import defaultdict
from datetime import datetime, timezone

import aiohttp
from rdflib import Namespace

from .comparison import Method, compare, street_name
from .extract import GENERIC, number
from .venues import key
from .website import public_socket

GEO = Namespace("http://www.opengis.net/ont/geosparql#")
ENDPOINT = "https://overpass-api.de/api/interpreter"
POINT = re.compile(r"POINT\s*\(\s*(-?\d+(?:\.\d+)?)\s+(-?\d+(?:\.\d+)?)\s*\)", re.I)
TYPES = ("node", "way", "relation")


def coordinates(graph, venue):
    shapes = list(graph.objects(venue.id, GEO.hasGeometry))
    if len(shapes) != 1:
        return None
    values = list(graph.objects(shapes[0], GEO.asWKT))
    if len(values) != 1 or not (point := POINT.fullmatch(str(values[0]).strip())):
        return None
    lon, lat = map(float, point.groups())
    if -90 <= lat <= 90 and -180 <= lon <= 180:
        return lat, lon
    return None


def agreement(venue, street):
    result = compare(venue, Method.EXPANDED)
    target = street_name(street, Method.EXPANDED)

    def relation(names):
        if len(names) != 1:
            return "unknown"
        return "matches" if target in names else "differs"

    return f"Postal street {relation(result.postal)}. Linked street {relation(result.linked)}."


def evidence(venue, tags, ref):
    street = tags["addr:street"].strip()
    line = f'{street} {tags["addr:housenumber"].strip()}'
    place = " ".join(tags.get(k, "").strip() for k in ("addr:postcode", "addr:city")).strip()
    return dict(status="found", address=", ".join(filter(None, (line, place))),
                source="https://www.openstreetmap.org/" + ref, ref=ref,
                reason=agreement(venue, street))


def reference(item):
    if (not isinstance(item, dict) or item.get("type") not in TYPES
            or type(item.get("id")) is not int or item["id"] <= 0):
        return None
    return f'{item["type"]}/{item["id"]}'


def load_osm(path):
    index = defaultdict(set)
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or not isinstance(data.get("elements"), list):
        raise ValueError("Expected an Overpass JSON file with an elements array.")
    for item in data["elements"]:
        if not (ref := reference(item)):
            continue
        tags = item.get("tags")
        if not isinstance(tags, dict):
            continue
        fields = [tags.get(k) for k in ("name", "addr:postcode", "addr:city", "addr:street", "addr:housenumber")]
        if not all(isinstance(v, str) and v.strip() for v in fields):
            continue
        name, code, city, street, house = fields
        index[key(name), key(code), key(city), key(house).replace(" ", "")].add((street, house, code, city, ref))
    return index


def lookup(index, venue):
    if len(venue.addresses) != 1:
        return None
    address, = venue.addresses
    if any(len(part) != 1 for part in (address.postal, address.postcodes, address.towns)):
        return None
    matches = set()
    for name in venue.names:
        branch = key(name), key(address.postcodes[0]), key(address.towns[0]), number(address.postal[0])
        matches.update(index.get(branch, ()))
    if len(matches) == 1:
        street, house, code, city, ref = matches.pop()
        return evidence(venue, {"addr:street": street, "addr:housenumber": house,
                                "addr:postcode": code, "addr:city": city}, ref)
    return None


def distance(point, item):
    center = item.get("center", item)
    if not isinstance(center, dict):
        return math.inf
    lat, lon = center.get("lat"), center.get("lon")
    if not all(type(v) in (float, int) and -180 <= v <= 180 for v in (lat, lon)):
        return math.inf
    # Short distances only. Compare locally to the unrounded graph point.
    return 111_200 * math.hypot(lat - point[0], (lon - point[1]) * math.cos(math.radians(point[0])))


def same_name(venue, name):
    def distinctive(value):
        return [word for word in re.findall(r"\w+", key(value)) if word not in GENERIC]

    words = distinctive(name)
    return bool(words) and any(distinctive(n) == words for n in venue.names)


def assess(venue, point, items):
    if len(items) >= 201:
        return dict(status="ambiguous", reason="Too many nearby objects to check reliably.")
    address, = venue.addresses
    code, town = key(address.postcodes[0]), key(address.towns[0])
    house = number(address.postal[0])
    matches = {}
    for item in items:
        ref = reference(item)
        if not ref or distance(point, item) > 100:
            continue
        tags = item.get("tags")
        if not isinstance(tags, dict) or not all(isinstance(v, str) for v in tags.values()):
            continue
        if not same_name(venue, tags.get("name", "")):
            continue
        if (key(tags.get("addr:postcode", code)) != code or key(tags.get("addr:city", town)) != town
                or key(tags.get("addr:housenumber", house)).replace(" ", "") != house):
            continue
        matches[ref] = tags
    if not matches:
        return dict(status="no_match", reason="No nearby OSM object matched the venue and branch.")
    if len(matches) != 1:
        return dict(status="ambiguous", reason="Several nearby objects could be this venue.")
    ref, tags = matches.popitem()
    if not all(tags.get(k, "").strip() for k in ("addr:street", "addr:housenumber")):
        return dict(status="incomplete", ref=ref, source="https://www.openstreetmap.org/" + ref,
                    reason="The nearby named object lacks a street or house number.")
    result = evidence(venue, tags, ref)
    if not all(tags.get(k, "").strip() for k in ("addr:postcode", "addr:city")):
        result["reason"] += " OSM omits the town or postcode."
    return result


async def nearby(point):
    # No venue name, address, input query or precise point leaves the server.
    query = f"[out:json][timeout:7];nwr(around:180,{point[0]:.3f},{point[1]:.3f})[name];out center 201;"
    headers = {"User-Agent": "StreetTrace/1.0 (https://github.com/vais-hnav/StreetTrace)",
               "Accept-Encoding": "identity"}
    async with aiohttp.ClientSession(headers=headers, trust_env=False, auto_decompress=False,
                                     connector=aiohttp.TCPConnector(socket_factory=public_socket),
                                     timeout=aiohttp.ClientTimeout(total=10)) as session:
        async with session.get(ENDPOINT, params={"data": query}, allow_redirects=False) as response:
            if response.status != 200:
                raise ValueError("Overpass unavailable")
            body = bytearray()
            async for chunk in response.content.iter_chunked(65536):
                if len(body) + len(chunk) > 1024 * 1024:
                    raise ValueError("Overpass response too large")
                body.extend(chunk)
    data = json.loads(body)
    if not isinstance(data, dict) or "remark" in data or not isinstance(data.get("elements"), list):
        raise ValueError("Incomplete Overpass response")
    return data["elements"]


class LiveOSM:
    """One bounded lookup at a time per app. Cache only the assessed result."""
    def __init__(self):
        self.cache = {}
        self.lock = asyncio.Lock()
        self.next_request = 0

    async def check(self, graph, venue):
        point = coordinates(graph, venue)
        if point is None:
            return dict(status="missing", reason="No single usable map point in the graph.")
        if len(venue.addresses) != 1 or not venue.names:
            return dict(status="missing", reason="A venue name and one postal record are required.")
        address, = venue.addresses
        if (any(len(v) != 1 or not key(v[0]) for v in (address.postcodes, address.towns, address.postal))
                or not number(address.postal[0])):
            return dict(status="missing", reason="Cannot distinguish the branch without a town, postcode and house number.")
        now = time.monotonic()
        if venue.id in self.cache:
            expiry, result = self.cache[venue.id]
            if expiry > now:
                return dict(result, cached=True)
        if self.lock.locked() or self.next_request > now:
            return dict(status="busy", reason="Map check busy. Retry shortly.")
        async with self.lock:
            self.next_request = now + 1
            checked = datetime.now(timezone.utc).isoformat(timespec="seconds")
            try:
                items = await nearby(point)
            except (aiohttp.ClientError, OSError, ValueError, RecursionError):
                return dict(status="unavailable", checked=checked, reason="OpenStreetMap could not be reached or returned incomplete data.")
            result = dict(assess(venue, point, items), checked=checked)
            if len(self.cache) >= 256:
                self.cache.pop(next(iter(self.cache)))
            self.cache[venue.id] = (now + 3600, result)
            return result
