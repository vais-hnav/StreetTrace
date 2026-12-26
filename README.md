# StreetTrace

StreetTrace helps editors investigate conflicting street addresses in an RDF knowledge graph. A venue may appear in a postal search and disappear when the directory follows its linked street.

**Available now.** The local app opens a Turtle file, shows its checksum and counts venues, streets and triples. Both User and Admin modes support offline venue lookup. An administrator can sign in to check whether the source has changed since it was loaded. Both modes leave the file untouched.

**Planned.** Website checks for a selected branch, admin review and verified export to a new Turtle dataset. The [interactive preview](design/preview.html) illustrates the future workflow with seven examples. Open it locally to try it without a server.

## Run locally

From the repository root, use Python 3.13 and a virtual environment. On macOS or Linux, start with the small fictional dataset included in Git.

```sh
python3.13 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m street_consistency --data tests/fixtures/tiny.ttl
```

Open [http://127.0.0.1:8000](http://127.0.0.1:8000). The fixture has two venues, one street and seven triples. Its checksum differs from the reference file. Press Ctrl+C to stop the server. Use `--port 8001` if needed.

### Use the course dataset

The real data stays outside Git. Obtain an authorized copy through the course, save it locally as `motores_niedersachsen_gastro.ttl` in the project root and run the following command. Alternatively, pass the location of your copy with `--data`.

```sh
.venv/bin/python -m street_consistency
```

The reference snapshot has 2,604 venues, 2,261 streets and 138,218 triples. A missing or invalid file produces a message with recovery instructions.

### Find a venue

Select **Find a venue** or open [Venue lookup](http://127.0.0.1:8000/venues). Enter part of a name, town or the full identifier. Use the Town field to narrow the results. Select a row to inspect it. On a phone, **Back to venues** or Escape returns to the selected result.

Try **SAM Urban Baker** in **Tarmstedt**. The postal path follows `schema:address` to the address node and reads `schema:streetAddress` (Poststraße 1). The linked path follows `schema:streetAddress` directly from the venue to a street and reads its `schema:name` (Hauptstraße). Expand **Inspect graph identifiers** to see where each value came from. Listed `schema:URL` values appear as text. No website is contacted.

For a fictional example, launch with `--data tests/fixtures/venues.ttl` and search for **Dorf Café**. Two IDs share that name.

### Compare street names

The **Spelling rule** control sets the result badges and the **Comparison** filter. Each detail page keeps the original values and shows both comparisons. **Basic** ignores case and extra spaces and removes a simple trailing postal house number. **Expanded** also treats a final “str.” like “straße”. Try **Kartoffelhaus** in **Osnabrück**. “Bierstr. 38” and “Bierstraße” agree only under Expanded.

**Missing data** means a street field or link is absent or blank. **Ambiguous** covers competing names and postal text that cannot be split reliably, such as a number range. Neither status establishes a conflict. An agreement compares names only and a disagreement does not establish which address is correct.

With the reference snapshot, print the IDs behind both Wiesmoor membership checks and verify the Tarmstedt totals with this command.

```sh
.venv/bin/python -m pytest -qs tests/test_venues.py::test_reference_memberships
```

For Hauptstraße in Wiesmoor the same 30 venues are grouped by which paths match the search. Missing and ambiguous evidence are tracked separately and can occur in any group.

| Rule | Both | Postal only | Linked only | Neither | Postal total | Linked total |
|---|---:|---:|---:|---:|---:|---:|
| Basic | 11 | 3 | 1 | 15 | 14 | 12 |
| Expanded | 11 | 5 | 1 | 13 | 16 | 12 |

### Enable Admin mode

The server starts in **User mode**. With no password configured it offers no sign-in. For **Admin mode**, stop the server and use this command from the project root. It prompts privately for a password for this run. Use a unique local password. For the course file, omit the `--data` argument and its value.

```sh
STREETTRACE_ADMIN_PASSWORD="$(.venv/bin/python -c 'from getpass import getpass; print(getpass("Local admin password: "))')" \
  .venv/bin/python -m street_consistency --data tests/fixtures/tiny.ttl
```

Choose **Admin sign in**, enter the same password and select **Check source file**. Verify that the file matches the loaded copy. Select **Sign out** to return to User mode. The server also expires sessions after 30 minutes or on restart. This is a local, single-server application. Keep it on loopback.

## Test

```sh
.venv/bin/python -m pip install -r requirements-dev.txt
.venv/bin/python -m pytest -q
.venv/bin/python tests/browser_check.py
.venv/bin/python tests/browser_venues.py
.venv/bin/python tests/browser_scan.py
```

The browser checks use headless Google Chrome with a temporary profile. For Playwright Chromium, run `.venv/bin/python -m playwright install chromium` and set `BROWSER_CHANNEL=""` before the browser command. Screenshots go to `outputs/ui/`. Reference tests and the venue browser checks require the local course snapshot.

### Street and directory views

Open [Street](http://127.0.0.1:8000/street), enter Wiesmoor and Hauptstraße and switch to Expanded. Select **Linked only** to see Ali Baba. Its postal street is Kornblumenweg 2. Open the row and press Escape or **Back to results** to return to the same selection.

[Directory](http://127.0.0.1:8000/directory) scans the whole local file. Filter by town, venue and comparison, then page through 25 rows at a time. Download the matching rows across all pages as JSON with the original values and IDs, normalized names, rule version, status and reason. Both views work offline.
