# StreetTrace detailed guide

[Quick start](../README.md) · [Street comparison](#compare-street-names) · [Website checks](#check-a-listed-website) · [OpenStreetMap](#openstreetmap-checks) · [Review](#review-privately-in-admin-mode) · [Export](#create-a-corrected-dataset) · [Tests](#test) · [Evaluation](#blind-review)

**Labeling the assessment?** Start with the [blind review instructions](#blind-review) before using any searches or opening predictions. Keep the assessment and demo separate.

See the [ontology diagram and evidence summary](evidence.md) for a reproducible graph query, the limits of the demonstration and the status of human evaluation.

## Run locally

From the repository root, use Python 3.13 and a virtual environment. On macOS or Linux, start with the small fictional dataset included in Git.

```sh
python3.13 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m street_consistency --data tests/fixtures/export.ttl
```

Open [http://127.0.0.1:8000](http://127.0.0.1:8000). The demo includes four fictional venues. Try **Fictional Café** with **Offline** selected. Its checksum differs from the reference file. Press Ctrl+C to stop the server. Use `--port 8001` if needed.

### Use the course dataset

The repository includes the original [Lower Saxony gastronomy graph](../motores_niedersachsen_gastro.ttl) supplied for Creation and Application of Knowledge Graphs, winter semester 2026/27. The app reads this file by default. Run the command below from the project root, or specify another snapshot with `--data`.

```sh
.venv/bin/python -m street_consistency
```

Check the input with `shasum -a 256 motores_niedersachsen_gastro.ttl` (or `sha256sum` on Linux). The expected digest is `0eb8c75ff065e7f8c002e2f8bf6db899b4681fb53c3d47212761828f3acd780c`. If it differs, keep that snapshot and its reviews separate.

The reference snapshot has 2,604 venues, 2,261 streets and 138,218 triples. A missing or invalid file produces a message with recovery instructions.

### Navigate the app

Open **Overview** for the dataset counts and source file. **Venue** shows the postal address and the linked street in separate sections. They appear side by side on wide screens and stack on phones. Read the status text to see whether the names agree. **Street** compares search results and **Directory** filters all venues.

The generated street scene is decorative and stored locally. The app loads no external fonts, map tiles or background images from third parties. The earlier prototype in `design/` uses a previous visual style.

### Find a venue

Select **Find a venue** or open [Venue lookup](http://127.0.0.1:8000/venues). Enter part of a name, town or the full identifier. Use the Town field to narrow the results. Select a row to inspect it. On a phone, **Back to venues** or Escape returns to the selected result.

Try **SAM Urban Baker** in **Tarmstedt**. The postal path follows `schema:address` to the address node and reads `schema:streetAddress` (Poststraße 1). The linked path follows `schema:streetAddress` directly from the venue to a street and reads its `schema:name` (Hauptstraße). Expand **Inspect graph identifiers** to see where each value came from. Select **Offline** before opening the venue to keep the lookup entirely local.

For a fictional example, launch with `--data tests/fixtures/venues.ttl` and search for **Dorf Café**. Two IDs share that name.

### Compare street names

The selected rule controls search, badges and filters. Open **Compare with Basic** to inspect the baseline alongside the default **Expanded** result. The original graph values stay visible above the comparison.

**Basic** casefolds Unicode (including ß to ss), collapses whitespace and removes simple trailing postal house numbers. It leaves unsupported endings unresolved.

**Expanded v2** parses ranges, slash numbers, letter suffixes, Nr., numeric comma endings and selected district or entrance notes. It keeps ordinals, road numbers and Roman numerals. It normalizes hyphens, common street suffixes, title punctuation, umlaut transliterations and a [short spelling list](../street_consistency/comparison.py). It uses the same keys for search and same-city candidates. The house number remains part of website branch checks. Previous decisions and evaluation manifests are tied to the older rule.

| Postal | Linked | Basic | Expanded |
|---|---|---|---|
| Lange Straße 6 - 10 | Ziegenplatz | Ambiguous | Streets differ |
| Dr. Heinrich-Jasper-Straße 65 | Dr.-Heinrich-Jasper-Straße | Streets differ | Names agree |
| Waldweg 2 / Wallweg 3 | Waldweg | Ambiguous | Ambiguous |

On the 2,604-venue snapshot, Basic gives 1,337 agreements, 1,125 differences, 114 ambiguous cases and 28 missing. Expanded gives 1,745 agreements, 823 differences, eight ambiguous cases and 28 missing. Reproduce these counts with `.venv/bin/python -m pytest -q tests/test_venues.py::test_reference_scan`. These counts describe the rules. They do not measure accuracy. Even equivalent spellings can refer to distinct street IDs. Multiple plausible addresses remain unresolved.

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
  .venv/bin/python -m street_consistency --data tests/fixtures/export.ttl
```

Choose **Admin sign in**, enter the same password and select **Check source file**. Verify that the file matches the loaded copy. Select **Sign out** to return to User mode. The server also expires sessions after 30 minutes or on restart. This is a local, single-server application. Keep it on loopback.

## Test

```sh
.venv/bin/python -m pip install -r requirements-dev.txt
.venv/bin/python -m pytest -q
.venv/bin/python tests/browser_check.py
.venv/bin/python tests/browser_website.py
.venv/bin/python tests/browser_review.py
.venv/bin/python tests/browser_export.py
```

With the reference file in the project root, also run the following checks.

```sh
.venv/bin/python tests/browser_venues.py
.venv/bin/python tests/browser_scan.py
.venv/bin/python tests/browser_candidate.py
```

The browser checks use headless Google Chrome with a temporary profile. For Playwright Chromium, run `.venv/bin/python -m playwright install chromium` and set `BROWSER_CHANNEL=""` before the browser command. Screenshots go to `outputs/ui/`. Reference tests and the venue browser checks require the local course snapshot.

### Street and directory views

Open [Street](http://127.0.0.1:8000/street), enter Wiesmoor and Hauptstraße and use Expanded. Select **Linked only** to see Ali Baba. Its postal street is Kornblumenweg 2. Open the row and press Escape or **Back to results** to return to the same selection.

[Directory](http://127.0.0.1:8000/directory) scans the whole local file. Filter by town, venue and comparison, then page through 25 rows at a time. Download the matching rows across all pages as JSON with the original values and IDs, normalized names, rule version, status and reason. Both views work offline.

### Check a listed website

In **Venue**, search for Landgasthof Evering in Emsbüren. Select the result or submit a unique match. Unless **Offline** is checked, the server reads the listed `schema:URL`. Choose a URL if several are listed. Typing, filtering and the Street and Directory views never start a check. Turning on Offline discards pending results. It cannot retract a request already sent.

StreetTrace reads up to three HTML pages within ten seconds, allowing at most 2 MiB per page. It limits both transferred and decoded HTML, accepts gzip, accepts HTTP and HTTPS on standard ports and limits navigation to the listed host and its www variant. The site sees a normal web request from your computer. No graph, search terms or credentials are sent. There is no AI service.

The website row shows a source, UTC time, extraction method and comparison or a reason to check manually. The extractor reads JSON-LD, scoped microdata and visible contact blocks with German postcodes. It checks business identity, locality, postcode and house number separately from street names. Script-rendered pages, uncertain identities and conflicting addresses may leave the result unresolved. A listed site does not prove ownership or identify a street ID.

The checker prefers contact and location links over legal notices. A town heading can identify the branch when the page title names the business. Different house numbers on one branch list can distinguish locations. Competing streets for the same number or conflicts between pages require review. Failure on a secondary page is flagged alongside available evidence. The checker never follows a redirect to a different domain.

After selecting a venue in Admin mode, expand **Record manual observation**. Enter the observed branch address, source URL, date and method. The server stores each observation with the venue ID and input checksum under `outputs/observations/` outside the web root. Saving leaves the graph untouched.

### OpenStreetMap checks

Opening a venue starts a separate map check, even if its website fails. The OpenStreetMap row shows the address, source link, check time and how the street compares with each graph value using Expanded. It cannot authorize a correction or supply missing website evidence.

Select **Offline** before opening a venue to skip external checks. For an eligible venue, StreetTrace reads a single GeoSPARQL point via `geo:hasGeometry` and `geo:asWKT`. It sends coordinates rounded to three decimal places and a 180 m search radius to [Overpass](https://overpass-api.de/api/interpreter). This reveals an approximate location. The venue name, address and search text stay out of the map query.

StreetTrace checks named nodes, ways and relations locally within 100 m of the original point, using centers for ways and relations. It requires a venue name and a single postal record with town, postcode and house number. Distinctive name words must match in order after removing generic terms such as Café. Conflicting town, postcode or house number tags exclude a candidate. The disputed street plays no part in selection.

Multiple candidates or more than 200 objects leave the result unresolved. A unique object needs both a street and house number to display an address. Missing town or postcode values stay blank. A match can still be wrong or outdated. Use the source link to check the branch. A busy or unavailable service offers a retry. The server allows one request at a time, at least a second apart, with a ten-second timeout and a 1 MiB response limit. It caches up to 256 assessed results in memory for one hour.

**Local option** — Launching with `--osm` replaces live map checks with a local extract, available even in Offline mode.

To compare with an existing local Overpass JSON response, keep a small extract under the ignored `data/` directory and run the following command.

```sh
.venv/bin/python -m street_consistency --osm data/area.json
```

The file must contain an `elements` array of nodes, ways or relations with numeric IDs and tags for `name`, `addr:street`, `addr:housenumber`, `addr:postcode` and `addr:city`. The app shows a single matching object by venue name, postcode, town and house number without using the disputed street to choose it. Incomplete tags, spelling differences or multiple matches can prevent a result. The extract stays local. It cannot fill a website field, approve a change or modify the graph. [© OpenStreetMap contributors](https://www.openstreetmap.org/copyright).

### Inspect a possible correction

In either mode, enable Offline and open SAM Urban Baker in Tarmstedt. Look below the comparisons. The candidate panel always uses Expanded, even with Basic selected. It requires a single postal address and current typed street in the venue’s exact city. It shows every matching street ID before testing uniqueness. The reference file has one match for SAM, none for Ali Baba and five for Neptun in Wiesmoor.

A website can contradict the postal record or support its spelling. It cannot choose an ID. Check the branch, date and street identity separately. Run `.venv/bin/python tests/browser_candidate.py` with the reference file to exercise the panel and a simulated contradiction.

### Review privately in Admin mode

For a fictional walkthrough, use the Admin launch command above with `--data tests/fixtures/review.ttl`. Open [Venue](http://127.0.0.1:8000/venues), turn on **Offline**, and select **Fictional Café**. Choose **Review and preview**. Inspect the old and new triples and the predicted effect on linked searches. Cancel to leave it pending, or enter a reviewer and reason, select **Defer**, then **Save decision**. Sign out and check that the review controls disappear.

Approval requires a confirmed branch and a reason for that specific ID. Check the listed site in Admin mode or save a manual reading above the comparison, then open the preview again. Enter the complete observed address as `Street 4, 01234 Town`, the page URL, date and method. The editor must verify the site and branch. The server checks the listed domain when present, street, number, postcode and town. Missing, ambiguous or contradictory evidence blocks approval. Automatic results are held in memory during the server run. Saved observations and decision records stay on disk.

Each preview creates a pending proposal and blank CSV template under `outputs/reviews/<proposal ID>/`. Private JSON history stores the decision, reviewer, timestamp, evidence and rationale. Keep these files private. A deferred case can later be approved or rejected. Approval and rejection are final for that proposal. Saving rechecks the input, rule, session, evidence and graph. It never writes Turtle or changes search results.

Run `.venv/bin/python tests/browser_review.py` for an isolated fictional walkthrough in Chrome. It uses a temporary application copy and removes the test records when finished.

### Create a corrected dataset

In Admin mode open **Dataset overview → Create corrected dataset**. Check the original checksum and every approval, source address, exact link and reason. Confirm once for the full set or cancel. With no approvals the confirmation is unavailable. Any invalid approval stops the whole batch. The unresolved count covers all expanded differences, missing and ambiguous records left unchanged, including rejected and deferred cases.

The server makes no website requests during export. It checks recorded evidence against the current branch and rebuilds the candidates. Keep the entire private review and observation directories intact. New decisions include local integrity receipts. Older Phase 7 records are checked against the graph, proposal and saved evidence but lack those receipts. Protect local files and the review key with operating system permissions.

StreetTrace reopens the temporary Turtle file, reverses exactly the logged links in memory and checks that the original graph is recovered, allowing blank node IDs to change. The new Turtle and JSON change report appear together under `outputs/exports/` after verification. Download links require Admin mode and last for this server run. The report includes both SHA-256 checksums, version, reviewer, branch evidence, rationale and removed and added triples. Keep downloaded files private too. Sign-out cannot revoke copies already downloaded.

The original stays loaded. To inspect the copy, stop the server and use the exact command printed with the result, substituting the generated name below.

```sh
.venv/bin/python -m street_consistency --data "outputs/exports/StreetTrace-<UTC>-<version>.ttl"
```

For an isolated, offline fictional demonstration run `.venv/bin/python tests/browser_export.py`. It uses disposable records, reopens the copy and checks Teststraße and Altweg. The fictional café moves to Teststraße, the neighbour stays on Altweg, the bakery remains pending and the station still lacks address data. Screenshots stay in `outputs/ui/phase-8/`.

## Offline demo

Install the development dependencies and Chrome once using the Test section. Run the server with `--data tests/fixtures/export.ttl`, open [Venue](http://127.0.0.1:8000/venues) and select **Offline** before opening a result. Choose **Fictional Café**. Compare the raw values, open graph identifiers and inspect the one same-city candidate. In Street, use Testdorf and Expanded. Altweg has three linked venues, Teststraße has none. The two postal counts are one and two. No live site is needed.

For a repeatable rehearsal, stop the server. These scripts start isolated servers.

```sh
.venv/bin/python tests/browser_review.py
.venv/bin/python tests/browser_export.py
.venv/bin/python -m pytest -q tests/test_evaluation.py -k synthetic
```

The review script signs in as Admin and opens a blank decision with a preview. Inspect the preview and export captures under `outputs/ui/phase-7/` and `outputs/ui/phase-8/`. The export script uses fictional evidence and an isolated approval. The last command exercises scoring with synthetic labels only.

The export script checks the Admin confirmation, verified downloads, logout and reopened searches without persisting a decision in your application. The final linked counts are two on Altweg and one on Teststraße. The postal counts stay the same. The review script checks cancellation, deferral, missing evidence, stale submission and rejection. The browser scripts block external requests and website checks during these fictional runs.

## Blind review

Keep the worksheets, source snapshots, labels and scores local. The course data and a reviewer are needed for a real assessment. No labels or real scores ship with the project. Run these commands from the project root. With the reference file in place, prepare a sample **once**, or use the existing files under `outputs/evaluation-v2/`.

```sh
.venv/bin/python -m street_consistency.evaluation prepare
```

Open **review.csv first** before searching these venues or viewing the other sheets. Import UTF-8 comma-separated files as text, including postcodes and dates. Keep the original row order, headers and provided fields. Edit only the blank columns described below. Save as UTF-8 CSV. The sample manifest records input checksum, rule version and ordered IDs. Use the same `--data` and `--out` for every step if overriding the defaults. Preparation refuses to overwrite an existing sample.

### 1. Compare street names in review.csv

Use the 15 venues in Blender, Borkum and Dahlenburg, five per town. Ignore house numbers when judging street names. Multiple values are separated by a vertical bar. Fill **label** and optionally **notes**. Judge the two printed names independently of which address is actually correct.

| label | Meaning |
|---|---|
| agree | Both names refer to the same street, allowing ordinary spelling variants. |
| disagree | Both names are clear and refer to different streets. |
| missing | Either street value is absent or blank. |
| ambiguous | The available text has competing interpretations or insufficient clarity. |

### 2. Read the branch pages in websites.csv

Use the same 15 IDs. Do this before seeing automatic results. Never fill gaps from graph text. For this assessment the extractor runs on one saved page per venue. This measures extraction from the same content the reviewer saw. It does not evaluate live navigation across multiple pages.

- **access** takes `no_url` if no site is listed, `unavailable` if a listed page cannot be obtained, or `saved`. For no URL leave the remaining evidence blank. For unavailable enter the check **date** as YYYY-MM-DD and explain the failure in **notes**.
- For saved pages, enter the final **source** URL on the listed domain and the **date**. Save the exact HTML reviewed in UTF-8 under the specified **page** filename next to the sheet, up to 2 MiB. Keep the files private. No automatic fetching occurs.
- Enter **branch** as `yes` for a confirmed branch and complete address, `no` if the page only covers other branches, or `unclear` if uncertain or incomplete. Check the business and location independently of street agreement. Only for yes, enter the published **address** as `Street 4, 01234 Town`. Preserve the published spelling. In **other_branches** list any known addresses of other branches on the page, in the same format separated by `|`. Describe uncertainty in **notes**.

### 3. Assess exact links in repairs.csv

This separate sample takes up to five eligible venues in ascending full venue ID order outside the assessment and development towns. Selection is fixed before checking sources. Leave every judgment field empty for an unreviewed case. For each reviewed case, fill **address_verdict** for the branch address and **target_verdict** for that specific proposed ID. Use `supported`, `contradicted` or `undecidable` for each. Record the independent **source**, **date** (YYYY-MM-DD) and **notes** explaining both judgments. Address evidence alone cannot establish the exact ID. If the segment cannot be distinguished, use undecidable. These judgments never authorize edits.

### Freeze and score

Only after a person completes the first two sheets, freeze the labels and saved-page checksums. Use `--reviewer self` instead of `independent` if you labeled your own work. Do not mix synthetic data into this assessment.

```sh
.venv/bin/python -m street_consistency.evaluation freeze --reviewer independent
.venv/bin/python -m street_consistency.evaluation score
```

Keep `frozen.json` unchanged. The scorer rejects mismatched sample fields, changed labels and changed page bytes. The local `scores.json` reports the following results.

- For each spelling rule, the four-by-four table has human rows and predicted columns. Disagreement is the positive class. Misses include missing and ambiguous predictions. Regressions list IDs correct under Basic and incorrect under Expanded.
- Website results distinguish listed URLs, accessible pages, branch labels, extractions and abstention reasons. Correct requires the complete reviewed address, ignoring case and whitespace. Wrong branch means a known other address or a result from a page labeled no. Unclear extractions without a known wrong branch are excluded from reviewed precision. Usable coverage counts correct results across all 15.
- A repair is supported only when both judgments support it. Either contradiction overrides uncertainty. Show supported over decidable and reviewed over sampled, keeping undecidable cases separate. Zero denominators are reported as `not measurable`. These small samples cannot establish graph-wide accuracy.

For an offline rehearsal without human data, run `.venv/bin/python -m pytest -q tests/test_evaluation.py -k synthetic`. The rehearsal uses temporary fictional data and synthetic labels. It does not score the reserved venues.
