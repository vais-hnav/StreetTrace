# StreetTrace

## What we are trying to solve

Imagine maintaining a tourism directory. Someone asks for businesses on Poststraße in Tarmstedt. The postal addresses give three results. The directory's street listings give two. The missing result is SAM Urban Baker. Its postal address says Poststraße 1, but its street listing points to Hauptstraße.

**Which venues disappear or appear when we switch between these two searches? Which address does the business publish?** StreetTrace will show the two directory entries alongside the address published on the venue's website. A directory editor will decide whether the evidence supports a change.

## Two ways to use StreetTrace

**User mode** opens by default. Anyone using the local app can inspect the loaded dataset. As the search features become available, users can compare streets, look up individual venues, check their listed websites and see why a correction might be possible. They cannot save evidence, make review decisions or create a corrected dataset.

**Admin mode** requires the editor to sign in. The editor can record evidence from a venue's own website, review each proposed street link and preview the changes. After a separate confirmation, StreetTrace creates a new Turtle dataset containing the approved corrections, along with a change log. Signing out returns to User mode. If no admin password is configured, only User mode is available.

On a computer, the results sit beside the selected venue. On a phone, the reader can open a venue and return to the same place in the results.

Try the [interactive preview](design/preview.html) with seven sample records. Search for Tarmstedt, then compare the bakery with Neptun in Wiesmoor. The preview makes no live requests and cannot edit the directory. The [phase prompts](CODEX_PROMPT.md) build the full application one step at a time.

## What happens when someone searches for a hotel?

Once the search identifies one hotel, the tool automatically checks the website listed for that hotel, even if the two directory entries agree. If several hotels match the name, the user selects the right branch first. The result shows the postal address, linked street, website address, a link to the page, the time checked and a short explanation of what matches.

If the site is missing, unreachable or lists several possible branches, the directory results still appear. The tool explains what it could not verify. An admin can record a manual website check with its source and date. If the branch or street remains uncertain, the case stays open.

## What we will do and why

| Step | What we will do | Why it matters |
|---|---|---|
| 1. Start with one search | Search for Hauptstraße in Wiesmoor using the postal address and then the directory's street listing. Keep both lists. | The first comparison lost three venues and gained one when we switched lists. Looking only at the totals would hide some changes. |
| 2. Show the evidence | Let people in either mode look up a venue, search a street or check the whole directory. Show both original values side by side, including blanks. | A missing entry and a conflicting entry need different responses. Venues with the same name can be different branches. |
| 3. Account for spelling | Compare names without house numbers. Repeat after treating “Str.” and “Straße” alike. Keep the house number for checking the branch. | This revealed two more postal matches in Wiesmoor. Switching lists now loses five venues and gains one. Spelling changes can expose a larger disagreement. |
| 4. Check the actual branch | Visit the listed website automatically. Look for the selected branch on the main page and relevant contact or location pages. Compare its published address with both directory entries. | The website may support either entry, both or neither. A chain's headquarters could be in a different town. |
| 5. Look for an alternative | If the streets still differ, look for a matching street in the same town. Show whether there is one possible replacement, several or none. | Wiesmoor has five entries named Hauptstraße. A website can confirm a street name without identifying the right street entry. |
| 6. Review in Admin mode | Check the branch address on the venue’s site and explain why the exact street entry is right. Preview the old and new links. Choose **approve**, **reject** or **defer**. | A website can support a street name even when several entries share that name. Saving a decision leaves the dataset unchanged. |
| 7. Create a corrected dataset | The admin confirms the approved changes. StreetTrace writes a new, dated Turtle file and a change log, then reopens the file to check every difference. | The original and earlier versions stay intact. The log shows exactly what changed and why. Unresolved cases stay unchanged. |
| 8. Repeat the search | Show who appeared or disappeared, and check that neighbouring venues stayed where they were. | Tarmstedter Hof shares the bakery's current street listing. Correcting the bakery must leave the hotel on Hauptstraße. |

## Examples for the demonstration

| Venue | What the editor sees | Expected decision |
|---|---|---|
| Pizzeria Tulipano, Wiesmoor | Hauptstraße 158 and Hauptstraße | The names agree. Leave the listing alone. |
| Landgasthof Evering, Emsbüren | The postal address says Lange Straße 24. The linked street contains the hotel name. | Check the listed site and display the published branch address with its source. If the page cannot be verified, say why. |
| SAM Urban Baker, Tarmstedt | Poststraße 1 and Hauptstraße. The [bakery's Tarmstedt listing](https://www.sam-urbanbaker.de/anfragen/) gives Poststr. 1. | Suggest Poststraße for review. The address supports the name. The editor still checks the exact street entry. |
| Ali Baba, Wiesmoor | Kornblumenweg 2 and Hauptstraße. No Kornblumenweg entry was found in the town's street list. | Explain the missing replacement. Leave the link unchanged. |

## How we will know whether it helped

1. Ask a second person to classify 15 other venues before seeing the tool's answers. If working alone, record the judgments first and explain that limitation.
2. Count correct flags, false alarms, missed disagreements and cases without enough information. Check whether recognizing abbreviations made a difference.
3. Have someone read a small set of business pages before seeing the tool's answers. Count how often the tool extracts the right branch address, picks a wrong branch or cannot decide.
4. Check proposed changes separately against independent evidence. Count how many were supported, contradicted or still uncertain. A smaller disagreement count by itself does not prove that the addresses became more accurate.
5. Repeat the same searches on the original and reviewed copies. If no real change is approved, use a clearly labelled fictional example to demonstrate the edit. Keep that demonstration separate from the real findings.

## Where we stop

The first version checks the listed site for one selected venue. Users can choose an offline lookup. Street searches and full-directory scans stay offline. There is no general web search or automatic change to an address. For each approved case, only that venue’s link to an existing street in its own town can change. If the website contradicts the postal address, the editor flags it for investigation. The original postal text and shared street names are preserved.

The feature works without AI. Later we can test whether Gemini Flash helps read difficult pages. A suggested address must still be traceable to the page and the right branch.

The final demonstration should fit into a few minutes. The [implementation plan](IMPLEMENTATION_PLAN.md) explains the ten build phases. After each verified phase, we will push only the project changes to [StreetTrace on GitHub](https://github.com/vais-hnav/StreetTrace). The course dataset, reviewed copies, private evidence and credentials stay local. The [UI guide](UI_GUIDE.md) describes the screens and quality checks. [Progress](progress.md) separates verified observations from work still to do.
