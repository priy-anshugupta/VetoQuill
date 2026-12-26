"""Capture the local UI from existing data, without issuing research requests."""

import argparse
from pathlib import Path

from playwright.sync_api import sync_playwright


def capture(port, folder):
    folder.mkdir(exist_ok=True, parents=True)
    base = f"http://127.0.0.1:{port}/"
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(
            viewport={"width": 1440, "height": 1024}, reduced_motion="reduce"
        )
        errors = []
        page.on("pageerror", lambda exc: errors.append(str(exc)))
        page.on(
            "response",
            lambda resp: (
                errors.append(str(resp.status) + " " + resp.url)
                if resp.status >= 400
                else None
            ),
        )

        def visit(path, selector):
            page.goto(base + "#" + path, wait_until="networkidle")
            page.wait_for_selector(selector)
            page.evaluate("document.fonts.ready")

        def shot(name, full=False):
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1")
            page.screenshot(
                path=folder / f"{name}.png", full_page=full, animations="disabled"
            )

        visit("replay", ".chapter")
        for i, name in enumerate(("01-baseline", "02-failure", "03-repair")):
            page.locator(".chapter").nth(i).click()
            page.locator(".captures img").evaluate("el=>el.decode()")
            shot(name)
        visit("research", ".brief")
        shot("04-research")
        page.locator('.source[data-v="E"]').click()
        page.locator("dialog").wait_for()
        shot("05-evidence")
        page.keyboard.press("Escape")
        visit("studies", "progress")
        shot("06-study")
        page.set_viewport_size({"width": 390, "height": 844})
        visit("replay", ".chapter")
        page.locator(".chapter").nth(1).click()
        page.locator(".captures img").evaluate("el=>el.decode()")
        shot("07-mobile-replay", True)
        browser.close()
        if errors:
            raise ValueError(errors)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8173)
    parser.add_argument("--folder", type=Path, default=Path("screenshots/VetoQuill"))
    args = parser.parse_args()
    capture(args.port, args.folder)
