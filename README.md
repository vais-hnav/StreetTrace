# StreetTrace

StreetTrace compares a venue’s postal address with its linked street in a local RDF knowledge graph. Search by venue or street, browse differences across the directory and check a selected venue’s website. Reviewed corrections can be exported to a separate Turtle file. The original stays unchanged.

## Run locally

Use Python 3.13 on macOS or Linux. From the project root, start with the included fictional venues.

```sh
python3.13 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m street_consistency --data tests/fixtures/export.ttl
```

Open [StreetTrace](http://127.0.0.1:8000), choose **Find a venue**, select **Offline** and search for **Fictional Café**. Compare Teststraße 4 in yellow with Altweg in blue. Press Ctrl+C in the terminal to stop.

## Use the course dataset

Place an authorized copy of `motores_niedersachsen_gastro.ttl` in the project root. The course file is excluded from Git.

```sh
.venv/bin/python -m street_consistency
```

Try **Hauptstraße** in **Wiesmoor** under **Search a street**. Expanded handles spelling variants and house number ranges. Basic shows the original comparison. Street and directory searches always run offline.

For review and export, set `STREETTRACE_ADMIN_PASSWORD` before launch. See the [detailed guide](docs/guide.md) for setup, optional local OpenStreetMap data, browser checks and evaluation. The [graph diagram](docs/evidence.md) explains both address paths.

## Run tests

```sh
.venv/bin/python -m pip install -r requirements-dev.txt
.venv/bin/python -m pytest -q
```
