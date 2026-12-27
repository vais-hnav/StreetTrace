"""Private, snapshot-bound previews and append-only human decisions."""
import hashlib
import hmac
import json
import secrets
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Literal

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field
from rdflib import SDO

from .candidate import inspect_link
from .comparison import Method, postal_name
from .extract import CAUTION, number
from .venues import key
from .website import checked_url

RULE = "expanded-v2"
SECRET = secrets.token_bytes(32)


class Selection(BaseModel):
    model_config = ConfigDict(extra="forbid")
    venue: str
    checksum: str


class Decision(Selection):
    model_config = ConfigDict(str_strip_whitespace=True)
    proposal: str
    preview: str
    action: Literal["approve", "reject", "defer"]
    reviewer: str = Field(min_length=1, max_length=120)
    reason: str = Field(min_length=1, max_length=1500)
    confirmed: bool = Field(False, strict=True)


def encode(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True).encode()


def proposal(directory, venue, checksum):
    case = inspect_link(directory, venue)
    if not case.target:
        raise HTTPException(409, case.reason)
    old, new = venue.streets[0], case.target
    identity = dict(checksum=checksum, rule=RULE, venue=str(venue.id), city=str(venue.cities[0]),
                    old=str(old.id), new=str(new.id))
    identifier = hashlib.sha256(encode(identity)).hexdigest()
    address = venue.addresses[0]
    return dict(identity, id=identifier, reason=case.reason,
                postal=[p.n3() for p in address.postal], linked=[n.n3() for n in old.names],
                proposed=[n.n3() for n in new.names],
                before=f"{venue.id.n3()} {SDO.streetAddress.n3()} {old.id.n3()} .",
                after=f"{venue.id.n3()} {SDO.streetAddress.n3()} {new.id.n3()} .")


def supports(venue, item):
    """Require the observed street and branch details together on one source."""
    a = venue.addresses[0]
    if len(a.postcodes) != 1 or len(a.towns) != 1 or not a.towns[0].strip() or not a.postcodes[0].strip():
        return False
    try:
        if not item["method"].strip() or date.fromisoformat(item["observed"]) > date.today():
            return False
        source = checked_url(item["source"])
        if CAUTION.search(str(source)):
            return False
        if venue.websites and not any(same_site(source, url) for url in venue.websites):
            return False
        street, place = item["address"].rsplit(",", 1)
    except (ValueError, KeyError, TypeError, AttributeError):
        return False
    return (key(place) == key(f"{a.postcodes[0]} {a.towns[0]}")
            and bool(number(street)) and number(street) == number(a.postal[0])
            and postal_name(street, Method.EXPANDED) == postal_name(a.postal[0], Method.EXPANDED))


def same_site(source, listed):
    try:
        checked_url(source, checked_url(str(listed)).raw_host)
        return True
    except ValueError:
        return False


def write_once(path: Path, data: bytes):
    with path.open("xb") as stream:
        stream.write(data)


def observation(result):
    return dict(address=result["address"], source=result["source"],
                observed=result["checked"][:10], method=result["method"], checked=result["checked"])


def verify_record(root, record):
    # Phase 7 records predate authentication tags. New records also have a
    # separate receipt, so removing the embedded tag cannot downgrade one.
    receipt = root / record["proposal"] / (record["action"] + ".receipt")
    if "signature" not in record and not receipt.exists():
        return
    payload = {k: v for k, v in record.items() if k != "signature"}
    expected = hmac.new((root / ".key").read_bytes(), encode(payload), "sha256").hexdigest()
    if record.get("signature") != expected or receipt.read_text() != expected:
        raise HTTPException(409, "Private decision changed. Check the review history.")


def review(directory, venue, selection, session, root, observations, automatic):
    plan = proposal(directory, venue, selection.checksum)
    folder = root / plan["id"]
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    for name, content in (
        ("proposals.json", encode([dict(plan, state="pending")])),
        ("decisions.csv", b"proposal,action,reviewer,timestamp,source,observed,address,method,confirmed,reason\n"),
    ):
        path = folder / name
        if not path.exists():
            write_once(path, content)
        elif path.read_bytes() != content:
            raise HTTPException(409, "Private proposal files changed. Check the local records.")
    history = [json.loads(p.read_bytes()) for p in sorted(folder.glob("decision-*.json"))]
    if any(entry["plan"] != plan or entry["proposal"] != plan["id"] or entry["action"] not in ("approve", "reject", "defer")
           for entry in history):
        raise HTTPException(409, "Decision history does not match this proposal.")
    for entry in history:
        verify_record(root, entry)
    items = []
    for path in sorted(observations.glob("*.json")):
        item = json.loads(path.read_bytes())
        if item["venue"] == selection.venue and item["checksum"] == selection.checksum:
            items.append(item)
    if automatic and automatic["status"] == "found":
        items.append(observation(automatic))
    block = ""
    if history and history[-1].get("conflict"):
        block = "Earlier website evidence conflicts with this address. Defer for investigation."
    elif automatic and automatic["status"] in ("ambiguous", "conflict", "unconfirmed"):
        block = automatic["reason"]
    elif not items:
        block = "Check the website or save a dated manual observation above."
    elif not all(supports(venue, item) for item in items):
        block = "Check for conflicting evidence, source domain or incomplete address. Use Street 4, 01234 Town."
    conflict = bool((automatic and (automatic["status"] == "conflict"
                                    or automatic.get("postal_match") == "differs"))
                    or (history and history[-1].get("conflict")))
    state = history[-1]["action"] if history else "pending"
    context = dict(plan=plan, evidence=items, block=block, history=history, state=state, automatic=automatic)
    # Bind the rendered preview to this login, including evidence and decision revisions.
    token = hmac.new(SECRET, encode([session, context]), "sha256").hexdigest()
    if isinstance(selection, Decision):
        if selection.proposal != plan["id"] or selection.preview != token:
            raise HTTPException(409, "Preview changed. Reopen the review.")
        if state in ("approve", "reject") or state == selection.action:
            raise HTTPException(409, "A decision already exists.")
        if selection.action == "approve" and (block or not selection.confirmed):
            raise HTTPException(409, block or "Confirm this branch and the exact target.")
        record = dict(selection.model_dump(exclude={"preview"}), plan=plan, evidence=items,
                      timestamp=datetime.now(timezone.utc).isoformat(), warning=block, automatic=automatic, conflict=conflict)
        key_file = root / ".key"
        if not key_file.exists():
            key_file.touch(mode=0o600, exist_ok=False)
            key_file.write_bytes(secrets.token_bytes(32))
        record["signature"] = hmac.new(key_file.read_bytes(), encode(record), "sha256").hexdigest()
        write_once(folder / (selection.action + ".receipt"), record["signature"].encode())
        write_once(folder / f"decision-{len(history):06d}.json", encode(record))
    return dict(context, preview=token)
