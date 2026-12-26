"""Keep a business name and a complete address together. Never dereference JSON-LD."""
import json
import re
from dataclasses import dataclass

from bs4 import BeautifulSoup

from .comparison import Method, compare, postal_name
from .venues import key


@dataclass(frozen=True)
class Evidence:
    business: str
    street: str
    postcode: str
    town: str
    source: str
    method: str
    uncertain: bool


def structured(obj, owner="", depth=0):
    if depth > 25:
        return
    if isinstance(obj, list):
        for item in obj:
            yield from structured(item, owner, depth+1)
    if isinstance(obj, dict):
        if isinstance(obj.get("name"), str):
            owner = obj["name"]
        fields = [obj.get(k) for k in ("streetAddress", "postalCode", "addressLocality")]
        if all(isinstance(v, str) and v.strip() for v in fields):
            yield owner, *fields
        for k, item in obj.items():
            if k != "@context":
                yield from structured(item, owner if k == "address" else "", depth+1)


LINE = re.compile(r"(?:^|[\n,])\s*([^\n,]{2,90}?\s+\d+\s?[a-zA-Z]?)\s*[,\n ]+\s*(?:D-)?(\d{5})\s+([^\n,|]{2,70})")
CAUTION = re.compile(r"impressum|headquarters|hauptsitz|firmensitz|branchenbuch|directory|zentrale", re.I)


def extract(html, source):
    soup = BeautifulSoup(html, "html.parser")
    title = soup.title.get_text(" ", strip=True) if soup.title else ""
    uncertain = bool(CAUTION.search(title + " " + source))
    found = []
    for script in soup.select('script[type="application/ld+json"]'):
        try:
            for name, street, code, town in structured(json.loads(script.get_text())):
                found.append(Evidence(name or title, street, code, town, source, "JSON-LD",
                                      uncertain or bool(CAUTION.search(name))))
        except (ValueError, RecursionError):
            continue
    for node in soup.select('script,style,template,noscript,[hidden],[aria-hidden=true],[style*="display:none"],[style*="display: none"]'):
        node.decompose()
    for block in soup.select("address,p,li,div,section,footer"):
        if block.find(["p", "address", "li", "div", "section"]):
            continue
        text = block.get_text("\n", strip=True)
        if len(text) > 1200:
            continue
        heading = block.find_previous(["h1", "h2", "h3", "h4"])
        name = heading.get_text(" ", strip=True) if heading else ""
        for match in LINE.finditer(text):
            prefix = text[:match.start()].strip().split("\n")[-1]
            business = " ".join(filter(None, (name, prefix))) or title
            found.append(Evidence(business, *match.groups(), source, "Visible text",
                                  uncertain or bool(CAUTION.search(business))))
    return found, [(a["href"], a.get_text(" ", strip=True)) for a in soup.select("a[href]")]


def identity(value):
    return set(re.findall(r"\w{3,}", key(value))) - {"hotel", "restaurant", "café", "cafe", "und", "gmbh"}


def number(value):
    match = re.search(r"\s(\d+\s?[a-z]?)$", key(value))
    return match[1].replace(" ", "") if match else ""


def assess(venue, evidence):
    if not evidence:
        return dict(status="no_address", reason="No complete address found on the pages checked.")
    branch = {(key(t), key(c)) for a in venue.addresses for t in a.towns for c in a.postcodes}
    relevant = [e for e in evidence if (key(e.town), key(e.postcode)) in branch
                and any(identity(n) and identity(n) <= identity(e.business) for n in venue.names)]
    unknown = dict(status="ambiguous", reason="Could not identify the branch from business name, town and postcode.")
    if len(venue.addresses) != 1 or len(branch) != 1 or not relevant:
        return dict(unknown, source=evidence[0].source, method=evidence[0].method)
    groups = {(postal_name(e.street, Method.EXPANDED), number(e.street)) for e in relevant}
    if len(groups) > 1:
        return dict(status="conflict", reason="Conflicting branch addresses. Check the sources manually.",
                    source=relevant[0].source, other_sources=sorted({e.source for e in relevant} - {relevant[0].source}))
    e = next((item for item in relevant if not item.uncertain), None)
    if e is None:
        return dict(status="unconfirmed", source=relevant[0].source, method=relevant[0].method,
                    reason="Directory, headquarters or legal notice only. Branch unconfirmed.")
    name, house = groups.pop()
    numbers = {number(p) for a in venue.addresses for p in a.postal}
    if not name or not house or numbers != {house} or any(
        not postal_name(p, Method.EXPANDED) for a in venue.addresses for p in a.postal
    ):
        return dict(unknown, source=e.source, method=e.method,
                    reason="House number is missing, unclear or conflicts with the postal record.")
    comparison = compare(venue, Method.EXPANDED)
    def relation(values):
        if len(values) != 1:
            return "unknown"
        return "matches" if name in values else "differs"
    return dict(status="found", postal_match=relation(comparison.postal), linked_match=relation(comparison.linked), source=e.source, method=e.method,
                address=f"{e.street}, {e.postcode} {e.town}",
                reason=f"Name, town, postcode and house number match. Postal street {relation(comparison.postal)}. "
                       f"Linked street {relation(comparison.linked)}. Listed site ownership is unconfirmed.")
