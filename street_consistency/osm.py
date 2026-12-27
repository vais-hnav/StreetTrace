"""Optional, local Overpass JSON. Never supplies website or approval evidence."""
import json
from collections import defaultdict

from .extract import number
from .venues import key


def load_osm(path):
    index = defaultdict(set)
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or not isinstance(data.get("elements"), list):
        raise ValueError("Expected an Overpass JSON file with an elements array.")
    for item in data["elements"]:
        if not isinstance(item, dict) or item.get("type") not in ("node", "way", "relation"):
            continue
        tags = item.get("tags")
        if not isinstance(tags, dict) or type(item.get("id")) is not int:
            continue
        fields = [tags.get(k) for k in ("name", "addr:postcode", "addr:city", "addr:street", "addr:housenumber")]
        if not all(isinstance(v, str) and v.strip() for v in fields):
            continue
        name, code, city, street, house = fields
        address = f"{street} {house}, {code} {city}"
        ref = f"{item['type']}/{item['id']}"
        index[key(name), key(code), key(city), key(house).replace(" ", "")].add((address, ref))
    return index


def lookup(index, venue):
    if len(venue.addresses) != 1:
        return None
    address, = venue.addresses
    if any(len(part) != 1 for part in (address.postal, address.postcodes, address.towns)):
        return None
    matches = set()
    for name in venue.names:
        branch = key(name), key(address.postcodes[0]), key(address.towns[0]), number(address.postal[0])
        matches.update(index.get(branch, ()))
    return matches.pop() if len(matches) == 1 else None
