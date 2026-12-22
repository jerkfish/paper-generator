"""Render ITT400 scheme Mermaid diagrams to PNG.

The answer Markdown keeps Mermaid sources in ```mermaid fences with classDef
colour styling.  This module renders arbitrary Mermaid sources to PNGs with
the locally installed Mermaid 11 bundle (reusing the cache at
``~/.cache/ict502_mermaid`` when present, or ``~/.cache/itt400_mermaid``).
"""
from __future__ import annotations

import functools
import http.server
import os
import socketserver
import threading
from pathlib import Path

from PIL import Image, ImageChops

RENDER_ROOT = Path(os.environ.get(
    "ITT400_MERMAID_DIR",
    str(Path.home() / ".cache" / "itt400_mermaid")))
if not (RENDER_ROOT / "node_modules" / "mermaid" / "dist" /
        "mermaid.esm.min.mjs").is_file():
    fallback = Path.home() / ".cache" / "ict502_mermaid"
    if (fallback / "node_modules" / "mermaid" / "dist" /
            "mermaid.esm.min.mjs").is_file():
        RENDER_ROOT = fallback
MERMAID = RENDER_ROOT / "node_modules" / "mermaid" / "dist" / \
    "mermaid.esm.min.mjs"

HTML = """<!doctype html>
<html><head><meta charset="utf-8">
<style>
body {{ margin: 20px; background: #ffffff; font-family: Arial, sans-serif; }}
.mermaid {{ font-size: 22px; }}
</style>
<script type="module">
import mermaid from './node_modules/mermaid/dist/mermaid.esm.min.mjs';
mermaid.initialize({{
  startOnLoad: true,
  theme: 'base',
  themeVariables: {{
    fontFamily: 'Arial, Helvetica, sans-serif',
    fontSize: '22px',
    primaryColor: '#EAF2FB',
    primaryBorderColor: '#1F4E79',
    primaryTextColor: '#102A43',
    secondaryColor: '#FFF4D6',
    tertiaryColor: '#E8F5E9',
    lineColor: '#1F4E79'
  }},
  flowchart: {{
    htmlLabels: true,
    curve: 'basis',
    useMaxWidth: false,
    nodeSpacing: 30,
    rankSpacing: 40
  }},
  xyChart: {{
    width: 900,
    height: 500
  }}
}});
</script></head><body>
<pre class="mermaid">
{mmd}
</pre></body></html>
"""


def _trim(path: Path, padding: int = 20) -> None:
    with Image.open(path) as source:
        image = source.convert("RGB")
    background = Image.new("RGB", image.size, image.getpixel((0, 0)))
    box = ImageChops.difference(image, background).getbbox()
    if not box:
        return
    crop = image.crop(box)
    canvas = Image.new("RGB", (crop.width + 2 * padding,
                              crop.height + 2 * padding), "white")
    canvas.paste(crop, (padding, padding))
    canvas.save(path, "PNG")


class _Handler(http.server.SimpleHTTPRequestHandler):
    extensions_map = {
        **http.server.SimpleHTTPRequestHandler.extensions_map,
        ".mjs": "application/javascript",
        ".js": "application/javascript",
    }

    def log_message(self, format, *args):  # noqa: A002
        return


def render_sources(sources: dict[str, str], out_dir: Path) -> dict[str, Path]:
    """Render Mermaid ``sources`` into ``out_dir`` with cache reuse."""
    out_dir.mkdir(parents=True, exist_ok=True)
    RENDER_ROOT.mkdir(parents=True, exist_ok=True)
    pending: dict[str, str] = {}
    written: dict[str, Path] = {}
    for key, source in sources.items():
        text = source.strip() + "\n"
        mmd_path = out_dir / f"{key}.mmd"
        png_path = out_dir / f"{key}.png"
        previous = (mmd_path.read_text(encoding="utf-8")
                    if mmd_path.is_file() else None)
        mmd_path.write_text(text, encoding="utf-8")
        written[key] = png_path
        if not (png_path.is_file() and previous == text):
            pending[key] = text
    if not pending:
        return written
    if not MERMAID.is_file():
        raise SystemExit(
            f"Mermaid is missing at {MERMAID}; run `bun add mermaid@11` in "
            f"{RENDER_ROOT}")
    from playwright.sync_api import sync_playwright

    handler = functools.partial(_Handler, directory=str(RENDER_ROOT))
    httpd = socketserver.TCPServer(("127.0.0.1", 0), handler)
    port = httpd.server_address[1]
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    failures = []
    try:
        with sync_playwright() as playwright:
            try:
                browser = playwright.chromium.launch(
                    channel="msedge", headless=True)
            except Exception:
                browser = playwright.chromium.launch(headless=True)
            page = browser.new_page(viewport={"width": 1700, "height": 1100},
                                    device_scale_factor=2)
            for key, source in pending.items():
                try:
                    html_path = RENDER_ROOT / f"{key}.html"
                    html_path.write_text(HTML.format(mmd=source),
                                         encoding="utf-8")
                    page.goto(f"http://127.0.0.1:{port}/{key}.html")
                    page.wait_for_timeout(700)
                    body_text = page.inner_text("body")
                    if "Syntax error in text" in body_text:
                        failures.append((key, body_text[:300]))
                        continue
                    element = page.query_selector("svg")
                    if element is None:
                        failures.append((key, "Mermaid produced no SVG"))
                        continue
                    target = out_dir / f"{key}.png"
                    element.screenshot(path=str(target))
                    _trim(target)
                except Exception as error:
                    failures.append((key, f"{type(error).__name__}: {error}"))
            browser.close()
    finally:
        httpd.shutdown()
    if failures:
        raise RuntimeError("Mermaid render failures: " + "; ".join(
            f"{key}: {message}" for key, message in failures[:10]))
    return written
