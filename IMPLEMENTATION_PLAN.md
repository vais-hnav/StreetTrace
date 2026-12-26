# Implementation plan for StreetTrace

**Research question.** For a fixed town and street, how does search membership change when we follow the postal address versus the linked street? How often can a listed website provide the correct branch address, and when does that evidence support a specific repair?

Build a local browser application from lookup to reviewed export. Each of the ten phases matches one [Codex prompt](CODEX_PROMPT.md). Use the [UI guide](UI_GUIDE.md) and [design preview](design/preview.html) throughout. The preview is a visual reference only. See [progress.md](progress.md) for completed work.

**After each verified phase**, update the progress log, review the staged files, commit only the StreetTrace changes and push to [StreetTrace on GitHub](https://github.com/vais-hnav/StreetTrace) following [AGENTS.md](AGENTS.md). Verify the remote commit. Keep the course data, local environment, passwords, private reviews and generated outputs out of Git. Report any blocked push separately from a successful local commit.

## 1. Establish a reproducible input

- Use Python, RDFLib and pytest. Check the actual interpreter and installed packages first. Use a project environment and pin tested versions. Put the application in `street_consistency/`, small synthetic test graphs in `tests/fixtures/` and generated files under `outputs/`.
- Accept a local Turtle file via `--data`. Resolve its path, open it read-only and record its SHA-256, triple count and distinct establishment count. Use the checksum in [progress.md](progress.md) to identify the reference snapshot. New snapshots get new counts and review records.
- Default to the local `./motores_niedersachsen_gastro.ttl` relative to the project, even when launched elsewhere. On a fresh clone, use an authorized local copy or supply its path with `--data`. Parse once per process. Fail clearly on invalid data. Build and test a tiny synthetic fixture first. If the full input is unavailable, show an actionable error. Keep test examples separate from real results. Phases 1–4 run locally. Phase 5 adds a bounded website check without an LLM.
- Build the web foundation now. Use FastAPI and Jinja with local CSS and JavaScript. Serve on loopback. Keep graph loading, comparison and repair in Python services independent of routes. Provide a launcher such as `python -m street_consistency` that prints the local URL. Write the README launch instructions as soon as the screen works.
- Display source filename, checksum, actual graph counts and input status. Use the brand, type hierarchy, spacing and visual focus states from the UI guide. Include honest loading and failure states. Avoid inactive navigation to future screens.
- Start in read-only **User mode**. When the local environment provides a nonempty `STREETTRACE_ADMIN_PASSWORD`, allow the editor to sign in to **Admin mode**. Use a server-side session and invalidate it on sign-out. Without a configured password, stay in User mode. Never expose the configured password in responses, logs, screenshots or Git. Check admin permission on the server for every protected action, including direct requests. Never accept a role supplied by the browser.

**Check** User mode by default, missing configuration, failed login, successful login, logout and rejection of an invalidated session. Verify that the reference input yields 138,218 triples and 2,604 distinct food establishments. A different checksum requires a new baseline, never a hard-coded answer.

## 2. Extract both paths without losing evidence

The source uses `schema: <https://schema.org/>` and `moto: <https://motores.ai/ontology/>`. Use the predicates exactly as recorded.

```text
schema:FoodEstablishment
  ├─ schema:URL ──────────────► website URL literal
  ├─ schema:address ──────────► schema:PostalAddress
  │                              ├─ schema:streetAddress ─► postal text
  │                              ├─ schema:addressLocality ─► town label
  │                              └─ schema:postalCode ─► postcode
  ├─ schema:streetAddress ────► moto:Street
  │                              ├─ schema:name ─► street label
  │                              └─ schema:containedInPlace ─► moto:City
  └─ schema:containedInPlace ─► moto:City
```

Use the following SPARQL as a starting point. Bind user input through RDFLib or filter the extracted records. Never interpolate unchecked text into a query.

```sparql
PREFIX schema: <https://schema.org/>
SELECT DISTINCT ?venue ?website ?city ?address ?town ?postcode ?postal ?street ?label ?streetCity
WHERE {
  ?venue a schema:FoodEstablishment .
  OPTIONAL { ?venue schema:URL ?website }
  OPTIONAL { ?venue schema:containedInPlace ?city }
  OPTIONAL {
    ?venue schema:address ?address .
    OPTIONAL { ?address schema:addressLocality ?town }
    OPTIONAL { ?address schema:postalCode ?postcode }
    OPTIONAL { ?address schema:streetAddress ?postal }
  }
  OPTIONAL {
    ?venue schema:streetAddress ?street .
    OPTIONAL { ?street schema:name ?label }
    OPTIONAL { ?street schema:containedInPlace ?streetCity }
  }
}
```

Group by venue IRI, the full identifier used in the graph. Preserve address fields under their address node and street names and cities under their street node. Multiple optional matches can produce extra rows. Deduplicate identical statements without pairing one node's fields with another's. Collect venue names separately, retaining all languages. Preserve literal tags and competing values.

Build a separate index from all typed `moto:Street` nodes keyed by their city IRI and normalized name. Store sets of street IRIs. The postal locality selects the town for search. The city IRI limits replacement candidates. Never infer a city ID from its printed name.

**Check** that 27 unlinked venues and the blank postal literal survive extraction. Read uppercase `schema:URL` as an `xsd:anyURI` literal. Count 2,273 venues with a URL and 331 without one. A second name or a shared website must never change venue counts.

**Browser outcome.** Build the real venue search list and detail screen now. Support partial name, town and full identifier. Preserve selection when returning to the list. Show both original values and the actual listed website if present. No external fetch yet. Use a short ID with a disclosure for the full IRI.

## 3. Compare names and measure search impact separately

1. **Basic comparison.** Normalize Unicode to NFC, casefold, trim and collapse whitespace. Strip an unambiguous trailing house number with an optional letter only from postal text. “Rathausstr. 4 a” becomes “rathausstr.” and “1. Südwieke 243” retains its leading “1.”. Preserve originals. For this version flag ranges like “50-52”, slash numbers like “37/38”, comma suffixes like “Kanalstraße II, 153” and multiple addresses as ambiguous. Never partially strip unsupported suffixes.
2. **Expanded comparison.** Repeat the same process, additionally expanding a terminal `str.` to `strasse` in postal street, linked name and search term. Python casefold already maps ß to ss. Test both separate and attached abbreviations. Never replace arbitrary internal substrings.
3. **Record status.** For each method, blank or absent street evidence is `missing`. Competing street names or unclear parsing are `ambiguous`. Otherwise label the name comparison `agree` or `disagree`. Record reasons. Track eligibility for repair separately. Two street IDs can share the same printed name and still block an edit.
4. **Street query.** Fix the town by postal locality for both paths. For a requested street, form sets P and L of distinct venue IDs with positive postal and linked matches. Report intersection, P-only, L-only and neither. Report missing or ambiguous evidence separately as an overlay. A single positive hit may still be unresolved. Never equate “neither” with “disagree”.

**Check** Wiesmoor / Hauptstraße against both rows of the reference table in [progress.md](progress.md). Include the actual venue IDs behind each count. For the expanded comparison, the symmetric difference contains six venues. The net change is four fewer linked hits.

**Browser outcome.** Add a status filter and comparison explanation to the venue screen. Preserve original spellings beside the result of each rule. Show an unresolved state when evidence is missing or ambiguous.

## 4. Connect venue, street and directory views

Implement venue lookup by ID or case-insensitive partial name plus town, town-and-street search, and a full scan. Show every matching ID when a name is ambiguous. Emit readable output and machine-readable rows including both raw values, normalized names, IDs, rule version, status and reason. Keep a reproducible order. Summarize counts and explicitly separate unresolved records.

In the browser, show **Venue**, **Street** and **Directory** navigation. Make each membership group a filter that reveals its venues. Switching Basic / Expanded must update counts and IDs together. Preserve town, street, comparison method, scroll and selection across drill-down. Paginate the directory. Limit the local audit download to read-only comparison results, excluding private review data and corrected datasets. Optional command-line helpers must call the same service.

**Check** that the same venue has the same graph evidence and graph status in every view. A partial name search may return several candidates. The selection for a repair must always use the full IRI.

## 5. Automatically check the selected venue’s website

In either mode, show both graph values immediately on a submitted venue lookup. Check the site asynchronously on the server, keyed by venue IRI and request ID. Keep the **Offline** switch visible before submission. Changing venue or switching offline invalidates late responses. Never send a background check because of typing, highlighting, filtering, rendering, browser history or a directory scan.

1. **Resolve the venue first.** A submitted venue search with a single match or an explicit selection from venue results triggers one lookup even for agreeing streets. If several venues match, show the IDs and wait for selection. With no URL, report `no_url`. For competing URLs, let the user choose. Street searches, full scans, scoring, exports and offline mode make zero external requests. Never substitute a general web search.
2. **Read only a few pages.** Use an HTTP client with a 10-second total budget, a 2 MiB decoded limit per page and at most three HTML pages. Start at the listed URL, then follow relevant same-site links such as Kontakt, Filialen, Anfragen or Impressum. Permit HTTP(S) only, validate public destinations at connection time and recheck every redirect. Reject private or local targets, embedded credentials and unrelated domains. Respect access restrictions and stop on blocks. Use read-only requests without credentials, forms, scripts or external JSON-LD context loading.
3. **Extract evidence.** Look for `PostalAddress` within JSON-LD associated with a business or branch. Then use BeautifulSoup and conservative patterns on visible contact blocks. Preserve the nearby branch heading, raw street, house number, postcode, town and page URL together. Never combine fields from different branches. Keep conflicting published values for review. A directory or an Impressum may identify a third party or registered office.
4. **Identify the branch before comparing streets.** Check business identity, locality and postcode. Use branch headings and house numbers to disambiguate. Never select an address merely because it agrees with the graph. Defer on several plausible branches, conflicting numbers or uncertain identity. Keep a separate flag for a directory or unconfirmed site. A listed URL alone cannot establish official ownership.
5. **Show three values.** Display postal text, linked street name and website address in one result, plus the final source link, UTC check time, extraction method and a brief reason. Normalize the extracted street using step 3. Report whether its street name matches the postal path, linked path, both or neither. Compare house number and postcode separately where available. Mark absent evidence unknown. If the website contradicts the postal address, suspend that repair for review.
6. **Fail visibly.** Distinguish offline, no URL, blocked or unreachable site, no address found, ambiguous branch, conflicting sources and usable evidence. Keep unavailable website fields empty. Only an authenticated admin can save manual website evidence. Record the observed branch address, page URL, check date and method alongside the venue ID and input checksum. Keep these records local and separate from the graph. Never fill gaps from graph values or update the graph during lookup.

**Acceptance tests.** Use mocked requests and fictional HTML. Cover a single hotel in JSON-LD, an abbreviated street in plain text, several branches with the wrong one first, headquarters only, conflicting pages, no address, timeout, unsafe redirect and missing URL. Check that the selected branch and cited page agree, that ambiguous cases stay unresolved and that lookups never mutate any triple. Assert zero requests for all offline views and unresolved venue selections. Reject manual evidence writes from User mode. Keep live demonstrations separate from reproducible tests.

## 6. Generate a suggestion only when justified

Show the same read-only candidate panel below the evidence in User and Admin modes. Show the current and proposed street, the number of matches and the reason to proceed or defer. Provide visible labels for pending proposals. No approval or export yet.

Use **only expanded disagreements** for proposals. Require one address, one current typed street, one venue city and one matching street city. Block the proposal if any is missing or multiple, even when two IDs have the same label. Look up the expanded postal street within that exact city. Keep all distinct results and reasons. A candidate must have one unambiguous name and city. Never silently discard an ambiguous match to manufacture uniqueness.

| Outcome | Action |
|---|---|
| Zero candidates | Defer. Do not fabricate a new street. |
| Multiple candidates | Show all IDs. Never select one by row order or popularity. |
| One candidate | Display a proposal. Show any other venues whose postal street and postcode support that candidate. These are internal clues. |
| Missing, ambiguous or already agreed | Explain the status. Do not change any triple. |

Restrict real changes to replacing one existing link. Attach any website observation to the proposal for the same venue. Keep graph candidates visible when evidence is unavailable, but defer the decision until the editor confirms the branch, source date and exact target. A website can support a name without identifying a physical street segment. If the site supports the existing link over the postal text, flag a possible postal error and do not propose changing the link to match that text.

**Check** the Tarmstedt, Ali Baba and Neptun cases in [progress.md](progress.md). Include a wrong-town candidate in a fixture and expect no proposal.

## 7. Review website evidence and preview corrections in Admin mode

Keep proposals read-only in User mode. Only a signed-in admin can open private evidence, record decisions or preview the proposed changes. Enforce access on the server, require same-origin writes, reject duplicate submissions and invalidate the form on sign-out. Never trust a browser-supplied path, approval state or changed triple.

1. Store `proposals.json`, a blank `decisions.csv` template and decision history under `outputs/`. Identify each proposal by the input checksum, rule version, city, venue, old street and new street IRIs. Preserve original terms and the reason. Start every decision as pending.
2. Show the website's branch address beside both graph values. Allow **approve**, **reject** and **defer**. An approval requires the proposal ID, reviewer, timestamp, source URL, date checked, extraction method, observed address, branch confirmation and an explicit reason for that exact street ID. A dated manual reading of the branch website can supply missing evidence. If the branch is uncertain, the evidence conflicts or the same-city candidate is no longer unique, block approval and explain why.
3. Recompute the candidate on the same input. Preview the old and new triples and affected searches before saving the decision. Reject stale, duplicate, contradictory, incomplete or mismatched approvals. Keep the graph untouched. This phase writes no Turtle files.

**Check** an isolated fictional case from pending through preview and a recorded decision. Test cancellation, rejection, deferral, missing evidence, wrong-branch evidence, a stale proposal, signed-out access and direct User-mode requests. Confirm the graph and input checksum stay the same throughout.

## 8. Create a corrected Turtle dataset in Admin mode

Add a separate **Create corrected dataset** action. Only an authenticated admin can confirm the export or retrieve the resulting dataset and private change log. Keep those files outside the static web root.

1. List approved changes with their evidence, show the number of cases still unresolved and preview exactly which links will change. Require explicit confirmation for this set. With no valid approvals, leave the action unavailable. Pending, rejected and deferred cases remain unchanged.
2. At confirmation, recheck the session, source checksum, rule version, recorded decisions, branch website evidence and exact street IDs against the preview. Require the Phase 6 eligibility checks and Phase 7 approval for each venue. Abort the whole export on stale, duplicate or invalid input and show the reason. Do not fetch websites during export.
3. Work on a separate graph. For each approved venue remove only `(venue, schema:streetAddress, oldStreet)` and insert `(venue, schema:streetAddress, newStreet)`. Preserve postal literals, language tags, street names and every other triple. Never invent a street.
4. Write a new version under `outputs/exports/` with a server-generated unique name, for example `StreetTrace-<UTC>-<version>.ttl`. Reject collisions and paths that alias the input or another export. Record input and output checksums, version, time, reviewer, approval IDs, evidence sources and dates, exact-target reasons and removed and added triples in the associated change log.
5. Reopen the Turtle file and compare the full graph difference with the approved changes. For N distinct approved venues require exactly N specified removals and N specified additions. Only offer the files once both the dataset and log have passed validation. On failure, leave the input and all earlier versions intact. Keep the current session on the original snapshot. To inspect the new version, open it separately with `--data`.

**Check** with isolated synthetic approvals for one and several venues. Include a neighbour sharing the old street. Compare both affected searches and prove that reversing the logged edits on a test copy recovers the original graph. Test cancelled confirmation, tampered evidence, stale input, repeated submission, output collision, failed verification, logout and direct User-mode requests. None may produce a usable new version. For the real Tarmstedt proposal, the expected effect of approval is one more linked result on Poststraße, one fewer on Hauptstraße, no postal changes and no change to Tarmstedter Hof. Treat this as a prediction until a real edit is approved and checked.

## 9. Prepare evaluation and complete UI quality checks

Build and exercise scoring with synthetic labels first. Leave human scores pending until Phase 10. Run the entire browser checklist in [UI_GUIDE.md](UI_GUIDE.md). Have a fresh reviewer inspect the workflow, fix issues and repeat the affected tests.

- **Reference cases.** Wiesmoor and Tarmstedt are development examples. Use them for reproducibility and demonstrations only.
- **Independent assessment.** Reserve all venues from Blender, Borkum and Dahlenburg, five each in this snapshot. Generate `review.csv` with venue ID, raw texts, locality, postcode and blank label and notes fields. Exclude system predictions and proposals. A person judges whether the names denote the same street using the four statuses, without seeing the scan. Freeze labels before scoring. Disclose self-labelling. Do not tune on these cases.
- **Detection.** Compare each method with the same 15 labels in a four-by-four count table. Show correctly flagged, falsely flagged and missed disagreements, including disagreements missed through abstention. Report missing and ambiguous predictions separately. Give denominators and use “not measurable” for zero denominators. Show any regressions.
- **Website evidence.** On the same 15 venues, separately record URL availability, page access, branch identification and address extraction. A reviewer labels page evidence before seeing extracted values. Compare against the same dated content. Report correct branch addresses out of reviewed extractions, wrong-branch count, and usable results out of 15, with reasons for abstaining. Exclude synthetic examples from real results. A matching street label alone is insufficient.
- **Repair.** Separately take the first five proposals by sorted venue IRI outside the development and assessment towns, or all if fewer. Freeze the selection before checking sources. Have a person check the branch address and the particular target separately. Record supported, contradicted and undecidable outcomes. Report supported / independently decidable proposals and reviewed / sampled. Approval alone is not independent validation. Keep zero or unknown outcomes visible. This small sample cannot establish graph-wide accuracy.

## 10. Score genuine reviews and prepare the handoff

Check the reviewer input, source fingerprint and frozen case IDs before scoring. Report measured results separately from fixture tests and observations. If some labels are unavailable, record the missing evidence and finish all independent work.

Run the tests and README in a clean environment. Document data access, commands, limitations and the graph diagram. Show a User-mode lookup, admin sign-in, a blank decision, a preview, a synthetic export, sign-out and scoring. Prepare the introduction, KG, application, evaluation with observed results, and reflection for the course PDF. Include code/data access, a run README and group members. See [progress.md](progress.md) for dates. Keep human decisions and final submission with the student.

## Later experiment — optional Gemini Flash fallback

Leave this off by default. After evaluating the local extractor, test Gemini only on readable pages where deterministic extraction found no usable address. With explicit opt-in, send a minimal public address excerpt, never the graph. Require a structured result and supporting text present in that excerpt. Reapply the same branch and conflict checks. No model result can override ambiguity or authorize a repair. Measure additional correct extractions and wrong-branch errors on the same pages. With no key, a quota failure or invalid output, retain the original result.
