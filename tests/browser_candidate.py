"""Offline reference checks plus a mocked contradiction."""
import os
import secrets
from pathlib import Path
from playwright.sync_api import expect, sync_playwright
from browser_check import server


def capture(page, name):
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.locator(".candidate").screenshot(path=Path("outputs/ui/phase-6") / f"{name}.png")


def login(page, url, password):
    page.goto(url + "login")
    page.get_by_label("Admin password").fill(password)
    page.get_by_label("Admin password").press("Enter")
    expect(page.locator(".mode")).to_contain_text("Admin mode")


if __name__ == "__main__":
    password = secrets.token_urlsafe(24)
    with sync_playwright() as pw, server(password=password) as url:
        browser = pw.chromium.launch(channel=os.getenv("BROWSER_CHANNEL", "chrome") or None)
        page = browser.new_page()
        page.route(url + "osm/check", lambda route: route.fulfill(json=dict(
            route.request.post_data_json, status="no_match", reason="No matching object.")))
        page.route(url + "check", lambda route: route.fulfill(json=dict(
            route.request.post_data_json, status="found", postal_match="differs",
            linked_match="matches", reason="Contradiction")))
        for width, height in [(1440, 900), (768, 1024), (390, 844), (320, 700), (720, 450)]:
            if width == 390:
                login(page, url, password)
            page.set_viewport_size(dict(width=width, height=height))
            page.goto(url + "venues")
            page.locator("#offline").check()
            for suffix, label in [("09441", "0 IDs"), ("10298", "5 IDs"), ("11140", "Pending")]:
                page.locator("#q").fill("Gastro_g_1000" + suffix)
                page.locator(".option", has_text=suffix).press("Enter")
                expect(page.locator(".lookup")).not_to_have_attribute("aria-busy", "true")
                expect(page.locator(".candidate")).to_contain_text(label)
                capture(page, f"{suffix}-{width}")
                if width < 730:
                    page.keyboard.press("Escape")
                    expect(page.locator(".option")).to_be_focused()
        page.locator("#offline").uncheck()
        page.locator(".option").click()
        expect(page.locator(".pending")).to_contain_text("possible postal error")
        capture(page, "conflict")
        browser.close()
