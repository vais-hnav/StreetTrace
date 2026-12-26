"""Offline venue checks against an isolated StreetTrace server in both modes."""

import os
import secrets
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

from browser_check import SOURCE, server

OUTPUT = Path("outputs/ui/phase-2")


def capture(page, name):
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), name
    for control in page.locator("summary:visible, button:visible, a:visible, input:visible").all():
        assert control.bounding_box()["height"] >= 44, name
    page.screenshot(path=OUTPUT / f"{name}.png", full_page=not name.endswith("-list"))


def search(page, q, town, title):
    page.locator("#town").fill(town)
    page.locator("#q").fill(q)
    expect(page.locator(".lookup")).not_to_have_attribute("aria-busy", "true", timeout=30000)
    expect(page.locator(".option", has_text=title).first).to_be_visible()


def checks(page, url, mode):
    page.goto(url)
    expect(page.locator(".mode")).to_contain_text(mode + " mode")
    page.locator(".lookup-link").click()
    expect(page.locator(".mode")).to_contain_text(mode + " mode")
    expect(page.locator(".result-count")).to_have_text("2604 venues", timeout=30000)
    search(page, "SAM Urban Baker", "Tarmstedt", "SAM Urban Baker")
    page.locator("#town").press("Tab")
    expect(page.locator(".option").first).to_be_focused()
    page.keyboard.press("Enter")
    detail = page.locator("#detail")
    expect(detail).to_be_focused()
    page.keyboard.press("Escape")
    expect(page.locator(".option").first).to_be_focused()
    expect(detail).to_contain_text("Poststraße 1")
    expect(detail).to_contain_text("Hauptstraße")
    expect(detail).to_contain_text("www.sam-urbanbaker.de")
    capture(page, mode + "-desktop")
    page.locator("summary").press("Space")
    expect(detail).to_contain_text("City/965609")
    expect(detail).to_contain_text("street/815877491")
    page.set_viewport_size({"width": 768, "height": 1024})
    capture(page, mode + "-tablet")
    page.set_viewport_size({"width": 390, "height": 844})
    search(page, "", "Wiesmoor", "Ali Baba")
    expect(page.locator(".result-count")).to_have_text("30 venues")
    capture(page, mode + "-list")
    ali = page.locator(".option", has_text="Ali Baba")
    ali.tap()
    expect(detail).to_be_visible()
    expect(detail).to_contain_text("No listed website")
    capture(page, mode + "-phone")
    page.keyboard.press("Escape")
    expect(ali).to_be_focused()
    neptun = page.locator(".option", has_text="Neptun")
    neptun.scroll_into_view_if_needed()
    position = page.evaluate("scrollY")
    neptun.tap()
    expect(detail).to_contain_text("Hauptstr. 201")
    page.locator("summary").tap()
    page.locator("#back").tap()
    expect(neptun).to_be_focused()
    assert abs(page.evaluate("scrollY") - position) < 3
    expect(page.locator("#town")).to_have_value("Wiesmoor")
    page.set_viewport_size({"width": 320, "height": 700})
    search(page, "https://motores.ai/resource/Gastro_g_100011140", "", "SAM Urban Baker")
    page.locator("#q").press("Enter")
    page.locator("summary").tap()
    capture(page, mode + "-narrow")
    page.locator("#back").tap()
    page.locator("#q").fill("no such café 9999")
    page.locator("#reset").tap()
    expect(page.locator("#q")).to_be_focused()
    expect(page.locator(".result-count")).to_have_text("2604 venues")
    page.set_viewport_size({"width": 1440, "height": 900})
    search(page, "Landgasthaus Specht", "", "Landgasthaus Specht")
    expect(detail).to_contain_text("No street link")
    search(page, "Scharfenstein", "", "Rangerstation")
    expect(detail).to_contain_text("Empty street field")


def main():
    if not SOURCE.exists():
        print("Skipped course checks. Local Turtle file is absent.")
        return
    OUTPUT.mkdir(parents=True, exist_ok=True)
    password = secrets.token_urlsafe(24)
    errors = []
    with sync_playwright() as pw, server(password=password) as url:
        browser = pw.chromium.launch(channel=os.getenv("BROWSER_CHANNEL", "chrome") or None)
        context = browser.new_context(viewport={"width": 1440, "height": 900}, has_touch=True)
        def local_only(route):
            if route.request.url.startswith(url):
                route.continue_()
            else:
                errors.append(route.request.url)
                route.abort()
        context.route("**/*", local_only)
        page = context.new_page()
        page.set_default_timeout(7000)
        page.on("pageerror", lambda exc: errors.append(str(exc)))
        checks(page, url, "User")
        page.locator(".mode a").click()
        page.get_by_label("Admin password").fill(password)
        page.get_by_label("Admin password").press("Enter")
        expect(page.locator(".mode")).to_contain_text("Admin mode")
        checks(page, url, "Admin")
        page.get_by_role("button", name="Sign out").click()
        expect(page.locator(".mode")).to_contain_text("User mode")
        zoom = browser.new_page(viewport={"width": 720, "height": 450}, device_scale_factor=2)
        zoom.goto(url + "venues")
        search(zoom, "sam urban", "", "SAM Urban")
        zoom.locator(".option").first.click()
        zoom.locator("summary").click()
        capture(zoom, "zoom-200")
        browser.close()
    assert not errors, errors
    print("Both modes passed. No external page requests.")


if __name__ == "__main__":
    main()
