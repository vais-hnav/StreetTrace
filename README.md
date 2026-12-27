# StreetTrace

StreetTrace shows when a venue’s postal address and the street linked to it in the knowledge graph disagree. A mismatch can change which venues appear in a street search.

## Get started

Install Python 3.13. On macOS or Linux, open a terminal in the StreetTrace folder and run this setup once.

```sh
python3.13 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
```

**Course dataset** — Place `motores_niedersachsen_gastro.ttl` beside this README if it’s missing. Run the following command.

```sh
.venv/bin/python -m street_consistency
```

**Demo** — If you don’t have the course file, run the included fictional example instead.

```sh
.venv/bin/python -m street_consistency --data tests/fixtures/export.ttl
```

Open [StreetTrace](http://127.0.0.1:8000) in your browser. Press **Ctrl+C** in the terminal to stop it.

## Try it

1. Choose **Find a venue** on **Overview** and select **Offline** to skip external checks.
2. Search for **SAM Urban Baker** in **Tarmstedt** and open the result. Compare **Poststraße 1** with **Hauptstraße**. In the demo, try **Fictional Café** instead.
3. Open **Street** to see which venues match by postal address, linked street or both. Use **Directory** to filter all venues and download results as JSON.

**Expanded** handles abbreviations, hyphens and house number ranges. Switch to **Basic** for a stricter comparison.

When you open a venue online, StreetTrace checks its listed website and sends rounded coordinates to Overpass for OpenStreetMap results. Check that the address belongs to the right branch.

[Admin mode](docs/guide.md#enable-admin-mode) lets reviewers approve, reject or defer corrections. Only approved changes go into a separate copy. The original stays unchanged.

See the [detailed guide](docs/guide.md) for all settings, examples and tests.
