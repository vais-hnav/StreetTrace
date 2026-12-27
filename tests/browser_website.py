"""Simulate delayed website results without contacting any listed website."""
import os
import secrets
from pathlib import Path
from playwright.sync_api import expect, sync_playwright
from browser_check import server

OUTPUT = Path("outputs/ui/phase-5")


def capture(page, name):
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.screenshot(path=OUTPUT / f"{name}.png", full_page=True)


def check(page, url, width, admin):
    page.set_viewport_size({"width": width, "height": 844})
    maps = []
    page.route(url + "osm/check", lambda route: maps.append(route))
    waiting = []
    page.route(url + "check", lambda route: waiting.append(route))
    page.goto(url + "venues")
    page.locator("#offline").uncheck()
    page.locator("#q").fill("Café")
    expect(page.locator(".option")).to_have_count(2)
    page.locator("#q").press("Enter")
    expect(page.locator(".lookup")).not_to_have_attribute("aria-busy", "true")
    expect(page.locator(".result-count")).to_contain_text("Choose a venue")
    assert not waiting and not maps

    def finish(route, address):
        data = route.request.post_data_json
        route.fulfill(json=dict(data, checked="2026-01-01T10:00:00Z", source="https://example.org/cafe",
                                status="found" if address else "unreachable", address=address,
                                method="Visible text", reason="Branch matches." if address else "Site did not respond."))

    def finish_map(route):
        route.fulfill(json=dict(route.request.post_data_json, status="found",
            checked="2026-01-01T10:00:00Z", address="Map Road 5, 01234 Altdorf",
            reason="Postal street differs. Linked street matches.", ref="node/42",
            source="https://www.openstreetmap.org/node/42"))

    def open_branch():
        with page.expect_request(url + "check"), page.expect_request(url + "osm/check"):
            page.locator(".option", has_text="Village Café").click()
        expect(page.locator("#report")).to_contain_text("Checking")
        expect(page.locator("#detail")).to_contain_text("Beispielstraße 5")
        return waiting.pop()

    first = open_branch()
    capture(page, f"loading-{width}")
    page.locator("#offline").check()
    finish(first, "Discarded")
    finish_map(maps.pop())
    expect(page.locator("#map-report")).to_contain_text("Offline")
    expect(page.locator("#report")).to_contain_text("Offline")
    capture(page, f"offline-{width}")
    page.locator("#offline").uncheck()
    if width < 730:
        page.locator("#back").click()
    old = open_branch()
    if width < 730:
        page.locator("#back").click()
    with page.expect_request(url + "check"), page.expect_request(url + "osm/check"):
        page.locator(".option", has_text="Neudorf").click()
    finish(old, "Discarded")
    finish_map(maps.pop(0))
    maps.pop().fulfill(json=dict(venue="https://example.org/b", status="unavailable", reason="Unavailable"))
    expect(page.locator("#map-report")).to_contain_text("Unavailable")
    with page.expect_request(url + "osm/check"):
        page.get_by_role("button", name="Retry map check").click()
    maps.pop().fulfill(json=dict(venue="https://example.org/b", status="missing", reason="No map point."))
    expect(page.locator("#map-report")).to_contain_text("No map point.")
    waiting.pop().continue_()
    expect(page.locator("#report")).to_contain_text("No listed website")
    if width < 730:
        page.locator("#back").click()
    finish(open_branch(), "")
    finish_map(maps.pop())
    expect(page.locator("#map-report")).to_contain_text("Map Road 5")
    expect(page.locator("#map-report a")).to_have_attribute("href", "https://www.openstreetmap.org/node/42")
    expect(page.locator("#report")).to_contain_text("Site did not respond")
    capture(page, f"failed-{width}")
    with page.expect_request(url + "check"):
        page.get_by_role("button", name="Retry").click()
    finish(waiting.pop(), "Beispielstraße 5, 01234 Altdorf")
    expect(page.locator("#report")).to_contain_text("01234 Altdorf")
    expect(page.locator(".manual")).to_have_count(int(admin))
    if admin:
        page.locator(".manual summary").click()
        expect(page.get_by_label("Observed branch address")).to_be_visible()
    capture(page, f"result-{width}")
    assert not waiting and not maps
    expect(page.locator("#map-report")).to_contain_text("Map Road 5")
    page.unroute(url + "osm/check")
    page.unroute(url + "check")


if __name__ == "__main__":
    password = secrets.token_urlsafe(24)
    errors = []
    with sync_playwright() as pw, server("--data", "tests/fixtures/venues.ttl", password=password) as url:
        browser = pw.chromium.launch(channel=os.getenv("BROWSER_CHANNEL", "chrome") or None)
        page = browser.new_page()
        page.set_default_timeout(6000)
        page.on("pageerror", lambda exc: errors.append(str(exc)))
        check(page, url, 1440, False)
        page.goto(url + "login")
        page.get_by_label("Admin password").fill(password)
        page.get_by_label("Admin password").press("Enter")
        expect(page.locator(".mode")).to_contain_text("Admin mode")
        check(page, url, 390, True)
        browser.close()
    assert not errors, errors
    print("Mocked website UI passed")
