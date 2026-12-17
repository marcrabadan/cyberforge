"""Build the static product site and generate illustrative assets from its demo."""
from pathlib import Path
import shutil
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "_site"


def check_journey(browser, width):
    page = browser.new_page(viewport={"width": width, "height": 900}, reduced_motion="reduce")
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))

    def check_layout():
        page.evaluate("document.fonts.ready")
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), (width, page.url)
        assert not errors, errors

    page.goto((OUT / "index.html").as_uri())
    assert "CyberForge" in page.title()
    page.evaluate("Promise.all(Array.from(document.images, i => i.decode()))")
    check_layout()
    if width <= 900:
        page.get_by_role("button", name="Menu").click()
        assert page.locator("#links").is_visible()
        page.keyboard.press("Escape")
        assert not page.locator("#links").is_visible()

    page.get_by_role("button", name="Simulate failure").click()
    assert "3 affected" in page.locator("output").inner_text()
    page.get_by_role("button", name="Restore database").click()
    assert "4 available" in page.locator("output").inner_text()

    page.get_by_role("link", name="Explore demo").click()
    page.locator("#infra").wait_for()
    check_layout()
    # Find the portal by its visible label independently of the simulation selector.
    portal = page.locator("#infra svg").get_by_text("portal", exact=True).locator("..")
    node_status = portal.locator("text:last-child")
    node_box = portal.locator("rect")
    failure_fill = node_box.get_attribute("fill")
    page.locator("#fail").click()
    assert page.locator("#affected").inner_text() == "0"
    assert page.locator("#impactlist span").all_inner_texts() == ["Available"] * 3
    assert node_status.text_content() == "AVAILABLE"
    assert node_box.get_attribute("fill") != failure_fill
    page.locator("#fail").click()
    assert page.locator("#affected").inner_text() == "3"
    assert page.locator("#impactlist span").all_inner_texts() == ["Affected"] * 3
    assert node_status.text_content() == "DEPENDENT"
    assert node_box.get_attribute("fill") == failure_fill

    for view in ("overview", "intel", "labs", "incident"):
        page.locator(f'[data-view="{view}"]').click()
        page.locator("#" + view).wait_for()
        check_layout()
        if view == "labs":
            page.get_by_role("button", name="SOC", exact=True).click()
            assert page.locator(".lab .category").all_text_contents() == ["SOC", "SOC"]

    page.get_by_role("button", name="Restore service").click()
    assert "blocked" in page.locator("#decisionnote").inner_text()
    for action in ("Preserve evidence", "Contain affected asset", "Verify recovery", "Restore service"):
        page.get_by_role("button", name=action).click()
    assert page.locator("#recovery").inner_text() == "Restored"
    page.get_by_role("button", name="Restart exercise").click()
    assert page.locator("#recovery").inner_text() == "Gated"
    page.get_by_role("link", name="CyberForge home").click()
    page.locator("#home").wait_for()
    check_layout()
    page.close()


def main():
    shutil.copytree(ROOT / "website", OUT, dirs_exist_ok=True)
    media = OUT / "media"
    media.mkdir(exist_ok=True)
    with sync_playwright() as p:
        browser = p.chromium.launch()
        for key, name in [("infra", "01-topology"), ("incident", "02-incident-command"), ("labs", "03-lab-catalog")]:
            page = browser.new_page(viewport={"width": 1440, "height": 900}, device_scale_factor=1)
            errors = []
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.goto((OUT / "demo.html").as_uri() + "#" + key)
            page.evaluate("document.fonts.ready")
            assert page.locator("#" + key).is_visible(), key
            if key == "incident":
                page.evaluate("decide('evidence');decide('contain')")
            assert not errors, errors
            page.screenshot(path=str(media / (name + ".png")))
            page.close()
        page = browser.new_page(viewport={"width": 1200, "height": 630}, device_scale_factor=1)
        page.goto((OUT / "social-card.html").as_uri())
        page.evaluate("document.fonts.ready")
        page.screenshot(path=str(media / "social-card.png"))
        page.close()
        for width in (1440, 900, 390, 320):
            check_journey(browser, width)
        browser.close()
    print("Static site and illustrative assets built in", OUT)

if __name__ == "__main__":
    main()
