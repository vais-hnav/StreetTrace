# StreetTrace · Progress

**Status on 26 December 2026** — Phase 1 is complete. StreetTrace loads a local Turtle file in User mode. A signed-in admin can recheck the file against the loaded snapshot. The [design preview](design/preview.html) uses separate sample data. Website lookup, human decisions and corrected datasets are planned for Phases 5, 7 and 8.

**Next action** — Start [Phase 2](CODEX_PROMPT.md#phase-2--find-a-venue-and-inspect-its-records). Use [the resume prompt](CODEX_PROMPT.md#resume-an-interrupted-phase) for a partial phase or a pending push. Verify the [GitHub](https://github.com/vais-hnav/StreetTrace) commit after every phase.

## Milestones

- [x] Read slides 11–18 and distinguish the assignment from the proposed address review application.
- [x] Inspect raw records, compare both spelling rules in Wiesmoor and check two streets in Tarmstedt.
- [x] Write the [project plan](PROJECT_PLAN.md), [implementation plan](IMPLEMENTATION_PLAN.md), [agent instructions](AGENTS.md) and build prompt.
- [x] Check URL coverage and add the website lookup to all five handoff documents.
- [x] Organize the project folder, verify the local copy, add the phase prompts and check the read-only design preview.
- [x] Check ten randomly selected restaurants and their listed sites separately from the reserved evaluation.
- [x] 1. Launch StreetTrace with dataset status, error recovery, read-only User mode and authenticated Admin mode.
- [ ] 2. Extract both paths and schema:URL. Search real venues in the browser.
- [ ] 3. Compare street names and explain each status. Reproduce the reference counts.
- [ ] 4. Connect Venue, Street and Directory views. Verify filter and focus restoration.
- [ ] 5. Check the listed site for one selected venue. Test failures, stale responses and offline mode.
- [ ] 6. Display eligible candidates and explain every reason to defer.
- [ ] 7. Review website evidence, record admin decisions and preview changes without editing the graph.
- [ ] 8. Let admins create a verified, versioned corrected Turtle dataset and private change log from approved corrections.
- [ ] 9. Prepare the blank comparison sheet, exercise scoring with fixtures and complete the browser audit.
- [ ] 10. Score genuine labels when available, verify a clean launch and prepare the report handoff.
- [ ] Optional later experiment. Evaluate Gemini Flash on difficult pages only after the non-LLM baseline.

## Local sources

The local reference input matches the original course copy byte for byte. It stays outside Git. See the [README](README.md#use-the-course-dataset) for setup. The course PDF is a separate reference and is not required at runtime.

- Course brief — `Project_Introduction.pdf`. Slide 18 warns about unreliable street data. The review and repair workflow is our project choice.
- Input — `./motores_niedersachsen_gastro.ttl`, 10,038,628 bytes. SHA-256 `0eb8c75ff065e7f8c002e2f8bf6db899b4681fb53c3d47212761828f3acd780c`. The source files remain unchanged.

## Read-only observations · 26 December 2026

RDFLib 7.6.0 parsed 138,218 triples, 2,604 distinct food establishments and 2,261 typed streets. There are 27 venues with no linked street and one further venue with a blank postal street. Some 86 venues have two names. Count IDs. Of the street entries, 234 are linked by multiple venues.

**Website coverage.** There are 2,273 venues with a listed `schema:URL` and 331 without one. The 2,106 distinct URL values include 71 shared by 238 venues. A hotel search should resolve the branch first. These counts describe the file only. The ten-restaurant pilot below checked a few pages manually. Automated extraction accuracy remains unmeasured.

**Wiesmoor, Hauptstraße** — Both searches used the same 30 venues selected by postal locality. We compared the postal street with the name on the linked street. Both methods removed simple house numbers and ignored case. The expanded run also recognized terminal “str.”.

| Method | Both | Postal only | Linked only | Neither | Postal total | Linked total |
|---|---:|---:|---:|---:|---:|---:|
| Basic | 11 | 3 | 1 | 15 | 14 | 12 |
| Expanded | 11 | 5 | 1 | 13 | 16 | 12 |

**Tarmstedt** — Among four venues, the expanded comparison for Poststraße returned three postal matches and two linked matches. Hauptstraße returned one postal match and two linked matches. SAM Urban Baker explains both differences. These are search memberships. They do not establish which addresses are correct.

**Development examples.** IDs below are relative to `https://motores.ai/resource/`. Use `City/{id}` for cities and `street/{id}` for streets.

| Venue and ID | Postal text | Linked label | What to check |
|---|---|---|---|
| Pizzeria Tulipano · `Gastro_g_100009440` | Hauptstraße 158 | Hauptstraße | Agreement. No proposal. |
| Landgasthof Evering · `Gastro_g_100006218` | Lange Straße 24 | Akzent Hotel Landgasthof Evering | Hotel lookup in Emsbüren. Show the listed website's result or explain failure. No same-city Lange Straße entry exists in this snapshot. |
| SAM Urban Baker · `Gastro_g_100011140` | Poststraße 1 | Hauptstraße | In Tarmstedt, city `965609`, one Poststraße entry `660902475` is a candidate to replace `815877491`. No approval. |
| Ali Baba · `Gastro_g_100009441` | Kornblumenweg 2 | Hauptstraße | No listed site. Expect `no_url` and no request. No Kornblumenweg candidate in Wiesmoor, city `898631`. Defer. |
| Neptun · `Gastro_g_100010298` | Hauptstr. 201 | Neptun | Five Hauptstraße entries in Wiesmoor after abbreviation handling. Defer. |
| Landgasthaus Specht · `Gastro_g_100037195` | Egge 8 | Absent | Missing link. |
| Rangerstation Scharfenstein · `Gastro_g_100011953` | Empty string | Scharfenstein | Missing postal information. |

**Bakery evidence, checked 26 December 2026.** The Tarmstedt section of the [bakery branch page](https://www.sam-urbanbaker.de/anfragen/) lists Poststr. 1, 27412 Tarmstedt. The existing graph links two other venues at Poststr. 15 and Poststraße 3a to street `660902475`. Tarmstedter Hof shares the old street `815877491`. These internal links provide context. The website supports the branch address without certifying a street ID. No real link has been approved or changed.

## Evaluation and submission

Reserve Blender, Borkum and Dahlenburg, five venues each, for a 15-record assessment separate from the examples. Record website coverage, correct addresses, wrong branches and abstentions on those same 15 records. Check up to five other candidate links separately, following Phase 9. Labels, extraction scores, proposal verification and before/after repair results are pending. Both sample sizes are project choices.

The course accepts groups of 1–3. The report route requires a 3–8 page PDF excluding references and appendices. The alternative requires signing up by 24 January 2027, presenting for up to 10 minutes on 26 January and submitting final slides as PDF. Both routes require code and data access, a simple run README and member list by **9 February 2027**.

## Work log

| Date | Completed and checked | Still open |
|---|---|---|
| 2026-12-26 | Reviewed the brief, ran read-only RDFLib and SPARQL probes, checked the example IDs and comparison counts, drafted the handoff. | No application, test suite, reviewer decisions or submission yet. |
| 2026-12-26 | After independent critique, clarified the two comparison methods, street identity, review conditions and separate evaluation samples. Ran the query printed in step 2 against the reference data and checked both Wiesmoor rows and both Tarmstedt streets. | Implementation step 1. The checks were exploratory runs, not a finished program. |
| 2026-12-26 | Planned the automatic website checks now in Phase 5, with an offline fallback, manual review and optional later Gemini extraction. Profiled the listed URLs in the graph. | Build from step 1. The website feature is planned only. |
| 2026-12-26 | Created the standalone folder, compared SHA-256 digests, prepared the per-phase prompts and tested the offline HTML preview with Playwright at widths 320, 390, 768, 1024 and 1440. All seven selections, filters, escape/back, empty results, identifier expansion and zero background requests passed. | Start Phase 1. Preview tests cover sample interactions only. |
| 2026-12-26 | Restaurant feasibility check (local file `outputs/feasibility-20261226/restaurants.md`) with `.venv/bin/python -` and seed 20261226, excluding the three reserved towns. Of ten comparable restaurants, five agreed under the basic rule and six after expansion. Three disagreements had no target and one had two. The wider offline check found 59 unique same-city candidates. Reproduced both Wiesmoor rows and both Tarmstedt streets. Reviewed eight listed URLs individually. Four business pages supplied relevant addresses, one directory postcode conflicted and three pages were inaccessible here. `shasum -a 256 motores_niedersachsen_gastro.ttl` matched. After creating the missing temporary parent folder, `.venv/bin/python -m pytest -q -p no:cacheprovider --basetemp=outputs/feasibility-20261226/test-tmp` passed all 10 existing tests. | Exploratory only. No UI change or screenshots, automatic extraction score, human approval or graph edit. Continue the existing build phase. Phase 5 is explicit in the prompts. |
| 2026-12-26 | Phase 1. Renamed the project and preview to StreetTrace. Added User and Admin modes, session expiry, sign-out and a read-only source check. Updated all ten phase prompts and the resume instructions with the project-only GitHub workflow. `.venv/bin/python -m pytest -q` passed 16 tests. The local reference still has 2,604 venues, 2,261 streets and 138,218 triples. | Phase 2 is next. No website extraction, admin decisions or dataset exports were performed. |
| 2026-12-26 | `.venv/bin/python tests/browser_check.py` passed with headless Chrome 159 after making the loading-state check wait for the real data request. Tested 1440 × 900, 768 × 1024, 390 × 844, 320 × 700 and a 720 × 450 viewport at double pixel density. Checked keyboard controls, loading, missing and invalid file recovery, failed and successful login, source verification, logout across tabs and Back. Screenshots are local in `outputs/ui/phase-1/`. | The double pixel density check approximates 200% zoom. No physical phone or screen reader test. |
| 2026-12-26 | Checked a clean copy of the staged project with `git checkout-index`. Changed pytest's temporary directory so the first run works without the ignored outputs folder. The clean copy passed 15 tests with one expected reference-data skip. The full local copy passed all 16. Checked all relative documentation links, numbered prompts, `git diff --cached --check`, ignored data paths and the original SHA-256. | Real course data and generated files remain local. The fictional `tests/fixtures/tiny.ttl` is the only tracked dataset. |

Append an entry after each session with commands run, evidence, limitations and the next step. Keep the status line and checklist current. Do not mark an unrun test as passed.
