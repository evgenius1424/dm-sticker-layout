#!/usr/bin/env python3
"""Upload and align composed sticker sheets in dm Foto through a browser."""
import argparse
import json
from pathlib import Path
from uuid import uuid4

from PIL import Image

CONFIGURATOR = "https://foto.dm.de/fotogeschenke/konfigurator.html#/configure;productId=5247"
HELPER = Path(__file__).with_name("editor.js")
ORIENTATIONS = {(126, 170): "portrait", (170, 126): "landscape"}


def sheets(path):
    data = json.loads(path.read_text(encoding="utf-8"))
    if "sheets" not in data:
        yield path.with_name("page.png"), data
        return
    for index, name in enumerate(data["sheets"], 1):
        layout = path.parent / name
        yield layout.with_name(f"sheet-{index:02d}.png"), json.loads(layout.read_text(encoding="utf-8"))


def load_job(path):
    job = list(sheets(path))
    if not job:
        raise ValueError("the layout contains no sheets")
    for image, layout in job:
        if tuple(layout["sheet_mm"]) not in ORIENTATIONS:
            raise ValueError("dm Freiform Sticker requires 126 × 170 mm or 170 × 126 mm trim")
        if not layout["stickers"]:
            raise ValueError(f"{image}: the layout contains no stickers")
        if not image.is_file():
            raise ValueError(f"{image} missing. Render the layout with compose.py first.")
        with Image.open(image) as rendered:
            if rendered.format != "PNG" or rendered.mode != "RGBA":
                raise ValueError(f"{image}: expected a transparent PNG from compose.py")
            dpi = rendered.info.get("dpi")
            if not dpi or any(
                abs(pixels - (trim + 6) * axis_dpi / 25.4) > 1
                for pixels, trim, axis_dpi in zip(rendered.size, layout["sheet_mm"], dpi)
            ):
                raise ValueError(f"{image}: PNG dimensions must match the layout and 3 mm bleed")
            alpha_min, alpha_max = rendered.getchannel("A").getextrema()
            if alpha_min != 0 or alpha_max == 0:
                raise ValueError(f"{image}: expected visible artwork and transparent padding")
    return job


def position_sheet(page, image, layout):
    page.bring_to_front()
    orientation = ORIENTATIONS[tuple(layout["sheet_mm"])]
    necessary_only = page.get_by_role("button", name="Nur technisch notwendige", exact=True)
    page.add_locator_handler(necessary_only, lambda: necessary_only.click())
    page.goto(CONFIGURATOR, wait_until="domcontentloaded")
    orientation_menu = page.locator("#select-orientation")
    orientation_menu.wait_for()
    label = "Hochformat" if orientation == "portrait" else "Querformat"
    if orientation_menu.inner_text().strip() != label:
        orientation_menu.click()
        page.get_by_role("option", name=label, exact=True).click()
    page.wait_for_function(
        "(label) => document.querySelector('#select-orientation')?.innerText.trim() === label",
        arg=label,
    )
    page.get_by_role("button", name="Jetzt gestalten", exact=True).click()

    page.get_by_role("button", name="Fotos", exact=True).click()
    uploader = page.locator(".ed-cw-file-select input[type=file]")
    uploader.first.wait_for(state="attached")
    if uploader.count() > 1:
        uploader = page.locator(".panel-toolbar-button.ed-cw-file-select input[type=file]")
    upload_name = f"{image.stem}-{uuid4().hex[:8]}.png"
    uploader.set_input_files({"name": upload_name, "mimeType": "image/png", "buffer": image.read_bytes()})
    page.get_by_role("img", name=f"Foto mit dem Titel: {upload_name}.", exact=True).wait_for()
    tip = page.get_by_role("button", name="Ok", exact=True)
    if tip.is_visible():
        tip.click()

    page.evaluate(HELPER.read_text(encoding="utf-8"))
    page.evaluate("(name) => dmSticker.place(name)", upload_name)
    page.locator("svg.product-svg rect.hit-area.bottomRight").wait_for()
    page.wait_for_function("() => dmSticker.inspect().contours > 0")
    page.evaluate("() => dmSticker.fitBleed()")

    page.get_by_role("button", name="Vergrößern, Ausschnitt wählen", exact=True).evaluate(
        "(button) => button.click()",
    )
    zoom = page.get_by_role("slider", name="Zoomstufe einstellen")
    zoom.evaluate("""slider => {
        slider.value = slider.min;
        slider.dispatchEvent(new Event('input', {bubbles: true}));
        slider.dispatchEvent(new Event('change', {bubbles: true}));
    }""")
    page.get_by_role("button", name="Übernehmen und Modus verlassen").evaluate(
        "(button) => button.click()",
    )
    page.wait_for_function(r"""() => {
        const svg = document.querySelector('svg.product-svg');
        return svg?.getAttribute('viewBox')?.split(/\s+/).slice(0, 2).every(value => Number(value) === 0)
          && dmSticker.inspect().contours > 0;
    }""")
    result = page.evaluate("() => dmSticker.inspect()")
    return {
        "sheet": str(image), "project": page.url,
        "expected_contours": len(layout["stickers"]), **result,
    }


