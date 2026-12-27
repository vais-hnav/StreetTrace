"""Opt-in browser checks against the real launcher. Run from the project root."""

import os
import secrets
import socket
import subprocess
import sys
import time
from contextlib import contextmanager
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

from playwright.sync_api import expect, sync_playwright

OUTPUT = Path("outputs/ui/phase-1")
SOURCE = Path("motores_niedersachsen_gastro.ttl")
TINY = Path("tests/fixtures/tiny.ttl")


@contextmanager
def server(*args, password=""):
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        address = sock.getsockname()
    command = [sys.executable, "-m", "street_consistency", "--port", str(address[1]), *args]
    env = dict(os.environ, STREETTRACE_ADMIN_PASSWORD=password)
    with subprocess.Popen(command, stdout=subprocess.DEVNULL, env=env) as process:
        try:
            for _ in range(200):
                if process.poll() is not None:
                    raise RuntimeError("Server exited during startup")
                with socket.socket() as probe:
                    if probe.connect_ex(address) == 0:
                        break
                time.sleep(0.05)
            else:
                raise TimeoutError("Server did not start")
            yield f"http://127.0.0.1:{address[1]}/"
        finally:
            if process.poll() is None:
                process.terminate()


def guard_offline(page, errors):
    def intercept(route):
        url = route.request.url
        if not url.startswith("http://127.0.0.1:") or url.split("?")[0].endswith("/check"):
            errors.append(url)
            route.abort()
        else:
            route.continue_()
    page.route("**/*", intercept)
    page.on("pageerror", lambda exc: errors.append(str(exc)))


def capture(page, name):
    page.wait_for_load_state("load")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), name
    for control in page.locator("summary:visible, button:visible, a:visible").all():
        assert control.bounding_box()["height"] >= 44, name
    page.screenshot(path=OUTPUT / f"{name}.png", full_page=True)
    print(name, page.viewport_size, flush=True)


def check_overview(page, url, source):
    # Hold the real response while checking the loading view, even on a fast machine.
    def inspect_loading(route):
        expect(page.locator(".loading")).to_be_visible()
        expect(page.locator(".spinner")).to_have_css("animation-name", "none")
        capture(page, "loading")
        route.continue_()

    if source == SOURCE:
        page.route("**/dataset", inspect_loading, times=1)
        with page.expect_request(url + "dataset"):
            page.goto(url)
        counts = ("2,604", "2,261", "138,218")
    else:
        page.goto(url)
        counts = ("2", "1", "7")
    expect(page.locator(".brand")).to_have_text("StreetTrace")
    expect(page.locator(".mode")).to_have_text("User mode")
    for key, count in zip(("venues", "streets", "triples"), counts):
        expect(page.locator("#" + key)).to_have_text(count, timeout=30000)
    expect(page.get_by_text(source.name, exact=True).first).to_be_visible()
    digest = sha256(source.read_bytes()).hexdigest()
    expect(page.locator("#checksum")).to_have_text(digest)
    expect(page.locator(".match" if source == SOURCE else ".notice")).to_be_visible()
    expect(page.locator(".poster img")).to_have_js_property("complete", True)
    assert page.locator(".poster img").evaluate("img => img.naturalWidth > 0")
    capture(page, "desktop")
    page.keyboard.press("Tab")
    summary = page.locator("summary")
    expect(summary).to_be_focused()
    expect(summary).to_have_css("outline-width", "3px")
    page.keyboard.press("Enter")
    expect(page.locator("details p").first).to_be_visible()
    capture(page, "keyboard")
    page.keyboard.press("Space")
    expect(page.locator("details p").first).to_be_hidden()
    page.keyboard.press("Tab")
    expect(page.locator(".lookup-link")).to_be_focused()
    page.keyboard.press("Tab")
    for path in ("/directory", "/street"):
        expect(page.locator(f'.start a[href="{path}"]')).to_be_focused()
        page.keyboard.press("Tab")
    expect(page.locator("#copy")).to_be_focused()
    expect(page.locator("#copy")).to_have_css("outline-width", "3px")
    page.keyboard.press("Enter")
    expect(page.locator("#copy")).to_have_text("Copied")
    assert page.evaluate("navigator.clipboard.readText()") == digest
    page.reload()
    for width, height, name in [(768, 1024, "tablet"), (390, 844, "phone"), (320, 700, "narrow")]:
        page.set_viewport_size({"width": width, "height": height})
        capture(page, name)
        summary.tap()
        expect(page.locator("details p").first).to_be_visible()
        summary.tap()


