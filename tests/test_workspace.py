"""Browser smoke checks against an isolated installation, with no external requests."""

import os
import socket
import subprocess
import sys
import time
from pathlib import Path

import httpx
import pytest
from playwright.sync_api import sync_playwright


@pytest.fixture(scope="module")
def offline(tmp_path_factory):
    scratch = tmp_path_factory.mktemp("workspace")
    with socket.socket() as bind:
        bind.bind(("127.0.0.1", 0))
        port = bind.getsockname()[1]
    env = dict(
        os.environ,
        VQ_DB=str(scratch / "test.sqlite"),
        VQ_PORT=str(port),
        SENTRY_DSN="",
        SENTRY_AUTH_TOKEN="",
        SENTRY_CLI_READBACK="0",
        OLLAMA_HOST="http://127.0.0.1:1",
    )
    process = subprocess.Popen(
        [sys.executable, "app.py"],
        env=env,
        cwd=Path(__file__).resolve().parents[1],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    base = f"http://127.0.0.1:{port}"
    try:
        with httpx.Client(trust_env=False) as client:
            for _ in range(160):
                try:
                    if client.get(base + "/api/info").is_success:
                        break
                except httpx.TransportError:
                    time.sleep(0.15)
            else:
                pytest.fail("Local test server did not start")
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            yield browser, base
            browser.close()
    finally:
        process.terminate()
        process.wait(timeout=10)


@pytest.mark.parametrize("width", [360, 768, 1440])
def test_workspace(offline, width):
    browser, base = offline
    page = browser.new_page(
        viewport={"width": width, "height": 900}, reduced_motion="reduce"
    )
    errors = []
    page.on("pageerror", lambda err: errors.append(str(err)))
    page.on(
        "request",
        lambda req: (
            errors.append(req.url) if not req.url.startswith(base + "/") else None
        ),
    )

    def click(action):
        page.locator(f'[data-a="{action}"]').first.click()

    def fits():
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")

    try:
        page.goto(base + "/#replay")
        page.wait_for_selector(".chapter")
        for step, context in enumerate(("G,M,E", "G", "G,E")):
            page.locator(".chapter").nth(step).click()
            assert page.locator(".keyline b").first.inner_text() == context
            assert (
                page.locator(".captures img").evaluate(
                    "async img => { await img.decode(); return img.naturalWidth; }"
                )
                > 1000
            )
            fits()
        click("recordedtrace")
        assert "279 input" in page.locator("dialog").inner_text()
        page.keyboard.press("Escape")
        page.locator('nav a[href="#research"]').click()
        page.wait_for_selector(".blank")
        fits()
        click("choose")
        page.locator('[data-a="case"][data-v="D6a"]').click()
        assert "glob.glob" in page.locator("#ask").input_value()
        click("run")
        page.get_by_text("Research interrupted").wait_for()
        assert "unavailable" in page.locator(".blank").inner_text()
        page.locator('nav a[href="#history"]').click()
        page.wait_for_selector(".listing")
        page.select_option("#filter", "P2")
        assert "No matching runs" in page.locator(".listing").inner_text()
        fits()
        page.locator('nav a[href="#studies"]').click()
        click("newstudy")
        assert page.locator('dialog [data-a="batch"]').count() == 3
        assert "stay local" in page.locator("dialog").inner_text()
        click("close")
        fits()
        assert errors == []
    finally:
        page.close()
