# StreetTrace

StreetTrace compares a venue’s postal address with the street linked to it in the Lower Saxony gastronomy knowledge graph. It checks the **address published on the venue’s website** and uses coordinates from the knowledge graph to look up the same venue in **OpenStreetMap (OSM)**. The two checks show which street each source supports and where the evidence is unclear.

## Features

- **Overview** shows the loaded dataset and counts of venues, streets and RDF triples.
- **Venue** searches by name, town or ID. It shows the original address and linked street side by side, with graph identifiers and possible alternatives in the same city.
- **Street** shows which venues match a town and street by postal address, by street link, by both or by neither.
- **Directory** filters all venues by town, name or comparison result and exports the matching records as JSON.

**Basic** ignores case and extra spaces and removes simple house numbers. **Expanded**, the default, also handles abbreviations, hyphens and house number ranges. Both preserve the original values.

## Address checks

### Website address check

StreetTrace reads structured address data and visible contact details on the venue’s listed website. It checks the business name, town, postcode and house number to distinguish branches before comparing the published street with both graph values.

### OpenStreetMap lookup

StreetTrace reads the venue’s GeoSPARQL point from the knowledge graph and sends rounded coordinates to the Overpass API. It checks nearby OSM nodes, ways and relations locally, using the venue name and address details other than the disputed street. The map check works independently of the website check, even if the site is unavailable.

### What the Offline switch controls

| Venue setting | Behaviour |
| --- | --- |
| **Offline off** (default) | Opening a venue or submitting a single match starts both checks when the required data is available. If several venues match, checks wait until you choose one. |
| **Offline on** | Skips the website and live OSM requests. Local graph comparisons, street candidates and any [local OSM extract](docs/guide.md#openstreetmap-checks) remain available. |

Typing, filtering, street searches and directory scans always stay local. Turning **Offline** on discards pending results. Turning it off takes effect the next time you open a venue. Neither check changes the graph.

## Get started

The repository includes the [course dataset](motores_niedersachsen_gastro.ttl) with 2,604 venues and 138,218 triples. With Python 3.13 installed, run these commands from the project folder on macOS or Linux.

```sh
python3.13 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m street_consistency
```

Open [StreetTrace](http://127.0.0.1:8000) in your browser. Press **Ctrl+C** in the terminal to stop it.

## Reproduce the report

Run the [evaluation script](report_study.py) from the project folder after setup. It runs offline and does not require the server.

```sh
.venv/bin/python report_study.py
```

[results.txt](results.txt) contains the recorded output. Under Expanded, 1,504 of 2,557 town and street searches returned different venue lists. The 15 functional cases check application behaviour. They do not establish which addresses are correct.

See the [guide](docs/guide.md) for tests and optional [admin review](docs/guide.md#enable-admin-mode).
