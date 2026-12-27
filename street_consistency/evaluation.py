"""Offline assessment. Prepare blind sheets, freeze human labels, then score."""
import argparse
import csv
import json
from collections import Counter
from datetime import date
from hashlib import sha256
from pathlib import Path

from .candidate import inspect_link
from .comparison import LABELS, Method, compare
from .dataset import DEFAULT_DATA, DatasetError, load_dataset
from .extract import assess, extract
from .review import RULE, same_site
from .venues import Directory, key
from .website import LIMIT, checked_url

TOWNS = ("Blender", "Borkum", "Dahlenburg")
EXCLUDED = {*TOWNS, "Wiesmoor", "Tarmstedt", "Emsbüren", "Aerzen", "Ilsenburg", "Achim", "Osnabrück"}
ROOT = Path("outputs/evaluation-v2")
FIELDS = {
    "review": ("label", "notes"),
    "websites": ("access", "date", "source", "branch", "address", "other_branches", "notes"),
    "repairs": ("address_verdict", "target_verdict", "source", "date", "notes"),
}
VERDICTS = ("supported", "contradicted", "undecidable")


def check(ok, message):
    if not ok:
        raise ValueError(message)


def raw(items):
    return " | ".join(map(str, items))


def samples(directory):
    venues = sorted(directory.venues, key=lambda v: str(v.id))
    sheets = {name: [] for name in FIELDS}
    for v in venues:
        towns = {str(t) for a in v.addresses for t in a.towns}
        base = dict(venue=str(v.id), name=v.title, locality=raw(sorted(towns)),
                    postcode=raw(p for a in v.addresses for p in a.postcodes),
                    postal=raw(p for a in v.addresses for p in a.postal),
                    linked=raw(n for s in v.streets for n in s.names))
        if towns.intersection(TOWNS):
            sheets["review"].append(base)
            sheets["websites"].append(dict(venue=base["venue"], name=v.title, locality=base["locality"],
                                           postcode=base["postcode"], listed_urls=raw(v.websites),
                                           page=f"page-{len(sheets['review']):02}.html"))
        elif towns and not towns.intersection(EXCLUDED) and len(sheets["repairs"]) < 5:
            case = inspect_link(directory, v)
            if case.target:
                sheets["repairs"].append(dict(base, city=str(v.cities[0]), current=str(v.streets[0].id),
                                              proposed=str(case.target.id), street=raw(case.target.names)))
    return sheets


def save(path, data):
    with path.open("x", encoding="utf-8") as file:
        json.dump(data, file, ensure_ascii=False, indent=2)


def fingerprint(snapshot, sheets):
    return dict(checksum=snapshot.sha256, rule=RULE,
                samples={name: [r["venue"] for r in rows] for name, rows in sheets.items()})


def prepare(root, manifest, sheets):
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    check(not any(root.iterdir()), "Keep the existing sheets. Use a new empty --out directory.")
    save(root / "sample.json", manifest)
    for name, rows in sheets.items():
        fields = list(rows[0] if rows else ["venue"]) + list(FIELDS[name])
        with (root / f"{name}.csv").open("x", encoding="utf-8-sig", newline="") as file:
            writer = csv.DictWriter(file, fields)
            writer.writeheader()
            writer.writerows(rows)


def labels(root, sheets):
    result = {}
    for name, expected in sheets.items():
        with (root / f"{name}.csv").open(encoding="utf-8-sig", newline="") as file:
            reader = csv.DictReader(file)
            fields = list(expected[0] if expected else ["venue"]) + list(FIELDS[name])
            check(reader.fieldnames == fields, f"Restore the {name} columns.")
            rows = list(reader)
        check(len(rows) == len(expected), f"Restore the {name} sample size.")
        for row, original in zip(rows, expected):
            check(None not in row and None not in row.values() and original.items() <= row.items(),
                  f"Restore the original {name} rows, order and raw fields.")
        result[name] = rows
    return result


