"""Headless UI check for the PocketPad layout editor.

Runs against a dry-run server so it never touches a real gamepad:

    $env:POCKETPAD_PORT='8091'
    $env:POCKETPAD_FORCE_DRY='1'
    python server/app.py

Then:

    python tools/ui_check.py
"""

import asyncio
import json
import os
from pathlib import Path

from playwright.async_api import async_playwright

BASE = os.environ.get("POCKETPAD_TEST_URL", "http://127.0.0.1:8091")
OUT = Path(__file__).resolve().parent.parent / ".tmp"
LAYOUT_KEY = "pocketpad.layout.v1"


async def drag(page, locator, dx, dy):
    box = await locator.bounding_box()
    await page.mouse.move(
        box["x"] + box["width"] / 2,
        box["y"] + box["height"] / 2,
    )
    await page.mouse.down()
    await page.mouse.move(
        box["x"] + box["width"] / 2 + dx,
        box["y"] + box["height"] / 2 + dy,
        steps=12,
    )
    await page.mouse.up()


async def main():
    OUT.mkdir(parents=True, exist_ok=True)
    errors = []

    async with async_playwright() as p:
        try:
            browser = await p.chromium.launch()
        except Exception:
            browser = await p.chromium.launch(channel="msedge")

        page = await browser.new_page(
            viewport={"width": 844, "height": 390},
            device_scale_factor=2,
        )
        await page.add_init_script(
            "Element.prototype.requestFullscreen = "
            "() => Promise.reject(new Error('test'));"
        )
        page.on(
            "console",
            lambda msg: errors.append(msg.text) if msg.type == "error" else None,
        )
        page.on("pageerror", lambda exc: errors.append(str(exc)))

        await page.goto(BASE + "/pad", wait_until="networkidle")
        await page.wait_for_timeout(800)
        await page.screenshot(path=str(OUT / "ui-default.png"))

        await page.click("#edit-toggle")
        await page.wait_for_timeout(200)
        assert await page.is_visible("#editor"), "editor panel did not open"

        # whole-cluster drag from the empty center cell
        await drag(page, page.locator(".face"), -130, 20)

        # global size
        await page.click("#size-up")
        await page.click("#size-up")

        # individual button drag: X only
        await drag(page, page.locator('[data-btn="x"]'), 24, -28)

        # left stick: move, then resize with the corner grip
        await drag(page, page.locator("#zone-left .stick"), 24, -24)
        await drag(page, page.locator("#zone-left .stick-grip"), 26, -26)

        raw = await page.evaluate("key => localStorage.getItem(key)", LAYOUT_KEY)
        print("layout:", raw)
        assert raw, "layout was not saved"
        data = json.loads(raw)
        assert data["v"] == 2, f"unexpected layout version: {data['v']}"
        assert data["scale"] == 1.1, f"unexpected scale: {data['scale']}"
        assert data["offsets"]["face"][0] < 0, "face cluster did not move left"
        assert data["buttons"]["x"] != [0, 0], "X did not move individually"
        assert data["buttons"].get("y") in (None, [0, 0]), "Y moved with X"
        left = data["sticks"]["left"]
        assert left["x"] != 0 or left["y"] != 0, "left stick did not move"
        assert left["scale"] > 1, "left stick did not resize"
        assert data["sticks"]["right"]["scale"] == 1, "right stick was affected"

        await page.screenshot(path=str(OUT / "ui-editing.png"))
        await page.click("#layout-done")
        await page.wait_for_timeout(400)
        await page.screenshot(path=str(OUT / "ui-custom.png"))

        await page.reload(wait_until="networkidle")
        await page.wait_for_timeout(600)
        saved = await page.evaluate("key => localStorage.getItem(key)", LAYOUT_KEY)
        assert saved == raw, "layout did not persist across reload"
        transform = await page.evaluate(
            "getComputedStyle(document.querySelector('.face')).transform"
        )
        assert transform not in ("none", ""), "saved cluster offset not applied"
        x_left = await page.evaluate(
            "getComputedStyle(document.querySelector('[data-btn=\"x\"]')).left"
        )
        assert x_left not in ("auto", "0px"), "saved X offset not applied"
        stick_scale = await page.evaluate(
            "getComputedStyle(document.querySelector('#zone-left .stick'))"
            ".getPropertyValue('--stick-scale')"
        )
        assert float(stick_scale or 0) > 1, "saved stick scale not applied"
        await page.screenshot(path=str(OUT / "ui-persisted.png"))

        await page.click("#edit-toggle")
        await page.click("#layout-reset")
        await page.wait_for_timeout(200)
        await page.click("#layout-done")
        reset = json.loads(
            await page.evaluate("key => localStorage.getItem(key)", LAYOUT_KEY)
        )
        assert reset["scale"] == 1, "scale reset failed"
        assert reset["offsets"]["face"] == [0, 0], "cluster reset failed"
        assert reset["buttons"] == {}, "button offsets not reset"
        assert reset["sticks"]["left"]["x"] == 0, "stick position not reset"
        assert reset["sticks"]["left"]["y"] == 0, "stick position not reset"
        assert reset["sticks"]["left"]["scale"] == 1, "stick scale not reset"

        print("console errors:", errors)
        assert not errors, f"console errors: {errors}"
        await browser.close()

    print("UI CHECK PASSED")
    print(
        "screenshots:",
        OUT / "ui-default.png",
        OUT / "ui-editing.png",
        OUT / "ui-custom.png",
        OUT / "ui-persisted.png",
    )


if __name__ == "__main__":
    asyncio.run(main())
