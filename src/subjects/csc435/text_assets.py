"""Approved .txt / Notepad figure assets rendered as code blocks.

Owner instruction (2026-12-23): "Any unparse NotePad.txt figure related just
put in a codeblock."  This module classifies approved CSC435 assets that are
text-file / Notepad / console-output samples and extracts their approved text
for rendering as preformatted code blocks instead of embedding screenshots.

The text comes from the Gate A-approved owner HTML recreation (``<pre>`` or
Notepad ``.text-content`` blocks).  One approved original crop
(``A-CSC435-2023-FEB-Q3-F1`` earnings.txt) had no HTML recreation; its text
is transcribed from the approved image
``data/tracking/csc435/bank/assets/A-CSC435-2023-FEB-Q3-F1.png`` and recorded
below.
"""
from __future__ import annotations

import html
import re
from pathlib import Path

from src import config

BANK = config.TRACKING_DIR / "csc435" / "bank"
OWNER_DIR = BANK / "review" / "owner_recreations"

TEXT_ASSET_OVERRIDES: dict[str, str] = {
    "A-CSC435-2023-FEB-Q3-F1": (
        "Profit earned for each delivery\n"
        "Date(Day)          Profit\n"
        "====================================\n"
        "02/09/2022(Wed)  RM2.07\n"
        "02/09/2022(Wed)  RM1.98\n"
        "02/09/2022(Wed)  RM1.84\n"
        "02/09/2022(Wed)  RM3.29\n"
        "02/09/2022(Wed)  RM1.86\n"
        "02/09/2022(Wed)  RM1.74\n"
        "02/09/2022(Wed)  RM1.85\n"
        "04/09/2022(Fri)  RM10.04\n"
        "04/09/2022(Fri)  RM7.52\n"
        "04/09/2022(Fri)  RM7.59\n"
        "04/09/2022(Fri)  RM7.56\n"
        "04/09/2022(Fri)  RM8.06\n"
        "04/09/2022(Fri)  RM2.36\n"
        "04/09/2022(Fri)  RM1.73\n"
        "06/09/2022(Sun)  RM4.38\n"
        "06/09/2022(Sun)  RM4.87\n"
        "06/09/2022(Sun)  RM4.29\n"
        "====================================\n"
        "Average profit for each order: RM4.94\n"
    ),
}


def _html_path(asset: dict) -> Path | None:
    name = asset.get("owner_recreation_html")
    if not name:
        return None
    path = OWNER_DIR / Path(str(name)).name
    return path if path.is_file() else None


def _title(raw: str) -> str:
    match = re.search(r"(?is)<title[^>]*>(.*?)</title>", raw)
    return " ".join(html.unescape(match.group(1)).split()) if match else ""


def _label_blob(asset: dict) -> str:
    return " ".join(
        str(asset.get(key) or "")
        for key in ("label", "caption")).lower()


def is_text_block_asset(asset: dict) -> bool:
    aid = str(asset.get("id") or "")
    if aid in TEXT_ASSET_OVERRIDES:
        return True
    label = _label_blob(asset)
    if ".txt" in label or "notepad" in label:
        return True
    path = _html_path(asset)
    if path is None:
        return False
    raw = path.read_text(encoding="utf-8", errors="replace")
    if "<pre" in raw.lower():
        return True
    title = _title(raw).lower()
    if "notepad" in title or "notepad" in raw.lower():
        return True
    if any(token in title for token in (
            "output", "student records", "listing of", "shortlist",
            "winner", "taxexpenses", "firsthalfexpenses")):
        return True
    return False


def _pre_lines(raw: str) -> list[str] | None:
    blocks = re.findall(r"(?is)<pre[^>]*>(.*?)</pre>", raw)
    if not blocks:
        return None
    parts = []
    for block in blocks:
        text = html.unescape(re.sub(r"(?s)<[^>]+>", "", block))
        text = text.replace("\r\n", "\n").replace("\r", "\n")
        lines = [line.rstrip() for line in text.strip("\n").splitlines()]
        while lines and not lines[0].strip():
            lines.pop(0)
        while lines and not lines[-1].strip():
            lines.pop()
        if lines:
            parts.append("\n".join(lines))
    return "\n\n".join(parts).splitlines() if parts else None


def _text_content_lines(raw: str) -> list[str] | None:
    match = re.search(
        r'(?is)<div[^>]*class="[^"]*text-content[^"]*"[^>]*>(.*?)</div>',
        raw)
    if not match:
        return None
    text = html.unescape(re.sub(r"(?s)<[^>]+>", "", match.group(1)))
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    lines = [line.rstrip() for line in text.strip("\n").splitlines()]
    return lines or None


def _output_table_lines(raw: str) -> list[str] | None:
    rows: list[list[str]] = []
    for row_html in re.findall(r"(?is)<tr[^>]*>(.*?)</tr>", raw):
        cells = []
        for cell_html in re.findall(r"(?is)<t[dh][^>]*>(.*?)</t[dh]>",
                                    row_html):
            text = html.unescape(re.sub(r"(?s)<[^>]+>", " ", cell_html))
            cells.append(" ".join(text.split()))
        if cells:
            rows.append(cells)
    chunks = []
    if rows:
        columns = max(len(row) for row in rows)
        widths = [max(len(row[i]) if i < len(row) else 0 for row in rows)
                  for i in range(columns)]
        for row in rows:
            cells = [(row[i] if i < len(row) else "")
                     for i in range(columns)]
            line = "  ".join(
                cells[i].ljust(widths[i]) if i < columns - 1 else cells[i]
                for i in range(columns)).rstrip()
            chunks.append(line)
    for para in re.findall(r"(?is)<p[^>]*>(.*?)</p>", raw):
        text = " ".join(html.unescape(
            re.sub(r"(?s)<[^>]+>", " ", para)).split())
        if text:
            chunks.append(text)
    return chunks or None


def extract_text_lines(asset: dict) -> list[str] | None:
    aid = str(asset.get("id") or "")
    if aid in TEXT_ASSET_OVERRIDES:
        return TEXT_ASSET_OVERRIDES[aid].rstrip("\n").splitlines()
    path = _html_path(asset)
    if path is None:
        return None
    raw = path.read_text(encoding="utf-8", errors="replace")
    lines = _pre_lines(raw)
    if lines:
        return lines
    lines = _text_content_lines(raw)
    if lines:
        return lines
    lines = _output_table_lines(raw)
    if lines:
        return lines
    return None