def page_bytes(root, row):
    path = root / row["page"]
    check(not path.is_symlink() and path.stat().st_size <= LIMIT, "Expected a local page up to 2 MiB.")
    return path.read_bytes()


def dated(row):
    check(date.fromisoformat(row["date"]) <= date.today(), "Check the observation date.")


def validate(root, tables):
    pages = {}
    for row in tables["review"]:
        check(row["label"] in LABELS, "Label each review row with agree, disagree, missing or ambiguous.")
    for row in tables["websites"]:
        access = row["access"]
        listed = row["listed_urls"].strip()
        check(access in (("saved", "unavailable") if listed else ("no_url",)), "Check website access labels.")
        if access == "no_url":
            check(not row["date"] and not row["source"], "No URL means no source or date.")
        else:
            dated(row)
        if access != "saved":
            check(not any(row[k] for k in ("branch", "address", "other_branches")),
                  "Leave unavailable evidence blank.")
            check(access != "unavailable" or row["notes"].strip(), "Explain unavailable pages.")
            continue
        source = checked_url(row["source"])
        check(any(same_site(source, url) for url in listed.split(" | ")), "Check the saved page domain.")
        check(row["branch"] in ("yes", "no", "unclear"), "Label each saved branch.")
        check((row["branch"] == "yes") == bool(row["address"].strip()), "Give only confirmed branch addresses.")
        check(not row["address"] or "," in row["address"], "Use Street 4, 01234 Town.")
        if row["address"]:
            check(key(row["address"]) not in {key(a) for a in row["other_branches"].split("|")},
                  "The confirmed address also appears under other branches.")
        content = page_bytes(root, row)
        check(content.decode("utf-8").strip(), "Empty website snapshot.")
        pages[row["page"]] = sha256(content).hexdigest()
    for row in tables["repairs"]:
        if not any(row[k] for k in FIELDS["repairs"]):
            continue
        check(all(row[k] in VERDICTS for k in ("address_verdict", "target_verdict"))
              and row["source"].strip() and row["notes"].strip(), "Complete both repair judgments and cite evidence.")
        dated(row)
    return pages


def freeze(root, tables, manifest, reviewer):
    check(reviewer in ("independent", "self"), "Specify --reviewer independent or self.")
    pages = validate(root, tables)
    save(root / "frozen.json", dict(manifest=manifest, reviewer=reviewer, labels=tables, pages=pages))


def ratio(n, d):
    return dict(count=n, total=d, rate=n / d if d else "not measurable")


def detection(rows, predictions):
    matrix = {human: dict.fromkeys(LABELS, 0) for human in LABELS}
    for row, prediction in zip(rows, predictions, strict=True):
        matrix[row["label"]][prediction] += 1
    counts = Counter(predictions)
    hits = matrix["disagree"]["disagree"]
    actual = sum(matrix["disagree"].values())
    return dict(human_by_prediction=matrix, correct_flags=hits, false_flags=counts["disagree"] - hits,
                missed=actual - hits, missed_by_abstention=sum(matrix["disagree"][k] for k in ("missing", "ambiguous")),
                missing=counts["missing"], ambiguous=counts["ambiguous"],
                precision=ratio(hits, counts["disagree"]), recall=ratio(hits, actual),
                accuracy=ratio(sum(matrix[k][k] for k in LABELS), len(rows)))


