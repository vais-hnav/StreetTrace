# UI guide · StreetTrace

Design for the person who has to decide whether an address deserves a second look. In one screen they should be able to identify the venue, compare its street names, see the source and understand the next safe action.

## Visual reference

[Open the interactive preview](design/preview.html) in a browser. It works directly from disk. Type “Wiesmoor”, select Neptun and open **Inspect graph identifiers**. Reset the search and compare the bakery. On a phone, use **Back to venues**.

Use the captured [desktop](design/desktop.png) and [phone](design/mobile.png) views as layout references when comparing screenshots of the implementation.

The seven static examples illustrate layout and interaction. The preview does no live lookup or editing. Its sample list and past manual evidence must never supply production results. Keep it separate from the application.

| Element | Design decision |
|---|---|
| Identity | A street sign in warm yellow on a deep green bar. Show StreetTrace and the active mode. Keep sign-in or sign-out easy to reach. Make the Offline control distinct from the access mode. |
| Layout | On desktop use a centred canvas about 1,200 px wide. Keep search and results in the left third and the selected record in the remaining space. Put the evidence above the proposed action. |
| Narrow screens | Stack labels above values as space tightens. Below about 730 px show the list or the detail view. Preserve search text, filters, scroll position and keyboard focus on return. |
| Typography | Local system sans serif for values and controls. A restrained serif for the page title. Use readable text for names, tabular digits for counts and wrapping monospace for expanded identifiers. |
| Colour | Pine `#103932` for header and primary actions, ink `#172e2b`, background `#f3f6f4`, white surfaces, pale green selection `#e2f2eb`. Use amber for disagreements, green for agreement and slate for missing data. Include a distinct icon and text for each state. |
| Spacing and controls | Use an 8 px spacing rhythm, thin borders, visible selection and restrained corners. Keep touch targets around 44 px. Avoid excessive panels, decorative charts and large banners that push the evidence out of view. |

## User and Admin modes

Start in **User mode**. Show the dataset overview and, as they become available, search, website checks and read-only proposals. When admin access is configured, offer sign-in with a labelled password field. A failed sign-in keeps the user in read-only mode and explains how to retry. Without a configured password, keep the app usable in User mode.

In **Admin mode**, show the active mode and a clear way to sign out. Only an authenticated admin can save manual website evidence, record decisions, create a corrected dataset or access its files. Add these actions only in the phases that implement them. When the session ends, clear private information and return to User mode. Never let a change of mode trigger a website request or a review decision.

## Interaction contract

1. **Find a venue.** Search locally as the user types. Show town and postcode. Disambiguate duplicates with full address and ID. Never interpret a highlighted first match as permission to visit its website. From Phase 5, submitting a single match or explicitly choosing one venue in either mode starts the website check, unless offline.
2. **Read the evidence.** Keep the original postal text, linked name and published address aligned in separate rows. Label each source. Open the full IRIs on demand. Clearly distinguish “Names agree”, “Streets differ”, “Missing data” and “Ambiguous”. Explain the comparison without jargon. A badge saying “Verified” would overstate what the street text proves.
3. **Handle slow and failed checks.** Display local results immediately. Restrict loading and retry to the website row. Show the final source link, time and method on success. Use different messages for “No listed website”, “Site did not respond” and “Could not identify the branch”. Discard late results when selection changes. In Admin mode, allow a manual website observation with its source URL and date. Label its method clearly. Street and directory screens stay offline.
4. **Compare streets.** Keep the town, street and comparison method visible. Opening a group lists its venues. Switching method updates all four counts and results together. Explain that an entry may match neither street search while its internal data remains incomplete.
5. **Scan the directory.** Page the full result set, show the current range and active filters, offer reset and label what the audit download contains. A scan must never trigger bulk website checks.
6. **Inspect a proposal.** Show the current and proposed street IDs side by side in both modes. Explain why a case has zero, one or several possible matches. A single candidate still needs a decision.
7. **Review in Admin mode.** In Phase 7, show the branch website evidence beside the two graph values. Ask for the exact street ID rationale and show the before and after preview. Offer **Approve**, **Reject** and **Defer**. Explain missing or conflicting evidence and keep approval unavailable until resolved. Saving a decision leaves the dataset unchanged.
8. **Create a corrected dataset in Admin mode.** In Phase 8, preview the approved changes and unresolved count. Require separate confirmation before creating a new Turtle file. Show the new filename, version, verified counts and change log after the export passes verification. State which dataset is currently loaded. Cancellation or failure leaves the source and previous versions untouched. Mark synthetic demonstrations conspicuously.

## Browser checks before closing a phase

Complete the applicable rows. Record the viewport, scenario, result and screenshot path in [progress.md](progress.md). Save test screenshots locally under `outputs/ui/phase-N/`. Use synthetic or public data for captures. Run browser tests against the actual app. Keep captures, credentials and reviewed datasets out of the public GitHub repository.

| Check | Expected behaviour |
|---|---|
| Layout | Inspect 1,440 × 900, 768 × 1,024 and 390 × 844 plus the 320 px boundary. At 200% zoom no essential content disappears. Long German names and full IRIs wrap without horizontal page scroll. |
| Keyboard | Tab through search, groups, results, evidence, forms and confirmation in a logical order. Enter or Space activates controls. Escape or Back restores focus. A visible focus ring never disappears behind a panel. |
| Accessibility | Use real headings, buttons, inputs and labels. Announce loading, count changes and errors with accessible status regions. Use text and symbols with sufficient contrast. Respect reduced motion. |
| Recovery | Empty results offer reset. A missing file shows how to correct the path. Switching venues mid-request never attaches evidence to the wrong venue. Offline use generates no external requests. |
| Data integrity | Confirm the Wiesmoor counts for Basic and Expanded comparisons in both User and Admin modes. Neptun has five possible street IDs. Ali Baba has no website. A missing address stays missing. The bakery's unique candidate still needs a reviewer. |
| Mode access | Test the default view, missing admin configuration, failed login, successful login and logout. Verify that User mode cannot access private forms, data or exports, including via direct requests and Back after sign-out. |
| Review safety | On synthetic data, cancel, defer, reject and attempt a stale approval. Verify each leaves the graph untouched. Saving a valid decision also leaves the graph unchanged. |
| Export safety | Confirm one approved correction in a fresh synthetic dataset. Verify one link replacement, an unchanged neighbour and the original checksum. Test cancellation, duplicate submission, failed verification and a session ending during confirmation. |

If a check cannot run, state the limitation and keep it open. Fix visual or behavioural defects and rerun the affected check before marking it complete.
