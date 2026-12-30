"""V2 question bank for MAT423 Linear Algebra I.

All 33 MAT423 papers (2004-2026) are processed.  Papers use a single
QUESTION 1..n structured stream: older papers have 7 (or more) questions and
the 2021-2026 papers have 5 questions, all totalling 100 marks.  Questions
are recovered from the MinerU V1 dossiers with original printed marks,
parts, subparts, equations and any figures/tables.  Missing or ambiguous
marks are recorded as needs_fix/unsure and never invented.

Run:
    uv run python -m src.subjects.mat423.bank_build
    uv run python -m src.subjects.mat423.bank_build --papers MAT423-2026-JUL
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import html
import json
import re
import shutil
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from PIL import Image

from src import config
from src.bank.duplicates import (cluster_duplicates, duplicate_map,
                                 near_duplicate_pairs)
from src.bank.quality import quality_band, quality_score
from src.bank.review import build_review_sheet
from src.bank.schema import normalize_text, question_content_hash
from src.bank.store import BankStore, load_json, save_json

SUBJECT = "MAT423"
TRACKING = config.TRACKING_DIR / "mat423"
BANK = TRACKING / "bank"
REGISTER = TRACKING / "papers_register.json"
STATUS = TRACKING / "extraction_status.json"
MARK_AUDIT = Path(__file__).with_name("mark_audit.json")

MONTH_CODE = {
    "JANUARY": "JAN", "FEBRUARY": "FEB", "MARCH": "MAR", "APRIL": "APR",
    "MAY": "MAY", "JUNE": "JUN", "JULY": "JUL", "AUGUST": "AUG",
    "SEPTEMBER": "SEP", "OCTOBER": "OCT", "NOVEMBER": "NOV", "DECEMBER": "DEC",
}

QUESTION_HEAD_RE = re.compile(
    r"(?i)^\s*QUESTION\s+(\d{1,2})"
    r"(?:\s*\(\s*\d+(?:\.\d+)?\s*MARKS?\s*\))?\s*[.:]?\s*$")
END_RE = re.compile(r"(?i)\bEND\s+OF\s+QUESTIONS?\b")
PART_HEAD_RE = re.compile(r"(?i)^\s*PART\s+([AB])\b.*$")
PART_LABEL_RE = re.compile(r"^\s*\(?([a-h])\s*[.)]\s*")
ROMAN_LABEL_RE = re.compile(
    r"^\s*\(?(i{1,3}|iv|v|vi{1,3}|vii|viii|ix|x)\s*[.)]\s*", re.I)
MARK_RE = re.compile(r"\(\s*(\d+(?:\.\d+)?)\s*marks?\s*\)", re.I)
EQ_TAG_RE = re.compile(
    r"\\tag\s*\{\s*(\d+(?:\.\d+)?)\s*marks?\s*\}", re.I)
NOISE_RE = re.compile(
    r"(?i)^\s*(CONFIDENTIAL|GONFIDENTIAL|©?\s*Hak Cipta.*|©?\s*Hak Clpta.*|"
    r"CS\s*[/\\].*(?:MAT423|MAT423).*|CD\s*[/\\].*(?:MAT423|MAT423).*|"
    r"@\s*Hak Cipta.*|END OF QUESTION PAPER.*|TERBUKA|"
    r"This (?:examination|test) paper.*)\s*$")
NOISE_PREFIX_RE = re.compile(
    r"(?i)^(?:\s*(?:©?\s*Hak Cipta[^\n]*?(?:CONFIDENTIAL|MARA)|"
    r"©?\s*Hak Cipta[^\n]*|\bCONFIDENTIAL\b|"
    r"CS\s*/\s*[A-Z]{3}\s*\d{4}\s*/\s*(?:MAT423|MAT423)(?:\s*/\s*MAT423)?|"
    r"CD\s*/\s*[A-Z]{3}\s*\d{4}\s*/\s*(?:MAT423|MAT423)(?:\s*/\s*MAT423)?)\s*)+")
FIGURE_REF_RE = re.compile(r"(?i)\b(Figure|Table)\s+(\d+(?:\.\d+)?)\b")

# Equation labels emitted inside display math by MinerU vlm, e.g.
#   $$\text { ii) } \quad \int ...$$
#   $$\mathrm{i)} \int_0^1 ...$$
#   $$\text { d) } \quad \text { If } ...$$
EQ_LABEL_PATTERNS = [
    re.compile(
        r"^\s*(?:\$\$)?\s*\\text\s*\{\s*\(?([a-h]|i{1,3}|iv|v|vi{1,3}|vii|viii|ix|x)\)"
        r"\s*\}\s*(?:\\quad)?\s*", re.I),
    re.compile(
        r"^\s*(?:\$\$)?\s*\\mathrm\s*\{\s*\(?([a-h]|i{1,3}|iv|v|vi{1,3}|vii|viii|ix|x)\)"
        r"\s*\}\s*(?:\\quad)?\s*", re.I),
    re.compile(
        r"^\s*(?:\$\$)?\s*\(?([a-h]|i{1,3}|iv|v|vi{1,3}|vii|viii|ix|x)\)\s*(?:\\quad)?\s*",
        re.I),
]
ROMAN_SEQUENCE = ["i", "ii", "iii", "iv", "v", "vi", "vii", "viii",
                  "ix", "x"]
ROMAN_INDEX = {value: index for index, value in enumerate(ROMAN_SEQUENCE)}

TOPIC_PATTERNS: dict[str, tuple[str, ...]] = {
    "matrices": (
        r"\bmatrix\b", r"\bmatrices\b", r"\btranspose\b",
        r"\btransposition\b", r"\binverse\b", r"\binvertible\b",
        r"\belementary\s+matri", r"\brow\s+operation", r"\bcolumn\s+operation",
        r"\bgauss\s*[-–]?\s*jordan\b", r"\bgauss(?:ian)?\s+elimination\b",
        r"\bsymmetric\s+matrix\b", r"\bskew\s*[-–]?\s*symmetric\b",
        r"\bsingular\b", r"\badjoint\b", r"\bcofactor\b",
    ),
    "systems_linear_equations": (
        r"\bsystem\s+of\s+linear\s+equations?\b",
        r"\bsystems?\s+of\s+linear\b", r"\baugmented\s+matrix\b",
        r"\bhomogeneous\b", r"\bconsistent\b", r"\binconsistent\b",
        r"\bcramer'?s?\s+rule\b", r"\bunique\s+solution\b",
        r"\binfinitely\s+many\s+solutions?\b", r"\bno\s+solution\b",
        r"\bsolve\s+the\s+following\s+system\b",
    ),
    "determinants": (
        r"\bdeterminants?\b", r"\bcofactor\s+(?:matrix|expansion)\b",
        r"\bminor\b", r"\bsingular\b", r"\badjoint\s+method\b",
        r"\bcramer'?s?\s+rule\b",
    ),
    "vector_spaces": (
        r"\bvector\s+space\b", r"\bsubspace\b", r"\bspans?\b",
        r"\bspanning\b", r"\bbasis\b", r"\blinearly\s+independent\b",
        r"\blinear\s+dependence\b", r"\bdimension\b", r"\brank\b",
        r"\bnullity\b", r"\bpolynomials?\s+of\s+degree\b",
        r"\bpolynomial\s+space\b", r"\baxiom\b",
        r"\bset\s+of\s+all\s+2\s*x\s*2\s+matrices\b",
    ),
    "linear_transformations": (
        r"\blinear\s+transformation\b", r"\btransformation\s+T\b",
        r"\bkernel\b", r"\brange\s+of\s+T\b", r"\bone\s*[-–]?\s*to\s*[-–]?\s*one\b",
        r"\bonto\b", r"\bnullity\s*\(\s*T\s*\)", r"\brank\s*\(\s*T\s*\)",
        r"\bdomain\b", r"\bcodomain\b", r"\bT\s*:\s*",
    ),
    "eigenvalues": (
        r"\beigenvalues?\b", r"\beigenvectors?\b", r"\beigenspace\b",
        r"\bdiagonalizable\b", r"\balgebraic\s+multiplicity\b",
        r"\bgeometric\s+multiplicity\b", r"\bcharacteristic\s+equation\b",
        r"\btrace\b",
    ),
}


def _num(value):
    """Return an int when the numeric value is whole, else a float."""
    if value is None:
        return 0
    number = float(value)
    if abs(number - round(number)) < 1e-9:
        return int(round(number))
    return round(number, 4)


def _fmt_marks(value) -> str:
    number = _num(value)
    return str(number)


def _timestamp() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _paper_id(row: dict) -> str:
    month = str(row.get("month") or "").strip().upper()
    year = str(row.get("year") or "").strip()
    code = MONTH_CODE.get(month, month[:3])
    if year and code:
        return f"{SUBJECT}-{year}-{code}"
    return f"{SUBJECT}-{Path(str(row.get('source') or '')).stem}"


def load_papers() -> list[dict]:
    rows = load_json(REGISTER, [])
    if isinstance(rows, dict):
        rows = rows.get("papers") or []
    papers = []
    for row in rows:
        if not isinstance(row, dict) or row.get("is_duplicate"):
            continue
        source = str(row.get("source") or row.get("file") or "")
        if not source:
            continue
        papers.append({
            "paper_id": _paper_id(row),
            "file": source,
            "pages": int(row.get("pages") or 0),
        })
    return sorted(papers, key=lambda p: p["paper_id"])


def _extraction_entry(paper_id: str) -> dict:
    status = load_json(STATUS, {})
    return dict((status.get("papers") or {}).get(paper_id) or {})


def _cache_dir(paper_id: str) -> Path | None:
    entry = _extraction_entry(paper_id)
    cache = Path(str(entry.get("cache_dir") or ""))
    if cache.is_dir():
        return cache
    root = TRACKING / "mineru" / paper_id
    if root.is_dir():
        dirs = [p for p in root.iterdir() if p.is_dir()]
        if dirs:
            return sorted(dirs)[0]
    return None


def _bbox(block: dict) -> list[float]:
    raw = block.get("bbox") or []
    try:
        values = [float(value) for value in raw]
    except (TypeError, ValueError):
        return [0.0, 0.0, 0.0, 0.0]
    while len(values) < 4:
        values.append(0.0)
    return values[:4]


def _strip_noise_lines(text: str) -> str:
    text = str(text or "").replace("\r", "\n")
    lines = []
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        line = NOISE_PREFIX_RE.sub("", line).strip()
        if not line:
            continue
        if NOISE_RE.match(line):
            continue
        lines.append(line)
    return "\n".join(lines).strip()


def _extract_marks(text: str) -> tuple[str, list]:
    value = str(text or "")
    value = re.sub(r"(?i)(\d+)\s*½", lambda m: f"{m.group(1)}.5", value)
    value = re.sub(
        r"(?i)(\d+)\s*\$?\s*\\frac\s*\{\s*1\s*\}\s*\{\s*2\s*\}\s*\$?",
        lambda m: f"{m.group(1)}.5", value)
    marks = [_num(match.group(1)) for match in MARK_RE.finditer(value)]
    if not marks:
        return value.strip(), []
    cleaned = MARK_RE.sub(" ", value)
    cleaned = re.sub(r"[ \t]+", " ", cleaned)
    cleaned = re.sub(r"\s*\n\s*", "\n", cleaned).strip()
    return cleaned, marks


def _strip_eq_tag(text: str) -> tuple[str, list]:
    marks = [_num(match.group(1)) for match in EQ_TAG_RE.finditer(text)]
    cleaned = EQ_TAG_RE.sub("", text)
    return cleaned.strip(), marks


def _strip_code_fence(value: str) -> str:
    text = str(value or "").strip()
    if text.startswith("<div"):
        text = re.sub(r"<br\s*/?>", "\n", text, flags=re.I)
        text = re.sub(r"<[^>]+>", "", text)
        text = html.unescape(text)
        return text.strip()
    text = re.sub(r"^```[^\n]*\n?", "", text)
    text = re.sub(r"\n?```\s*$", "", text)
    return text.strip()


def _is_watermark_image(path: Path) -> bool:
    """Detect the pink TERBUKA watermark crops emitted by MinerU."""
    try:
        with Image.open(path) as image:
            image = image.convert("RGB")
            image.thumbnail((240, 240))
            pixels = list(image.getdata())
    except Exception:
        return False
    if not pixels:
        return False
    pink = sum(1 for red, green, blue in pixels
               if red - green > 18 and red - blue > 8
               and blue - green > -5 and red > 140)
    return pink / len(pixels) > 0.04


def _image_label(caption: str) -> str:
    match = re.match(r"(?i)^\s*((?:Figure|Table)\s+\d+(?:\.\d+)?)", caption or "")
    if match:
        return re.sub(r"\s+", " ", match.group(1)).strip().title()
    return ""


def _is_caption_candidate(entry: str) -> bool:
    text = str(entry or "").strip()
    if not text or len(text) > 110:
        return False
    if re.match(r"(?i)^\s*(?:[a-h]|[ivx]+)[.)]\s+", text):
        return False
    if re.match(r"^\s*[-•–]\s*", text):
        return False
    cleaned, marks = _extract_marks(text)
    if not cleaned.strip() and marks:
        return False
    return True


def _split_caption_entries(captions: list[str]) -> tuple[str, list[str]]:
    entries = [str(c or "").strip() for c in captions if str(c or "").strip()]
    if not entries:
        return "", []
    strict = [entry for entry in entries
              if re.match(r"(?i)^(?:Figure|Table)\s+\d+(?:\.\d+)?\b", entry)]
    if strict:
        caption = strict[0]
        return caption, [entry for entry in entries if entry != caption]
    caption = ""
    for entry in entries:
        if _is_caption_candidate(entry):
            caption = entry
            break
    if not caption:
        return "", entries
    return caption, [entry for entry in entries if entry != caption]


def _expand_caption_blocks(blocks: list[dict]) -> list[dict]:
    """Move question text accidentally captured inside image/table captions.

    MinerU often places task statements or mark lines in the caption array.
    Genuine captions stay with the asset; other entries become text blocks so
    the question parser sees them in reading order.
    """
    result: list[dict] = []
    for block in blocks:
        btype = str(block.get("type") or "").lower()
        if btype not in ("image", "table"):
            result.append(block)
            continue
        key = "image_caption" if btype == "image" else "table_caption"
        raw = block.get(key)
        if isinstance(raw, str):
            captions = [raw]
        elif isinstance(raw, list):
            captions = [str(item or "") for item in raw]
        else:
            captions = []
        if not captions:
            result.append(block)
            continue
        caption, extras = _split_caption_entries(captions)
        if not extras:
            result.append(block)
            continue
        updated = dict(block)
        updated[key] = [caption] if caption else []
        synthetic = [{
            "type": "text", "text": entry,
            "page_idx": block.get("page_idx"),
            "bbox": block.get("bbox") or [],
        } for entry in extras if entry.strip()]
        if btype == "image":
            result.append(updated)
            result.extend(synthetic)
        else:
            result.extend(synthetic)
            result.append(updated)
    return result


def _clean_equation(text: str) -> str:
    value = str(text or "").strip()
    value = value.replace("\\_", "_")
    return value


def _eq_label(text: str) -> tuple[str, str, str]:
    """Return ``(kind, label, cleaned)`` for an equation block label."""
    for pattern in EQ_LABEL_PATTERNS:
        match = pattern.match(text)
        if not match:
            continue
        label = match.group(1).lower()
        opened = text.lstrip().startswith("$$")
        rest = text[match.end():].strip()
        if opened or rest.endswith("$$"):
            if rest.endswith("$$"):
                rest = rest[:-2].rstrip()
            if rest.startswith("$$"):
                rest = rest[2:].strip()
            rest = "$$\n" + rest + "\n$$"
        kind = "roman" if label in ROMAN_INDEX else "part"
        return kind, label, rest
    return "", "", text


def _topic_tags(text: str) -> list[str]:
    lowered = text.lower()
    scores: dict[str, int] = {}
    for topic, patterns in TOPIC_PATTERNS.items():
        score = sum(len(re.findall(pattern, lowered)) for pattern in patterns)
        if score:
            scores[topic] = score
    if not scores:
        return ["general"]
    ordered = sorted(scores.items(), key=lambda item: (-item[1], item[0]))
    top = ordered[0][1]
    tags = [topic for topic, score in ordered if score == top]
    if len(tags) == 1 and len(ordered) > 1 and ordered[1][1] >= max(2, top - 1):
        tags.append(ordered[1][0])
    return tags[:3]


def _new_part(label: str, note: str = "") -> dict:
    return {
        "label": label,
        "intro_blocks": [],
        "subparts": [],
        "direct_marks": [],
        "notes": [note] if note else [],
    }


def _new_subpart(label: str) -> dict:
    return {"label": label, "blocks": [], "marks": [], "notes": []}


def _blocks_text(blocks: list[dict]) -> str:
    parts = []
    for block in blocks:
        kind = block.get("kind")
        if kind == "equation":
            text = str(block.get("text") or "").strip()
            if text:
                parts.append(text)
        elif kind in ("figure", "table"):
            display = str(block.get("display") or "").strip()
            if display:
                parts.append(display)
            elif kind == "table":
                text = str(block.get("text") or "").strip()
                if text:
                    parts.append(text)
        else:
            text = str(block.get("text") or "").strip()
            if text:
                parts.append(text)
    return "\n".join(part for part in parts if part).strip()


def _parse_html_table(value: str) -> dict | None:
    """Convert a simple MinerU HTML table body into the review schema."""
    text = str(value or "").strip()
    if not text or "<tr" not in text.lower():
        return None
    rows = []
    for row_match in re.finditer(r"(?is)<tr[^>]*>(.*?)</tr>", text):
        cells = []
        for cell_match in re.finditer(
                r"(?is)<t[dh]([^>]*)>(.*?)</t[dh]>", row_match.group(1)):
            attrs, inner = cell_match.group(1), cell_match.group(2)
            colspan_match = re.search(
                r"(?i)colspan\s*=\s*['\"]?(\d+)", attrs)
            colspan = int(colspan_match.group(1)) if colspan_match else 1
            clean = re.sub(r"(?is)<br\s*/?>", " ", inner)
            clean = re.sub(r"(?is)<[^>]+>", " ", clean)
            clean = html.unescape(clean)
            clean = " ".join(clean.split())
            cells.append({"text": clean, "colspan": colspan})
        if cells:
            rows.append({"cells": cells})
    return {"rows": rows} if rows else None


def _prepare_events(blocks: list[dict],
                    figure_captions: dict[str, str] | None = None
                    ) -> tuple[list[dict], list[dict]]:
    """Clean MinerU blocks and split standalone mark blocks out."""
    events: list[dict] = []
    standalone: list[dict] = []
    figure_captions = figure_captions or {}
    for index, raw in enumerate(blocks):
        btype = str(raw.get("type") or "").lower()
        raw_text = str(raw.get("text") or "")
        if btype == "header" and QUESTION_HEAD_RE.match(
                _strip_noise_lines(raw_text)):
            btype = "text"
        if btype in ("header", "footer", "page_number"):
            continue
        page_idx = int(raw.get("page_idx") or 0)
        bbox = _bbox(raw)
        if btype == "code":
            code_text = _strip_code_fence(
                str(raw.get("code_body") or raw.get("text") or ""))
            code_text = _strip_noise_lines(code_text)
            if not code_text:
                continue
            if END_RE.search(code_text):
                break
            events.append({
                "kind": "text", "text": code_text, "raw": code_text,
                "marks": [], "mark_sources": [],
                "page_idx": page_idx, "bbox": bbox, "index": index,
                "label_kind": "", "label": "", "is_code": True,
                "display_page": page_idx + 1,
            })
        elif btype in ("text", "title", "aside", "aside_text"):
            text = _strip_noise_lines(str(raw.get("text") or ""))
            if not text:
                continue
            if END_RE.search(text):
                break
            if QUESTION_HEAD_RE.match(text):
                continue
            lines = text.splitlines()
            has_inner_labels = len(lines) > 1 and any(
                PART_LABEL_RE.match(line.strip())
                or ROMAN_LABEL_RE.match(line.strip())
                for line in lines[1:])
            if has_inner_labels:
                y0, y1 = bbox[1], bbox[3]
                height = max(1.0, (y1 - y0) / max(1, len(lines)))
                pieces = []
                for line_index, line in enumerate(lines):
                    pieces.append((
                        line.strip(),
                        [bbox[0], y0 + line_index * height, bbox[2],
                         y0 + (line_index + 1) * height],
                    ))
            else:
                pieces = [(text, bbox)]
            for piece_text, piece_bbox in pieces:
                if not piece_text:
                    continue
                if END_RE.search(piece_text):
                    break
                if QUESTION_HEAD_RE.match(piece_text):
                    continue
                cleaned, marks = _extract_marks(piece_text)
                if not cleaned and marks:
                    standalone.append({
                        "kind": "mark", "marks": marks,
                        "page_idx": page_idx, "bbox": piece_bbox,
                        "index": index,
                    })
                    continue
                if not cleaned:
                    continue
                label_kind = ""
                label = ""
                body = cleaned
                part_match = PART_LABEL_RE.match(body)
                if part_match:
                    label_kind = "part"
                    label = part_match.group(1).lower()
                    body = body[part_match.end():].strip()
                else:
                    roman_match = ROMAN_LABEL_RE.match(body)
                    if roman_match:
                        label_kind = "roman"
                        label = roman_match.group(1).lower()
                        body = body[roman_match.end():].strip()
                inline_split = None
                if label_kind == "part" and ":" in body:
                    colon = body.find(":")
                    after = body[colon + 1:]
                    match = re.search(
                        r"(?<![\w(])(i|ii|iii|iv|v)\)\s+", after)
                    if match:
                        inline_split = (
                            body[:colon + 1].rstrip(),
                            match.group(1).lower(),
                            after[match.end():].strip(),
                        )
                if inline_split is not None:
                    prefix, sub_label, sub_body = inline_split
                    events.append({
                        "kind": "text", "text": prefix, "raw": cleaned,
                        "marks": marks,
                        "mark_sources": ["mineru_inline"] * len(marks),
                        "page_idx": page_idx, "bbox": piece_bbox,
                        "index": index, "label_kind": label_kind,
                        "label": label, "display_page": page_idx + 1,
                    })
                    events.append({
                        "kind": "text", "text": sub_body, "raw": cleaned,
                        "marks": [], "mark_sources": [],
                        "page_idx": page_idx, "bbox": piece_bbox,
                        "index": index, "label_kind": "roman",
                        "label": sub_label, "display_page": page_idx + 1,
                    })
                else:
                    events.append({
                        "kind": "text", "text": body, "raw": cleaned,
                        "marks": marks,
                        "mark_sources": ["mineru_inline"] * len(marks),
                        "page_idx": page_idx, "bbox": piece_bbox,
                        "index": index, "label_kind": label_kind,
                        "label": label, "display_page": page_idx + 1,
                    })
        elif btype == "equation":
            text = _clean_equation(str(raw.get("text") or ""))
            if not text:
                continue
            text, marks = _strip_eq_tag(text)
            kind, label, cleaned_eq = _eq_label(text)
            if kind:
                text = cleaned_eq
            events.append({
                "kind": "equation", "text": text, "marks": marks,
                "mark_sources": ["mineru_tag"] * len(marks),
                "page_idx": page_idx, "bbox": bbox, "index": index,
                "label_kind": kind, "label": label,
                "display_page": page_idx + 1,
            })
        elif btype in ("image", "chart"):
            captions = []
            for key in ("image_caption", "chart_caption", "table_caption"):
                value = raw.get(key)
                if isinstance(value, list):
                    captions.extend(str(v or "").strip() for v in value
                                    if str(v or "").strip())
                elif isinstance(value, str) and value.strip():
                    captions.append(value.strip())
            marks: list = []
            caption_parts: list[str] = []
            for entry in captions:
                if len(entry) > 180:
                    continue
                cleaned_caption, found = _extract_marks(entry)
                marks.extend(found)
                if cleaned_caption.strip():
                    caption_parts.append(cleaned_caption.strip())
            caption = caption_parts[0] if caption_parts else ""
            img_rel = str(raw.get("img_path") or "")
            if img_rel and figure_captions:
                override = figure_captions.get(Path(img_rel).name)
                if override:
                    caption = override
            events.append({
                "kind": "figure", "text": "", "caption": caption,
                "img_rel": img_rel, "page_idx": page_idx, "bbox": bbox,
                "index": index, "marks": marks,
                "mark_sources": ["mineru_caption"] * len(marks),
                "label_kind": "", "label": _image_label(caption),
                "display_page": page_idx + 1,
            })
        elif btype == "table":
            caption = ""
            value = raw.get("table_caption")
            if isinstance(value, list) and value:
                caption = str(value[0] or "").strip()
            elif isinstance(value, str):
                caption = value.strip()
            events.append({
                "kind": "table", "text": str(raw.get("table_body") or ""),
                "caption": caption, "marks": [], "mark_sources": [],
                "page_idx": page_idx, "bbox": bbox, "index": index,
                "label_kind": "", "label": "", "display_page": page_idx + 1,
            })
        else:
            continue
    # Drop empty label-only blocks that are not followed by content before the
    # next label (MinerU sometimes emits a stray "i)" near a figure/footer).
    filtered: list[dict] = []
    for position, event in enumerate(events):
        if (event["kind"] in ("text", "equation") and event.get("label")
                and not str(event.get("text") or "").strip()
                and not event.get("marks")):
            following = None
            for candidate in events[position + 1:]:
                following = candidate
                break
            if following is None or following.get("label_kind"):
                continue
        filtered.append(event)
    # Lookahead: next explicit label after each event.
    for position, event in enumerate(filtered):
        nxt = None
        for candidate in filtered[position + 1:]:
            if candidate.get("label_kind"):
                nxt = (candidate["label_kind"], candidate["label"])
                break
        event["next_label"] = nxt
    return filtered, standalone



def _strip_appendix(text: str) -> str:
    lines = str(text or "").splitlines()
    stop_prefixes = (
        "APPENDIX", "FORMULA LIST", "THE GROUND TRUTH IMAGE DISPLAYS",
        "RULES OF DIFFERENTIATION", "TABLE OF INTEGRALS",
        "SIGMA NOTATION", "END OF QUESTION PAPER",
    )
    kept = []
    for line in lines:
        upper = line.strip().upper()
        if any(upper.startswith(prefix) for prefix in stop_prefixes):
            break
        kept.append(line)
    return chr(10).join(kept).strip()


def _sanitize_question(question: dict) -> dict:
    question["stem"] = _strip_appendix(question.get("stem") or "")
    question["native_text"] = _strip_appendix(
        question.get("native_text") or "")
    blocks = question.get("native_text_blocks") or []
    first = blocks[0] if blocks else {}
    question["native_text_blocks"] = [{
        "type": "text",
        "text": question["native_text"],
        "normalised": normalize_text(question["native_text"]),
        "page": first.get("page", 1),
        "bbox": first.get("bbox", []),
    }]
    for part in question.get("parts") or []:
        part["text"] = _strip_appendix(part.get("text") or "")
        for sub in part.get("subparts") or []:
            sub["text"] = _strip_appendix(sub.get("text") or "")
    question["topic_tags"] = _topic_tags(
        question["native_text"] + " " + " ".join(
            str(part.get("text") or "") + " " + " ".join(
                str(sub.get("text") or "")
                for sub in part.get("subparts") or [])
            for part in question.get("parts") or []))
    question["content_hash"] = question_content_hash(question)
    return question


def _parse_question(blocks: list[dict], paper_id: str, question_no: int,
                    paper_file: str, cache: Path,
                    heading_marks=None, question_id: str | None = None,
                    part_label: str | None = None,
                    slot_hint: str | None = None) -> tuple[dict, list[dict],
                                                           list[dict]]:
    """Parse one question's MinerU blocks.

    Returns ``(question, assets, unsure)``.
    """
    notes: list[str] = []
    assets: list[dict] = []
    unsure: list[dict] = []
    qid = question_id or f"{paper_id}-Q{question_no}"
    audit = load_json(MARK_AUDIT, {})
    events, standalone = _prepare_events(
        blocks, figure_captions=audit.get("figure_captions") or {})
    # Attach standalone printed mark blocks to their anchor event before the
    # structural pass, so mark-shift rules see all marks for each item.
    for mark in standalone:
        mark_page = mark["page_idx"]
        mark_y = mark["bbox"][1]
        candidates = [
            event for event in events
            if event.get("page_idx") == mark_page
            and event["bbox"][1] <= mark_y + 2.0
            and event.get("index", 0) < mark.get("index", 10**9)
        ]
        anchor_event = None
        if candidates:
            anchor_event = max(candidates,
                               key=lambda ev: (ev["bbox"][1], ev["bbox"][2]))
        else:
            earlier = [event for event in events
                       if event.get("index", 0) < mark.get("index", 10**9)]
            if earlier:
                anchor_event = earlier[-1]
                notes.append(
                    f"mark block on page {mark_page + 1} attached by reading "
                    "order (no same-page geometric anchor)")
        if anchor_event is None:
            notes.append(
                f"unattached mark block on page {mark_page + 1}: "
                f"{mark['marks']}")
            continue
        existing_marks = anchor_event.setdefault("marks", [])
        fresh = []
        for value in mark["marks"]:
            if value in existing_marks:
                notes.append(
                    f"duplicate printed mark block ({_fmt_marks(value)}) "
                    "ignored; value already present on the same item")
                continue
            fresh.append(value)
        existing_marks.extend(fresh)
        anchor_event.setdefault("mark_sources", []).extend(
            ["mineru_standalone"] * len(fresh))
    preamble: list[dict] = []
    preamble_marks: list[int] = []
    parts: list[dict] = []
    current_part: dict | None = None
    current_sub: dict | None = None
    content_records: list[dict] = []
    image_blocks: list[dict] = []
    table_blocks: list[dict] = []

    def bind_blocks() -> list[dict]:
        if current_sub is not None:
            return current_sub["blocks"]
        if current_part is not None:
            return current_part["intro_blocks"]
        return preamble

    def add_marks(marks: list[int], part: dict | None, sub: dict | None,
                  source: str = "") -> None:
        nonlocal preamble_marks
        if not marks:
            return
        if sub is not None:
            for value in marks:
                sub["marks"].append(value)
                sub.setdefault("mark_sources", []).append(source or "mineru")
        elif part is not None:
            for value in marks:
                part["direct_marks"].append(value)
                part.setdefault("direct_mark_sources", []).append(
                    source or "mineru")
        else:
            preamble_marks.extend(marks)

    def create_part(label: str, note: str = "", implicit: bool = False) -> dict:
        part = _new_part(label, note)
        part["implicit"] = implicit
        part["direct_mark_sources"] = []
        parts.append(part)
        return part

    def create_sub(label: str, note: str = "",
                   implicit: bool = False) -> dict:
        sub = _new_subpart(label)
        sub["implicit"] = implicit
        sub["mark_sources"] = []
        sub["notes"] = [note] if note else []
        assert current_part is not None
        current_part["subparts"].append(sub)
        return sub

    for event in events:
        kind = event["kind"]
        page_idx = event["page_idx"]
        bbox = event["bbox"]
        marks = list(event.get("marks") or [])
        mark_sources = list(event.get("mark_sources")
                            or ["mineru"] * len(marks))
        if len(mark_sources) != len(marks):
            mark_sources = ["mineru"] * len(marks)
        label_kind = event.get("label_kind") or ""
        label = event.get("label") or ""
        source = "mineru"
        rec_kind = kind

        if kind in ("text", "equation"):
            text = str(event.get("text") or "")
            if label_kind == "part":
                moved = []
                previous_part = parts[-1] if parts else None
                if (previous_part is not None and marks
                        and not previous_part["subparts"]
                        and not previous_part["direct_marks"]):
                    standalone_present = any(
                        value == "mineru_standalone"
                        for value in mark_sources)
                    tag_indices = [
                        idx for idx, value in enumerate(mark_sources)
                        if value == "mineru_tag"]
                    should_move = bool(tag_indices) and (
                        previous_part.get("implicit")
                        or standalone_present)
                    if should_move:
                        moved = [marks[idx] for idx in tag_indices]
                        add_marks(moved, previous_part, None,
                                  "mineru_tag_shifted_to_previous")
                        marks = [value for idx, value in enumerate(marks)
                                 if idx not in tag_indices]
                        mark_sources = [
                            value for idx, value in enumerate(mark_sources)
                            if idx not in tag_indices]
                        notes.append(
                            f"part {previous_part['label']}: equation tag "
                            "on the next labelled part moved to this part "
                            "(printed beside it)")
                part = create_part(label)
                current_part = part
                current_sub = None
                target_block = part["intro_blocks"]
            elif label_kind == "roman":
                # If the previous implicit subpart has no mark yet and this
                # new labelled block carries both a VLM equation tag and a
                # standalone mark, the tag belongs to the previous item
                # (right-aligned mark drift).
                moved = []
                if (current_sub is not None and not current_sub["marks"]
                        and marks):
                    standalone_present = any(
                        value == "mineru_standalone"
                        for value in mark_sources)
                    tag_indices = [
                        idx for idx, value in enumerate(mark_sources)
                        if value == "mineru_tag"]
                    should_move = bool(tag_indices) and (
                        current_sub.get("implicit") or standalone_present)
                    if should_move:
                        moved = [marks[idx] for idx in tag_indices]
                        add_marks(moved, current_part, current_sub,
                                  "mineru_tag_shifted_to_previous")
                        marks = [value for idx, value in enumerate(marks)
                                 if idx not in tag_indices]
                        mark_sources = [
                            value for idx, value in enumerate(mark_sources)
                            if idx not in tag_indices]
                if current_part is None:
                    current_part = create_part("", "implicit part",
                                               implicit=True)
                current_sub = create_sub(label)
                target_block = current_sub["blocks"]
                if moved:
                    notes.append(
                        f"part {current_part['label'] or '?'}: equation tag "
                        "moved to the previous unlabelled subpart because "
                        "the printed mark sits beside it")
            else:
                # unlabeled text/equation
                implicit_created = False
                new_part_here = False
                if (kind == "text" and current_sub is not None
                        and current_sub["marks"] and current_part is not None
                        and len(current_part["label"]) == 1
                        and not re.match(r"^\s*\[?\s*\(?\s*Hint\b",
                                         str(event.get("text") or ""), re.I)
                        and event.get("next_label") == ("roman", "i")):
                    next_code = chr(ord(current_part["label"]) + 1)
                    current_part = create_part(
                        next_code,
                        "part label not detected in MinerU text; inferred "
                        "before the next roman subparts", implicit=True)
                    current_sub = None
                    implicit_created = True
                    new_part_here = True
                if current_sub is not None:
                    # Missing roman label between i and iii, or after a
                    # marked subpart (e.g. "Hence, sketch ..." = vi).
                    nxt = event.get("next_label")
                    current_index = ROMAN_INDEX.get(current_sub["label"])
                    next_roman = (nxt and nxt[0] == "roman"
                                  and ROMAN_INDEX.get(nxt[1]))
                    need_new = False
                    if current_index is not None:
                        if next_roman and next_roman > current_index + 1:
                            need_new = True
                        elif current_sub["marks"] and marks and (
                                nxt is None
                                or nxt[0] == "part"
                                or (nxt[0] == "roman"
                                    and next_roman is not None
                                    and next_roman > current_index + 1)):
                            need_new = True
                    if need_new:
                        missing = ROMAN_SEQUENCE[current_index + 1]
                        previous = current_sub
                        current_sub = create_sub(
                            missing,
                            "subpart label not detected in MinerU text; "
                            "inferred from sequence", implicit=True)
                        implicit_created = True
                        if marks and not previous["marks"]:
                            standalone_present = any(
                                value == "mineru_standalone"
                                for value in mark_sources)
                            tag_indices = [
                                idx for idx, value in enumerate(mark_sources)
                                if value == "mineru_tag"]
                            if standalone_present and tag_indices:
                                moved = [marks[idx] for idx in tag_indices]
                                add_marks(
                                    moved, current_part, previous,
                                    "mineru_tag_shifted_to_previous")
                                marks = [
                                    value for idx, value in enumerate(marks)
                                    if idx not in tag_indices]
                                mark_sources = [
                                    value for idx, value
                                    in enumerate(mark_sources)
                                    if idx not in tag_indices]
                                notes.append(
                                    f"part {current_part['label']}: equation "
                                    "tag moved to the previous subpart "
                                    f"{previous['label']} (printed beside it)")
                elif current_part is not None and not new_part_here:
                    nxt = event.get("next_label")
                    if (nxt and nxt[0] == "roman"
                            and ROMAN_INDEX.get(nxt[1], 0) > 0
                            and not current_part["subparts"]):
                        current_sub = create_sub(
                            "i",
                            "subpart label i not detected in MinerU text; "
                            "inferred before next subpart", implicit=True)
                        implicit_created = True
                    elif (nxt and nxt[0] == "part"
                          and len(nxt[1]) == 1
                          and len(current_part["label"]) == 1
                          and ord(nxt[1]) > ord(current_part["label"]) + 1):
                        # Missing top-level part (e.g. c) absent between b/d)
                        missing_code = chr(ord(current_part["label"]) + 1)
                        current_part = create_part(
                            missing_code,
                            "part label not detected in MinerU text; "
                            "inferred from sequence", implicit=True)
                        current_sub = None
                        implicit_created = True
                    elif (kind == "equation" and marks
                          and not current_part["subparts"]
                          and len(current_part["label"]) == 1
                          and (current_part["direct_marks"]
                               or any(sp["marks"]
                                      for sp in current_part["subparts"]))
                          and (nxt is None
                               or (nxt[0] == "part"
                                   and len(nxt[1]) == 1
                                   and ord(nxt[1])
                                   > ord(current_part["label"]) + 1))):
                        # A marked equation with no label after a completed
                        # part is the next unlabelled part (e.g. 2018-JUN Q10
                        # b) missing before the second integral).
                        next_code = chr(ord(current_part["label"]) + 1)
                        current_part = create_part(
                            next_code,
                            "part label not detected in MinerU text; "
                            "inferred from sequence", implicit=True)
                        current_sub = None
                        implicit_created = True
                else:
                    # No part yet.  An unlabeled equation before part b) is
                    # part a) (e.g. 2018-JUN Q2).
                    nxt = event.get("next_label")
                    if (kind == "equation" and nxt
                            and nxt[0] == "part" and nxt[1] == "b"):
                        current_part = create_part(
                            "a",
                            "part label a not detected in MinerU text; "
                            "inferred before part b", implicit=True)
                        current_sub = None
                        implicit_created = True
                target_block = bind_blocks()

            if kind == "text":
                record = {
                    "kind": "text", "text": text, "raw": event.get("raw", ""),
                    "marks": list(marks), "page_idx": page_idx, "bbox": bbox,
                    "index": event["index"], "label": label,
                    "display_page": page_idx + 1,
                }
            else:
                record = {
                    "kind": "equation", "text": text,
                    "marks": list(marks), "page_idx": page_idx, "bbox": bbox,
                    "index": event["index"], "label": label,
                    "display_page": page_idx + 1,
                }
            target_block.append(record)
            add_marks(marks, current_part, current_sub, source)
            content_records.append({
                **record,
                "part": current_part, "subpart": current_sub,
            })

        elif kind in ("figure", "table"):
            caption = str(event.get("caption") or "")
            record = {
                "kind": kind, "text": "" if kind == "figure"
                else str(event.get("text") or ""),
                "caption": caption, "img_rel": event.get("img_rel", ""),
                "page_idx": page_idx, "bbox": bbox, "index": event["index"],
                "marks": list(marks), "label": caption,
                "display_page": page_idx + 1,
            }
            bind_blocks().append(record)
            add_marks(marks, current_part, current_sub, "mineru_caption")
            content_records.append({
                **record, "part": current_part, "subpart": current_sub,
            })
            if kind == "figure":
                image_blocks.append(record)
            elif kind == "table":
                table_blocks.append(record)

    # Build explicit labelled parts.  If a preamble carries marks while the
    # first labelled part is b), the preamble is the unlabelled part a.
    if parts and preamble and preamble_marks:
        first_label = parts[0]["label"]
        if first_label == "b":
            inferred = create_part(
                "a", "part a label not detected in MinerU text; inferred "
                     "from the preamble before part b", implicit=True)
            # move the new part to the front
            parts.remove(inferred)
            parts.insert(0, inferred)
            inferred["intro_blocks"] = list(preamble)
            inferred["direct_marks"] = list(preamble_marks)
            inferred["direct_mark_sources"] = ["mineru"] * len(preamble_marks)
            preamble = []
            preamble_marks = []
            notes.append(
                "part a label missing in MinerU output; preamble treated as "
                "part a because part b follows")
        else:
            notes.append(
                "marks found on unlabelled preamble before part "
                f"{first_label}; attached to preamble and flagged")
            parts[0]["direct_marks"].extend(preamble_marks)
            parts[0]["direct_mark_sources"].extend(
                ["mineru"] * len(preamble_marks))
            preamble_marks = []
    if not parts:
        single = create_part("", implicit=True)
        single["intro_blocks"] = list(preamble)
        single["direct_marks"] = list(preamble_marks)
        single["direct_mark_sources"] = ["mineru"] * len(preamble_marks)
        parts = [single]
        preamble = []
        preamble_marks = []

    # Rename an implicit unlabelled part that carries subparts before part b).
    for index, part in enumerate(parts):
        if part["label"] == "" and part["subparts"] and index + 1 < len(parts) \
                and parts[index + 1]["label"] == "b":
            part["label"] = "a"
            part["notes"].append(
                "part a label not detected in MinerU text; inferred before "
                "part b")
            notes.append(
                "part a label missing in MinerU output; subparts treated as "
                "part a because part b follows")
        if part["label"] == "" and part["subparts"] and part["implicit"] \
                and index == 0 and len(parts) == 1:
            # Single question with only roman-labelled subparts; keep part
            # unlabelled and let the subparts carry the marks.
            pass

    # Convert marks printed on a part's intro block into an implicit subpart
    # when the part also has roman subparts (e.g. b) Evaluate: eq (3 marks);
    # ii) eq (4 marks)).
    for part in parts:
        if not part["subparts"]:
            continue
        marked_intro = [block for block in part["intro_blocks"]
                        if block.get("marks")]
        if not marked_intro or not part["direct_marks"]:
            continue
        first_existing = part["subparts"][0]["label"]
        first_index = ROMAN_INDEX.get(first_existing)
        if first_index is None or first_index == 0:
            continue
        label = ROMAN_SEQUENCE[first_index - 1]
        new_sub = _new_subpart(label)
        new_sub["implicit"] = True
        new_sub["mark_sources"] = list(part.get("direct_mark_sources") or [])
        new_sub["notes"] = [
            "subpart label not detected in MinerU text; inferred from "
            "the mark-bearing block before the next subpart"]
        # Move marked intro blocks (and any blocks after the intro heading
        # that belong to this item) into the implicit subpart.
        keep_intro = []
        moved_blocks = []
        seen_marked = False
        for block in part["intro_blocks"]:
            if block.get("marks"):
                seen_marked = True
                moved_blocks.append(block)
            elif seen_marked:
                moved_blocks.append(block)
            else:
                keep_intro.append(block)
        if not moved_blocks:
            moved_blocks = list(part["intro_blocks"])
            keep_intro = []
        new_sub["blocks"] = moved_blocks
        new_sub["marks"] = []
        for block in moved_blocks:
            for value in block.get("marks") or []:
                new_sub["marks"].append(value)
        # If direct marks include standalone marks anchored to these blocks,
        # keep their values; direct list is the authoritative total here.
        if len(new_sub["marks"]) != len(part["direct_marks"]):
            new_sub["marks"] = list(part["direct_marks"])
        part["intro_blocks"] = keep_intro
        part["direct_marks"] = []
        part["direct_mark_sources"] = []
        part["subparts"].insert(0, new_sub)
        # Rewire content record bindings for the moved blocks.
        for rec in content_records:
            for block in moved_blocks:
                if rec.get("index") == block.get("index"):
                    rec["part"] = part
                    rec["subpart"] = new_sub
        notes.append(
            f"part {part['label']}: unlabelled mark-bearing item treated as "
            f"subpart {label} before subpart {first_existing}")

    # Marks of an unlabelled preamble when explicit parts exist: attach to
    # first part only if the preamble has no text (rare stray mark).
    if preamble and preamble_marks:
        parts[0]["direct_marks"].extend(preamble_marks)
        parts[0]["direct_mark_sources"].extend(
            ["mineru"] * len(preamble_marks))
        notes.append("unlabelled preamble marks attached to first part")
        preamble_marks = []

    # A single printed mark after all nested subparts is the part total
    # (MAT423 often prints e.g "(7 marks)" once for a) i–ii).
    for part in parts:
        subs = part["subparts"]
        if len(subs) < 2 or part["direct_marks"]:
            continue
        marked = [sub for sub in subs if sub["marks"]]
        if len(marked) == 1 and marked[0] is subs[-1]:
            values = list(marked[0]["marks"])
            marked[0]["marks"] = []
            part["direct_marks"] = values
            part["direct_mark_sources"] = ["mineru_part_total"] * len(values)
            marked[0]["notes"].append(
                "printed mark follows all subparts and is read as the part "
                "total, not an individual subpart mark")
            part["marks_source"] = "mineru_part_total"
            part["notes"].append(
                "single printed mark after all nested subparts read as part "
                f"total ({sum(values)} marks)")

    # Compute part marks and notes.
    for part in parts:
        subparts = part["subparts"]
        direct = list(part["direct_marks"])
        if subparts:
            nested_total = sum(sum(sp["marks"]) for sp in subparts)
            if direct:
                if len(direct) == 1 and nested_total and direct[0] == nested_total:
                    part["marks_total"] = direct[0]
                    part["marks_source"] = "mineru_part_total"
                    part["notes"].append(
                        "part total equals sum of nested subpart marks")
                elif nested_total:
                    part["marks_total"] = sum(direct) + nested_total
                    part["marks_source"] = "mineru_part_plus_nested"
                    part["notes"].append(
                        f"part-level marks {direct} plus nested subparts "
                        f"{nested_total}")
                else:
                    part["marks_total"] = sum(direct)
                    if part.get("marks_source") != "mineru_part_total":
                        part["marks_source"] = "mineru"
            else:
                part["marks_total"] = nested_total
                part["marks_source"] = "mineru_nested"
                missing = [sp["label"] for sp in subparts if not sp["marks"]]
                if missing:
                    notes.append(
                        f"part {part['label'] or '?'}: subpart(s) "
                        f"{', '.join(missing)} have no printed marks")
            if part.get("marks_source") != "mineru_part_total":
                missing = [sp["label"] for sp in subparts if not sp["marks"]]
                if missing and not part["direct_marks"]:
                    notes.append(
                        f"part {part['label'] or '?'}: incomplete subpart "
                        "marks")
        else:
            if not direct:
                part["marks_total"] = 0
                part["marks_source"] = "missing"
                notes.append(
                    f"part {part['label'] or '?'}: no printed marks found")
            elif len(direct) == 1:
                part["marks_total"] = direct[0]
                part["marks_source"] = "mineru"
            else:
                part["marks_total"] = sum(direct)
                part["marks_source"] = "mineru_sum_unlabelled"
                part["notes"].append(
                    "multiple unlabelled items with printed marks "
                    f"{direct}; summed to {sum(direct)}")
        for sp in subparts:
            sp["marks_total"] = sum(sp["marks"])
            if len(sp["marks"]) > 1:
                notes.append(
                    f"part {part['label']}.{sp['label']}: multiple printed "
                    f"marks {sp['marks']} summed")

    # Compute question total.  A single trailing printed mark after several
    # unmarked parts is the whole-question total (MAT423 Q3 pattern), not a
    # mark for the last part alone.
    question_total_override = None
    question_total_source = ""
    last_part = parts[-1] if parts else None
    last_subs_unmarked = bool(last_part) and all(
        not sp.get("marks_total") for sp in last_part.get("subparts") or [])
    if (len(parts) >= 2
            and all(not p.get("marks_total") for p in parts[:-1])
            and last_part.get("marks_total")
            and last_subs_unmarked):
        total_value = _num(last_part["marks_total"])
        last_part["marks_total"] = 0
        last_part["direct_marks"] = []
        last_part["direct_mark_sources"] = []
        last_part["marks_source"] = "question_total_trailing"
        last_part["notes"].append(
            "trailing printed mark read as the whole-question total, not a "
            "mark for this part alone")
        question_total_override = total_value
        question_total_source = "mineru_trailing_question_total"
        notes.append(
            f"single printed mark ({_fmt_marks(total_value)} marks) after "
            "all parts read as the whole-question total; parts have no "
            "individual marks printed")
        notes = [note for note in notes
                 if "no printed marks found" not in note
                 and "incomplete subpart" not in note
                 and "question total incomplete" not in note]
        notes = list(dict.fromkeys(notes))
    elif heading_marks is not None:
        part_sum = _num(sum(_num(p.get("marks_total") or 0)
                            for p in parts))
        if part_sum <= 0:
            question_total_override = _num(heading_marks)
            question_total_source = "heading_marks_fallback"
            notes.append(
                f"question total {_fmt_marks(heading_marks)} taken from "
                "printed QUESTION heading because parts carry no printed "
                "marks")
    if question_total_override is not None:
        missing_parts = []
        marks_total = _num(question_total_override)
        if (heading_marks is not None
                and abs(marks_total - float(heading_marks)) > 1e-6):
            notes.append(
                f"question total {marks_total} does not match printed "
                f"QUESTION heading {heading_marks}")
    else:
        missing_parts = [part["label"] for part in parts
                         if not part.get("marks_total")]
        marks_total = _num(sum(_num(part.get("marks_total") or 0)
                               for part in parts))
        if marks_total <= 0:
            notes.append("question has no positive printed marks")
        if missing_parts:
            notes.append(
                "question total incomplete; missing marks for part(s) "
                + ", ".join(label or "?" for label in missing_parts))
        if (heading_marks is not None
                and abs(marks_total - float(heading_marks)) > 1e-6):
            notes.append(
                f"question total {marks_total} does not match printed "
                f"QUESTION heading {heading_marks}")

    # Assets: copy/crop each image block.
    all_text = _blocks_text(preamble) + "\n" + "\n".join(
        _blocks_text(part["intro_blocks"]) + "\n" + "\n".join(
            _blocks_text(sp["blocks"]) for sp in part["subparts"])
        for part in parts)
    refs = []
    for match in FIGURE_REF_RE.finditer(all_text):
        ref = f"{match.group(1).title()} {match.group(2)}"
        if ref not in refs:
            refs.append(ref)
    existing_labels = set()
    for block in image_blocks + table_blocks:
        label = _image_label(str(block.get("caption") or ""))
        if not label:
            label = str(block.get("label") or "").strip()
        if label:
            existing_labels.add(label)
    unresolved_figure_refs = [ref for ref in refs
                              if ref not in existing_labels
                              and ref.lower().startswith("figure")]
    unresolved_table_refs = [ref for ref in refs
                             if ref not in existing_labels
                             and ref.lower().startswith("table")]
    used_labels = set(existing_labels)
    next_figure = 1
    for block in image_blocks:
        caption = str(block.get("caption") or "").strip()
        label = _image_label(caption) or str(block.get("label") or "").strip()
        if not caption:
            if unresolved_figure_refs:
                ref = unresolved_figure_refs.pop(0)
                caption = ref
                label = ref
                block["label_inferred"] = True
            else:
                while f"Figure {next_figure}" in used_labels:
                    next_figure += 1
                label = f"Figure {next_figure}"
                caption = label
                used_labels.add(label)
                next_figure += 1
                block["label_generated"] = True
        elif not label:
            label = caption
        block["caption"] = caption
        block["label"] = label
    next_table = 1
    for block in table_blocks:
        caption = str(block.get("caption") or "").strip()
        label = _image_label(caption) or ""
        if not caption:
            if unresolved_table_refs:
                ref = unresolved_table_refs.pop(0)
                caption = ref
                label = ref
                block["label_inferred"] = True
            else:
                while f"Table {next_table}" in used_labels:
                    next_table += 1
                label = f"Table {next_table}"
                caption = label
                used_labels.add(label)
                next_table += 1
                block["label_generated"] = True
        elif not label:
            label = caption
        block["caption"] = caption
        block["label"] = label

    asset_specs = ([("F", block) for block in image_blocks]
                   + [("T", block) for block in table_blocks])
    counters = {"F": 0, "T": 0}
    asset_ids: list[str] = []
    for prefix, block in asset_specs:
        counters[prefix] += 1
        caption = block.get("caption") or ""
        label = str(block.get("label") or _image_label(caption) or caption)
        inferred = bool(block.get("label_inferred")
                        or block.get("label_generated"))
        if prefix == "T":
            kind = "figure" if label.lower().startswith("figure") else "table"
        else:
            kind = ("table" if label.lower().startswith("table")
                    else "figure")
        aid = f"A-{qid}-{prefix}{counters[prefix]}"
        target = BANK / "assets" / f"{aid}.png"
        copied = False
        treatment = "mineru_image" if prefix == "F" else "page_crop_table"
        source_path = None
        if prefix == "F" and block.get("img_rel"):
            source_path = (cache / block["img_rel"]).resolve()
        if source_path is not None and source_path.is_file():
            copied = _save_png(source_path, target)
        if not copied:
            copied = _crop_page_bbox(
                config.PAPERS_ROOT / SUBJECT / paper_file,
                int(block.get("page_idx") or 0), block.get("bbox") or [],
                target)
            treatment = ("page_crop_bbox" if prefix == "F"
                         else "page_crop_table")
        asset = {
            "id": aid,
            "question_id": qid,
            "kind": kind,
            "path": str(target) if copied else "",
            "source_paper": paper_id,
            "source_file": paper_file,
            "source_page": int(block.get("page_idx") or 0) + 1,
            "bbox": block.get("bbox") or [],
            "dpi": 300 if copied and treatment.startswith("page_crop") else None,
            "sha256": _sha256(target) if copied else "",
            "caption": caption or label,
            "label": label,
            "treatment": treatment,
            "verdict": "pending",
            "provenance": {
                "parser": "mineru",
                "model": "vlm",
                "img_rel": block.get("img_rel") or "",
                "caption_inferred": inferred,
            },
        }
        if prefix == "T":
            native = _parse_html_table(str(block.get("text") or ""))
            if native:
                asset["native_table"] = native
        if not copied:
            asset["issue"] = "image crop unavailable"
            notes.append(f"asset {aid} could not be copied or cropped")
        assets.append(asset)
        asset_ids.append(aid)
        block["display"] = f"[{label}]"
        block["asset_id"] = aid

    # If a figure reference has no matching figure asset, use a page-crop
    # fallback from the V1 dossier when available.
    labels = {a["label"] for a in assets}
    unresolved_refs = [ref for ref in refs if ref not in labels]
    fallback_counter = 0
    if unresolved_refs:
        fallback = load_json(cache / "review" / "normalized.json", {}).get(
            "fallback") or []
        for ref in list(unresolved_refs):
            item = next((f for f in fallback
                         if f.get("question_id") == qid
                         and str(f.get("label") or "") == ref), None)
            if not item:
                continue
            fallback_counter += 1
            aid = f"A-{qid}-C{fallback_counter}"
            target = BANK / "assets" / f"{aid}.png"
            copied = False
            source_page = int(item.get("page_idx") or 0)
            pdf_path = config.PAPERS_ROOT / SUBJECT / paper_file
            copied = _crop_page_bbox(pdf_path, source_page, [], target)
            if not copied:
                src = Path(str(item.get("path") or ""))
                copied = src.is_file() and _save_png(src, target)
            asset = {
                "id": aid,
                "question_id": qid,
                "kind": "page_crop",
                "path": str(target) if copied else "",
                "source_paper": paper_id,
                "source_file": paper_file,
                "source_page": source_page + 1,
                "bbox": [],
                "dpi": 300,
                "sha256": _sha256(target) if copied else "",
                "caption": ref,
                "label": ref,
                "treatment": "page_crop_fallback",
                "verdict": "pending",
                "reason": str(item.get("reason") or ""),
                "provenance": {"parser": "mineru", "model": "vlm"},
            }
            if not copied:
                asset["issue"] = "fallback page render unavailable"
                notes.append(f"asset {aid} fallback could not be copied")
            assets.append(asset)
            asset_ids.append(aid)
            labels.add(ref)
            unresolved_refs.remove(ref)
    if unresolved_refs:
        notes.append("unresolved references: " + ", ".join(unresolved_refs))

    # Apply page-image-verified mark audit corrections (if any).
    def clear_note_markers(markers: list[str] | None) -> None:
        if not markers:
            return
        notes[:] = [note for note in notes
                    if not any(marker in note for marker in markers)]
        for part in parts:
            part["notes"] = [
                note for note in part.get("notes") or []
                if not any(marker in note for marker in markers)]
            for sp in part["subparts"]:
                sp["notes"] = [
                    note for note in sp.get("notes") or []
                    if not any(marker in note for marker in markers)]

    def page_text_block(text: str, page: int, index: int) -> dict:
        return {
            "kind": "text", "text": text, "raw": text,
            "marks": [], "mark_sources": [],
            "page_idx": max(0, page - 1), "bbox": [],
            "index": index, "label": "", "display_page": page,
        }

    for correction in (audit.get("corrections") or []):
        if str(correction.get("question_id") or "") != qid:
            continue
        value = _num(correction.get("marks") or 0)
        if value <= 0:
            continue
        c_part = str(correction.get("part") or "")
        c_sub = str(correction.get("subpart") or "")
        target_part = next((part for part in parts
                            if part["label"] == c_part), None)
        if target_part is None:
            continue
        if c_sub:
            target_sub = next((sp for sp in target_part["subparts"]
                               if sp["label"] == c_sub), None)
            if target_sub is None:
                continue
            target_sub["marks"] = [value]
            target_sub["mark_sources"] = ["page_image_verified"]
            target_sub["notes"].append(
                f"mark corrected to {value} from the source page image "
                f"({correction.get('evidence', '')})")
        else:
            target_part["direct_marks"] = [value]
            target_part["direct_mark_sources"] = ["page_image_verified"]
            target_part["notes"].append(
                f"mark corrected to {value} from the source page image "
                f"({correction.get('evidence', '')})")
        notes.append(
            f"part {c_part}{('.' + c_sub) if c_sub else ''}: mark {value} "
            "verified from the source page image "
            f"({correction.get('evidence', '')})")
        clear_note_markers(correction.get("clear_notes"))
        # Recompute marks after correction.
        if c_sub:
            target_part["marks_total"] = sum(
                _num(sp.get("marks_total") or 0)
                for sp in target_part["subparts"])
            # marks_total is recomputed below from subpart mark lists
            target_part["marks_total"] = sum(
                sum(sp.get("marks") or []) if isinstance(sp.get("marks"), list)
                else _num(sp.get("marks_total") or 0)
                for sp in target_part["subparts"])
            target_part["marks_source"] = "mineru_nested"
            target_part["direct_marks"] = []
        else:
            target_part["marks_total"] = value
            target_part["marks_source"] = "page_image_verified"

    # Apply page-image-verified structure/text restorations (if any).
    for repair in (audit.get("add_subparts") or []):
        if str(repair.get("question_id") or "") != qid:
            continue
        r_part = str(repair.get("part") or "")
        r_label = str(repair.get("label") or "")
        target_part = next((part for part in parts
                            if part["label"] == r_part), None)
        if target_part is None or not r_label:
            continue
        if any(sp["label"] == r_label for sp in target_part["subparts"]):
            continue
        value = _num(repair.get("marks") or 0)
        page = int(repair.get("page") or 1)
        text = str(repair.get("text") or "")
        sub = _new_subpart(r_label)
        sub["implicit"] = False
        sub["marks"] = [value] if value > 0 else []
        sub["marks_total"] = value if value > 0 else 0
        sub["mark_sources"] = [str(repair.get("source")
                                   or "page_image_verified")] if value else []
        sub["notes"] = [
            "text and mark restored from the source page image "
            f"({repair.get('evidence', '')})"]
        sub["blocks"] = [page_text_block(
            text, page, 9000000 + ROMAN_INDEX.get(r_label, 90))]
        target_part["subparts"].append(sub)
        target_part["subparts"].sort(
            key=lambda sp: ROMAN_INDEX.get(sp["label"], 99))
        notes.append(
            f"part {r_part}.{r_label}: text and mark restored from the "
            f"source page image ({repair.get('evidence', '')})")
        clear_note_markers(repair.get("clear_notes"))

    for repair in (audit.get("text_repairs") or []):
        if str(repair.get("question_id") or "") != qid:
            continue
        r_part = str(repair.get("part") or "")
        r_sub = str(repair.get("subpart") or "")
        target_part = next((part for part in parts
                            if part["label"] == r_part), None)
        if target_part is None:
            continue
        page = int(repair.get("page") or 1)
        if repair.get("move_preamble_to_part_intro"):
            target_part["intro_blocks"] = (
                list(preamble) + list(target_part["intro_blocks"]))
            preamble.clear()
            target_part["implicit"] = False
        if repair.get("part_intro"):
            target_part["intro_blocks"] = [page_text_block(
                str(repair["part_intro"]), page, 9300000)] + [
                block for block in target_part["intro_blocks"]
                if block.get("kind") == "equation"]
        if not r_sub:
            clear_note_markers(repair.get("clear_notes"))
            target_part["notes"] = [
                note for note in target_part.get("notes") or []
                if "label not detected" not in note
                and "implicit part" not in note]
            notes.append(
                f"part {r_part}: text restored from the source page image "
                f"({repair.get('evidence', '')})")
            continue
        target_sub = next((sp for sp in target_part["subparts"]
                           if sp["label"] == r_sub), None)
        if target_sub is None:
            continue
        if repair.get("move_tables_to_intro"):
            tables = [block for block in target_sub["blocks"]
                      if block.get("kind") == "table"]
            for table in tables:
                table["marks"] = []
                table["mark_sources"] = []
            target_part["intro_blocks"].extend(tables)
            target_sub["blocks"] = [
                block for block in target_sub["blocks"]
                if block.get("kind") != "table"]
        text = str(repair.get("text") or "")
        if text:
            kept = [block for block in target_sub["blocks"]
                    if block.get("kind") == "equation"]
            target_sub["blocks"] = [page_text_block(
                text, page, 9100000 + ROMAN_INDEX.get(r_sub, 90))] + kept
        if repair.get("clear_inferred_label"):
            target_sub["implicit"] = False
            target_sub["notes"] = [
                note for note in target_sub.get("notes") or []
                if "label not detected" not in note]
        notes.append(
            f"part {r_part}.{r_sub}: question text restored from the "
            f"source page image ({repair.get('evidence', '')})")
        clear_note_markers(repair.get("clear_notes"))

    for split in (audit.get("part_splits") or []):
        if str(split.get("question_id") or "") != qid:
            continue
        s_part = str(split.get("part") or "")
        target_part = next((part for part in parts
                            if part["label"] == s_part), None)
        if target_part is None:
            continue
        page = int(split.get("page") or 1)
        part_marks = _num(split.get("part_marks") or 0)
        new_label = str(split.get("new_label") or "")
        new_marks = _num(split.get("new_marks") or 0)
        if not new_label:
            continue
        target_part["intro_blocks"] = [page_text_block(
            str(split.get("part_text") or ""), page, 9200000)]
        target_part["direct_marks"] = [part_marks] if part_marks else []
        target_part["direct_mark_sources"] = (["page_image_verified"]
                                              if part_marks else [])
        target_part["marks_total"] = part_marks
        target_part["marks_source"] = "page_image_verified"
        new_part = create_part(new_label)
        new_part["intro_blocks"] = [page_text_block(
            str(split.get("new_text") or ""), page, 9200001)]
        new_part["direct_marks"] = [new_marks] if new_marks else []
        new_part["direct_mark_sources"] = (["page_image_verified"]
                                           if new_marks else [])
        new_part["marks_total"] = new_marks
        new_part["marks_source"] = "page_image_verified"
        parts.remove(new_part)
        parts.insert(parts.index(target_part) + 1, new_part)
        notes.append(
            f"part {s_part}.{new_label}: part text and printed marks "
            "restored from the source page image "
            f"({split.get('evidence', '')})")
        clear_note_markers(split.get("clear_notes"))

    for repair in (audit.get("add_parts") or []):
        if str(repair.get("question_id") or "") != qid:
            continue
        label = str(repair.get("label") or "")
        if not label or any(part["label"] == label for part in parts):
            continue
        new_part = create_part(label)
        new_part["intro_blocks"] = [page_text_block(
            str(repair.get("text") or ""), int(repair.get("page") or 1),
            9400000 + ord(label[0]))]
        repaired_marks = _num(repair.get("marks") or 0)
        new_part["direct_marks"] = [repaired_marks] if repaired_marks else []
        new_part["direct_mark_sources"] = (
            ["page_image_verified"] if repaired_marks else [])
        new_part["marks_total"] = repaired_marks
        new_part["marks_source"] = "page_image_verified"
        new_part["notes"] = [
            "part restored from the source page image "
            f"({repair.get('evidence', '')})"]
        notes.append(
            f"part {label}: text restored from the source page image "
            f"({repair.get('evidence', '')})")
        clear_note_markers(repair.get("clear_notes"))

    for rewrite in (audit.get("part_rewrites") or []):
        if str(rewrite.get("question_id") or "") != qid:
            continue
        label = str(rewrite.get("part") or "")
        target_part = next((part for part in parts
                            if part["label"] == label), None)
        if rewrite.get("remove"):
            if target_part is not None:
                parts.remove(target_part)
                notes.append(
                    f"part {label or '?'}: unlabelled OCR fragment removed "
                    f"as verified from the source page image "
                    f"({rewrite.get('evidence', '')})")
            clear_note_markers(rewrite.get("clear_notes"))
            continue
        if target_part is None:
            target_part = _new_part(label)
            target_part["implicit"] = False
            target_part["direct_mark_sources"] = []
            parts.append(target_part)
        page = int(rewrite.get("page") or 1)
        evidence = str(rewrite.get("evidence") or "")
        if "text" in rewrite:
            text = str(rewrite.get("text") or "")
            target_part["intro_blocks"] = (
                [page_text_block(text, page, 9500000)] if text else [])
        has_subparts = "subparts" in rewrite
        if has_subparts:
            subs = []
            for offset, item in enumerate(rewrite.get("subparts") or []):
                sub = _new_subpart(str(item.get("label") or ""))
                sub["implicit"] = False
                sp_marks = _num(item.get("marks") or 0)
                sub["marks"] = [sp_marks] if sp_marks > 0 else []
                sub["marks_total"] = sp_marks if sp_marks > 0 else 0
                sub["mark_sources"] = (
                    ["page_image_verified"] if sp_marks > 0 else [])
                sub["notes"] = (
                    [f"text and mark verified from the source page image "
                     f"({evidence})"] if evidence and sp_marks > 0 else [])
                sub["blocks"] = [page_text_block(
                    str(item.get("text") or ""),
                    int(item.get("page") or page), 9500100 + offset)]
                subs.append(sub)
            target_part["subparts"] = subs
        if "marks" in rewrite:
            value = _num(rewrite.get("marks") or 0)
            target_part["direct_marks"] = [value] if value > 0 else []
            target_part["direct_mark_sources"] = (
                ["page_image_verified"] if value > 0 else [])
            target_part["marks_total"] = value
            if has_subparts and target_part["subparts"]:
                target_part["marks_source"] = (
                    "mineru_part_total" if value > 0 else "missing")
            else:
                target_part["marks_source"] = (
                    "page_image_verified" if value > 0 else "missing")
        elif has_subparts:
            target_part["direct_marks"] = []
            target_part["direct_mark_sources"] = []
            target_part["marks_source"] = "mineru_nested"
        target_part["notes"] = []
        if evidence:
            notes.append(
                f"part {label}: structure/marks verified from the source "
                f"page image ({evidence})")
        clear_note_markers(rewrite.get("clear_notes"))

    if all(not part["label"] or len(part["label"]) == 1 for part in parts):
        parts.sort(key=lambda part: part["label"] or "")

    for total_repair in (audit.get("question_totals") or []):
        if str(total_repair.get("question_id") or "") != qid:
            continue
        value = _num(total_repair.get("marks") or 0)
        if value <= 0:
            continue
        question_total_override = value
        question_total_source = "page_image_verified"
        notes.append(
            f"question total {_fmt_marks(value)} verified from the source "
            f"page image ({total_repair.get('evidence', '')})")
        notes = [note for note in notes
                 if "question has no positive printed marks" not in note
                 and "question total incomplete" not in note]

    # Recompute all part totals after any audit corrections.
    for part in parts:
        if part["subparts"]:
            sub_total = sum(
                sum(sp.get("marks") or []) if isinstance(sp.get("marks"), list)
                else _num(sp.get("marks_total") or 0)
                for sp in part["subparts"])
            direct = list(part.get("direct_marks") or [])
            if part.get("marks_source") == "mineru_part_total" and direct:
                part["marks_total"] = sum(direct)
            elif direct:
                part["marks_total"] = sum(direct) + sub_total
            else:
                part["marks_total"] = sub_total
            for sp in part["subparts"]:
                sp["marks_total"] = sum(sp.get("marks") or []) \
                    if isinstance(sp.get("marks"), list) \
                    else int(sp.get("marks_total") or 0)
        else:
            if part.get("marks_source") == "page_image_verified":
                continue
            if part.get("direct_marks"):
                part["marks_total"] = sum(part["direct_marks"])
            elif not part.get("marks_total"):
                part["marks_total"] = 0
    if question_total_override is not None:
        part_sum = _num(sum(_num(part.get("marks_total") or 0)
                            for part in parts))
        if part_sum > 0:
            if abs(part_sum - float(question_total_override)) > 1e-6:
                notes.append(
                    f"part marks {part_sum} conflict with question total "
                    f"{question_total_override}")
            marks_total = part_sum
        else:
            missing_parts = []
            marks_total = _num(question_total_override)
    else:
        missing_parts = [part["label"] for part in parts
                         if not part.get("marks_total")]
        marks_total = _num(sum(_num(part.get("marks_total") or 0)
                               for part in parts))
        if heading_marks is not None and abs(
                marks_total - float(heading_marks)) > 1e-6:
            message = (f"question total {marks_total} does not match "
                       f"printed QUESTION heading {heading_marks}")
            if message not in notes:
                notes.append(message)
    if marks_total <= 0:
        if "question has no positive printed marks" not in notes:
            notes.append("question has no positive printed marks")
    if missing_parts:
        message = ("question total incomplete; missing marks for part(s) "
                   + ", ".join(label or "?" for label in missing_parts))
        if message not in notes:
            notes.append(message)
    else:
        # Drop earlier missing-mark notes that the audit correction resolved.
        resolved_markers = (
            "have no printed marks", "no printed marks found",
            "incomplete subpart", "question total incomplete",
            "no positive printed marks",
        )
        notes = [note for note in notes
                 if not any(marker in note for marker in resolved_markers)]
    notes = list(dict.fromkeys(notes))

    blocking_markers = (
        "have no printed marks", "no printed marks found",
        "incomplete subpart", "unresolved references", "could not be copied",
        "unattached mark", "multiple printed marks", "both part-level",
        "question total incomplete", "no positive printed marks",
        "does not match printed QUESTION heading",
        "conflict with question total",
    )
    blocking_notes = [note for note in notes
                      if any(marker in note for marker in blocking_markers)]
    status = "needs_fix" if blocking_notes else "extracted"

    # Native text reconstruction.
    lines: list[str] = []
    stem_text = _blocks_text(preamble)
    if stem_text:
        lines.append(stem_text)

    def part_lines(part: dict) -> list[str]:
        out: list[str] = []
        intro = _blocks_text(part["intro_blocks"])
        label = part["label"]
        if part.get("subparts"):
            if intro:
                out.append(f"{label}) {intro}" if label else intro)
            for sp in part["subparts"]:
                body = _blocks_text(sp["blocks"])
                title = f"{sp['label']})"
                if body:
                    out.append(f"{title} {body}")
                else:
                    out.append(title)
                if sp.get("marks_total"):
                    out.append(f"({_fmt_marks(sp['marks_total'])} marks)")
            if part.get("marks_source") in (
                    "mineru_part_total", "mineru_part_plus_nested") \
                    and part.get("marks_total"):
                out.append(f"({_fmt_marks(part['marks_total'])} marks)")
        else:
            body = intro
            if label and body:
                out.append(f"{label}) {body}")
            elif label:
                out.append(f"{label})")
            elif body:
                out.append(body)
            if part.get("marks_total"):
                out.append(f"({_fmt_marks(part['marks_total'])} marks)")
        return out

    for part in parts:
        lines.extend(part_lines(part))
    native_text = "\n".join(line for line in lines if line).strip()
    if not native_text:
        native_text = _blocks_text(preamble) or "QUESTION " + str(question_no)

    parts_payload = []
    for part in parts:
        part_payload = {
            "label": part["label"],
            "text": _blocks_text(part["intro_blocks"]),
            "marks": _num(part.get("marks_total") or 0),
            "marks_source": part.get("marks_source", ""),
            "notes": part.get("notes") or [],
            "subparts": [{
                "label": sp["label"],
                "text": _blocks_text(sp["blocks"]),
                "marks": _num(sp.get("marks_total") or 0),
                "notes": sp.get("notes") or [],
            } for sp in part["subparts"]],
        }
        parts_payload.append(part_payload)

    if question_total_override is not None:
        subpart_marks = [{
            "label": "total",
            "marks": _num(question_total_override),
            "source": question_total_source,
        }]
    else:
        subpart_marks = [{
            "label": part["label"],
            "marks": _num(part.get("marks_total") or 0),
            "source": part.get("marks_source", ""),
        } for part in parts]
    if len(parts_payload) > 1 and any(not p["label"] for p in parts_payload):
        notes.append("unlabelled part present alongside labelled parts")

    pages = sorted({int(rec.get("page_idx") or 0) + 1
                    for rec in content_records})
    if not pages:
        pages = [1]
    blocks_meta = [{
        "type": "text",
        "text": native_text,
        "normalised": normalize_text(native_text),
        "page": pages[0],
        "bbox": content_records[0]["bbox"] if content_records else [],
    }]
    question = {
        "id": qid,
        "source_paper": paper_id,
        "source_file": paper_file,
        "pages": pages,
        "part": part_label if part_label is not None else f"Q{question_no}",
        "question_no": question_no,
        "slot_hint": slot_hint if slot_hint is not None else f"Q{question_no}",
        "marks": _num(marks_total),
        "subpart_marks": subpart_marks,
        "marks_complete": not missing_parts,
        "native_text": native_text,
        "native_text_blocks": blocks_meta,
        "native_tables": [],
        "parts": parts_payload,
        "stem": stem_text,
        "assets": asset_ids,
        "refs": refs,
        "unresolved_refs": unresolved_refs,
        "topic_tags": _topic_tags(native_text),
        "duplicate_cluster": "",
        "status": status,
        "quality_score": 0.0,
        "quality_band": "",
        "content_hash": "",
        "parse_notes": notes,
        "review_notes": "; ".join(notes),
        "source": {
            "parser": "mineru",
            "model": "vlm",
            "paper_id": paper_id,
            "question_no": question_no,
            "dossier": str(cache / "review" / "normalized.json"),
        },
    }
    question["content_hash"] = question_content_hash(question)
    for item in notes:
        if ("from the source page image" in item
                and item not in blocking_notes):
            continue
        unsure.append({
            "stage": "V2_bank",
            "paper_id": paper_id,
            "question_id": qid,
            "item": item,
            "blocking": item in blocking_notes,
        })
    return question, assets, unsure

def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _save_png(source: Path, target: Path) -> bool:
    try:
        with Image.open(source) as image:
            image = image.convert("RGB")
            target.parent.mkdir(parents=True, exist_ok=True)
            image.save(target, format="PNG")
        return True
    except Exception:
        return False


def _crop_page_bbox(pdf_path: Path, page_idx: int, bbox: list[float],
                    target: Path) -> bool:
    if not pdf_path.is_file():
        return False
    try:
        import pymupdf
        with pymupdf.open(str(pdf_path)) as pdf:
            if not 0 <= int(page_idx) < len(pdf):
                return False
            page = pdf[int(page_idx)]
            width, height = page.rect.width, page.rect.height
            x0, y0, x1, y1 = [float(v) for v in bbox] if len(bbox) >= 4 \
                else [0.0, 0.0, 0.0, 0.0]
            if bbox and max(x0, y0, x1, y1) > 0:
                if max(x0, y0, x1, y1) <= 1000:
                    x0, y0 = x0 / 1000 * width, y0 / 1000 * height
                    x1, y1 = x1 / 1000 * width, y1 / 1000 * height
                clip = pymupdf.Rect(max(0, x0), max(0, y0),
                                    min(width, x1), min(height, y1))
                if clip.is_empty or clip.width < 5 or clip.height < 5:
                    clip = page.rect
            else:
                clip = page.rect
            pix = page.get_pixmap(dpi=250, clip=clip, alpha=False)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(pix.tobytes("png"))
        return True
    except Exception:
        return False


def _paper_blocks(cache: Path) -> list[dict]:
    normalized = load_json(cache / "review" / "normalized.json", {})
    path = Path(str(normalized.get("content_list") or ""))
    if not path.is_file():
        candidates = list(cache.glob("*_content_list.json"))
        if not candidates:
            return []
        path = candidates[0]
    payload = load_json(path, [])
    if not isinstance(payload, list):
        return []
    kept = []
    for block in payload:
        if not isinstance(block, dict):
            continue
        if str(block.get("type") or "").lower() == "image":
            rel = str(block.get("img_path") or "")
            image_path = (cache / rel) if rel else None
            if image_path and image_path.is_file() \
                    and _is_watermark_image(image_path):
                continue
        kept.append(block)
    return _expand_caption_blocks(kept)


def _apply_text_repairs(blocks: list[dict], paper_id: str,
                        audit: dict) -> list[dict]:
    """Apply page-image-verified block repairs declared in mark_audit."""
    repairs = [r for r in (audit.get("block_repairs") or [])
               if str(r.get("paper_id") or "") == paper_id]
    moves = [m for m in (audit.get("block_moves") or [])
             if str(m.get("paper_id") or "") == paper_id]
    if not repairs and not moves:
        return blocks
    result = list(blocks)
    for repair in repairs:
        page = repair.get("page_idx")
        prefix = str(repair.get("block_starts_with") or "")
        for index, block in enumerate(result):
            if page is not None and int(block.get("page_idx") or 0) != int(page):
                continue
            text = str(block.get("text") or block.get("code_body") or "")
            raw_value = text
            if str(block.get("type") or "").lower() == "code":
                raw_value = _strip_code_fence(raw_value)
            cleaned = _strip_noise_lines(raw_value)
            if not prefix or not cleaned.startswith(prefix):
                continue
            heading = str(repair.get("heading") or "")
            strip_prefix = str(repair.get("strip_prefix") or "")
            replacement = text.replace(prefix, prefix[len(strip_prefix):], 1) \
                if strip_prefix else text
            new_blocks = []
            if heading:
                new_blocks.append({
                    "type": "text", "text": heading,
                    "page_idx": block.get("page_idx"),
                    "bbox": block.get("bbox") or [],
                })
            updated = dict(block)
            if "text" in block or not block.get("code_body"):
                updated["text"] = replacement
            else:
                updated["code_body"] = replacement
            new_blocks.append(updated)
            result[index:index + 1] = new_blocks
            break
    for move in (audit.get("block_moves") or []):
        if str(move.get("paper_id") or "") != paper_id:
            continue
        starts = str(move.get("block_starts_with") or "")
        target_starts = str(move.get("before_starts_with") or "")
        page = move.get("page_idx")
        source_index = None
        for index, block in enumerate(result):
            if page is not None and int(block.get("page_idx") or 0) != int(page):
                continue
            raw_value = str(block.get("text") or block.get("code_body") or "")
            if str(block.get("type") or "").lower() == "code":
                raw_value = _strip_code_fence(raw_value)
            text = _strip_noise_lines(raw_value)
            if starts and text.startswith(starts):
                source_index = index
                break
        if source_index is None:
            continue
        block = result.pop(source_index)
        target_index = None
        for index, candidate in enumerate(result):
            if page is not None and int(candidate.get("page_idx") or 0) != int(page):
                continue
            raw_value = str(
                candidate.get("text") or candidate.get("code_body") or "")
            if str(candidate.get("type") or "").lower() == "code":
                raw_value = _strip_code_fence(raw_value)
            text = _strip_noise_lines(raw_value)
            if target_starts and text.startswith(target_starts):
                target_index = index
                break
        if target_index is None:
            result.append(block)
        else:
            result.insert(target_index, block)
    return result


def _cover_counts(blocks: list[dict]) -> dict:
    cover = []
    for block in blocks:
        if int(block.get("page_idx") or 0) != 0:
            continue
        btype = str(block.get("type") or "").lower()
        if btype in ("header", "footer", "page_number"):
            continue
        text = block.get("text") or block.get("code_body") or ""
        if text:
            cover.append(str(text))
    blob = " ".join(" ".join(cover).split())

    def find(part: str):
        match = re.search(
            rf"(?i)\bPART\s+{part}\s*:?\s*\(\s*(\d+)\s*([^)]*)\)",
            blob)
        if match and "question" in match.group(2).lower():
            return int(match.group(1))
        return None

    return {
        "part_a_count": find("A"),
        "part_b_count": find("B"),
    }


def _part_a_section_total(blocks: list[dict], regions: dict):
    """Return the printed PART A mark total when it is present."""
    for block in blocks:
        if int(block.get("page_idx") or 0) == 0:
            continue
        btype = str(block.get("type") or "").lower()
        if btype in ("header", "footer", "page_number"):
            continue
        text = _strip_noise_lines(str(block.get("text") or ""))
        match = re.search(
            r"(?i)\bPART\s+A[^\n]{0,60}?\(?\s*(\d+(?:\.\d+)?)\s*MARKS?\b",
            text)
        if match:
            return _num(match.group(1))
    for block in regions.get("part_a_blocks") or []:
        btype = str(block.get("type") or "").lower()
        if btype != "text":
            continue
        text = _strip_noise_lines(str(block.get("text") or "")).strip()
        match = re.fullmatch(
            r"\(\s*(\d+(?:\.\d+)?)\s*marks?\s*\)", text, re.I)
        if match and float(match.group(1)) > 5:
            return _num(match.group(1))
    return None


def _region_blocks(blocks: list[dict]) -> dict:
    """Split blocks into PART A and PART B regions (cover excluded)."""
    indexed = list(enumerate(blocks))
    part_a_index = None
    for i, block in indexed:
        if int(block.get("page_idx") or 0) == 0:
            continue
        btype = str(block.get("type") or "").lower()
        if btype in ("footer", "page_number", "image", "table",
                     "code", "equation"):
            continue
        if btype in ("header", "aside", "aside_text"):
            text = str(block.get("text") or "").strip()
        else:
            text = str(block.get("text") or "")
        cleaned = _strip_noise_lines(text).strip()
        if len(cleaned) <= 120 and re.match(r"(?i)^\s*PART\s*A\b", cleaned):
            part_a_index = i
            break
    part_b_index = None
    start = (part_a_index + 1) if part_a_index is not None else 0
    for i in range(start, len(blocks)):
        block = blocks[i]
        if int(block.get("page_idx") or 0) == 0:
            continue
        btype = str(block.get("type") or "").lower()
        if btype in ("footer", "page_number", "image", "table",
                     "code", "equation"):
            continue
        if btype in ("header", "aside", "aside_text"):
            text = str(block.get("text") or "").strip()
        else:
            text = str(block.get("text") or "")
        cleaned = _strip_noise_lines(text).strip()
        if len(cleaned) <= 120 and re.match(r"(?i)^\s*PART\s*B\b", cleaned):
            part_b_index = i
            break
    if part_b_index is None:
        for i in range(start, len(blocks)):
            block = blocks[i]
            cleaned = _strip_noise_lines(
                str(block.get("text") or "")).strip()
            if QUESTION_HEAD_RE.match(cleaned):
                part_b_index = i
                break
    part_a_blocks = []
    if part_a_index is not None:
        end = part_b_index if part_b_index is not None else len(blocks)
        part_a_blocks = blocks[part_a_index + 1:end]
    part_b_blocks = (blocks[part_b_index:]
                     if part_b_index is not None else [])
    return {
        "part_a_index": part_a_index,
        "part_b_index": part_b_index,
        "part_a_blocks": part_a_blocks,
        "part_b_blocks": part_b_blocks,
    }


def _mcq_option_letters(text: str) -> set[str]:
    letters = set()
    for match in re.finditer(
            r"(?<![A-Za-z0-9])([A-D])[.)]\s*|(?<![A-Za-z0-9])([a-d])[.)]\s+",
            text):
        letters.add((match.group(1) or match.group(2)).upper())
    return letters


MCQ_START_RE = re.compile(r"^\s*(\d{1,2})\s*[.)]\s+")


def _part_a_asset(block: dict, qid: str, paper_id: str, paper_file: str,
                  cache: Path, counter: int, notes: list[str]):
    caption = ""
    raw_caption = block.get("image_caption") or block.get("chart_caption") or ""
    if isinstance(raw_caption, list):
        candidates = [str(item or "").strip() for item in raw_caption
                      if str(item or "").strip()]
    else:
        candidates = [str(raw_caption or "").strip()]
    for candidate in candidates:
        if len(candidate) <= 180:
            cleaned, _ = _extract_marks(candidate)
            if cleaned.strip():
                caption = cleaned.strip()
                break
    label = _image_label(caption) or caption or f"Figure {counter}"
    if not caption:
        caption = label
    aid = f"A-{qid}-F{counter}"
    target = BANK / "assets" / f"{aid}.png"
    copied = False
    treatment = "mineru_image"
    source_path = None
    if block.get("img_path"):
        source_path = (cache / str(block["img_path"])).resolve()
    if source_path is not None and source_path.is_file():
        copied = _save_png(source_path, target)
    if not copied:
        copied = _crop_page_bbox(
            config.PAPERS_ROOT / SUBJECT / paper_file,
            int(block.get("page_idx") or 0), block.get("bbox") or [], target)
        treatment = "page_crop_bbox"
    asset = {
        "id": aid,
        "question_id": qid,
        "kind": "table" if label.lower().startswith("table") else "figure",
        "path": str(target) if copied else "",
        "source_paper": paper_id,
        "source_file": paper_file,
        "source_page": int(block.get("page_idx") or 0) + 1,
        "bbox": block.get("bbox") or [],
        "dpi": 300 if treatment == "page_crop_bbox" else None,
        "sha256": _sha256(target) if copied else "",
        "caption": caption,
        "label": label,
        "treatment": treatment,
        "verdict": "pending",
        "provenance": {
            "parser": "mineru", "model": "vlm",
            "img_rel": block.get("img_path") or "",
            "caption_inferred": not bool(_image_label(caption)),
        },
    }
    if not copied:
        asset["issue"] = "image crop unavailable"
        notes.append(f"asset {aid} could not be copied or cropped")
    return asset


def _parse_part_a(blocks: list[dict], paper_id: str, paper_file: str,
                  cache: Path, expected_count: int | None,
                  section_total, audit: dict):
    """Parse PART A objective questions into separate bank records."""
    notes: list[str] = []
    assets: list[dict] = []
    elements: dict[int, list[dict]] = {}
    pages: dict[int, set[int]] = {}
    raw_blocks: dict[int, list[dict]] = {}
    order: list[int] = []
    current: int | None = None
    repairs = {
        int(row.get("number")): row
        for row in (audit.get("part_a_repairs") or [])
        if str(row.get("paper_id") or "") == paper_id
        and str(row.get("number") or "").isdigit()
    }

    def start_item(number: int) -> None:
        nonlocal current
        if number not in elements:
            elements[number] = []
            pages[number] = set()
            raw_blocks[number] = []
            order.append(number)
        current = number

    for raw in blocks:
        btype = str(raw.get("type") or "").lower()
        if btype in ("header", "footer", "page_number"):
            continue
        page_idx = int(raw.get("page_idx") or 0)
        if btype == "image":
            if current is not None:
                elements[current].append({"kind": "image", "block": raw})
                pages[current].add(page_idx + 1)
                raw_blocks[current].append(raw)
            continue
        if btype == "table":
            if current is not None:
                text = str(raw.get("table_body") or "").strip()
                if text:
                    elements[current].append({"kind": "text", "text": text})
                    pages[current].add(page_idx + 1)
                    raw_blocks[current].append(raw)
            continue
        if btype == "code":
            text = _strip_code_fence(
                str(raw.get("code_body") or raw.get("text") or ""))
            text = _strip_noise_lines(text)
            if current is not None and text:
                elements[current].append({"kind": "text", "text": text})
                pages[current].add(page_idx + 1)
                raw_blocks[current].append(raw)
            continue
        if btype not in ("text", "title", "aside", "aside_text"):
            continue
        text = _strip_noise_lines(str(raw.get("text") or ""))
        if not text:
            continue
        if END_RE.search(text):
            break
        buffer: list[str] = []

        def flush() -> None:
            if current is not None and buffer:
                chunk = "\n".join(buffer).strip()
                if chunk:
                    elements[current].append({"kind": "text", "text": chunk})
                    pages[current].add(page_idx + 1)
                    raw_blocks[current].append(raw)
                buffer.clear()

        for line in text.splitlines():
            match = MCQ_START_RE.match(line)
            if match:
                number = int(match.group(1))
                valid = (1 <= number <= 99)
                if valid and ((current is None and number == 1)
                              or (current is not None and number > current)):
                    if expected_count is not None and number > expected_count:
                        notes.append(
                            f"PART A item number {number} exceeds expected "
                            f"count {expected_count}")
                    flush()
                    start_item(number)
                    buffer.append(line.strip())
                    continue
            if current is not None:
                total_match = re.fullmatch(
                    r"\(\s*(\d+(?:\.\d+)?)\s*marks?\s*\)",
                    line.strip(), re.I)
                if (total_match and section_total is not None
                        and abs(float(total_match.group(1))
                                - float(section_total)) < 1e-6
                        and float(total_match.group(1)) > 5
                        and current != 1):
                    continue
                buffer.append(line.strip())
        flush()

    for number, repair in repairs.items():
        if number not in elements and repair.get("text"):
            elements[number] = [{
                "kind": "text", "text": str(repair["text"])}]
            pages[number] = {int(repair.get("page") or 1)}
            raw_blocks[number] = []
            order.append(number)

    if expected_count is None:
        expected_count = max(order) if order else 0
        notes.append(
            "PART A expected objective count not found on cover; inferred "
            f"{expected_count} from numbered items")
    missing = [n for n in range(1, expected_count + 1) if n not in elements]
    if missing:
        notes.append(
            "PART A numbered items missing: "
            + ", ".join(str(n) for n in missing))
    extra = [n for n in order if n < 1 or n > expected_count]
    if extra:
        notes.append("PART A items outside expected range: "
                     + ", ".join(str(n) for n in extra))
    section_total_printed = section_total is not None
    marks_inferred = not section_total_printed
    per_mark = 0
    if section_total_printed and expected_count:
        per_mark = _num(section_total / expected_count)
        if abs(per_mark * expected_count - float(section_total)) > 1e-6:
            notes.append(
                f"PART A total {section_total} does not divide evenly by "
                f"{expected_count} questions")
    questions: list[dict] = []
    for number in sorted(order):
        qid = f"{paper_id}-A{number:02d}"
        q_notes = list(notes)
        text_chunks: list[str] = []
        q_assets: list[str] = []
        image_counter = 0
        for element in elements.get(number) or []:
            if element.get("kind") == "image":
                image_counter += 1
                asset = _part_a_asset(
                    element["block"], qid, paper_id, paper_file, cache,
                    image_counter, q_notes)
                assets.append(asset)
                q_assets.append(asset["id"])
                text_chunks.append(f"[{asset['label']}]")
            else:
                chunk = str(element.get("text") or "").strip()
                if chunk:
                    text_chunks.append(chunk)
        repair = repairs.get(number)
        if repair:
            evidence = str(repair.get("evidence") or "")
            if repair.get("replace_text"):
                text_chunks = [str(repair.get("text") or "").strip()]
            elif repair.get("append_text"):
                text_chunks.append(str(repair.get("append_text") or "").strip())
            if repair.get("append_text") or repair.get("replace_text"):
                q_notes.append(
                    "objective item text/options restored from the source "
                    f"page image ({evidence})")
        native_raw = "\n".join(chunk for chunk in text_chunks if chunk).strip()
        repair_marks = None
        if repair and repair.get("marks") is not None:
            repair_marks = _num(repair.get("marks"))
            q_notes.append(
                f"objective item mark {_fmt_marks(repair_marks)} verified "
                f"from source page ({repair.get('evidence') or 'audit'})")
        native_text, extracted_marks = _extract_marks(native_raw)
        q_mark = 0
        q_mark_source = ""
        if repair_marks is not None and repair_marks > 0:
            q_mark = repair_marks
            q_mark_source = "audit_verified"
        elif len(extracted_marks) == 1 and extracted_marks[0] > 0:
            q_mark = extracted_marks[0]
            q_mark_source = "printed_item"
        elif len(extracted_marks) > 1:
            q_mark = extracted_marks[0]
            q_mark_source = "printed_item"
            q_notes.append(
                "multiple printed marks found for objective item: "
                + ", ".join(_fmt_marks(value) for value in extracted_marks))
        elif per_mark > 0:
            q_mark = per_mark
            q_mark_source = "section_total_div_count"
        else:
            q_mark = 0
            q_mark_source = "missing"
            q_notes.append("no printed mark found for objective item")
        if not native_text:
            q_notes.append("objective item has no extracted text")
        options = _mcq_option_letters(native_text)
        if not {"A", "B", "C", "D"} <= options:
            q_notes.append(
                "objective options A-D not all detected (found "
                + (", ".join(sorted(options)) or "none") + ")")
        has_asset_issue = any("could not be copied" in note
                              for note in q_notes)
        q_marks_missing = q_mark <= 0
        status = "needs_fix" if (
            q_marks_missing or has_asset_issue
            or not native_text
            or not {"A", "B", "C", "D"} <= options) else "extracted"
        q_pages = sorted(pages.get(number) or {1})
        q_blocks = raw_blocks.get(number) or []
        first_bbox = q_blocks[0].get("bbox") if q_blocks else []
        parts_payload = [{
            "label": "objective",
            "text": native_text,
            "marks": q_mark,
            "marks_source": q_mark_source,
            "notes": q_notes,
            "subparts": [],
        }]
        question = {
            "id": qid,
            "source_paper": paper_id,
            "source_file": paper_file,
            "pages": q_pages,
            "part": "A",
            "question_no": number,
            "slot_hint": f"A{number:02d}",
            "marks": q_mark,
            "subpart_marks": [{
                "label": "objective",
                "marks": q_mark,
                "source": q_mark_source,
            }],
            "marks_complete": not q_marks_missing and q_mark > 0,
            "marks_basis": {
                "section_total": (_num(section_total)
                                  if section_total_printed else None),
                "objective_count": expected_count,
                "per_question": q_mark,
                "section_total_source": ("printed"
                                         if section_total_printed
                                         else "per_item_printed"),
            },
            "native_text": native_text,
            "native_text_blocks": [{
                "type": "text",
                "text": native_text,
                "normalised": normalize_text(native_text),
                "page": q_pages[0] if q_pages else 1,
                "bbox": first_bbox or [],
            }],
            "native_tables": [],
            "parts": parts_payload,
            "stem": "",
            "assets": q_assets,
            "refs": [],
            "unresolved_refs": [],
            "topic_tags": [],
            "duplicate_cluster": "",
            "status": status,
            "quality_score": 0.0,
            "quality_band": "",
            "content_hash": "",
            "parse_notes": q_notes,
            "review_notes": "; ".join(q_notes),
            "source": {
                "parser": "mineru",
                "model": "vlm",
                "paper_id": paper_id,
                "section": "A",
                "objective_no": number,
                "dossier": str(cache / "review" / "normalized.json"),
            },
        }
        questions.append(question)
    item_total = _num(sum(_num(q.get("marks") or 0) for q in questions))
    if not section_total_printed:
        section_total = item_total
    marks_inferred = any(not q.get("marks_complete") for q in questions)
    meta = {
        "expected_count": expected_count,
        "found": len(questions),
        "missing": missing,
        "extra": extra,
        "section_total": _num(section_total),
        "per_question_marks": _num(per_mark) if per_mark else (
            _num(section_total / expected_count) if expected_count else 0),
        "marks_inferred": marks_inferred,
        "notes": notes,
    }
    unsure = []
    for note in notes:
        if ("missing:" in note or "not printed/readable" in note
                or "not divide evenly" in note or "exceeds expected" in note):
            unsure.append({
                "stage": "V2_bank", "paper_id": paper_id,
                "item": f"PART A: {note}", "blocking": True,
            })
    return questions, assets, unsure, meta


def _printed_page_gaps(blocks: list[dict]) -> list[dict]:
    """Return real missing printed pages.

    MinerU sometimes omits a page-number block when a TERBUKA watermark sits
    over the header.  That is not a missing source page.  A gap is only real
    when the PDF has fewer pages than the printed page count on the cover.
    """
    if not blocks:
        return []
    total_pages = max(int(b.get("page_idx") or 0) for b in blocks) + 1
    cover = " ".join(
        " ".join(str(b.get("text") or "").split())
        for b in blocks if int(b.get("page_idx") or 0) == 0)
    expected = None
    match = re.search(
        r"(?i)(\d{1,3})\s*(?:printed|pint\w*|print\w*)?\s*pages?\b", cover)
    if match:
        expected = int(match.group(1))
    if expected is None or total_pages >= expected:
        return []
    pages = []
    for block in blocks:
        btype = str(block.get("type") or "").lower()
        if btype != "page_number":
            continue
        text = str(block.get("text") or "").strip()
        if text.isdigit():
            pages.append((int(block.get("page_idx") or 0), int(text)))
    if not pages:
        return []
    pages.sort()
    gaps = []
    for (prev_idx, prev_num), (cur_idx, cur_num) in zip(pages, pages[1:]):
        if cur_num > prev_num + 1:
            gaps.append({
                "after_pdf_page": prev_idx + 1,
                "before_pdf_page": cur_idx + 1,
                "printed_before": prev_num,
                "printed_after": cur_num,
                "missing_printed_pages": list(range(prev_num + 1, cur_num)),
            })
    return gaps


def _order_question_headings(blocks: list[dict]) -> list[dict]:
    """Move header-typed QUESTION headings to their page/vertical position.

    MinerU sometimes classifies a ``QUESTION n`` heading as a page header and
    lists it at the end of that page's blocks.  Reinsert it before the first
    block on the same page that starts at or below its y coordinate.
    """
    def is_heading(block: dict) -> bool:
        btype = str(block.get("type") or "").lower()
        text = _strip_noise_lines(str(block.get("text") or "")).strip()
        if int(block.get("page_idx") or 0) == 0:
            return False
        if btype in ("text", "header", "aside", "aside_text") and (
                len(text) <= 120
                and re.match(r"(?i)^\s*PART\s*[AB]\b", text)):
            return True
        if btype == "header" and QUESTION_HEAD_RE.match(text):
            return True
        if btype == "aside_text" and (
                PART_LABEL_RE.fullmatch(text)
                or ROMAN_LABEL_RE.fullmatch(text)):
            return True
        return False

    headings = [block for block in blocks if is_heading(block)]
    if not headings:
        return blocks
    result = [block for block in blocks if not is_heading(block)]
    headings.sort(key=lambda block: (int(block.get("page_idx") or 0),
                                     _bbox(block)[1]))
    for heading in headings:
        page = int(heading.get("page_idx") or 0)
        y0, y1 = _bbox(heading)[1], _bbox(heading)[3]
        insert_at = None
        last_same_page = None
        for index, block in enumerate(result):
            bpage = int(block.get("page_idx") or 0)
            if bpage < page:
                continue
            if bpage > page:
                insert_at = index
                break
            last_same_page = index
            by0, by1 = _bbox(block)[1], _bbox(block)[3]
            if by0 >= y0 or (by0 <= y0 <= by1) or (by0 <= y1 <= by1):
                insert_at = index
                break
        if insert_at is None:
            insert_at = (last_same_page + 1) if last_same_page is not None \
                else len(result)
        result.insert(insert_at, heading)
    return result


def _split_questions(blocks: list[dict],
                     skip_pages: set[int] | None = None) -> dict[int, list[dict]]:
    """Split content list blocks into question-number buckets."""
    blocks = _order_question_headings(blocks)
    skip_pages = skip_pages or set()
    questions: dict[int, list[dict]] = {}
    current: int | None = None
    skipping = False
    end_barrier: tuple[int, float] | None = None
    for raw in blocks:
        btype = str(raw.get("type") or "").lower()
        raw_unstripped = str(raw.get("text") or "")
        page = int(raw.get("page_idx") or 0)
        is_end = bool(END_RE.search(raw_unstripped))
        if not is_end and btype in ("image", "table"):
            caption = (raw.get("image_caption") or raw.get("table_caption")
                       or "")
            if isinstance(caption, list):
                caption = " ".join(str(item or "") for item in caption)
            if END_RE.search(str(caption or "")):
                is_end = True
        if is_end:
            box = _bbox(raw)
            end_barrier = (page, box[1] if box else 0.0)
            continue
        if end_barrier is not None:
            barrier_page, barrier_y = end_barrier
            if page > barrier_page:
                break
            if page == barrier_page:
                box = _bbox(raw)
                if box and box[1] >= barrier_y - 1.0:
                    continue
        raw_text = _strip_noise_lines(raw_unstripped)
        if btype == "header" and QUESTION_HEAD_RE.match(raw_text):
            btype = "text"
        if btype in ("header", "footer", "page_number"):
            continue
        if btype in ("text", "title", "aside", "aside_text"):
            text = raw_text
            if not text:
                continue
            if END_RE.search(text):
                break
            match = QUESTION_HEAD_RE.match(text)
            if match:
                current = int(match.group(1))
                skipping = False
                questions.setdefault(current, [])
                continue
        if current is not None:
            page = int(raw.get("page_idx") or 0)
            if page in skip_pages:
                skipping = True
            if skipping:
                continue
            questions.setdefault(current, []).append(raw)
    return questions


def _question_heading_marks(blocks: list[dict]) -> dict[int, object]:
    marks: dict[int, object] = {}
    for raw in blocks:
        text = _strip_noise_lines(str(raw.get("text") or "")).strip()
        match = QUESTION_HEAD_RE.match(text)
        if not match:
            continue
        found = re.search(
            r"(?i)\(\s*(\d+(?:\.\d+)?)\s*MARKS?\s*\)", text)
        if found:
            marks[int(match.group(1))] = _num(found.group(1))
    return marks


def build(papers_filter: list[str] | None = None) -> dict:
    all_papers = load_papers()
    wanted = {p.upper() for p in papers_filter or []}
    if wanted:
        all_papers = [p for p in all_papers if p["paper_id"].upper() in wanted]
    if not all_papers:
        raise SystemExit(f"{REGISTER} is missing or has no unique papers")
    store = BankStore(BANK).ensure()
    all_questions: list[dict] = []
    all_assets: list[dict] = []
    all_unsure: list[dict] = []
    papers_done: list[dict] = []
    audit = load_json(MARK_AUDIT, {})
    for paper in all_papers:
        paper_id = paper["paper_id"]
        cache = _cache_dir(paper_id)
        if cache is None:
            all_unsure.append({
                "stage": "V2_bank", "paper_id": paper_id,
                "item": "No MinerU V1 dossier found for this paper.",
                "blocking": True,
            })
            continue
        blocks = _apply_text_repairs(_paper_blocks(cache), paper_id, audit)
        if not blocks:
            all_unsure.append({
                "stage": "V2_bank", "paper_id": paper_id,
                "item": "MinerU content_list.json missing in dossier.",
                "blocking": True,
            })
            continue
        blocks = _order_question_headings(blocks)
        regions = _region_blocks(blocks)
        gaps = _printed_page_gaps(blocks)
        skip_pages = {gap["before_pdf_page"] - 1 for gap in gaps}
        two_part = regions["part_a_index"] is not None
        paper_questions: list[dict] = []
        if two_part:
            streams = [
                ("A", regions["part_a_blocks"], "A"),
                ("B", regions["part_b_blocks"][1:], "B"),
            ]
        else:
            streams = [("Q", regions["part_b_blocks"] or blocks, None)]
        for stream_key, stream, printed_part in streams:
            if not stream:
                if two_part:
                    all_unsure.append({
                        "stage": "V2_bank", "paper_id": paper_id,
                        "item": f"PART {stream_key} blocks missing from "
                                "content_list.",
                        "blocking": True,
                    })
                continue
            buckets = _split_questions(stream, skip_pages=skip_pages)
            heading_marks = _question_heading_marks(stream)
            for number in sorted(buckets):
                if printed_part is not None:
                    qid = f"{paper_id}-{stream_key}{number}"
                    part_label = stream_key
                    slot_hint = f"{stream_key}{number}"
                else:
                    qid = f"{paper_id}-Q{number}"
                    part_label = f"Q{number}"
                    slot_hint = f"Q{number}"
                question, assets, unsure = _parse_question(
                    buckets[number], paper_id, number, paper["file"], cache,
                    heading_marks=heading_marks.get(number),
                    question_id=qid, part_label=part_label,
                    slot_hint=slot_hint)
                question = _sanitize_question(question)
                if gaps:
                    question["source_complete"] = False
                    question["source_gaps"] = gaps
                paper_questions.append(question)
                all_assets.extend(assets)
                all_unsure.extend(unsure)
        if gaps:
            for gap in gaps:
                all_unsure.append({
                    "stage": "V2_bank", "paper_id": paper_id,
                    "item": (
                        "source PDF is missing printed page(s) "
                        f"{gap['missing_printed_pages']} between PDF pages "
                        f"{gap['after_pdf_page']} and "
                        f"{gap['before_pdf_page']}; blocks after the gap "
                        "were not assigned to a question"),
                    "blocking": True,
                })
        if not paper_questions:
            all_unsure.append({
                "stage": "V2_bank", "paper_id": paper_id,
                "item": "No questions extracted from content_list.",
                "blocking": True,
            })
        all_questions.extend(paper_questions)
        papers_done.append({
            "paper": paper_id,
            "file": paper["file"],
            "questions": len(paper_questions),
            "part_a_questions": sum(1 for q in paper_questions
                                    if q.get("part") == "A"),
            "part_b_questions": sum(1 for q in paper_questions
                                    if q.get("part") == "B"),
            "marks": _num(sum(_num(q.get("marks") or 0)
                              for q in paper_questions)),
            "needs_fix": sum(1 for q in paper_questions
                             if q["status"] == "needs_fix"),
            "incomplete_source": bool(gaps),
            "printed_page_gaps": gaps,
        })
    exact_clusters = [c for c in cluster_duplicates(all_questions)
                      if c["count"] > 1]
    dup_map = duplicate_map(all_questions)
    for q in all_questions:
        q["duplicate_cluster"] = dup_map.get(q["id"], "")
    near_pairs = near_duplicate_pairs(all_questions)
    asset_lookup = {a["id"]: a for a in all_assets}
    for q in all_questions:
        q["quality_score"] = quality_score(q, asset_lookup)
        q["quality_band"] = quality_band(q["quality_score"])
        store.save_question(q)
    for asset in all_assets:
        store.save_asset(asset)
    qids = {q["id"] for q in all_questions}
    aids = {a["id"] for a in all_assets}
    for path in store.questions_dir.glob("*.json"):
        if path.stem not in qids:
            path.unlink()
    for path in store.assets_dir.glob("*.json"):
        if path.stem not in aids:
            path.unlink()
    for q in all_questions:
        if q["status"] == "needs_fix":
            all_unsure.append({
                "stage": "V2_bank", "paper_id": q["source_paper"],
                "question_id": q["id"], "item": "; ".join(
                    q.get("parse_notes") or []) or "needs_fix",
                "blocking": True,
            })
    all_unsure.extend([
        {"stage": "V2_bank", "item": "Gate A owner review pending.",
         "blocking": True},
        {"stage": "V2_bank", "item": "No official MAT423 answer scheme was "
         "supplied; answers must remain model_unofficial or "
         "solver_verified.", "blocking": False},
    ])
    statuses = Counter(q["status"] for q in all_questions)
    counts = {
        "papers": len(papers_done),
        "papers_expected": len(all_papers),
        "papers_missing": len(all_papers) - len(papers_done),
        "papers_incomplete": sum(1 for row in papers_done
                                 if row.get("incomplete_source")),
        "questions": len(all_questions),
        "extracted": statuses.get("extracted", 0),
        "needs_fix": statuses.get("needs_fix", 0),
        "approved": 0,
        "rejected": 0,
        "assets": len(all_assets),
        "fallback_assets": sum(1 for a in all_assets
                               if a.get("treatment") in (
                                   "page_crop_fallback", "page_crop_bbox")),
        "references": sum(len(q.get("refs") or []) for q in all_questions),
        "unresolved_references": sum(
            len(q.get("unresolved_refs") or []) for q in all_questions),
        "duplicate_clusters": len(exact_clusters),
        "near_duplicate_pairs": len(near_pairs),
        "unsure": len(all_unsure),
        "marks_total": _num(sum(_num(q.get("marks") or 0)
                                for q in all_questions)),
    }
    topics: dict[str, int] = {}
    for q in all_questions:
        for topic in q.get("topic_tags") or ["general"]:
            topics[topic] = topics.get(topic, 0) + 1
    index = {
        "schema_version": 2,
        "subject": SUBJECT,
        "generated_on": _now(),
        "model": "vlm",
        "counts": counts,
        "topics": dict(sorted(topics.items())),
        "papers": papers_done,
        "missing_papers": [],
        "questions": [{
            "id": q["id"], "source_paper": q["source_paper"],
            "part": q["part"], "question_no": q["question_no"],
            "slot_hint": q.get("slot_hint", ""),
            "marks": q["marks"], "status": q["status"],
            "topic_tags": q["topic_tags"],
            "quality_score": q["quality_score"],
            "quality_band": q["quality_band"],
            "refs": q["refs"], "assets": q["assets"],
        } for q in all_questions],
    }
    save_json(BANK / "index.json", index)
    save_json(BANK / "unsure.json", {
        "subject": SUBJECT, "generated_on": _now(), "items": all_unsure})
    save_json(BANK / "duplicates.json", {
        "exact": exact_clusters, "near": near_pairs})
    save_json(BANK / "corrections.json", {})
    save_json(BANK / "approvals.json", {
        "subject": SUBJECT,
        "gate_a": {"status": "pending", "by": "", "on": "", "evidence": []},
        "by_qid": {},
    })
    save_json(BANK / "answers.json", {"by_qid": {}})
    marks_csv = BANK / "review" / "marks.csv"
    marks_csv.parent.mkdir(parents=True, exist_ok=True)
    with marks_csv.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(["paper", "question_id", "question_no", "marks",
                         "status", "parts", "notes"])
        for q in all_questions:
            writer.writerow([
                q["source_paper"], q["id"], q["question_no"], q["marks"],
                q["status"],
                ";".join(f"{p.get('label', '')}={p.get('marks')}"
                         for p in q.get("parts") or []),
                "; ".join(q.get("parse_notes") or []),
            ])
    _write_paper_index(index, store.review_dir)
    review = build_review_sheet(
        store, store.review_dir, subject=SUBJECT,
        title="MAT423 v2 question bank")
    report = {
        "schema_version": 2,
        "subject": SUBJECT,
        "generated_on": _now(),
        "gate": "A",
        "status": "pending",
        "counts": counts,
        "topics": index["topics"],
        "papers": papers_done,
        "missing_papers": [],
        "source_anomalies": [{
            "paper": row["paper"],
            "file": row["file"],
            "printed_page_gaps": row.get("printed_page_gaps") or [],
            "note": ("source PDF is missing printed page(s); extracted "
                     "questions cover the available pages only"),
        } for row in papers_done if row.get("incomplete_source")],
        "needs_fix": [{
            "id": q["id"], "source_paper": q["source_paper"],
            "question_no": q["question_no"], "marks": q["marks"],
            "reasons": q.get("parse_notes") or [],
        } for q in all_questions if q["status"] == "needs_fix"],
        "unsure": all_unsure,
        "review_sheet": str(review),
        "marks_csv": str(marks_csv),
        "questions_dir": str(store.questions_dir),
        "assets_dir": str(store.assets_dir),
        "owner_approval": {
            "required": True, "approved": False,
            "by": "", "on": "", "note": "",
        },
    }
    save_json(BANK / "gate1_report.json", report)
    (BANK / "gate1_report.md").write_text(
        _gate_report_md(report), encoding="utf-8")
    return {"counts": counts, "review": str(review),
            "report": str(BANK / "gate1_report.md")}

def _write_paper_index(index: dict, review_dir: Path) -> Path:
    groups: dict[str, list[dict]] = {}
    for question in index.get("questions") or []:
        groups.setdefault(question["source_paper"], []).append(question)
    rows = []
    for paper, questions in sorted(groups.items()):
        links = ", ".join(
            f"<a href='index.html#{q['id']}'>{q['id']}</a>"
            for q in questions)
        marks = _num(sum(_num(q.get("marks") or 0) for q in questions))
        needs = sum(1 for q in questions if q.get("status") == "needs_fix")
        rows.append(
            f"<tr><td>{paper}</td><td>{len(questions)}</td>"
            f"<td>{marks}</td><td>{needs}</td><td>{links}</td></tr>")
    page = """<!doctype html>
