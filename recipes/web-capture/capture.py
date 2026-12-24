#!/usr/bin/env python3
"""Capture 2x Retina webpage screenshots and high-res embedded images for video B-roll."""

from __future__ import annotations

import argparse
import glob
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys


COOKIE_DISMISS_SELECTORS = [
    "button:has-text('Accept')",
    "button:has-text('Accept All')",
    "button:has-text('Got it')",
    "button:has-text('No thanks')",
    "button:has-text('Continue reading')",
    "[aria-label='Close']",
]


def find_chromium(explicit: str | None = None) -> str | None:
    if explicit and Path(explicit).is_file():
        return explicit
    env_bin = os.environ.get("FAVORCUT_CHROMIUM")
    if env_bin and Path(env_bin).is_file():
        return env_bin

    candidates = [
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
        "/Applications/Chromium.app/Contents/MacOS/Chromium",
        shutil.which("google-chrome"),
        shutil.which("chromium"),
        shutil.which("chromium-browser"),
    ]
    for c in candidates:
        if c and Path(c).is_file() and os.access(c, os.X_OK):
            return c

    cache_roots = [
        Path.home() / "Library/Caches/ms-playwright",
        Path.home() / ".cache/ms-playwright",
    ]
    for root in cache_roots:
        if not root.is_dir():
            continue
        for hit in sorted(glob.glob(str(root / "chromium-*" / "**" / "MacOS" / "*"), recursive=True)):
            if os.path.isfile(hit) and os.access(hit, os.X_OK):
                return hit
        for hit in sorted(glob.glob(str(root / "chromium-*" / "chrome-linux" / "chrome"))):
            if os.path.isfile(hit) and os.access(hit, os.X_OK):
                return hit
    return None


def load_targets(args: argparse.Namespace) -> list[dict]:
    if args.config:
        raw = json.loads(args.config.read_text(encoding="utf-8"))
        return raw["targets"] if isinstance(raw, dict) else raw
    if args.url:
        scrolls = [int(x.strip()) for x in args.scrolls.split(",") if x.strip()]
        return [
            {
                "name": args.name or "capture",
                "url": args.url,
                "viewport": {"width": args.width, "height": args.height},
                "scrolls": scrolls or [0],
                "extract_imgs": args.extract_imgs,
            }
        ]
    raise ValueError("Provide either --config <targets.json> or --url <https://...>")


def capture_targets(targets: list[dict], out_dir: Path, scale: int = 2, chromium: str | None = None, wait_ms: int = 2500) -> list[dict]:
    try:
        from playwright.sync_api import sync_playwright
    except ImportError as exc:
        raise RuntimeError(
            "playwright is required for web-capture: `pip install playwright && playwright install chromium`"
        ) from exc

    out_dir.mkdir(parents=True, exist_ok=True)
    exe = find_chromium(chromium)
    print(f"Using Chromium: {exe or 'playwright-bundled'}", flush=True)

    report: list[dict] = []
    with sync_playwright() as p:
        launch_kwargs = {"headless": True}
        if exe:
            launch_kwargs["executable_path"] = exe
        browser = p.chromium.launch(**launch_kwargs)
        context = browser.new_context(
            device_scale_factor=scale,
            user_agent=(
                "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
            ),
        )
        for target in targets:
            page = context.new_page()
            vp = target.get("viewport") or {"width": 1100, "height": 900}
            page.set_viewport_size(vp)
            entry = {
                "name": target["name"],
                "url": target["url"],
                "status": "ok",
                "shots": [],
                "imgs": [],
            }
            try:
                resp = page.goto(target["url"], wait_until="domcontentloaded", timeout=25000)
                page.wait_for_timeout(wait_ms)
                for sel in COOKIE_DISMISS_SELECTORS:
                    try:
                        loc = page.locator(sel).first
                        if loc.is_visible(timeout=400):
                            loc.click(timeout=400)
                            page.wait_for_timeout(300)
                    except Exception:
                        pass

                entry["title"] = page.title()
                entry["http_status"] = resp.status if resp else None

                for idx, sy in enumerate(target.get("scrolls") or [0]):
                    if sy > 0:
                        page.evaluate(f"window.scrollTo(0, {int(sy)})")
                        page.wait_for_timeout(600)
                    suffix = "" if idx == 0 else f"_s{idx}"
                    shot_path = out_dir / f"{target['name']}{suffix}.png"
                    page.screenshot(path=str(shot_path))
                    entry["shots"].append(str(shot_path))

                if target.get("extract_imgs"):
                    imgs = page.evaluate(
                        """() => Array.from(document.querySelectorAll('img')).map(img => ({
                            src: img.currentSrc || img.src,
                            alt: img.alt || '',
                            w: img.naturalWidth || 0,
                            h: img.naturalHeight || 0
                        })).filter(x => x.w >= 450 && x.h >= 220 && x.src && x.src.startsWith('http'))"""
                    )
                    seen: set[str] = set()
                    img_i = 0
                    for im in imgs:
                        if im["src"] in seen:
                            continue
                        seen.add(im["src"])
                        img_i += 1
                        if img_i > 6:
                            break
                        low = im["src"].lower()
                        ext = ".jpg" if (".jpg" in low or ".jpeg" in low) else (".webp" if ".webp" in low else ".png")
                        dst = out_dir / f"{target['name']}_img{img_i}{ext}"
                        r = subprocess.run(
                            ["curl", "-sL", "--max-time", "15", "-A", "Mozilla/5.0", "-o", str(dst), im["src"]],
                            stdout=subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL,
                        )
                        if r.returncode == 0 and dst.exists() and dst.stat().st_size > 15000:
                            entry["imgs"].append({"file": str(dst), "w": im["w"], "h": im["h"], "alt": im["alt"][:80]})
                        elif dst.exists():
                            dst.unlink()
            except Exception as exc:
                entry["status"] = f"error: {exc}"
            finally:
                page.close()
            report.append(entry)
            print(json.dumps(entry, ensure_ascii=False), flush=True)
        browser.close()

    (out_dir / "harvest_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=None, help="JSON config file with target list")
    parser.add_argument("--url", default="", help="Single URL to capture when --config is omitted")
    parser.add_argument("--name", default="capture", help="Output filename prefix for --url mode")
    parser.add_argument("--out", type=Path, required=True, help="Output directory for PNG screenshots")
    parser.add_argument("--width", type=int, default=1100)
    parser.add_argument("--height", type=int, default=900)
    parser.add_argument("--scrolls", default="0", help="Comma-separated vertical scroll offsets in px")
    parser.add_argument("--scale", type=int, default=2, help="Device scale factor (default 2x Retina)")
    parser.add_argument("--extract-imgs", action="store_true", help="Also download large embedded images")
    parser.add_argument("--chromium", default=None, help="Optional explicit Chromium/Chrome executable path")
    parser.add_argument("--wait-ms", type=int, default=2500)
    args = parser.parse_args()

    targets = load_targets(args)
    capture_targets(targets, args.out, scale=args.scale, chromium=args.chromium, wait_ms=args.wait_ms)


if __name__ == "__main__":
    main()
