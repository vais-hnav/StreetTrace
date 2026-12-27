# StreetTrace

StreetTrace shows when a venue’s postal address and the street linked to it in the knowledge graph disagree. A mismatch can change which venues appear in a street search.

## Get started

Install Python 3.13. On macOS or Linux, open a terminal in the StreetTrace folder and run this setup once.

```sh
python3.13 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
```

Start the app with the included [Lower Saxony gastronomy knowledge graph](motores_niedersachsen_gastro.ttl). This is the original course dataset with 2,604 venues and 138,218 triples.

```sh
.venv/bin/python -m street_consistency
```

For a small fictional demo, use this command instead.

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

## Reproduce the report

Run the [evaluation script](report_study.py) from the project folder after setup. It runs offline and does not require the server.

```sh
.venv/bin/python report_study.py
```

Compare the output with [results.txt](results.txt). Under Expanded, 1,504 of 2,557 town and street searches returned different venue lists. The 15 functional cases check application behaviour. They do not establish which addresses are correct.

See the [guide](docs/guide.md) for tests and optional [admin review](docs/guide.md#enable-admin-mode).
