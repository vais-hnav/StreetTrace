import asyncio
import socket
from dataclasses import replace

import pytest
from rdflib import Literal, URIRef

from street_consistency import website
from street_consistency.extract import assess, extract
from street_consistency.venues import Address, Street, Venue

HOME = "https://example.org/"
HOTEL = Venue(URIRef("urn:hotel"), (Literal("Hotel Flora"),), (), (Literal(HOME),),
              (Address(URIRef("urn:a"), (Literal("Waldstraße 3"),), (Literal("Dorf"),),
                       (Literal("12345"),)),),
              (Street(URIRef("urn:s"), (Literal("Markt"),), ()),))
CONTACT = "<h2>Hotel Flora</h2><address>Waldstr. 3<br>12345 Dorf</address>"
SCHEMA = """<script type="application/ld+json">
{"@context":"https://schema.org","@type":"Hotel","name":"Hotel Flora",
 "address":{"@type":"PostalAddress","streetAddress":"Waldstr. 3",
 "postalCode":"12345","addressLocality":"Dorf"}}
</script>"""


def result(html):
    return assess(HOTEL, extract(html, HOME)[0])


def test_identity_and_conflicts():
    wrong = CONTACT.replace("Dorf", "Anderswo")
    assert result(wrong + SCHEMA)["method"] == "JSON-LD"
    assert result(CONTACT)["method"] == "Visible text"
    assert "Postal street matches" in result(CONTACT)["reason"]
    assert "Linked street differs" in result(CONTACT)["reason"]
    assert result(wrong)["status"] == "ambiguous"
    assert result(CONTACT.replace("Flora", "Other"))["status"] == "ambiguous"
    assert result(CONTACT.replace("3<br>", "2<br>"))["status"] == "ambiguous"
    assert result(CONTACT + SCHEMA.replace("Waldstr.", "Park"))["status"] == "conflict"
    assert result(CONTACT.replace("Hotel", "Hauptsitz Hotel"))["status"] == "unconfirmed"
    assert result("<p>No address</p>")["status"] == "no_address"


def test_pages_and_selection(monkeypatch):
    visits = []

    async def read(session, url, site):
        visits.append(str(url))
        links = "".join(f'<a href="/kontakt{i}">Kontakt</a>' for i in range(5))
        return url, links if str(url) == HOME else CONTACT

    monkeypatch.setattr(website, "read_page", read)
    assert asyncio.run(website.check(replace(HOTEL, websites=())))["status"] == "no_url"
    multiple = replace(HOTEL, websites=(Literal(HOME), Literal(HOME + "other")))
    assert asyncio.run(website.check(multiple))["status"] == "choose"
    assert asyncio.run(website.check(HOTEL, HOME+"wrong"))["status"] == "blocked"
    assert not visits
    data = asyncio.run(website.check(multiple, HOME))
    assert data["source"] == HOME+"kontakt0" and data["status"] == "found"
    assert visits == [HOME, HOME+"kontakt0", HOME+"kontakt1"]


def test_slow_and_failed(monkeypatch):
    async def slow(*args):
        await asyncio.sleep(1)

    async def failed(*args):
        raise OSError()

    monkeypatch.setattr(website, "TIMEOUT", .05)
    for read in (slow, failed):
        monkeypatch.setattr(website, "read_page", read)
        data = asyncio.run(website.check(HOTEL))
        assert not data["address"] and data["status"] == "unreachable"


@pytest.mark.parametrize("target", ["http://localhost/", "https://127.0.0.1/", "http://[::1]",
                                    "file:///a", "https://user:pass@example.org/"])
def test_blocked(target):
    with pytest.raises(ValueError):
        website.checked_url(target)


