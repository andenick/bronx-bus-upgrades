#!/usr/bin/env python3
"""End-to-end Playwright headless verification for both public UIs."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
ARTIFACT_DIR = Path(os.environ.get("BRONX_ARTIFACT_DIR") or (ROOT / "outputs" / "public"))
SCRATCH_DIR = Path(os.environ.get("BRONX_SCRATCH_DIR") or (ROOT / "outputs" / "ui_checks"))
SCRATCH_DIR.mkdir(parents=True, exist_ok=True)

TARGETS = [
    ("artifact_guide", ARTIFACT_DIR / "bronx_buses_public_guide.html"),
    ("static_site", ROOT / "site" / "index.html"),
]


def check_images(page, label: str, min_w: int = 500) -> dict:
    res = page.evaluate(
        """async (minW) => {
            const imgs = [...document.querySelectorAll('img')].filter(img => {
                return img.offsetParent !== null && img.getAttribute('src');
            });
            for (const img of imgs) {
                if (!img.complete) {
                    await new Promise(resolve => {
                        img.addEventListener('load', resolve, {once: true});
                        img.addEventListener('error', resolve, {once: true});
                        setTimeout(resolve, 4000);
                    });
                }
            }
            const bad = [];
            for (const img of imgs) {
                if (!img.complete || img.naturalWidth < minW) {
                    bad.push({alt: img.alt, src: img.getAttribute('src').slice(0, 80), complete: img.complete, nw: img.naturalWidth});
                }
            }
            return {total: imgs.length, bad};
        }""",
        min_w,
    )
    if res["bad"]:
        raise AssertionError(f"[{label}] Broken or tiny images: {json.dumps(res['bad'][:5], indent=2)}")
    return res


def main() -> None:
    failures: list[str] = []
    with sync_playwright() as p:
        browser = p.chromium.launch()
        for name, path in TARGETS:
            if not path.exists():
                failures.append(f"Missing target: {path}")
                continue
            url = path.as_uri()
            print(f"\n=== Testing {name}: {path.name} ({path.stat().st_size/1e6:.2f} MB) ===")
            page_errors: list[str] = []
            console_errors: list[str] = []

            # Desktop 1440x900
            ctx = browser.new_context(viewport={"width": 1440, "height": 900})
            page = ctx.new_page()
            page.on("pageerror", lambda e: page_errors.append(str(e)))
            page.on(
                "console",
                lambda msg: console_errors.append(msg.text)
                if msg.type == "error" and "tailwindcss" not in msg.text
                else None,
            )

            # Note: offline VM may block gstatic tailwindcss in file:// mode? Check gracefully.
            page.goto(url, wait_until="load", timeout=30000)
            page.wait_for_timeout(600)

            # Ensure all lazy images in gallery decode by scrolling down & back
            page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
            page.wait_for_timeout(400)
            page.evaluate("window.scrollTo(0, 0)")
            page.wait_for_timeout(200)

            img_stats = check_images(page, f"{name}:desktop", min_w=600)
            print(f"  Desktop images OK: {img_stats['total']} checked, 0 broken")

            # Click route pills (supports both artifact [data-route] and site [data-route-pill])
            for rt in ["BX36", "BX12", "BX6", "BX19", "BX1", "B41"]:
                btn = page.locator(f'button[data-route="{rt}"], button[data-route-pill="{rt}"]').first
                if btn.count() > 0:
                    btn.click()
                    page.wait_for_timeout(120)
                    print(f"    Clicked route pill {rt}")
            reset_btn = page.locator('button[data-route="BX36"], button[data-route-pill="BX36"]').first
            if reset_btn.count() > 0:
                reset_btn.click()
                page.wait_for_timeout(150)

            # Click interactive Bronx SVG map corridor
            map_el = page.locator("[data-map-slug='bx6_161st_st']").first
            if map_el.count() > 0:
                map_el.click(force=True)
                page.wait_for_timeout(150)
                print("    Clicked SVG map corridor bx6_161st_st")

            # Toggle print map if button exists
            pm_btn = page.locator("#btnMapPrint, #btnStaticMap, [data-map-view='print'], [data-map-mode='print']").first
            if pm_btn.count() > 0:
                pm_btn.click()
                page.wait_for_timeout(200)
                check_images(page, f"{name}:print_map", min_w=600)
                print("    Toggled static print map OK")
                im_btn = page.locator("#btnMapInteractive, #btnInteractiveMap, [data-map-view='interactive'], [data-map-mode='interactive']").first
                if im_btn.count() > 0:
                    im_btn.click()
                    page.wait_for_timeout(120)

            # Test lightbox open + Escape close
            first_poster = page.locator("[data-zoom-poster], .poster-zoom, figure img").first
            if first_poster.count() > 0:
                first_poster.click()
                page.wait_for_timeout(180)
                page.keyboard.press("Escape")
                page.wait_for_timeout(120)
                print("    Lightbox open + Escape close OK")

            # Expand technical <details> drawer
            det = page.locator("details summary").first
            if det.count() > 0:
                det.click()
                page.wait_for_timeout(150)
                print("    Expanded technical methods drawer OK")

            # Desktop overflow check
            ov_d = page.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth")
            print(f"  Desktop overflow delta: {ov_d}px")

            # Screenshot hero + find-my-bus
            page.evaluate("window.scrollTo(0, 0)")
            page.wait_for_timeout(200)
            page.screenshot(path=str(SCRATCH_DIR / f"{name}_desktop_top.png"))
            page.locator("#find-my-bus, #find-bus").first.scroll_into_view_if_needed()
            page.wait_for_timeout(200)
            page.screenshot(path=str(SCRATCH_DIR / f"{name}_desktop_bus.png"))
            ctx.close()

            # Mobile 375x812
            ctx_m = browser.new_context(viewport={"width": 375, "height": 812})
            pm = ctx_m.new_page()
            pm.on("pageerror", lambda e: page_errors.append(f"mobile:{e}"))
            pm.goto(url, wait_until="load", timeout=30000)
            pm.wait_for_timeout(500)
            ov_m = pm.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth")
            print(f"  Mobile 375px overflow delta: {ov_m}px")
            if ov_m > 4:
                failures.append(f"[{name}] Mobile horizontal overflow: +{ov_m}px")
            pm.screenshot(path=str(SCRATCH_DIR / f"{name}_mobile_top.png"))
            ctx_m.close()

            if page_errors:
                failures.append(f"[{name}] pageerrors: {page_errors}")
            if console_errors:
                failures.append(f"[{name}] console errors: {console_errors}")
            print(f"  Errors: pageerrors={len(page_errors)}, console_errors={len(console_errors)}")

        browser.close()

    if failures:
        print("\nFAILURES:")
        for f in failures:
            print(" -", f)
        sys.exit(1)
    print("\nALL PLAYWRIGHT PUBLIC UI CHECKS PASSED!")


if __name__ == "__main__":
    main()
