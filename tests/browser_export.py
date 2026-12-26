"""One fictional batch in a disposable application copy with no live network calls."""
import json
import os
import secrets
import shutil
from contextlib import chdir
from pathlib import Path
from tempfile import TemporaryDirectory

from playwright.sync_api import expect, sync_playwright
from browser_candidate import login
from browser_check import guard_offline, server

OUTPUT = Path("outputs/ui/phase-8").resolve()
SOURCE = Path("tests/fixtures/export.ttl").resolve()


def capture(page, label):
    for width, height in [(1440, 900), (768, 1024), (390, 844), (320, 700), (720, 450)]:
        page.set_viewport_size(dict(width=width, height=height))
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        for control in page.locator("button:visible, a:visible").all():
            assert control.bounding_box()["height"] >= 44
        if label in ("confirm", "verified"):
            expect(page.locator("#export")).to_contain_text("Fictional demonstration")
            expect(page.locator("#export")).to_contain_text("Altweg")
            expect(page.locator("#export")).to_contain_text("Teststr.")
            page.locator("#export").screenshot(path=OUTPUT / f"report-{label}-{width}.png")
        page.screenshot(path=OUTPUT / f"{label}-{width}.png", full_page=True)


def check(page, url, password, path):
    page.goto(url)
    expect(page.locator("#venues")).to_have_text("4")
    expect(page.locator("#export-open")).to_have_count(0)
    capture(page, "user")
    login(page, url, password)
    page.locator("#export-open").press("Enter")
    expect(page.locator("#export")).to_contain_text("No approved changes")
    expect(page.locator("#export-save")).to_have_count(0)
    capture(page, "empty")
    page.goto(url + "venues")
    page.locator("#offline").check()
    page.locator(".option", has_text="Fictional Café").press("Enter")
    expect(page.locator(".manual summary")).to_be_visible()
    page.locator(".manual summary").press("Enter")
    page.get_by_label("Observed branch address").fill("Teststraße 4, 01234 Testdorf")
    page.get_by_label("Source URL").fill("https://example.org/cafe")
    page.get_by_label("Date checked").fill("2025-01-01")
    page.get_by_role("button", name="Save observation").click()
    expect(page.locator(".manual")).to_contain_text("Saved locally")
    page.get_by_role("button", name="Review and preview").click()
    page.get_by_label("Reviewer", exact=True).fill("Synthetic tester")
    page.locator("textarea").fill("Fictional ex:new uniquely matches Teststraße in ex:city.")
    page.get_by_label("I verified").check()
    page.get_by_label("Approve", exact=True).check()
    page.locator(".save").click()
    expect(page.locator(".candidate")).to_contain_text("Saved privately")
    page.goto(url)
    page.locator("#export-open").press("Enter")
    expect(page.locator("#export h2")).to_be_focused()
    expect(page.locator("#export")).to_contain_text("1 approved · 2 unresolved")
    capture(page, "confirm")
    page.keyboard.press("Escape")
    expect(page.locator("#export-open")).to_be_focused()
    assert not (path / "outputs/exports").exists()
    page.locator("#export-open").click()
    page.locator("#export-save").press("Enter")
    expect(page.locator("#export")).to_contain_text("1 removed · 1 added")
    capture(page, "verified")
    paths = page.locator("#export a").evaluate_all("links => links.map(link => link.href)")
    assert len(paths) == 2
    for target in paths:
        assert page.request.get(target).status == 200
    page.get_by_role("button", name="Sign out").click()
    expect(page.locator(".mode")).to_contain_text("User mode")
    page.go_back()
    expect(page.locator("#export")).to_have_count(0)
    for target in paths:
        assert page.request.get(target).status == 403
    ttl, = (path / "outputs/exports").glob("*.ttl")
    log, = ttl.parent.glob("*.json")
    assert json.loads(log.read_bytes())["removed"] == 1
    return ttl


if __name__ == "__main__":
    password = secrets.token_urlsafe(24)
    OUTPUT.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=OUTPUT) as temp, sync_playwright() as pw:
        path = Path(temp)
        shutil.copytree("street_consistency", path / "street_consistency")
        source = path / "fictional.ttl"
        shutil.copy(SOURCE, source)
        browser = pw.chromium.launch(channel=os.getenv("BROWSER_CHANNEL", "chrome") or None)
        page = browser.new_page()
        page.set_default_timeout(6000)
        forbidden = []
        guard_offline(page, forbidden)
        with chdir(path), server("--data", source, password=password) as url:
            ttl = check(page, url, password, path)
        with chdir(path), server("--data", ttl) as url:
            for street, yes, no in [("Altweg", "Neighbour", "Café"), ("Teststraße", "Café", "Neighbour")]:
                page.goto(url + f"street?town=Testdorf&street={street}&method=expanded&group=both")
                expect(page.locator(".record")).to_contain_text(yes)
                expect(page.locator(".record")).not_to_contain_text(no)
        assert not forbidden and source.read_bytes() == SOURCE.read_bytes()
        browser.close()
