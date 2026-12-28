# StreetTrace

StreetTrace finds conflicting street names in a dataset of restaurants and other venues in Lower Saxony. It compares each postal address with the street linked to the venue. You can check both against the venue’s website and OpenStreetMap.

## Investigate a mismatch

The dataset is included. With Python 3.13 on macOS or Linux, run these commands from the project folder.

```sh
python3.13 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m street_consistency
```

Open [Venue lookup](http://127.0.0.1:8000/venues), select **Offline** to skip external requests, and search for **SAM Urban Baker** in **Tarmstedt**. The postal address says Poststraße 1. The linked street says Hauptstraße.

## Reproduce the report

Run `.venv/bin/python report_study.py` offline to reproduce the [recorded results](results.txt).

[How the checks work](StreetTrace.md) · [Review and export corrections](docs/guide.md)
