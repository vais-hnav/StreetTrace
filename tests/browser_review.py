"""Use an isolated application copy and a fictional venue. Never touch live reviews."""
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

OUTPUT = Path("outputs/ui/phase-7").resolve()
SOURCE = Path("tests/fixtures/review.ttl").resolve()


def capture(page, name):
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    for item in page.locator(".review button, .review label.choice").all():
        assert item.bounding_box()["height"] >= 44
    page.screenshot(path=OUTPUT / f"{name}.png", full_page=True)


def check(page, url, password, path):
    def open_venue():
        page.goto(url + "venues")
        page.locator("#offline").check()
        page.locator(".option").press("Enter")
        expect(page.locator(".lookup")).not_to_have_attribute("aria-busy", "true")

    def press(name):
        page.get_by_role("button", name=name, exact=True).press("Enter")

    def preview():
        press("Review and preview")
        expect(page.locator(".review h3")).to_be_focused()
        expect(page.locator(".review")).to_contain_text("<https://schema.org/streetAddress>")
        expect(page.locator(".review")).to_contain_text("Altweg (−1)")
        expect(page.locator(".review")).to_contain_text("Teststr.")

    def decide(label, reason):
        page.get_by_label("Reviewer", exact=True).fill("Fictional editor")
        page.locator("textarea").fill(reason)
        page.get_by_label(label, exact=True).check()
        press("Save decision")
        expect(page.locator(".candidate")).to_contain_text("Saved privately")

    open_venue()
    expect(page.locator(".candidate button")).to_have_count(0)
    login(page, url, password)
    open_venue()
    preview()
    expect(page.get_by_label("Approve", exact=True)).to_be_disabled()
    expect(page.locator(".warning")).to_contain_text("Approval blocked")
    expect(page.locator(".save")).to_be_disabled()
    capture(page, "missing")
    press("Cancel")
    expect(page.get_by_role("button", name="Review and preview")).to_be_focused()
    assert not list(path.rglob("decision-*.json"))
    preview()
    decide("Defer", "Fictional branch still needs a source.")
    capture(page, "deferred")
    def observe():
        page.locator(".manual summary").press("Enter")
        page.get_by_label("Observed branch address").fill("Teststraße 4, 01234 Testdorf")
        page.get_by_label("Source URL").fill("https://example.org/cafe")
        page.get_by_label("Date checked").fill("2025-01-01")
        press("Save observation")
        expect(page.locator(".manual")).to_contain_text("Saved locally")

    preview()
    observe()
    expect(page.locator(".candidate")).to_contain_text("Evidence changed")
    expect(page.locator(".review form")).to_have_count(0)
    press("Save observation")
    expect(page.locator(".manual")).to_contain_text("Already saved")
    preview()
    expect(page.locator(".review")).to_contain_text("Deferred")
    expect(page.locator(".review")).to_contain_text("Teststraße 4, 01234 Testdorf")
    for width, height in [(1440, 900), (768, 1024), (390, 844), (320, 700), (720, 450)]:
        page.set_viewport_size(dict(width=width, height=height))
        if width == 390:
            page.locator(".option").click()
            preview()
        capture(page, f"preview-{width}")
    # Change evidence in a second request after opening the fictional preview.
    page.get_by_label("Reviewer", exact=True).fill("Synthetic stale test")
    page.locator("textarea").fill("Teststraße is linked to ex:new only in ex:city.")
    page.get_by_label("I verified").check()
    page.get_by_label("Approve", exact=True).check()
    item = json.loads(next(path.rglob("observations/*.json")).read_bytes())
    item["observed"] = "2025-01-02"
    result = page.request.post(url + "admin/observations", data=item, headers={"Origin": url.rstrip("/")})
    assert result.status == 201
    press("Save decision")
    expect(page.locator(".candidate")).to_contain_text("Preview changed")
    assert len(list(path.rglob("decision-*.json"))) == 1
    capture(page, "stale")
    page.locator("textarea").press("Escape")
    preview()
    decide("Reject", "Fictional editor rejects this segment.")
    preview()
    expect(page.locator(".review h3")).to_contain_text("Rejected")
    expect(page.locator(".review form")).to_have_count(0)
    capture(page, "rejected")
    press("Sign out")
    expect(page.locator(".mode")).to_contain_text("User mode")
    page.go_back()
    expect(page.locator(".mode")).to_contain_text("User mode")
    open_venue()
    expect(page.locator(".manual, .review, .candidate button")).to_have_count(0)
    expect(page.locator("body")).not_to_contain_text("Fictional editor")
    capture(page, "signed-out")
    assert [json.loads(p.read_bytes())["action"] for p in sorted(path.rglob("decision-*.json"))] == ["defer", "reject"]


if __name__ == "__main__":
    password = secrets.token_urlsafe(24)
    OUTPUT.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=OUTPUT) as temp, sync_playwright() as pw:
        path = Path(temp)
        shutil.copytree("street_consistency", path / "street_consistency")
        source = path / "fictional.ttl"
        shutil.copy(SOURCE, source)
        browser = pw.chromium.launch(channel=os.getenv("BROWSER_CHANNEL", "chrome") or None)
        page = browser.new_page(viewport=dict(width=1440, height=900))
        page.set_default_timeout(5000)
        errors = []
        guard_offline(page, errors)
        with chdir(path), server("--data", str(source), password=password) as url:
            check(page, url, password, path)
        assert list(path.rglob("*.ttl")) == [source] and source.read_bytes() == SOURCE.read_bytes()
        browser.close()
        assert not errors, errors