<html><head><meta charset="utf-8">
<title>MAT423 v2 bank — by paper</title>
<style>
body { font-family: Arial, sans-serif; margin: 2rem; }
table { border-collapse: collapse; }
td, th { border: 1px solid #aaa; padding: .3rem .5rem; }
</style></head><body>
<h1>MAT423 v2 bank — by paper</h1>
<p><a href="index.html">Open the review sheet</a></p>
<table><tr><th>Paper</th><th>Questions</th><th>Marks</th>
<th>Needs fix</th><th>Questions</th></tr>
""" + "\n".join(rows) + """
</table></body></html>
"""
    path = review_dir / "index_by_paper.html"
    path.write_text(page, encoding="utf-8")
    return path


def _gate_report_md(report: dict) -> str:
    counts = report["counts"]
    lines = [
        "# MAT423 v2 — Gate A bank review",
        "",
        f"Generated: {report['generated_on']}",
        "Status: **pending owner approval**",
        "",
        "## Counts",
        "",
        f"- Papers processed: {counts['papers']} of "
        f"{counts['papers_expected']}",
        f"- Questions: {counts['questions']}",
        f"- Status: {counts['extracted']} extracted, "
        f"{counts['needs_fix']} needs_fix, 0 rejected",
        f"- Marks captured: {counts['marks_total']}",
        f"- Assets: {counts['assets']} "
        f"({counts['fallback_assets']} page-crop fallbacks)",
        f"- References: {counts['references']} "
        f"({counts['unresolved_references']} unresolved)",
        f"- Exact duplicate clusters: {counts['duplicate_clusters']}",
        f"- Near-duplicate pairs (review aid): "
        f"{counts['near_duplicate_pairs']}",
        f"- Open unsure items: {counts['unsure']}",
        "",
        "## Papers",
        "",
        "| Paper | Questions | Marks | Needs fix |",
        "|---|---:|---:|---:|",
    ]
    for row in report["papers"]:
        lines.append(
            f"| {row['paper']} | {row['questions']} | {row['marks']} | "
            f"{row['needs_fix']} |")
    lines += ["", "## Source anomalies", ""]
    if report.get("source_anomalies"):
        for item in report["source_anomalies"]:
            gaps = item.get("printed_page_gaps") or []
            detail = "; ".join(
                f"printed page(s) {gap.get('missing_printed_pages')} "
                f"missing between PDF pages {gap.get('after_pdf_page')} "
                f"and {gap.get('before_pdf_page')} (printed "
                f"{gap.get('printed_before')} -> "
                f"{gap.get('printed_after')})" for gap in gaps)
            lines.append(
                f"- `{item['paper']}`: {detail}. Questions were extracted "
                "from the available pages; blocks after the gap were not "
                "assigned to any question.")
    else:
        lines.append("None.")
    lines += ["", "## Needs fix", ""]
    if not report["needs_fix"]:
        lines.append("None.")
    for row in report["needs_fix"][:250]:
        lines.append(
            f"- `{row['id']}` ({row['marks']} marks): "
            + "; ".join(row["reasons"]))
    if len(report["needs_fix"]) > 250:
        lines.append(
            f"- … and {len(report['needs_fix']) - 250} more in "
            "`gate1_report.json`")
    lines += [
        "",
        "## Review",
        "",
        f"- Review sheet: `{report['review_sheet']}`",
        f"- By paper: `{BANK / 'review' / 'index_by_paper.html'}`",
        f"- Marks table: `{report['marks_csv']}`",
        f"- Questions: `{report['questions_dir']}`",
        f"- Assets: `{report['assets_dir']}`",
        "",
        "Gate A is **not approved**. Review the sheet, correct marks/assets "
        "and record the owner approval in `bank/approvals.json`.",
        "",
    ]
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--papers", nargs="*", default=None)
    args = parser.parse_args()
    result = build(args.papers)
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
