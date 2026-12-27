"""Reproduce the course report offline from the project root using python report_study.py."""
from collections import Counter, defaultdict
from hashlib import sha256
from rdflib import Literal, URIRef, RDF, SDO
from street_consistency.dataset import load_dataset
from street_consistency.venues import Directory, Venue, Street, Address, key
from street_consistency.comparison import Method, compare, membership
from street_consistency.candidate import inspect_link

dataset = load_dataset()
if not dataset.is_reference:
    raise SystemExit("This study requires the reference course snapshot.")
directory = Directory(dataset.graph)
venues = directory.venues
basic, expanded = Method.BASIC, Method.EXPANDED
print("Reference SHA-256", dataset.sha256)
print("Triples, venues, typed streets", dataset.triple_count, len(venues), len(directory.streets))
print("Typed addresses, cities", *(len(set(dataset.graph.subjects(RDF.type, cls))) for cls in
      [SDO.PostalAddress, URIRef("https://motores.ai/ontology/City")]))
print("Multiple names", sum(len(v.names)>1 for v in venues))
print("No link", sum(not v.streets for v in venues))
print("Blank street", sum(any(not p.strip() for a in v.addresses for p in a.postal) for v in venues))
print("Shared streets", sum(n>1 for n in Counter(s.id for v in venues for s in v.streets).values()))
urls = Counter(u for v in venues for u in set(v.websites))
print("Venues with URL, distinct URLs, shared URLs", sum(bool(v.websites) for v in venues),
      len(urls), sum(n>1 for n in urls.values()))
print("Transitions", sorted(Counter((compare(v,basic).status,compare(v,expanded).status)
                                   for v in venues).items()))
towns = defaultdict(list)
for v in venues:
    localities = {key(t) for a in v.addresses for t in a.towns}
    assert len(localities)==1 and '' not in localities
    towns[localities.pop()].append(v)
print("Distinct postal localities",len(towns))
for v in towns["holtland"]:
    print("Holtland", v.title, [str(p) for a in v.addresses for p in a.postal],
          [str(n) for street in v.streets for n in street.names])
for method in Method:
    print(method,sorted(Counter(compare(v, method).status for v in venues).items()))
    totals = Counter()
    affected = set()
    for town, local in sorted(towns.items()):
        targets = {s for v in local for r in [compare(v,method)] for s in r.postal+r.linked}
        for target in sorted(targets):
            groups = membership(local,town,target,method)
            common, lost, gained = (groups[k] for k in ('both','postal_only','linked_only'))
            assert common or lost or gained
            totals["queries"] += 1
            if not (lost or gained):
                totals["identical"] += 1
            if lost or gained:
                if method==expanded and len(lost)==len(gained):
                    print("Equal counts",town,target,sorted(v.title for v in local if str(v.id) in lost),
                          sorted(v.title for v in local if str(v.id) in gained),len(common))
                totals["changed"] += 1
                affected.update(lost | gained)
                totals["equal_count_changes"] += len(lost)==len(gained)
                totals["postal_empty"] += not (common or lost)
                totals["linked_empty"] += not (common or gained)
                totals["overlapping_changes"] += bool(common)
                totals["nonempty_changes"] += bool(common or lost) and bool(common or gained)
    print("All observed queries",dict(totals),"distinct affected venues",len(affected))
outcomes = Counter()
for v in venues:
    if compare(v,expanded).status == "disagree":
        p = inspect_link(directory,v)
        label = ("one target" if p.target else p.reason)
        outcomes[label] += 1
print("Candidate outcomes",sorted(outcomes.items()))

results = []
def case(desc, actual, expected):
    ok = actual == expected
    results.append(ok)
    print(len(results),desc,actual,"PASS" if ok else f"FAIL, expected {expected}")
for town, street, rule, counts in [
    ("Wiesmoor","Hauptstraße",basic,(11,3,1,15)),
    ("Wiesmoor","Hauptstraße",expanded,(11,5,1,13)),
    ("Tarmstedt","Poststraße",expanded,(2,1,0,1)),
    ("Tarmstedt","Hauptstraße",expanded,(1,0,1,2))]:
    groups = membership(venues,town,street,rule)
    case(f"{town} {street} {rule}",tuple(len(groups[k]) for k in
         ["both","postal_only","linked_only","neither"]),counts)
    for k in ["postal_only","linked_only"]:
        print(k,sorted(v.title for v in venues if str(v.id) in groups[k]))
for suffix, expected in [
    (100009440,("agree",None,None)),(100011140,("disagree",1,"660902475")),
    (100009441,("disagree",0,None)),(100010298,("disagree",5,None)),
    (100006218,("disagree",0,None)),(100037195,("missing",None,None)),
    (100011953,("missing",None,None))]:
    v, = directory.search(f"Gastro_g_{suffix}")
    p = inspect_link(directory,v)
    case(f"{suffix} {v.title}",(compare(v,expanded).status,
         len(p.matches) if p.matches is not None else None,
         str(p.target.id).split("/")[-1] if p.target else None),expected)
for text, label, expected in [
    ("Lange Str. 4 a","Lange Straße","agree"),("Weg 50-52","Weg","agree"),
    ("Lange Straße 6 - 10","Ziegenplatz","disagree"),("Weg 1 / Platz 3","Weg","ambiguous")]:
    a = Address(URIRef("urn:a"),(Literal(text),),(Literal("Dorf"),),())
    s = Street(URIRef("urn:s"),(Literal(label),),())
    v = Venue(URIRef("urn:v"),(),(),(),(a,),(s,))
    case(f"{text} vs {label}",compare(v,expanded).status,expected)
print("Functional cases",sum(results),"/",len(results))
assert all(results) and sha256(dataset.path.read_bytes()).hexdigest()==dataset.sha256