def review_needed(result):
    if (
        result["contours"] != result["expected_contours"]
        or result["artworkCount"] != 1
        or not result["artwork"]
        or not result["frame"]
    ):
        return True
    bleed = result["bleed"]
    width = bleed["right"] - bleed["left"]
    if width <= 0 or bleed["bottom"] <= bleed["top"]:
        return True
    tolerance = max(3, width * 0.02)
    return any(abs(result[key][edge] - bleed[edge]) > tolerance
               for key in ("artwork", "frame") for edge in ("top", "left", "bottom", "right"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("layout", type=Path, help="layout.json or manifest.json after composition")
    parser.add_argument("--profile", type=Path, default=Path(".dm-browser"), help="dedicated browser profile folder")
    parser.add_argument("--show", action="store_true", help="keep project tabs open for visual review")
    args = parser.parse_args()
    try:
        job = load_job(args.layout.resolve())
    except (OSError, ValueError, KeyError, TypeError) as error:
        parser.exit(1, f"Could not read the print job: {error}\n")

    try:
        from playwright.sync_api import Error, sync_playwright
    except ImportError:
        parser.exit(1, "Install the browser adapter: python -m pip install playwright; "
                    "then run python -m playwright install chromium.\n")

    report_path = args.layout.with_name("dm-review.json")
    results = []
    try:
        with sync_playwright() as driver:
            browser = driver.chromium.launch_persistent_context(
                args.profile.resolve(), headless=not args.show, viewport={"width": 1280, "height": 800},
            )
            browser.set_default_timeout(12000)
            for index, (image, layout) in enumerate(job):
                page = browser.pages[0] if index == 0 and browser.pages else browser.new_page()
                try:
                    result = position_sheet(page, image, layout)
                    result["status"] = "review-needed" if review_needed(result) else "aligned"
                except (Error, ValueError) as error:
                    result = {"sheet": str(image), "project": page.url, "status": "failed", "error": str(error)}
                screenshot = image.with_name(f"{image.stem}-dm.png")
                try:
                    page.screenshot(path=screenshot, timeout=3000)
                    result["screenshot"] = str(screenshot)
                except Error as error:
                    result["screenshot_error"] = str(error)
                    if result["status"] == "aligned":
                        result["status"] = "review-needed"
                results.append(result)
                temporary = report_path.with_suffix(".tmp")
                temporary.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
                temporary.replace(report_path)
                print(f"{image.name}: {result['status']} — {result['project']}", flush=True)
                if result["status"] == "failed":
                    print(result["error"], flush=True)
                    break
            if args.show:
                print("Close the browser window when you finish reviewing the projects.", flush=True)
                browser.wait_for_event("close", timeout=0)
            else:
                browser.close()
    except Error as error:
        parser.exit(1, f"dm editor automation stopped: {error}\n")

    print(f"Review report: {report_path}")
    if any(result["status"] != "aligned" for result in results):
        parser.exit(1, "Review the report and screenshots before proceeding.\n")


if __name__ == "__main__":
    main()
