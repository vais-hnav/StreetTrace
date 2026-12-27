"""One ordered set of public comparison rows for the browser and JSON audit."""

from collections import Counter
from dataclasses import asdict

from .comparison import LABELS, Method, compare, membership
from .venues import Directory, key

GROUPS = {"both": "Both", "postal_only": "Postal only", "linked_only": "Linked only", "neither": "Neither"}


def scan(directory: Directory, method: Method, town="", street=None, group="", status="", q=""):
    venues = directory.search(q, town) if street is None else [
        v for v in directory.venues if any(key(t) == key(town) for a in v.addresses for t in a.towns)
    ]
    groups = membership(venues, town, street, method) if street is not None else {}
    selected = groups.get(group) if group in GROUPS else None
    rows = [(v, compare(v, method)) for v in venues if selected is None or str(v.id) in selected]
    counts = Counter(result.status for _, result in rows)
    if status in LABELS:
        rows = [row for row in rows if row[1].status == status]
    return rows, counts, groups


def audit(rows, method):
    return [
        dict(venue=str(v.id), names=v.names, cities=v.cities,
             addresses=[asdict(a) for a in v.addresses], streets=[asdict(s) for s in v.streets],
             rule=method.value, version=2 if method == Method.EXPANDED else 1, **asdict(result))
        for v, result in rows
    ]