def test_endpoint_redirect_and_size():
    with pytest.raises(website.Blocked):
        website.public_socket((socket.AF_INET, socket.SOCK_STREAM, 0, "", ("10.0.0.1", 443)))

    class Mock:
        status = 302
        headers = {"Location": "https://outside.example/kontakt"}
        content_type = "text/html"

        def get(self, url, **kwargs):
            assert str(url) == HOME and not kwargs["allow_redirects"]
            return self

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            pass

        def raise_for_status(self):
            pass

        async def iter_chunked(self, size):
            yield b"x" * (website.LIMIT+1)

    response = Mock()
    response.content = response
    for status in (302, 403, 200):
        response.status = status
        with pytest.raises(website.Blocked):
            asyncio.run(website.read_page(response, HOME, "example.org"))


def test_locality_heading_and_branch_identity():
    page = """<title>Locations | Flora</title><h2>Dorf</h2>
      <p>Waldstr. 3 , 12345 Dorf<br>Mo – Fr</p>"""
    assert result(page)["address"] == "Waldstr. 3, 12345 Dorf"
    assert result(page.replace("h2>Dorf", "h2>Other"))["status"] == "ambiguous"
    assert result(page.replace("Locations", "Zentrale"))["status"] == "unconfirmed"
    assert result(page.replace("12345", "54321"))["status"] == "ambiguous"
    assert result(page.replace("Waldstr. 3", "Waldstr. 1–3"))["status"] == "ambiguous"
    assert result(page + page.replace("Waldstr.", "Hof"))["status"] == "conflict"
    assert result(page + page.replace("3 ,", "5 ,"))["status"] == "found"
    assert result(page + SCHEMA.replace('3"', '5"'))["status"] == "conflict"


def test_structured_values_microdata_and_ranges():
    wrapped = SCHEMA.replace('"12345"', '12345').replace('"Dorf"', '[{"@value":"Dorf"}]')
    assert result(wrapped)["status"] == "found"
    page = """<div itemscope><b itemprop="name">Hotel Flora</b>
      <div itemprop="address" itemscope>
        <meta itemprop="streetAddress" content="Waldstr. 3">
        <meta itemprop="postalCode" content="12345">
        <meta itemprop="addressLocality" content="Dorf">
      </div></div>"""
    assert result(page)["method"] == "Microdata"
    assert result(page.replace('itemprop="postalCode"', ''))["status"] == "no_address"
    hotel = replace(HOTEL, addresses=(replace(HOTEL.addresses[0], postal=(Literal("Waldstraße 3 - 5"),)),))
    assert assess(hotel, extract(CONTACT.replace("3<br>", "3–5<br>"), HOME)[0])["status"] == "found"
    assert assess(hotel, extract(CONTACT, HOME)[0])["status"] == "ambiguous"


def test_broken_secondary_does_not_discard_evidence(monkeypatch):
    visits = []

    async def read(session, url, site):
        visits.append(url.path)
        if url.path == "/":
            return url, '<a href="/impressum">Legal</a><a href="/anfahrt">Kontakt</a>'
        if url.path == "/anfahrt":
            return url, CONTACT
        raise OSError()

    monkeypatch.setattr(website, "read_page", read)
    data = asyncio.run(website.check(HOTEL))
    assert visits == ["/", "/anfahrt", "/impressum"]
    assert data["partial"] and data["status"] == "found"
    assert data["source"] == HOME + "anfahrt"


def test_bounded_gzip_and_legacy_encoding():
    import gzip

    class Response:
        status = 200
        content_type = "text/html"
        charset = None
        headers = {"Content-Encoding": "gzip"}

        def get(self, *args, **kwargs):
            return self

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            pass

        def raise_for_status(self):
            pass

        async def iter_chunked(self, size):
            yield self.body

    response = Response()
    response.content = response
    response.body = gzip.compress("Straße".encode("latin1"))
    assert asyncio.run(website.read_page(response, HOME, "example.org"))[1] == "Straße"
    for body in (response.body[:-3], b"bad", gzip.compress(b"x" * (website.LIMIT + 1))):
        response.body = body
        with pytest.raises(website.Blocked):
            asyncio.run(website.read_page(response, HOME, "example.org"))
