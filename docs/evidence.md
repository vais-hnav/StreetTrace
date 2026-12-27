# What changes when a search follows the street link?

On the reference graph, switching from postal text to street links for Hauptstraße in Wiesmoor loses five venues and adds one under Expanded. The total drops by four, but **six distinct venues change membership**. This describes what a directory reader finds. It cannot tell an editor which address is correct.

## Graph paths

```mermaid
flowchart LR
    V["schema:FoodEstablishment"] -->|schema:address| A["schema:PostalAddress"]
    A -->|schema:streetAddress| P["Postal text"]
    A -->|schema:addressLocality| T["Town text"]
    A -->|schema:postalCode| Z["Postcode"]
    V -->|schema:streetAddress| S["moto:Street"]
    S -->|schema:name| N["Linked street name"]
    V -->|schema:containedInPlace| C["moto:City"]
    S -->|schema:containedInPlace| D["moto:City"]
    V -->|schema:URL| U["Website URL literal"]
```

Here `schema:` means `https://schema.org/` and `moto:` means `https://motores.ai/ontology/`. The diagram shows the paths used, without assuming every edge exists or is unique. The two city nodes can differ. The postal locality selects the search population. An editor needs matching city identifiers for a proposed link. A URL points outside the graph and provides no branch confirmation by itself.

## Reproduce the observation

Use the [reference input](guide.md#use-the-course-dataset) and install [test dependencies](guide.md#test). Run the following from the repository root.

```sh
.venv/bin/python -m pytest -qs tests/test_venues.py::test_reference_memberships
```

| Development search | Rule | Postal hits | Linked hits |
|---|---|---:|---:|
| Wiesmoor · Hauptstraße | Basic | 14 | 12 |
| Wiesmoor · Hauptstraße | Expanded | 16 | 12 |
| Tarmstedt · Poststraße | Expanded | 3 | 2 |
| Tarmstedt · Hauptstraße | Expanded | 1 | 2 |

The test prints the Wiesmoor sets. With the same 30 venue IDs, expanding abbreviations adds Gaststätte Fiedler and Neptun to postal-only hits. A match on neither path says nothing about whether those paths agree with each other.

To trace the Tarmstedt bakery independently of the app, follow both paths in RDFLib. This query reads the local file only.

```sh
.venv/bin/python - <<'PY'
from rdflib import Graph

graph = Graph().parse("motores_niedersachsen_gastro.ttl", format="turtle")
for row in graph.query("""
    PREFIX s: <https://schema.org/>
    SELECT ?address ?postal ?street ?label ?city WHERE {
      <https://motores.ai/resource/Gastro_g_100011140>
          s:address ?address ; s:streetAddress ?street ; s:containedInPlace ?city .
      ?address s:streetAddress ?postal .
      ?street s:name ?label ; s:containedInPlace ?city .
    }
"""):
    print(*(term.n3() for term in row))
PY
```

The address node gives Poststraße 1. Street 815877491 gives Hauptstraße in city 965609. In **Venue** with **Offline** selected, the app offers 660902475 for review. A unique name in that city cannot establish the exact segment. No real edit or measured improvement follows from this example.

## What was evaluated?

Run [the offline study](../README.md#reproduce-the-report) to reproduce the [recorded results](../results.txt). The study counts each distinct postal locality and normalised street name observed on either path once. With Expanded, the two paths returned different sets of venues for 1,504 of 2,557 combinations. In 12 of these searches the totals were equal.

The 15 functional cases cover four street searches, seven venue records and four constructed address pairs. They are separate from the blind review below.

- **Input profile.** The reference snapshot has 2,604 venue IDs. Of these, 2,273 have a listed URL. Among the 15 reserved IDs, nine have a listed URL. Neither count measures page access or extraction.
- **Fictional rehearsal.** The [offline demonstration](guide.md#offline-demo) replaces one link on a disposable graph. The original, postal values and neighbouring link survive. In [the scoring test](../tests/test_evaluation.py), the first synthetic row deliberately labels Teststraße and Teststr. as `disagree`. Expanded predicts `agree`, accounting for its one missed disagreement. This tests how the scorer counts errors.
- **Human evaluation pending.** No labels were supplied for the 15 comparisons, 15 website assessments or five separate proposal reviews. Both confusion tables, website accuracy and coverage, wrong branches, proposal support and real before/after effects remain unknown. No real approvals were supplied.

After [blind review](guide.md#blind-review), join a local `scores.json` entry in `cases` by full venue ID to `frozen.json → labels → review` and the same row of `review.csv`. Verify the manifest, label and both predictions before counting the corresponding table cells. Keep that trail private. A replay measures extraction on saved pages only. The small town sample and ordered proposals cannot estimate directory-wide accuracy.
