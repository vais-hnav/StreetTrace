# StreetTrace

StreetTrace helps editors investigate conflicting street addresses in an RDF knowledge graph. A venue may appear in a postal search and disappear when the directory follows its linked street.

**Available now.** The local app opens a Turtle file, shows its checksum and counts venues, streets and triples. User mode is read-only. An administrator can sign in to check whether the source has changed since it was loaded. Both modes leave the file untouched.

**Planned.** Venue and street search, website checks for a selected branch, admin review and verified export to a new Turtle dataset. The [interactive preview](design/preview.html) illustrates the future workflow with seven examples. Open it locally to try it without a server.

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

The [reference snapshot](progress.md#local-sources) has 2,604 venues, 2,261 streets and 138,218 triples. A missing or invalid file produces a message with recovery instructions.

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
```

The browser checks use headless Google Chrome with a temporary profile. For Playwright Chromium, run `.venv/bin/python -m playwright install chromium` and set `BROWSER_CHANNEL=""` before the browser command. Screenshots go to `outputs/ui/phase-1/`. The suite can run with only the fixture. The full reference checks require the local course snapshot.

## Continue development

Read the [project plan](PROJECT_PLAN.md), [implementation plan](IMPLEMENTATION_PLAN.md), [UI guide](UI_GUIDE.md) and [progress log](progress.md). Copy the next block from [the ten Codex prompts](CODEX_PROMPT.md). In Phase 5, both modes will check a selected venue’s listed website. In Phase 7 an admin will decide on individual proposals. [Phase 8](CODEX_PROMPT.md#phase-8--create-a-corrected-turtle-dataset-in-admin-mode) will create and verify a new version while preserving the original graph and prior exports.

After each verified phase, follow the [GitHub checklist](AGENTS.md#github-after-each-phase) to review, commit, push and verify the project changes. Keep real datasets, evidence, decisions, exports, credentials and generated files local.