def websites(root, rows, venues, pages):
    results, outcomes, reasons = [], Counter(), Counter()
    for row in rows:
        status = row["access"]
        result = dict(status=status, reason=row["notes"] or status)
        if status == "saved":
            content = page_bytes(root, row)
            check(sha256(content).hexdigest() == pages[row["page"]], "Website content changed.")
            evidence, _ = extract(content.decode("utf-8"), row["source"])
            result = assess(venues[row["venue"]], evidence)
        if result["status"] != "found":
            outcome = "abstain"
            reasons[result["status"]] += 1
        else:
            address = key(result["address"])
            if row["branch"] == "yes" and address == key(row["address"]):
                outcome = "correct"
            elif row["branch"] == "no" or address in {key(a) for a in row["other_branches"].split("|")}:
                outcome = "wrong_branch"
            elif row["branch"] == "unclear":
                outcome = "unverified"
            else:
                outcome = "different_address"
        outcomes[outcome] += 1
        results.append(dict(result, venue=row["venue"], outcome=outcome,
                            observed=row["date"], page=row["page"], reviewed_source=row["source"]))
    found = len(rows) - outcomes["abstain"]
    return dict(sampled=len(rows), listed=sum(bool(r["listed_urls"].strip()) for r in rows),
                accessible=len(pages), human_branch=Counter(r["branch"] or "unavailable" for r in rows),
                correct=ratio(outcomes["correct"], found - outcomes["unverified"]),
                wrong_branch=outcomes["wrong_branch"], unverified=outcomes["unverified"],
                different_address=outcomes["different_address"], extracted=ratio(found, len(rows)),
                usable=ratio(outcomes["correct"], len(rows)), abstentions=reasons, details=results)


def repairs(rows):
    counts = Counter()
    for row in rows:
        values = {row["address_verdict"], row["target_verdict"]}
        if values == {""}:
            continue
        if "contradicted" in values:
            counts["contradicted"] += 1
        elif "undecidable" in values:
            counts["undecidable"] += 1
        else:
            counts["supported"] += 1
    return dict(reviewed=ratio(sum(counts.values()), len(rows)),
                address=Counter(r["address_verdict"] or "pending" for r in rows),
                target=Counter(r["target_verdict"] or "pending" for r in rows),
                supported=ratio(counts["supported"], counts["supported"] + counts["contradicted"]),
                contradicted=counts["contradicted"], undecidable=counts["undecidable"])


def score(root, tables, manifest, directory):
    frozen = json.loads((root / "frozen.json").read_bytes())
    check(frozen["manifest"] == manifest and frozen["labels"] == tables
          and frozen["pages"] == validate(root, tables), "Frozen labels, pages or sample changed.")
    venues = {str(v.id): v for v in directory.venues}
    rows = tables["review"]
    predictions = {method: [compare(venues[r["venue"]], method).status for r in rows] for method in Method}
    regressions = [r["venue"] for i, r in enumerate(rows)
                   if predictions[Method.BASIC][i] == r["label"] != predictions[Method.EXPANDED][i]]
    details = [dict(venue=r["venue"], label=r["label"], basic=predictions[Method.BASIC][i],
                    expanded=predictions[Method.EXPANDED][i]) for i, r in enumerate(rows)]
    return dict(manifest=manifest, reviewer=frozen["reviewer"], regressions=regressions, cases=details,
                detection={m: detection(rows, values) for m, values in predictions.items()},
                websites=websites(root, tables["websites"], venues, frozen["pages"]),
                repairs=repairs(tables["repairs"]))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("step", choices=("prepare", "freeze", "score"))
    parser.add_argument("--data", type=Path, default=DEFAULT_DATA)
    parser.add_argument("--out", type=Path, default=ROOT)
    parser.add_argument("--reviewer", choices=("independent", "self"))
    args = parser.parse_args()
    root = args.out
    try:
        snapshot = load_dataset(args.data)
        directory = Directory(snapshot.graph)
        sheets = samples(directory)
        check(Counter(r["locality"] for r in sheets["review"]) == Counter(dict.fromkeys(TOWNS, 5)),
              "Expected five venues in each assessment town. Check the input.")
        manifest = fingerprint(snapshot, sheets)
        if args.step == "prepare":
            prepare(root, manifest, sheets)
            print(f"Open {root / 'review.csv'} first. Scores pending.")
            return
        check(manifest == json.loads((root / "sample.json").read_bytes()), "Input, rules or sample changed.")
        tables = labels(root, sheets)
        if args.step == "freeze":
            freeze(root, tables, manifest, args.reviewer)
            print("Labels and page checksums frozen.")
        else:
            save(root / "scores.json", score(root, tables, manifest, directory))
            print(f"Report saved under {root}.")
    except (OSError, ValueError, DatasetError, KeyError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
