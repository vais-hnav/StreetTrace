# StreetTrace · Phase prompts

Open **`StreetTrace/`** in Codex. Copy one block per chat. Start at the first unfinished phase in [progress.md](progress.md). Use the [resume prompt](#resume-an-interrupted-phase) for a partial phase or a pending push. The [README](README.md) explains how to use a local Turtle file. The [interactive preview](design/preview.html) uses seven sample records.

**User mode** is read-only. **Admin mode** requires sign-in. Both modes can inspect website evidence from Phase 5. Only an admin can record evidence, decide on changes in Phase 7 and [create a corrected Turtle dataset in Phase 8](#phase-8--create-a-corrected-turtle-dataset-in-admin-mode). The original always stays intact.

**After every phase**, run the relevant tests and browser checks, update the log, inspect the staged changes and follow the [GitHub checklist](AGENTS.md#github-after-each-phase). Commit and push only the verified StreetTrace changes to [vais-hnav/StreetTrace](https://github.com/vais-hnav/StreetTrace). Keep data, credentials, private reviews and generated outputs local. Verify the remote commit and share its link. Leave failed pushes pending for the resume prompt.

## Phase 1 · Launch the local web app

```text
Work only in StreetTrace/ (if already inside it, stay there). Read AGENTS.md, progress.md, PROJECT_PLAN.md, IMPLEMENTATION_PLAN.md and UI_GUIDE.md. Follow their one-phase workflow. Implement Phase 1 only.

Show me what we are building and why. Inspect the local Turtle file, verify its fingerprint, set up the Python environment and test a tiny synthetic graph first. Build the first working browser screen using the local UI guide. Show real dataset name, status and counts. Handle missing or invalid input honestly. Default to read-only User mode. Enable Admin sign-in only when STREETTRACE_ADMIN_PASSWORD is configured locally. Use an expiring server-side session and protect every admin endpoint, including the action to check whether the source file changed on disk. Check failed sign-in, expiry, logout and denied direct requests. Never commit credentials. Run the tests and open the page at desktop and mobile sizes. Fix visible issues, save evidence and give me the exact launch command and local URL.

Explain the main files.

After verification, update progress.md. Follow AGENTS.md to commit and push only the Phase 1 StreetTrace changes to origin. Verify the remote commit, share its link and stop.
```

**Try it.** Start the server and look for 2,604 venues and 138,218 triples. The page should say which file supplied them.

## Phase 2 · Find a venue and inspect its records

```text
In the StreetTrace project read AGENTS.md, progress.md, PROJECT_PLAN.md, IMPLEMENTATION_PLAN.md and UI_GUIDE.md. Implement Phase 2 only. Explain both address paths. Use RDFLib and SPARQL on the local TTL. Keep missing values, multiple names, city IDs and schema:URL. In both User and Admin modes, build a working venue lookup by name and town with an accessible results list. Show the selected venue's two raw street values and source identifiers. Keep this phase offline.

Test duplicate names, missing values and the URL counts. Inspect the UI with real data on desktop and mobile. Give me a search to try.

After verification, update progress.md. Follow AGENTS.md to commit and push only the Phase 2 StreetTrace changes to origin. Verify the remote commit, share its link and stop.
```

**Try it.** Search for SAM Urban Baker in Tarmstedt. Check that you can see both Poststraße 1 and Hauptstraße. Ali Baba in Wiesmoor has no listed URL.

## Phase 3 · Explain why street names agree or differ

```text
In the StreetTrace project read AGENTS.md, progress.md, PROJECT_PLAN.md, IMPLEMENTATION_PLAN.md and UI_GUIDE.md. Implement Phase 3 only. Build and test the basic and expanded street comparisons. Preserve originals, distinguish agree, disagree, missing and ambiguous, and show how a spelling rule affects the selected record. Explain changes using plain language and text labels, not colour alone. Prove the two Wiesmoor reference rows from the graph without using reference values in application logic.

Run tests, inspect the browser and explain one abbreviation and one unresolved case.

After verification, update progress.md. Follow AGENTS.md to commit and push only the Phase 3 StreetTrace changes to origin. Verify the remote commit, share its link and stop.
```

**Try it.** Check that Pizzeria Tulipano agrees, SAM differs and Landgasthaus Specht shows a missing street link.

## Phase 4 · Compare streets and scan the directory

```text
In the StreetTrace project read AGENTS.md, progress.md, PROJECT_PLAN.md, IMPLEMENTATION_PLAN.md and UI_GUIDE.md. Implement Phase 4 only. Make Venue, Street and Directory usable in the browser through the same local comparison service. Add the town and street search, spelling switch, four clickable membership groups, full scan, filters and drill-down. Preserve selection, filters, focus and scroll when I return. Keep everything offline. Use the preview as visual direction and the real data as the source of truth.

Test the Wiesmoor counts with both spelling rules and both access modes, keyboard navigation and a narrow screen. Show what changed and why.

After verification, update progress.md. Follow AGENTS.md to commit and push only the Phase 4 StreetTrace changes to origin. Verify the remote commit, share its link and stop.
```

**Try it.** Search for Hauptstraße in Wiesmoor. Expanded mode gives 11 both, 5 postal only, 1 linked only and 13 neither. Open the linked-only group and return without losing your search.

## Phase 5 · Check the selected venue's website

```text
In the StreetTrace project read AGENTS.md, progress.md, PROJECT_PLAN.md, IMPLEMENTATION_PLAN.md and UI_GUIDE.md. Implement Phase 5 only. In both User and Admin modes, check a single confirmed venue’s listed schema:URL within the plan's request limits. Run extraction on the server. Display the graph immediately, then the branch address, source, check time, method and reason in the same view. Provide an offline control. Only a signed-in admin may save a manual website observation with the venue ID, input checksum, observed branch address, source URL, date and method. Test that User mode cannot save evidence. Never fetch while typing, scanning, changing filters or selecting among unresolved matches. Prevent stale results after switching venues.

Test using mocked pages including multiple branches, conflicts, no URL, slow responses and failures. Check the browser states at two sizes. Keep Gemini disabled.

After verification, update progress.md. Follow AGENTS.md to commit and push only the Phase 5 StreetTrace changes to origin. Verify the remote commit, share its link and stop.
```

**Try it.** Select Landgasthof Evering in Emsbüren. Look for an address with a source or a clear explanation of why the check failed. Turn on offline mode and repeat.

## Phase 6 · Inspect possible corrections

```text
In the StreetTrace project read AGENTS.md, progress.md, PROJECT_PLAN.md, IMPLEMENTATION_PLAN.md and UI_GUIDE.md. Implement Phase 6 only. Show read-only proposals in both User and Admin modes. Show why a street is a candidate, identify the exact city and current and proposed street IDs, and explain why the editor should defer a case. Require a single eligible current link and a unique same-city replacement after expanded comparison. Keep website evidence separate from street identity. Do not apply edits or generate approvals.

Test SAM, Ali Baba, Neptun, a wrong-city street and contradictory website evidence. Inspect blocked and pending states.

After verification, update progress.md. Follow AGENTS.md to commit and push only the Phase 6 StreetTrace changes to origin. Verify the remote commit, share its link and stop.
```

**Try it.** SAM has one possible replacement in the graph, Ali Baba has none and Neptun has five possible street IDs. No row should be approved.

## Phase 7 · Review website evidence in Admin mode

```text
In the StreetTrace project read AGENTS.md, progress.md, PROJECT_PLAN.md, IMPLEMENTATION_PLAN.md and UI_GUIDE.md. Implement Phase 7 only. Keep proposals read-only in User mode. In Admin mode show both graph values beside the branch website evidence. Offer approve, reject and defer. Start pending, require an explicit human decision and preview the exact old and new triples and affected searches. Never approve on my behalf.

Require a confirmed branch, dated website source, observed address, extraction method and a reason for the exact target ID. On the server recheck the session, input checksum, rule version, venue, current link and unique same-city candidate. Block incomplete, ambiguous, conflicting, stale or duplicate approvals. Keep the decision history private. Save decisions without changing the graph or writing a Turtle file.

Test the browser with isolated synthetic decisions, including cancellation, deferral, rejection and missing evidence. Prove that User mode, signed-out sessions and cross-origin requests cannot save a decision. Verify the source checksum remains unchanged.

After verification, update progress.md. Follow AGENTS.md to commit and push only the Phase 7 StreetTrace changes to origin. Verify the remote commit, share its link and stop.
```

**Try it.** In a fictional example, inspect the proposed link and defer it. Sign out and check that private review controls have disappeared.

## Phase 8 · Create a corrected Turtle dataset in Admin mode

```text
In the StreetTrace project read AGENTS.md, progress.md, PROJECT_PLAN.md, IMPLEMENTATION_PLAN.md and UI_GUIDE.md. Implement Phase 8 only. Build an admin-only “Create corrected dataset” action using the recorded Phase 7 decisions. Show the original filename and checksum, unresolved count, approved venues, website evidence, current and proposed street IDs and the exact changes. Ask for explicit confirmation of that set. Keep User mode read-only and deny direct access to private files and endpoints.

On the server revalidate the session, source fingerprint, rule version, each human approval, website address for that branch and the exact unique same-city target. A dated manual reading of the branch website is allowed. Stop on stale, conflicting, duplicate or invalid approvals. With no valid approvals, create nothing. Do not fetch websites during export. Leave all pending, rejected and deferred cases untouched.

In a separate graph replace only the approved venue-to-street links. Preserve postal literals, language tags, shared streets and every other triple. Write a new uniquely versioned StreetTrace-<UTC>-<version>.ttl under outputs/exports/ and a private change log with both checksums, reviewer, evidence, reasons and exact triple changes. Never overwrite the input or an earlier export. Reopen the file and verify exactly one specified removal and addition per approved venue before allowing the admin to download the dataset and log. Keep the original loaded. Show how to reopen the new file with --data.

Use only synthetic approvals in isolated tests. Exercise one and multiple corrections, a shared neighbour, unchanged searches for unrelated venues, rollback, expired access, cancellation, stale input, output collisions, repeat submissions and failed verification. Inspect both modes on desktop and phone. Show the verified difference and explain remaining unresolved records.

After verification, update progress.md. Follow AGENTS.md to commit and push only the Phase 8 StreetTrace changes to origin. Verify the remote commit, share its link and stop.
```

**Try it.** Create a corrected copy from the fictional example. Reopen it and compare both street searches. Confirm the neighbour and original file are unchanged. Sign out and verify that the export and private log are inaccessible.

## Phase 9 · Evaluate the app and refine the UI

```text
In the StreetTrace project read AGENTS.md, progress.md, PROJECT_PLAN.md, IMPLEMENTATION_PLAN.md and UI_GUIDE.md. Implement Phase 9 only. Prepare the blank 15-venue review sheet without predictions and a separate proposal sample. Build the scoring workflow for internal agreement, website extraction and repairs. Test it using clearly marked synthetic labels. Leave all real scores pending until human labels exist.

Run the full browser acceptance checklist in UI_GUIDE.md. Inspect desktop and mobile screenshots, keyboard flow, loading and failure states. Have a fresh reviewer critique usability and data integrity. Fix problems and rerun checks. Document setup and the demo. Explain exactly what I need to label. Test access restrictions in both modes and the Phase 8 export checks.

After verification, update progress.md. Follow AGENTS.md to commit and push only the Phase 9 StreetTrace changes to origin. Verify the remote commit, share its link and stop.
```

**Try it.** Open the blank worksheet before viewing predictions. Check that the demo works without internet access.

## Phase 10 · Score real results and prepare the handoff

```text
In the StreetTrace project read AGENTS.md, progress.md, PROJECT_PLAN.md, IMPLEMENTATION_PLAN.md and UI_GUIDE.md. Work on Phase 10 only. Verify genuine reviewer inputs and score the frozen cases where evidence is available. If labels are missing, finish the independent work, list the exact missing inputs and leave the affected results pending. Never invent results or approvals.

Rehearse the UI demonstration from a clean start, rerun tests and check the source checksum. Prepare the README, ontology diagram, evidence summary and a course report draft using only verified results. Distinguish demonstrations from evaluation. Explain limitations and remaining human decisions. Leave the course submission, private report and supporting data local.

After verification, update progress.md. Follow AGENTS.md to commit and push only the Phase 10 StreetTrace changes to origin. Verify the remote commit, share its link and stop.
```

**Try it.** Follow the README in a clean environment. Trace one claim back to the underlying graph, one observation to its source, and one measured result to the corresponding reviewer label.

## Resume an interrupted phase

```text
Open StreetTrace/ if needed. Read AGENTS.md, progress.md, PROJECT_PLAN.md, IMPLEMENTATION_PLAN.md and UI_GUIDE.md. Inspect the local files, tests, current branch and remote. First check whether the last verified phase still needs its GitHub push. If so, verify the existing commit and push it without duplicating work, then report the remote commit and stop. Otherwise identify the first unfinished phase and resume only that block in CODEX_PROMPT.md. Preserve completed work. Explain changes, run checks, fix regressions and update progress.md. Commit and push only this phase’s verified StreetTrace changes to origin per AGENTS.md. Verify the remote commit, report its link and stop. If all ten phases and pushes are done, summarize remaining human tasks without adding features.
```

Gemini is a separate, optional experiment after the baseline. No phase needs a model key.
