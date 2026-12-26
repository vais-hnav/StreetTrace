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
