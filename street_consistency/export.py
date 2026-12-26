"""Reconstruct the approved batch, stage a copy and verify it before publication."""
import json
import os
from collections import Counter, defaultdict
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
from uuid import uuid4

from fastapi import HTTPException
from rdflib import Graph, SDO, URIRef
from rdflib.compare import isomorphic

from . import review
from .candidate import inspect_link
from .comparison import Method, compare


def require(condition, message):
    if not condition:
        raise HTTPException(409, message)


def validate_approval(record, venue, manual, latest):
    stamp = datetime.fromisoformat(record["timestamp"])
    require(stamp.tzinfo and stamp <= datetime.now(timezone.utc)
            and record["confirmed"] is True and not record["warning"]
            and record["conflict"] is False and record["reviewer"].strip()
            and record["reason"].strip(), "Incomplete or conflicting approval.")
    evidence = list(manual)
    for result in (record["automatic"], latest):
        if result is None:
            continue
        require(result["status"] == "found" and result["venue"] == str(venue.id)
                and result["postal_match"] == "matches" and result["linked_match"] == "differs",
                "The website check does not support this change.")
        item = review.observation(result)
        require(review.supports(venue, item), "The website address conflicts with this branch.")
    if record["automatic"]:
        evidence.append(review.observation(record["automatic"]))
    require(evidence and evidence == record["evidence"]
            and all(review.supports(venue, item) for item in evidence),
            "Missing, changed or conflicting branch evidence. Review the observation.")


def batch(snapshot, directory, root, observations, automatic):
    """Read only. Include every approval for this snapshot or fail the entire batch."""
    venues = {str(v.id): v for v in directory.venues}
    manual = defaultdict(list)
    for path in sorted(observations.glob("*.json")):
        item = json.loads(path.read_bytes())
        if item["checksum"] == snapshot.sha256:
            manual[item["venue"]].append(item)
    changes, states = [], {}
    for folder in sorted({p.parent for p in root.glob("*/decision-*.json")}):
        paths = sorted(folder.glob("decision-*.json"))
        records = [json.loads(p.read_bytes()) for p in paths]
        saved, = json.loads((folder / "proposals.json").read_bytes())
        if saved["checksum"] != snapshot.sha256 and all(
                r["checksum"] != snapshot.sha256 and r["plan"]["checksum"] != snapshot.sha256
                for r in records):
            continue  # Independent history for a different loaded dataset.
        identifier = saved["venue"]
        require(identifier in venues and identifier not in states, "Unknown or duplicate reviewed venue.")
        venue = venues[identifier]
        plan = review.proposal(directory, venue, snapshot.sha256)
        require(folder.name == plan["id"] and saved == dict(plan, state="pending"),
                "Proposal, rule or street IDs changed.")
        for index, (path, record) in enumerate(zip(paths, records)):
            require(path.name == f"decision-{index:06d}.json" and record["plan"] == plan
                    and record["checksum"] == snapshot.sha256 and record["proposal"] == plan["id"]
                    and record["venue"] == identifier and record["action"] in ("approve", "reject", "defer")
                    and (index == 0 or (index == 1 and records[0]["action"] == "defer"
                                       and record["action"] != "defer")),
                    "Stale, duplicate or conflicting decisions. Check the review history.")
            review.verify_record(root, record)
        last = records[-1]
        states[identifier] = last["action"]
        if last["action"] == "approve":
            require(not any(r["conflict"] for r in records), "A previous decision reports conflicting evidence.")
            validate_approval(last, venue, manual[identifier], automatic.get(venue.id))
            changes.append(dict(last, name=venue.title, approval_id=sha256(review.encode(last)).hexdigest()))

    remaining = Counter()
    for venue in venues.values():
        status = compare(venue, Method.EXPANDED).status
        if status == "agree":
            continue
        state = states.get(str(venue.id))
        if state == "approve":
            continue
        if not state and status == "disagree":
            state = "pending" if inspect_link(directory, venue).target else "blocked"
        remaining[state or status] += 1
    return dict(source=snapshot.path.name, input_sha256=snapshot.sha256, rule=review.RULE,
                synthetic=bool(venues) and all(v.startswith("https://example.org/") for v in venues),
                changes=changes, unresolved=sum(remaining.values()), remaining=dict(remaining))


def links(record):
    plan = record["plan"]
    return tuple((URIRef(plan["venue"]), SDO.streetAddress, URIRef(plan[k])) for k in ("old", "new"))


def verify(original, reopened, changes):
    # Reversing precisely the requested delta must recover the entire graph,
    # including blank-node structure even when the parser remaps their labels.
    for record in changes:
        old, new = links(record)
        require(new in reopened and old not in reopened, "Reopened street link does not match the approval.")
        reopened.remove(new).add(old)
    require(len(original) == len(reopened) and isomorphic(original, reopened),
            "Unexpected graph difference. Nothing was published.")


def stage(snapshot, preview, temp):
    changes = preview["changes"]
    require(changes, "No approved records.")
    graph = Graph()
    graph += snapshot.graph
    for record in changes:
        old, new = links(record)
        require(old in graph and new not in graph, "Current street link changed.")
        graph.remove(old).add(new)
    now = datetime.now(timezone.utc)
    version = uuid4().hex
    name = f"StreetTrace-{now:%Y%m%dT%H%M%SZ}-{version}"
    turtle = temp / (name + ".ttl")
    log = temp / (name + ".json")
    # N-Triples is a Turtle subset. Use absolute IRIs and explicit literal types.
    turtle.write_bytes(graph.serialize(format="nt", encoding="utf-8"))
    data = turtle.read_bytes()
    reopened = Graph().parse(data=data, format="turtle")
    verify(snapshot.graph, reopened, changes)
    report = dict(preview, version=version, timestamp=now.isoformat(), filename=turtle.name,
                  output_sha256=sha256(data).hexdigest(), removed=len(changes), added=len(changes))
    log.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    require(json.loads(log.read_bytes()) == report, "Could not verify the change log.")
    return report, {path.name: sha256(path.read_bytes()).hexdigest() for path in (turtle, log)}


def publish(temp: Path, files):
    created = []
    try:
        for name, digest in files.items():
            src = temp / name
            require(sha256(src.read_bytes()).hexdigest() == digest, "Staged file changed.")
            dest = temp.parent / name
            os.link(src, dest)  # Atomic no-replace, including symlinks and existing aliases.
            created.append(dest)
    except Exception:
        for path in created:
            path.unlink()
        raise
