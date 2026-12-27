# StreetTrace

StreetTrace shows where a venue’s postal address and its linked street disagree. Search by venue or street, compare website and OpenStreetMap addresses, and export reviewed corrections without changing the original dataset.

## Try the demo

With Python 3.13 installed, open a terminal in the StreetTrace folder and run these commands on macOS or Linux.

```sh
python3.13 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m street_consistency --data tests/fixtures/export.ttl
```

Open [StreetTrace](http://127.0.0.1:8000). Choose **Find a venue**, select **Offline**, and search for **Fictional Café**. You’ll see **Teststraße 4** beside **Altweg**.

Press **Ctrl+C** in the terminal to stop the app.

## Run with the course dataset

Put `motores_niedersachsen_gastro.ttl` next to this README if it’s missing. After setup, run the app with this command.

```sh
.venv/bin/python -m street_consistency
```

Opening a venue checks its listed website and sends rounded coordinates to Overpass for OpenStreetMap results. Select **Offline** first to skip both requests.

See the [detailed guide](docs/guide.md) for all features, review and export settings, tests, and evaluation.