def check_recovery(page, directory):
    path = directory / ("GroßeStraße" * 6 + ".ttl")
    with server("--data", path) as url:
        page.goto(url)
        expect(page.get_by_role("alert")).to_contain_text("File not found")
        expect(page.locator("#venues")).to_have_count(0)
        capture(page, "missing")
        path.write_text("<a> a .", encoding="utf-8")
        page.keyboard.press("Tab")
        expect(page.get_by_role("button", name="Try again")).to_be_focused()
        page.keyboard.press("Enter")
        expect(page.get_by_role("alert")).to_contain_text("Invalid Turtle")
        expect(page.locator("#venues")).to_have_count(0)
        page.set_viewport_size({"width": 390, "height": 844})
        capture(page, "invalid")
        path.write_bytes(TINY.read_bytes())
        page.get_by_role("button", name="Try again").tap()
        expect(page.locator("#venues")).to_have_text("2")
        expect(page.locator("#triples")).to_have_text("7")
        expect(page.locator(".notice")).to_contain_text("different checksum")
        capture(page, "recovered-fixture")


def check_modes(page):
    password = secrets.token_urlsafe(24)
    with server("--data", TINY, password=password) as url:
        for width, height in [(1440, 900), (768, 1024), (390, 844), (320, 700)]:
            page.set_viewport_size({"width": width, "height": height})
            page.goto(url)
            expect(page.locator(".mode")).to_contain_text("User mode")
            check = page.get_by_role("button", name="Check source file")
            expect(check).to_have_count(0)
            page.keyboard.press("Tab")
            expect(page.get_by_role("link", name="Admin sign in")).to_be_focused()
            page.keyboard.press("Enter")
            field = page.get_by_label("Admin password")
            expect(field).to_be_visible()
            capture(page, f"login-{width}")
            field.fill("incorrect")
            field.press("Enter")
            expect(page.get_by_role("alert")).to_contain_text("Incorrect password")
            expect(field).to_have_value("")
            field.fill(password)
            field.press("Enter")
            expect(page.locator(".mode")).to_contain_text("Admin mode")
            check.tap()
            expect(page.locator("#source-check-result")).to_contain_text("matches")
            capture(page, f"admin-{width}")
            other = page.context.new_page()
            other.goto(url)
            expect(other.locator(".mode")).to_contain_text("Admin mode")
            page.get_by_role("button", name="Sign out").tap()
            expect(page.locator(".mode")).to_contain_text("User mode")
            expect(other.locator(".mode")).to_contain_text("User mode")
            other.close()
            expect(check).to_have_count(0)
            page.go_back()
            expect(check).to_have_count(0)


def check_preview(browser):
    """Refresh the two design references from the offline preview."""
    for width, height, name in [(1440, 900, "desktop"), (390, 844, "mobile")]:
        page = browser.new_page(viewport={"width": width, "height": height})
        page.goto(Path("design/preview.html").resolve().as_uri())
        expect(page.locator(".brand")).to_have_text("StreetTrace")
        if name == "mobile":
            page.locator(".option").first.click()
        expect(page.locator("#detail")).to_be_visible()
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        page.screenshot(path=OUTPUT / f"preview-{name}.png", full_page=True)
        page.close()


def main():
    OUTPUT.mkdir(parents=True, exist_ok=True)
    errors = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel=os.getenv("BROWSER_CHANNEL", "chrome") or None)
        print("Chromium", browser.version)
        context = browser.new_context(
            viewport={"width": 1440, "height": 900}, has_touch=True, reduced_motion="reduce",
            permissions=["clipboard-read", "clipboard-write"],
        )
        context.route("**/*", lambda route: route.continue_() if route.request.url.startswith(
            "http://127.0.0.1:"
        ) else (errors.append(route.request.url), route.abort()))
        page = context.new_page()
        page.on("pageerror", lambda exc: errors.append(str(exc)))
        check_preview(browser)
        source = SOURCE if SOURCE.exists() else TINY
        if source == TINY:
            print("No local reference file. Using a synthetic fixture and skipping reference checks.")
        with server("--data", source) as url:
            check_overview(page, url, source)
            # Equivalent CSS viewport and pixel density to 1440 x 900 at 200% zoom.
            zoom = browser.new_page(viewport={"width": 720, "height": 450}, device_scale_factor=2)
            zoom.goto(url)
            expect(zoom.locator("#checksum")).to_be_visible()
            capture(zoom, "zoom-200")
            zoom.close()
        with TemporaryDirectory(dir=OUTPUT) as tmp:
            check_recovery(page, Path(tmp))
        check_modes(page)
        browser.close()
    assert not errors, errors
    print("Browser checks passed")


if __name__ == "__main__":
    main()
