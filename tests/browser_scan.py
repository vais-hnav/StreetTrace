"""Street and directory drill-down with only loopback traffic allowed."""
import os
import secrets
from pathlib import Path

from playwright.sync_api import expect, sync_playwright
from browser_check import SOURCE, guard_offline, server


def check(page, url, mode, width):
    page.set_viewport_size({"width": width, "height": 700 if width == 320 else 900})
    page.goto(url + "street")
    expect(page.locator(".mode")).to_contain_text(mode)
    expect(page.get_by_label("Spelling rule")).to_have_value("expanded")
    page.get_by_label("Spelling rule").select_option("basic")
    expect(page.locator(".street-intro img")).to_have_js_property("complete", True)
    capture(page, f"street-start-{mode}-{width}")
    page.get_by_label("Town").fill("Wiesmoor")
    page.get_by_label("Street", exact=True).fill("Hauptstraße")
    page.get_by_role("button", name="Search").click()
    expect(page.locator(".groups b")).to_have_text(["11", "3", "1", "15"])
    page.get_by_label("Spelling rule").select_option("expanded")
    expect(page.locator(".groups b")).to_have_text(["11", "5", "1", "13"])
    linked = page.locator(".groups a").nth(2)
    linked.press("Enter")
    expect(page.locator(".record")).to_have_count(1)
    expect(page.locator(".record")).to_contain_text("Ali Baba")
    capture(page, f"{mode}-{width}")
    row = page.locator(".record")
    row.press("Enter")
    expect(page.locator("#detail")).to_contain_text("Kornblumenweg 2")
    page.keyboard.press("Escape")
    expect(row).to_be_focused()
    expect(page.locator(".groups [aria-current]")).to_contain_text("Linked only")
    expect(page.locator("[name=method]")).to_have_value("expanded")
    page.locator("nav a").last.click()
    capture(page, f"directory-{mode}-{width}")
    expect(page.locator(".range").first).to_contain_text("1–25 of 2604")
    page.get_by_role("combobox", name="Comparison").select_option("disagree")
    page.get_by_text("Next page").click()
    row = page.locator(".record").nth(12)
    row.scroll_into_view_if_needed()
    row.focus()
    y = page.evaluate("scrollY")
    row.press("Enter")
    expect(page.locator("#detail")).to_be_visible()
    capture(page, f"detail-{mode}-{width}")
    page.locator("dialog button").click()
    expect(row).to_be_focused()
    assert abs(page.evaluate("scrollY") - y) < 3
    expect(page.locator("[name=status]")).to_have_value("disagree")


def capture(page, name):
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    # Check field text against its own surface as well as the control height.
    for field in page.locator(".criteria input:visible, .criteria select").all():
        assert field.evaluate(r"""el => {
            const style = getComputedStyle(el);
            const luminance = color => {
                const [r,g,b] = color.match(/\d+/g).slice(0,3).map(n => {
                    const c = n / 255;
                    return c <= .04045 ? c / 12.92 : ((c + .055) / 1.055) ** 2.4;
                });
                return .2126*r + .7152*g + .0722*b;
            };
            const text = luminance(style.color);
            const fill = luminance(style.backgroundColor);
            const contrast = (Math.max(text,fill)+.05) / (Math.min(text,fill)+.05);
            return contrast >= 4.5 && el.offsetHeight >= 44;
        }"""), name
    page.screenshot(path=Path("outputs/ui/phase-4") / (name + ".png"), full_page=False)


if __name__ == "__main__" and SOURCE.exists():
    password = secrets.token_urlsafe(24)
    errors = []
    with sync_playwright() as pw, server(password=password) as url:
        browser = pw.chromium.launch(channel=os.getenv("BROWSER_CHANNEL", "chrome") or None)
        page = browser.new_page()
        page.set_default_timeout(6500)
        guard_offline(page, errors)
        for mode in ["User", "Admin"]:
            if mode == "Admin":
                page.goto(url + "login")
                page.get_by_label("Admin password").fill(password)
                page.get_by_label("Admin password").press("Enter")
                expect(page.locator(".mode")).to_contain_text(mode)
            for width in [1440, 768, 390, 320, 720]:
                check(page, url, mode, width)
        browser.close()
    assert not errors, errors
    print("Both modes passed")
