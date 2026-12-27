"""Keep a business name and a complete address together. Never dereference JSON-LD."""
import json
import re
from dataclasses import dataclass

from bs4 import BeautifulSoup

from .comparison import HOUSE_TOKEN, Method, compare, postal_name, split_postal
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


def scalar(value):
    if isinstance(value, dict):
        value = value.get("@value")
    if isinstance(value, list) and len(value) == 1:
        return scalar(value[0])
    return str(value).strip() if isinstance(value, (str, int)) else ""


def structured(obj, owner="", depth=0):
    if depth > 25:
        return
    if isinstance(obj, list):
        for item in obj:
            yield from structured(item, owner, depth+1)
    if isinstance(obj, dict):
        owner = scalar(obj.get("name")) or owner
        fields = [scalar(obj.get(k)) for k in ("streetAddress", "postalCode", "addressLocality")]
        if all(fields) and re.fullmatch(r"\d{5}", fields[1]):
            yield owner, *fields
        for k, item in obj.items():
            if k != "@context":
                yield from structured(item, owner if k == "address" else "", depth+1)


LINE = re.compile(
    rf"(?:^|[\n,|•·;])\s*(?:Adresse:\s*)?([^\n,|•·;]{{2,90}}?(?:[ \t]+|(?<=str\.)){HOUSE_TOKEN})"
    r"[\s,|•·;]+(?:D[E]?[- ])?(\d{5})[ \t]+([^\n,|•·;]{2,70})", re.I
)
NEUTRAL = {"kontakt", "contact", "adresse", "anfahrt", "öffnungszeiten", "standorte", "anschrift"}
CAUTION = re.compile(r"impressum|verwaltung|geschäftsführung|sitz der gesellschaft|tripadvisor|yelp\.|gelbeseiten|headquarters|hauptsitz|firmensitz|branchenbuch|directory|zentrale", re.I)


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
    for scope in soup.select('[itemtype$="/PostalAddress"],[itemprop="address"]'):
        fields = []
        for prop in ("streetAddress", "postalCode", "addressLocality"):
            nodes = scope.select(f'[itemprop="{prop}"]')
            if len(nodes) != 1 or nodes[0].find_parent(attrs={"itemscope": True}) is not scope:
                break
            fields.append(nodes[0].get("content") or nodes[0].get_text(" ", strip=True))
        if len(fields) == 3 and all(fields) and re.fullmatch(r"\d{5}", fields[1]):
            parent = scope.find_parent(attrs={"itemscope": True})
            owner = parent.select_one('[itemprop="name"]') if parent else None
            name = owner.get_text(" ", strip=True) if owner else title
            found.append(Evidence(name, *fields, source, "Microdata",
                                  uncertain or bool(CAUTION.search(name + " " + scope.get_text(" ")))))
    for block in soup.select("address,p,li,div,section,footer,td,article"):
        if block.find(["p", "address", "li", "div", "section", "td", "article"]):
            continue
        text = block.get_text("\n", strip=True).replace("\xa0", " ")
        text = re.sub(r"[–—‑]", "-", text)
        if len(text) > 1200:
            continue
        # Inline markup often splits postcodes and street names across spans.
        text = re.sub(r"(\b\d{5})\s*\n", r"\1 ", text)
        text = re.sub(r"(?<=[a-zäöü.])\n(?=\d{1,4}[a-z]?(?:[,\s]|$))", " ", text, flags=re.I)
        for match in LINE.finditer(text):
            heading = block.find_previous(["h1", "h2", "h3", "h4"])
            name = heading.get_text(" ", strip=True) if heading else ""
            prefix = text[:match.start()].strip().split("\n")[-1]
            street, code, town = match.groups()
            neutral = NEUTRAL | {key(town), ""}
            business = next((part for part in (prefix, name) if key(part).strip(" :") not in neutral), title)
            found.append(Evidence(business, street.strip(), code, town.strip(), source, "Visible text",
                                  uncertain or bool(CAUTION.search(name + " " + text))))
    return found, [(a["href"], a.get_text(" ", strip=True)) for a in soup.select("a[href]")]


GENERIC = {"hotel", "restaurant", "café", "cafe", "und", "gmbh", "bistro", "gasthaus",
           "pension", "bar", "der", "die", "das", "zum", "zur", "gaststätte"}


def identity(value):
    return set(re.findall(r"\w{3,}", key(value))) - GENERIC


def number(value):
    return split_postal(value)[1]


def assess(venue, evidence):
    if not evidence:
        return dict(status="no_address", reason="No complete address found on the pages checked.")
    branch = {(key(t), key(c)) for a in venue.addresses for t in a.towns for c in a.postcodes}
    names = [identity(n) for n in venue.names]
    relevant = [e for e in evidence if (key(e.town), key(e.postcode)) in branch
                and any(n and n <= identity(e.business) for n in names)]
    unknown = dict(status="ambiguous", reason="Could not identify the branch from business name, town and postcode.")
    if len(venue.addresses) != 1 or len(branch) != 1 or not relevant:
        return dict(unknown, source=evidence[0].source, method=evidence[0].method)
    numbers = {number(p) for a in venue.addresses for p in a.postal}
    # Distinct branch numbers on a single locations page can identify a branch.
    # Preserve conflicts across pages or when a number is missing.
    if (len(numbers) == 1 and "" not in numbers and len({e.source for e in relevant}) == 1
            and len({e.method for e in relevant}) == 1 and all(number(e.street) for e in relevant)):
        exact = [e for e in relevant if number(e.street) in numbers]
        if exact:
            relevant = exact
    groups = {(postal_name(e.street, Method.EXPANDED), number(e.street)) for e in relevant}
    if len(groups) > 1:
        return dict(status="conflict", reason="Conflicting branch addresses. Check the sources manually.",
                    source=relevant[0].source, other_sources=sorted({e.source for e in relevant} - {relevant[0].source}))
    e = next((item for item in relevant if not item.uncertain), None)
    if e is None:
        return dict(status="unconfirmed", source=relevant[0].source, method=relevant[0].method,
                    reason="Directory, headquarters or legal notice only. Branch unconfirmed.")
    name, house = groups.pop()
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
