"""Offline venue checks against an isolated StreetTrace server in both modes."""

import os
import secrets
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

from browser_check import SOURCE, server

OUTPUT = Path("outputs/ui/phase-3")


def capture(page, name):
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), name
    for control in page.locator("summary:visible, button:visible, a:visible, input:not(#offline):visible, .offline:visible, select:visible").all():
        assert control.bounding_box()["height"] >= 44, name
    page.screenshot(path=OUTPUT / f"{name}.png", full_page=not name.endswith("-list"))


def search(page, q, town, title):
    page.locator("#town").fill(town)
    page.locator("#q").fill(q)
    expect(page.locator(".lookup")).not_to_have_attribute("aria-busy", "true", timeout=30000)
    expect(page.locator(".option", has_text=title).first).to_be_visible()


def check_comparisons(page, mode):
    detail = page.locator("#detail")
    search(page, "Gastro_g_100006574", "", "Kartoffelhaus")
    expect(detail.locator(".identity .badge")).to_have_text("Streets differ")
    expect(detail.locator(".metadata")).to_contain_text("Bierstr. 38")
    page.get_by_label("Expanded").check()
    expect(detail.locator(".identity .badge")).to_have_text("Names agree")
    capture(page, mode + "-spelling")
    search(page, "", "Wiesmoor", "Neptun")
    expect(page.locator(".result-count")).to_have_text("30 venues")
    # Read each normalized pair from the UI, including records that hit neither path.
    groups = {"basic": [0] * 4, "expanded": [0] * 4}
    for option in page.locator(".option").all():
        identifier = option.get_attribute("value").rsplit("/", 1)[1]
        option.click()
        expect(detail.locator(".eyebrow")).to_have_text(identifier)
        for rule, counts in groups.items():
            postal, linked = detail.locator(f'[data-method="{rule}"] dd').all_text_contents()
            counts[2 * (postal != "hauptstrasse") + (linked != "hauptstrasse")] += 1
    assert groups == {"basic": [11, 3, 1, 15], "expanded": [11, 5, 1, 13]}, groups
    print(mode, "Wiesmoor", groups, flush=True)
    page.locator("#status").select_option("ambiguous")
    expect(page.locator(".result-count")).to_have_text("1 venue")
    expect(detail.locator(".reason")).to_contain_text("unresolved")
    capture(page, mode + "-ambiguous")
    page.locator("#status").select_option("agree")
    expect(page.locator(".option", has_text="Pizzeria Tulipano")).to_be_visible()
    page.locator("#status").select_option("missing")
    page.locator("#reset").click()
    expect(page.get_by_label("Basic")).to_be_checked()
    expect(page.locator(".result-count")).to_have_text("2604 venues")


def checks(page, url, mode):
    page.goto(url)
    expect(page.locator(".mode")).to_contain_text(mode + " mode")
    page.locator(".lookup-link").click()
    expect(page.locator(".mode")).to_contain_text(mode + " mode")
    expect(page.locator(".result-count")).to_have_text("2604 venues", timeout=30000)
    page.locator("#offline").check()
    check_comparisons(page, mode)
    search(page, "SAM Urban Baker", "", "Achim")
    expect(page.locator(".result-count")).to_have_text("2 venues")
    expect(page.locator(".option", has_text="Tarmstedt")).to_be_visible()
    search(page, "SAM Urban Baker", "Tarmstedt", "SAM Urban Baker")
    page.locator("#town").press("Tab")
    expect(page.get_by_label("Basic")).to_be_focused()
    page.keyboard.press("Tab")
    expect(page.locator("#status")).to_be_focused()
    page.keyboard.press("Tab")
    expect(page.locator("#search button")).to_be_focused()
    page.keyboard.press("Tab")
    expect(page.locator(".option").first).to_be_focused()
    page.keyboard.press("Enter")
    detail = page.locator("#detail")
    expect(detail).to_be_focused()
    page.keyboard.press("Escape")
    expect(page.locator(".option").first).to_be_focused()
    expect(detail).to_contain_text("Poststraße 1")
    expect(detail).to_contain_text("Hauptstraße")
    expect(detail.locator(".identity .badge")).to_have_text("Streets differ")
    expect(detail).to_contain_text("www.sam-urbanbaker.de")
    capture(page, mode + "-desktop")
    page.locator("#detail > details summary").press("Space")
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
    page.locator("#detail > details summary").tap()
    page.locator("#back").tap()
    expect(neptun).to_be_focused()
    assert abs(page.evaluate("scrollY") - position) < 3
    expect(page.locator("#town")).to_have_value("Wiesmoor")
    page.set_viewport_size({"width": 320, "height": 700})
    search(page, "https://motores.ai/resource/Gastro_g_100011140", "", "SAM Urban Baker")
    page.locator("#q").press("Enter")
    page.locator("#detail > details summary").tap()
    capture(page, mode + "-narrow")
    page.locator("#back").tap()
    page.locator("#q").fill("no such café 9999")
    page.locator("#reset").tap()
    expect(page.locator("#q")).to_be_focused()
    expect(page.locator(".result-count")).to_have_text("2604 venues")
    page.set_viewport_size({"width": 1440, "height": 900})
    search(page, "Landgasthaus Specht", "", "Landgasthaus Specht")
    expect(detail).to_contain_text("No street link")
    expect(detail.locator(".identity .badge")).to_have_text("Missing data")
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
        zoom.locator("#offline").check()
        search(zoom, "sam urban", "Tarmstedt", "SAM Urban")
        zoom.locator(".option").first.click()
        zoom.locator("#detail > details summary").click()
        capture(zoom, "zoom-200")
        browser.close()
    assert not errors, errors
    print("Both modes passed. No external page requests.")


if __name__ == "__main__":
    main()
