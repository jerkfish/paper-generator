"""
V5 assembly for MAT423 Linear Algebra I seeds 1-3.

Each seed follows the current MAT423 format profile:

* five (5) structured questions, QUESTION 1..5;
* five distinct current-format source papers (2021-2026) whose printed
  per-question marks sum exactly to 100 marks (11-27 each, no tolerance);
* duration 3 HOURS.

Every slot is filled by an approved past-paper question with a usable
model_unofficial answer. Generated scheme answers are mathematics notation
only (LaTeX), as detailed as possible, per owner instruction 2026-12-30.

Run:
    uv run python -m src.subjects.mat423.assemble_v5 --seeds 1-3
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import html
import json
import re
import random
import zipfile
from collections import Counter
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path

import docx
import pymupdf
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Inches, Pt

from src import config
from src.assemble.pdf_export import export_pdf
from src.assemble.recycle import rewrite_references
from src.bank.store import BankStore, load_json, save_json
from src.subjects.mat133.render_v5 import (
    _marks_line,
    _omml_element,
    _plain_math,
    _set_run_font,
)
from src.subjects.mat423 import roles

SUBJECT = "MAT423"
TRACKING = config.TRACKING_DIR / "mat423"
BANK = TRACKING / "bank"
FORMAT = TRACKING / "format_profile.json"
PAPER_TEMPLATE = (config.subject_reference_dir(SUBJECT) /
                  "MAT423 TEMPLATE.docx")
SCHEME_TEMPLATE = config.subject_reference_dir(SUBJECT) / "MAT423 SCHEME.docx"
OUT = config.PROJECT_ROOT / "outputs" / "review" / "mat423_v2" / "seeds"
CACHE = OUT / "_math"
DIAGRAMS_DIR = TRACKING / "diagrams" / "scheme"
REUSE_CAP = roles.REUSE_CAP
QUESTION_COUNT = roles.QUESTION_COUNT
TOTAL_MARKS = roles.TOTAL_MARKS
FORBIDDEN = (
    "CSC662", "CSC510", "CSC435", "MAT421", "CSC520", "needs_fix",
    "placeholder", "TODO", "data/reference", "Ground Truth",
    "Marking points", "mermaid", "```",
)
APPENDIX_MARKERS = ()


def _now() -> str:
    return datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def _today() -> str:
    return datetime.now(timezone.utc).strftime('%Y-%m-%d')


def clean_text(text: str) -> str:
    """Normalise whitespace; keep asset placeholders for the renderer."""
    value = str(text or '').replace('\r', '\n')
    value = re.sub(r'[ \t]+\n', '\n', value)
    value = re.sub(r'\n{3,}', '\n\n', value)
    return value.strip()


def _strip_outer_braces(value: str) -> str:
    value = str(value or "").strip()
    while value.startswith("{") and value.endswith("}"):
        depth = 0
        ok = True
        for index, char in enumerate(value):
            if char == "{":
                depth += 1
            elif char == "}":
                depth -= 1
                if depth < 0 or (depth == 0 and index != len(value) - 1):
                    ok = False
                    break
        if not ok or depth != 0:
            break
        value = value[1:-1].strip()
    return value


_ARRAY_RE = re.compile(
    r"\\begin\{array\}\s*\{[^{}]*\}(.*?)\\end\{array\}", re.S)


def _unwrap_arrays(text: str) -> str:
    """Replace single-row ``array`` groups with their content."""
    def repl(match):
        body = match.group(1)
        if "\\\\" in body:
            return match.group(0)
        cells = [_strip_outer_braces(cell) for cell in body.split("&")]
        cells = [cell.strip() for cell in cells if cell.strip()]
        return " ".join(cells)
    value = str(text or "")
    previous = None
    while value != previous:
        previous = value
        value = _ARRAY_RE.sub(repl, value)
    return value


def _find_inline_cases(line: str):
    for match in re.finditer(r"\$([^$\n]+)\$", str(line or "")):
        parsed = _split_cases(match.group(1))
        if parsed and len(parsed[1]) > 1:
            return match, parsed
    return None


def _questions() -> dict[str, dict]:
    store = BankStore(BANK)
    assets = {str(row["id"]): row for row in store.assets()}
    answers = store.answers_by_question()
    rows = {}
    for question in store.questions():
        if question.get("status") != "approved":
            continue
        row = dict(question)
        row["_assets"] = [
            assets[aid] for aid in question.get("assets") or []
            if aid in assets and assets[aid].get("verdict") == "approved"]
        row["_answer"] = answers.get(question["id"])
        rows[question["id"]] = row
    return rows


def _tie(seed: int, slot: str, qid: str) -> str:
    return hashlib.sha1(f"{seed}:{slot}:{qid}".encode("utf-8")).hexdigest()


@lru_cache(maxsize=8)
def build_plans(seed_count: int = 3) -> list[dict]:
    """Build deterministic sum-exact approved-only plans for MAT423 seeds."""
    questions = _questions()
    plans = roles.build_plans(
        seed_count=seed_count, questions=list(questions.values()),
        require_usable_answers=True)
    for plan in plans:
        fig_n = 0
        table_n = 0
        for row in plan['slots']:
            question = questions[row['question_id']]
            labels = {}
            for aid in question.get('assets') or []:
                asset = _asset_by_id(question, aid)
                if asset is None:
                    continue
                old = str(asset.get('label') or asset.get('caption')
                          or '').strip()
                if str(asset.get('kind')) == 'table':
                    table_n += 1
                    new = f'Table {table_n}'
                else:
                    fig_n += 1
                    new = f'Figure {fig_n}'
                labels[aid] = {'old': old, 'new': new}
            row['asset_labels'] = labels
            row['role'] = row.get('slot')
        plan['selection'] = 'sum_exact_structured_10_distinct_papers'
        plan['asset_renumbering'] = 'sequential'
    return plans


# ---------------------------------------------------------------------------
# assets and helpers
# ---------------------------------------------------------------------------

def _mapping_for_slot(slot: dict) -> dict[str, str]:
    mapping = {}
    for info in (slot.get("asset_labels") or {}).values():
        old = str(info.get("old") or "").strip()
        match = re.match(r"(?i)^(figure|table)\s+(\d+)$", old)
        if not match:
            continue
        key = f"{match.group(1).title()} {int(match.group(2))}"
        mapping[key] = info.get("new", key)
    return mapping


def _rewrite_slot_text(text: str, slot: dict) -> str:
    mapping = _mapping_for_slot(slot)
    cleaned = clean_text(text)
    return rewrite_references(cleaned, mapping) if mapping else cleaned


def _asset_by_id(question: dict, aid: str) -> dict | None:
    for asset in question.get("_assets") or []:
        if asset.get("id") == aid:
            return asset
    return None


def _owner_recreation_text(asset: dict) -> str:
    name = asset.get("owner_recreation_html")
    if not name:
        return ""
    path = BANK / "review" / "owner_recreations" / Path(str(name)).name
    if not path.is_file():
        return ""
    raw = path.read_text(encoding="utf-8", errors="replace")
    raw = re.sub(r"<(style|script|title)[^>]*>.*?</\1>", " ", raw,
                 flags=re.S | re.I)
    text = re.sub(r"<[^>]+>", " ", raw)
    return " ".join(html.unescape(text).split())


def _has_baked_label(asset: dict) -> bool:
    old = str(asset.get("label") or "").strip()
    match = re.match(r"(?i)^(figure|table)\s+(\d+)$", old)
    if not match:
        return False
    pattern = rf"\b{match.group(1)}\s+{int(match.group(2))}\b"
    return bool(re.search(pattern, _owner_recreation_text(asset), flags=re.I))


def _caption_for_asset(asset: dict, new_label: str) -> str:
    old = str(asset.get('label') or '').strip()
    caption = ' '.join(str(asset.get('caption') or '').split())
    standard = bool(re.match(r'(?i)^(figure|table)\s+\d+$', old))
    if not standard and old:
        if caption and caption.lower() != old.lower():
            return f"{new_label}: {caption}"
        return f"{new_label}: {old}"
    if not caption and not standard:
        return ''
    if not caption:
        return new_label
    if old and caption.lower().startswith(old.lower()):
        return new_label + caption[len(old):]
    if re.match(r'(?i)^(figure|table)\s+\d+$', caption):
        return re.sub(r'(?i)^(figure|table)\s+\d+', new_label, caption)
    return f"{new_label}: {caption}"


def _add_asset(doc, asset: dict, info: dict, *,
               max_width_cm: float = 12.5,
               max_height_cm: float = 8.0) -> None:
    new_label = str(info.get("new") or asset.get("label") or "")
    caption = _caption_for_asset(asset, new_label)
    path = Path(str(asset.get("path") or ""))
    if not path.is_file():
        return
    try:
        from PIL import Image
        with Image.open(path) as image:
            width_px, height_px = image.size
        width_cm = max_width_cm
        height_cm = width_cm * height_px / max(1, width_px)
        if height_cm > max_height_cm:
            height_cm = max_height_cm
            width_cm = height_cm * width_px / max(1, height_px)
    except Exception:
        width_cm, height_cm = max_width_cm, None
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(5)
    p.paragraph_format.space_after = Pt(2)
    p.paragraph_format.line_spacing = 1.5
    p.paragraph_format.keep_with_next = bool(caption)
    if height_cm:
        p.add_run().add_picture(str(path), width=Cm(width_cm),
                                height=Cm(height_cm))
    else:
        p.add_run().add_picture(str(path), width=Cm(width_cm))
    if caption:
        cap = doc.add_paragraph()
        cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
        cap.paragraph_format.space_before = Pt(0)
        cap.paragraph_format.space_after = Pt(6)
        cap.paragraph_format.line_spacing = 1.5
        cap.paragraph_format.keep_together = True
        run = cap.add_run(caption)
        _set_run_font(run, 8.5, italic=True)


def _marks(doc, marks: int) -> None:
    _marks_line(doc, marks)
    doc.paragraphs[-1].paragraph_format.line_spacing = 1.5


def _strip_marks(text: str) -> str:
    value = re.sub(r"\(\s*\d+(?:\.\d+)?\s*marks?\s*\)", "",
                   str(text or ""), flags=re.I)
    return value.strip()


MATH_RE = re.compile(
    r"\$\$(.+?)\$\$|\$([^$]+?)\$|\\\((.+?)\\\)|\\\[(.+?)\\\]", re.S)
PROSE_RE = re.compile(
    r"\b(the|and|so|then|thus|need|where|with|for|is|are|or|hence|"
    r"since|if|let|from|gives|answer|mark|marks|find|state|determine)\b",
    re.I)


def _add_math(p, latex: str, cache: Path, key: str, *,
              display: bool = False, max_width_cm: float = 6.0) -> None:
    """Insert a native Word equation, preserving matrix row separators."""
    value = str(latex or "").strip()
    if _split_cases(value):
        run = p.add_run(_plain_math(value))
        _set_run_font(run)
        return
    element = _omml_element(value)
    if element is None:
        run = p.add_run(_plain_math(value))
        _set_run_font(run)
        return
    p._p.append(copy.deepcopy(element))


def _add_rich_text(p, text: str, cache: Path, key: str,
                   size: float = 10.5, *, bold: bool = False,
                   italic: bool = False) -> None:
    """Add text with inline/display ``$...$`` maths as native Word equations.

    Unlike the generic mathtext helper, this subject-specific renderer keeps
    ``\\\\`` row separators inside LaTeX matrix environments intact.
    """
    value = str(text or "")
    bullet = ""
    stripped = value.lstrip()
    if stripped.startswith("•"):
        bullet = "• "
        while stripped.startswith("•"):
            stripped = stripped[1:].lstrip()
        value = stripped
        run = p.add_run(bullet)
        _set_run_font(run, size, bold=bold, italic=italic)
    if ("$" not in value and "\\(" not in value and "\\[" not in value
            and re.search(r"\\[A-Za-z]+", value)):
        if PROSE_RE.search(value):
            run = p.add_run(_plain_math(value))
            _set_run_font(run, size, bold=bold, italic=italic)
        else:
            _add_math(p, value.strip(), cache, key)
        return
    position = 0
    for match in MATH_RE.finditer(value):
        plain = value[position:match.start()]
        if plain:
            run = p.add_run(plain)
            _set_run_font(run, size, bold=bold, italic=italic)
        latex = next(group for group in match.groups()
                     if group is not None)
        _add_math(p, latex, cache, key)
        position = match.end()
    tail = value[position:]
    if tail:
        run = p.add_run(tail)
        _set_run_font(run, size, bold=bold, italic=italic)


def _split_cases(latex: str) -> tuple[str, list[list[str]]] | None:
    """Return ``(prefix, rows)`` for a LaTeX cases/array expression."""
    match = re.search(r"\\begin\{(array|cases)\}", str(latex or ""))
    if not match:
        return None
    env = match.group(1)
    raw_prefix = str(latex)[:match.start()].strip()
    if env == "array" and not raw_prefix.endswith(("\\{", "\\lbrace")):
        # Only an array immediately preceded by an opening brace is piecewise
        # cases. A set containing a matrix (e.g. ``\left\{\left[
        # \begin{array}...\right]\right\}``) or a plain array is rendered by
        # the OMML converter with its rows/columns intact.
        return None
    prefix = raw_prefix
    prefix = re.sub(r"\\left\s*\\\{?\s*$", "", prefix).strip()
    start = match.end()
    if env == "array":
        brace = re.match(r"\s*\{[^{}]*\}", str(latex)[start:])
        if brace:
            start += brace.end()
    end = str(latex).find(f"\\end{{{env}}}", start)
    if end == -1:
        return None
    body = str(latex)[start:end]
    rows = []
    for raw_row in re.split(r"\\\\", body):
        cells = [cell.strip() for cell in raw_row.split("&")]
        cells = [cell for cell in cells if cell]
        if cells:
            rows.append(cells)
    if not rows:
        return None
    return prefix, rows


def _clean_case_cell(cell: str) -> str:
    value = _strip_outer_braces(str(cell or "").strip())
    value = re.sub(r"^\s*\[[^\]]*\]\s*", "", value)
    value = re.sub(r"^[,;]\s*", "", value)
    value = re.sub(
        r"\\[dt]?frac\s*\{\s*([^{}]*?)\s*\}\s*\{\s*([^{}]*?)\s*\}",
        r"\\frac{\1}{\2}", value)
    value = re.sub(r"\\[dt]?frac\s*(\d)\s*(\d)",
                   r"\\frac{\1}{\2}", value)
    value = re.sub(r"\\[dt]?frac", r"\\frac", value)
    value = re.sub(r"\\([A-Za-z]+)\s+\{", r"\\\1{", value)
    value = re.sub(r"\{\s*([^{}]*?)\s*\}", r"{\1}", value)
    value = re.sub(r"\\text\{([^{}]*?)\}", r"\1", value)
    value = re.sub(r"\\mathrm\{([^{}]*?)\}", r"\1", value)
    value = re.sub(r"\s+", " ", value).strip()
    return value


def _case_math(cell: str) -> str:
    value = _clean_case_cell(cell)
    value = re.sub(r"\s*\^\s*", "^", value)
    value = re.sub(r"\s*_\s*", "_", value)
    return value


def _add_piecewise(doc, latex: str, cache: Path, key: str,
                   *, size: float = 10.5, line_spacing: float = 1.5,
                   left_indent: float = 0.55) -> bool:
    parsed = _split_cases(latex)
    if not parsed:
        return False
    prefix, rows = parsed
    for index, cells in enumerate(rows):
        p = doc.add_paragraph()
        pf = p.paragraph_format
        pf.left_indent = Inches(left_indent)
        pf.space_before = Pt(2 if index == 0 else 0)
        pf.space_after = Pt(0)
        pf.line_spacing = line_spacing
        pf.keep_together = True
        pf.keep_with_next = index < len(rows) - 1
        if index == 0:
            if prefix:
                _add_rich_text(p, "$" + _case_math(prefix) + "$",
                               cache, key, size=size)
                run = p.add_run("  { ")
                _set_run_font(run, size)
            else:
                run = p.add_run("{ ")
                _set_run_font(run, size)
        else:
            run = p.add_run("    ")
            _set_run_font(run, size)
        expression = cells[0]
        _add_rich_text(p, "$" + _case_math(expression) + "$",
                       cache, key, size=size)
        if len(cells) > 1:
            run = p.add_run("     ")
            _set_run_font(run, size)
            condition = _plain_math(_clean_case_cell(cells[1]))
            condition = re.sub(r"\(([-+]?\d+)\)/\(([-+]?\d+)\)",
                               r"\1/\2", condition)
            run = p.add_run(condition)
            _set_run_font(run, size)
    return True


def _split_top_level_equals(value: str) -> list[str]:
    parts = []
    start = 0
    braces = 0
    delimiters = 0
    index = 0
    length = len(value)
    while index < length:
        if value.startswith("\\left", index):
            following = value[index + 5:index + 6]
            if not following.isalpha():
                delimiters += 1
                index += 5
                continue
        if value.startswith("\\right", index):
            following = value[index + 6:index + 7]
            if not following.isalpha():
                delimiters = max(0, delimiters - 1)
                index += 6
                continue
        char = value[index]
        if char == "{":
            braces += 1
        elif char == "}":
            braces = max(0, braces - 1)
        elif char == "=" and braces == 0 and delimiters == 0:
            parts.append(value[start:index].strip())
            start = index + 1
        index += 1
    parts.append(value[start:].strip())
    return parts


def _matching_brace_end(text: str, open_index: int) -> int:
    depth = 0
    index = open_index
    while index < len(text):
        char = text[index]
        if char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0:
                return index
        index += 1
    return -1


def _unwrap_long_boxed(latex: str, max_len: int = 80) -> str:
    """Remove \\boxed{...} around long final statements so they can wrap."""
    value = str(latex or "")
    changed = True
    while changed:
        changed = False
        index = value.find("\\boxed{")
        while index != -1:
            open_index = value.find("{", index)
            end = _matching_brace_end(value, open_index)
            if end == -1:
                break
            content = value[open_index + 1:end]
            if len(content) > max_len:
                value = value[:index] + content + value[end + 1:]
                changed = True
                break
            index = value.find("\\boxed{", end + 1)
    return value


def _mark_text_breaks(latex: str) -> str:
    """Insert break markers after top-level \\text{...} groups."""
    value = str(latex or "")
    out: list[str] = []
    index = 0
    brace = 0
    env = 0
    delim = 0
    while index < len(value):
        if value.startswith("\\begin{", index):
            env += 1
            out.append("\\begin{")
            index += len("\\begin{")
            continue
        if value.startswith("\\end{", index):
            env = max(0, env - 1)
            out.append("\\end{")
            index += len("\\end{")
            continue
        if (value.startswith("\\left", index)
                and not (index + 5 < len(value)
                         and value[index + 5].isalpha())):
            delim += 1
            out.append("\\left")
            index += 5
            continue
        if (value.startswith("\\right", index)
                and not (index + 6 < len(value)
                         and value[index + 6].isalpha())):
            delim = max(0, delim - 1)
            out.append("\\right")
            index += 6
            continue
        char = value[index]
        if char == "{":
            brace += 1
            out.append(char)
            index += 1
            continue
        if char == "}":
            brace = max(0, brace - 1)
            out.append(char)
            index += 1
            continue
        if (brace == 0 and env == 0 and delim == 0
                and value.startswith("\\text{", index)):
            open_index = value.find("{", index)
            end = _matching_brace_end(value, open_index)
            if end != -1:
                content = value[open_index + 1:end]
                out.append(value[index:end + 1])
                rest = value[end + 1:]
                if (len(content.strip()) >= 8 and rest.strip()
                        and not rest.lstrip().startswith((
                            ",", ";", ".", ":", ")", "\\right"))):
                    out.append(" \\BREAK ")
                index = end + 1
                continue
        out.append(char)
        index += 1
    return "".join(out)


def _display_len(value: str) -> int:
    """Approximate visible width of a LaTeX line (matrices count compactly)."""
    text = str(value or "")
    text = re.sub(r"\\begin\{[^}]+\}(?:\{[^}]*\})?", "", text)
    text = re.sub(r"\\end\{[^}]+\}", "", text)
    text = re.sub(r"\\[A-Za-z]+", "", text)
    text = re.sub(r"[{}&]", " ", text)
    text = re.sub(r"\s+", " ", text)
    return len(text.strip())


def _split_display_lines(latex: str, max_chars: int = 85) -> list[str]:
    """Break a long display equation at top-level separators.

    Separators inside ``\\text{...}``, nested matrix environments or
    ``\\left...\\right`` delimiters are ignored, so matrices stay intact and
    multiple matrices/products can wrap onto continuation lines.
    """
    value = " ".join(_mark_text_breaks(
        _unwrap_long_boxed(str(latex or ""))).split())
    if _display_len(value) <= max_chars:
        return [" ".join(value.replace("\\BREAK", " ").split())]
    pieces: list[str] = []
    start = 0
    index = 0
    brace = 0
    env = 0
    delim = 0
    while index < len(value):
        if value.startswith("\\begin{", index):
            env += 1
            index += len("\\begin{")
            continue
        if value.startswith("\\end{", index):
            env = max(0, env - 1)
            index += len("\\end{")
            continue
        if (value.startswith("\\left", index)
                and not (index + 5 < len(value)
                         and value[index + 5].isalpha())):
            delim += 1
            index += 5
            continue
        if (value.startswith("\\right", index)
                and not (index + 6 < len(value)
                         and value[index + 6].isalpha())):
            delim = max(0, delim - 1)
            index += 6
            continue
        char = value[index]
        if char == "{":
            brace += 1
            index += 1
            continue
        if char == "}":
            brace = max(0, brace - 1)
            index += 1
            continue
        if brace == 0 and env == 0 and delim == 0:
            if value.startswith("\\BREAK", index):
                piece = value[start:index].strip()
                if piece:
                    pieces.append(piece)
                index += len("\\BREAK")
                start = index
                continue
            matched = None
            for token in ("\\Rightarrow", "\\implies", "\\iff",
                          "\\Leftrightarrow", "\\quad", "\\qquad",
                          "=", ",", ";"):
                if value.startswith(token, index):
                    matched = token
                    break
            if matched:
                if matched in (",", ";", "\\quad", "\\qquad"):
                    end = index + len(matched)
                    piece = value[start:end].strip()
                    if piece:
                        pieces.append(piece)
                    start = end
                else:
                    piece = value[start:index].strip()
                    if piece:
                        pieces.append(piece)
                    start = index
                index += len(matched)
                continue
        index += 1
    tail = value[start:].strip()
    if tail:
        pieces.append(tail)
    if not pieces:
        return [value]
    lines: list[str] = []
    current = ""
    for piece in pieces:
        candidate = piece if not current else current + " " + piece
        if current and _display_len(candidate) > max_chars:
            lines.append(current)
            current = piece
        else:
            current = candidate
    if current:
        lines.append(current)
    cleaned = [" ".join(line.replace("\\BREAK", " ").split())
               for line in lines if line.strip()]
    return cleaned or [value.replace("\\BREAK", " ").strip()]


def _split_top_level_math(body: str, separator: str) -> list[str]:
    """Split an aligned equation block at top-level separators only.

    Row separators (``\\\\``) and alignment tabs (``&``) inside nested
    environments such as bmatrix/pmatrix/vmatrix/array/cases belong to those
    matrices and must not split the aligned row.
    """
    parts: list[str] = []
    start = 0
    index = 0
    env_depth = 0
    while index < len(body):
        if body.startswith("\\begin{", index):
            env_depth += 1
            index += len("\\begin{")
            continue
        if body.startswith("\\end{", index):
            env_depth = max(0, env_depth - 1)
            index += len("\\end{")
            continue
        if env_depth == 0 and body.startswith(separator, index):
            parts.append(body[start:index])
            index += len(separator)
            if separator == "\\\\" and index < len(body) and body[index] == "[":
                close = body.find("]", index)
                if close != -1:
                    index = close + 1
            start = index
            continue
        index += 1
    parts.append(body[start:])
    return parts


def _split_aligned(latex: str) -> list[str] | None:
    """Split a ``\\begin{aligned}...\\end{aligned}`` block into lines."""
    match = re.search(r"\\begin\{(aligned|align\*?|split)\}", str(latex))
    if not match:
        return None
    env = match.group(1)
    end_token = f"\\end{{{env}}}"
    start = match.end()
    end = str(latex).find(end_token, start)
    if end == -1:
        return None
    body = str(latex)[start:end]
    lines = []
    for row in _split_top_level_math(body, "\\\\"):
        cells = [cell.strip() for cell in _split_top_level_math(row, "&")]
        line = " ".join(cell for cell in cells if cell).strip()
        if line:
            lines.append(line)
    return lines or None


def _normalise_math_spacing(latex: str) -> str:
    """Replace LaTeX control-space ``\\ `` with a no-break space.

    Whitespace collapsing turns a trailing ``\\ `` into a lone backslash, so
    normalise it before wrapping; ``~`` converts to the same MathML no-break
    space as ``\\ `` without depending on a trailing space.
    """
    return re.sub(r"(?<!\\)\\ ", "~", str(latex or ""))


def _render_display_block(doc, latex: str, cache: Path, key: str,
                          *, size: float = 10.5,
                          line_spacing: float = 1.5) -> None:
    latex = _normalise_math_spacing(_unwrap_arrays(latex))
    if _split_cases(latex):
        if _add_piecewise(doc, latex, cache, key, size=size,
                          line_spacing=line_spacing):
            return
    aligned = _split_aligned(latex)
    if aligned:
        lines = []
        for row in aligned:
            lines.extend(_split_display_lines(row))
    else:
        lines = _split_display_lines(latex)
    for index, line in enumerate(lines):
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        pf = p.paragraph_format
        pf.space_before = Pt(2 if index == 0 else 0)
        pf.space_after = Pt(2 if index == len(lines) - 1 else 0)
        pf.line_spacing = line_spacing
        pf.keep_together = True
        pf.keep_with_next = index < len(lines) - 1
        visible = _display_len(line)
        line_size = size if visible <= 95 else max(
            6.5, size * 90 / max(1, visible))
        _add_rich_text(p, "$$\n" + line + "\n$$", cache, key,
                       size=line_size)


def _add_question_text(doc, text: str, cache: Path, qid: str,
                       *, prefix: str = "", size: float = 10.5,
                       line_spacing: float = 1.5) -> None:
    """Render cleaned question text with display equations as OMML."""
    lines = _strip_marks(clean_text(text)).splitlines()
    index = 0
    first_line = True

    def add_prefix(p) -> None:
        if not prefix:
            return
        run = p.add_run(prefix)
        _set_run_font(run, size, bold=True)
        run = p.add_run("\t")
        _set_run_font(run, size)

    def emit_line(value: str, *, with_prefix: bool) -> None:
        value = value.strip()
        if not value:
            return
        p = doc.add_paragraph()
        pf = p.paragraph_format
        pf.left_indent = Inches(0.55)
        if with_prefix:
            pf.first_line_indent = Inches(-0.32)
        pf.space_before = Pt(2 if with_prefix else 0)
        pf.space_after = Pt(0)
        pf.line_spacing = line_spacing
        pf.keep_together = True
        if with_prefix:
            add_prefix(p)
        _add_rich_text(p, value, cache, qid, size=size)

    def emit_labelled_display(latex: str) -> None:
        p = doc.add_paragraph()
        pf = p.paragraph_format
        pf.left_indent = Inches(0.55)
        pf.first_line_indent = Inches(-0.32)
        pf.space_before = Pt(2)
        pf.space_after = Pt(0)
        pf.line_spacing = line_spacing
        pf.keep_together = True
        add_prefix(p)
        _add_rich_text(p, "$$\n" + latex + "\n$$", cache, qid, size=size)

    def emit_label_only() -> None:
        p = doc.add_paragraph()
        pf = p.paragraph_format
        pf.left_indent = Inches(0.55)
        pf.first_line_indent = Inches(-0.32)
        pf.space_before = Pt(2)
        pf.space_after = Pt(0)
        pf.line_spacing = line_spacing
        pf.keep_with_next = True
        add_prefix(p)

    while index < len(lines):
        line = _unwrap_arrays(lines[index].rstrip())
        stripped = line.strip()
        if not stripped:
            index += 1
            continue
        if stripped == "$$":
            block = []
            index += 1
            while index < len(lines) and lines[index].strip() != "$$":
                block.append(lines[index])
                index += 1
            if index < len(lines):
                index += 1
            latex = _unwrap_arrays("\n".join(block).strip())
            simple = (not _split_cases(latex)
                      and not _split_aligned(latex)
                      and len(_split_display_lines(latex)) <= 1)
            if first_line and prefix and simple:
                emit_labelled_display(latex)
            else:
                if first_line and prefix:
                    emit_label_only()
                _render_display_block(doc, latex, cache, qid, size=size,
                                      line_spacing=line_spacing)
            first_line = False
            continue
        if (stripped.startswith("$$") and stripped.endswith("$$")
                and len(stripped) > 4):
            _render_display_block(doc, stripped[2:-2], cache, qid, size=size,
                                  line_spacing=line_spacing)
            first_line = False
            index += 1
            continue
        inline = _find_inline_cases(stripped)
        if inline:
            match, _parsed = inline
            before = stripped[:match.start()].strip()
            after = stripped[match.end():].strip()
            if before:
                emit_line(before, with_prefix=first_line)
            elif first_line and prefix:
                emit_label_only()
            _add_piecewise(doc, match.group(1), cache, qid, size=size,
                           line_spacing=line_spacing, left_indent=0.55)
            first_line = False
            if after:
                emit_line(after, with_prefix=False)
            index += 1
            continue
        emit_line(stripped, with_prefix=first_line)
        first_line = False
        index += 1


def _strip_asset_placeholders(text: str, assets: list[dict]) -> str:
    value = str(text or '')
    for asset in assets:
        old = str(asset.get('label') or '').strip()
        if old:
            value = re.sub(
                r"\[\s*" + re.escape(old) + r"\s*\]", "", value,
                flags=re.I)
    value = re.sub(r"\[\s*(?:Figure|Table)\s+\d+\s*\]", "", value,
                   flags=re.I)
    return value


def _old_labels_in(text: str, assets: list[dict]) -> list[str]:
    found: list[tuple[int, str]] = []
    raw = str(text or '')
    for asset in assets:
        old = str(asset.get('label') or '').strip()
        if not old:
            continue
        standard = re.match(r'(?i)^(figure|table)\s+(\d+)$', old)
        if standard:
            pattern = (rf"\b{standard.group(1)}\s+"
                       rf"{int(standard.group(2))}\b")
        else:
            pattern = (r"\[\s*" + re.escape(old) + r"\s*\]|"
                       r"\b" + re.escape(old) + r"\b")
        match = re.search(pattern, raw, flags=re.I)
        if match:
            found.append((match.start(), str(asset['id'])))
    seen: set[str] = set()
    ordered: list[str] = []
    for _pos, aid in sorted(found):
        if aid not in seen:
            seen.add(aid)
            ordered.append(aid)
    return ordered


# ---------------------------------------------------------------------------
# paper rendering
# ---------------------------------------------------------------------------

def _add_question(doc, question: dict, slot: dict, number: int,
                  cache: Path) -> None:
    qid = str(question["id"])
    heading = doc.add_paragraph()
    heading.paragraph_format.space_before = Pt(8)
    heading.paragraph_format.space_after = Pt(3)
    heading.paragraph_format.line_spacing = 1.5
    heading.paragraph_format.keep_with_next = True
    if number == 1:
        heading.paragraph_format.page_break_before = True
    run = heading.add_run(f"QUESTION {number}")
    _set_run_font(run, 11, bold=True)
    assets = list(question.get("_assets") or [])
    labels = slot.get("asset_labels") or {}
    inserted: set[str] = set()

    def insert_assets(text: str) -> None:
        for aid in _old_labels_in(text, assets):
            if aid in inserted:
                continue
            asset = _asset_by_id(question, aid)
            if asset is not None:
                _add_asset(doc, asset, labels.get(aid) or {})
                inserted.add(aid)

    def display_text(raw: str) -> str:
        cleaned = _rewrite_slot_text(raw, slot)
        return _strip_asset_placeholders(cleaned, assets)

    def emit_block(raw: str, prefix: str) -> None:
        display = display_text(raw)
        if clean_text(display):
            _add_question_text(doc, display, cache, qid, prefix=prefix)
        elif prefix:
            p = doc.add_paragraph()
            p.paragraph_format.line_spacing = 1.5
            run = p.add_run(prefix)
            _set_run_font(run, 10.5, bold=True)
        insert_assets(raw)

    stem = str(question.get("stem") or "")
    if clean_text(display_text(stem)):
        _add_question_text(doc, display_text(stem), cache, qid)
        insert_assets(stem)
    parts = list(question.get("parts") or [])
    for part in parts:
        label = str(part.get("label") or "")
        intro = str(part.get("text") or "")
        subparts = list(part.get("subparts") or [])
        if subparts:
            emit_block(intro, f"{label})" if label else "")
            for sub in subparts:
                sub_label = str(sub.get("label") or "")
                sub_text = str(sub.get("text") or "")
                emit_block(sub_text, f"{sub_label})" if sub_label else "")
                if int(sub.get("marks") or 0) > 0:
                    _marks(doc, int(sub["marks"]))
            if all(int(sub.get("marks") or 0) <= 0 for sub in subparts):
                if int(part.get("marks") or 0) > 0:
                    _marks(doc, int(part["marks"]))
        else:
            emit_block(intro, f"{label})" if label else "")
            if int(part.get("marks") or 0) > 0:
                _marks(doc, int(part["marks"]))
    if parts and sum(int(p.get("marks") or 0) for p in parts) == 0:
        if int(question.get("marks") or 0) > 0:
            _marks(doc, int(question["marks"]))
    for aid in question.get("assets") or []:
        if aid in inserted:
            continue
        asset = _asset_by_id(question, aid)
        if asset is not None:
            _add_asset(doc, asset, labels.get(aid) or {})
            inserted.add(aid)


def build_paper(plan: dict, out_dir: Path) -> Path:
    questions = _questions()
    target = out_dir / "paper.docx"
    document = docx.Document(str(PAPER_TEMPLATE))
    for index, slot in enumerate(plan["slots"], start=1):
        question = questions[slot["question_id"]]
        _add_question(document, question, slot, index, CACHE)
    end = document.add_paragraph()
    end.alignment = WD_ALIGN_PARAGRAPH.CENTER
    end.paragraph_format.space_before = Pt(18)
    end.paragraph_format.line_spacing = 1.5
    run = end.add_run("END OF QUESTION PAPER")
    _set_run_font(run, 10.5, bold=True)
    document.save(str(target))
    return target


# ---------------------------------------------------------------------------
# scheme rendering
# ---------------------------------------------------------------------------

def _scheme_document() -> docx.Document:
    document = docx.Document(str(SCHEME_TEMPLATE))
    body = document.element.body
    children = list(body.iterchildren())
    for index, child in enumerate(children[:-1]):
        if child.tag != qn("w:p"):
            continue
        ppr = child.find(qn("w:pPr"))
        if ppr is None or ppr.find(qn("w:sectPr")) is None:
            continue
        following = children[index + 1]
        if following.tag != qn("w:p"):
            break
        if not any((node.text or "").strip()
                   for node in following.iter(qn("w:t"))):
            body.remove(following)
        break
    return document


def _md_math_text(text: str) -> str:
    def repl(match):
        value = match.group(1)
        value = re.sub(
            r"\\[dt]?frac\s*\{\s*([^{}]*?)\s*\}\s*\{\s*([^{}]*?)\s*\}",
            r"\\frac{\1}{\2}", value)
        value = re.sub(r"\\[dt]?frac\s*(\d)\s*(\d)",
                       r"\\frac{\1}{\2}", value)
        try:
            return _plain_math(value)
        except Exception:
            return value
    return re.sub(r"\$([^$\n]+)\$", repl, str(text or ""))


def _table_cells(line: str) -> list[str]:
    value = line.strip()
    if value.startswith("|"):
        value = value[1:]
    if value.endswith("|"):
        value = value[:-1]
    return [cell.strip() for cell in value.split("|")]


def _is_table_separator(line: str) -> bool:
    cells = _table_cells(line)
    return bool(cells) and all(
        re.fullmatch(r":?-{3,}:?", cell) for cell in cells)


def _set_table_borders(table) -> None:
    borders = OxmlElement("w:tblBorders")
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        element = OxmlElement(f"w:{edge}")
        element.set(qn("w:val"), "single")
        element.set(qn("w:sz"), "4")
        element.set(qn("w:space"), "0")
        element.set(qn("w:color"), "606060")
        borders.append(element)
    table._tbl.tblPr.append(borders)


def _shade_cell(cell, fill: str) -> None:
    shading = OxmlElement("w:shd")
    shading.set(qn("w:val"), "clear")
    shading.set(qn("w:color"), "auto")
    shading.set(qn("w:fill"), fill)
    cell._tc.get_or_add_tcPr().append(shading)


def _add_markdown_table(doc, headers: list[str], rows: list[list[str]],
                        size: float = 8.2) -> None:
    columns = len(headers)
    table = doc.add_table(rows=1, cols=columns)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    _set_table_borders(table)
    margins = OxmlElement("w:tblCellMar")
    for edge, width in (("top", 25), ("bottom", 25),
                        ("left", 70), ("right", 70)):
        element = OxmlElement(f"w:{edge}")
        element.set(qn("w:w"), str(width))
        element.set(qn("w:type"), "dxa")
        margins.append(element)
    table._tbl.tblPr.append(margins)
    section = doc.sections[-1]
    total_cm = (section.page_width - section.left_margin
                - section.right_margin) / 360000
    fractions = [1 / columns] * columns
    if columns == 2:
        fractions = [0.34, 0.66]
    elif columns == 3:
        fractions = [0.24, 0.38, 0.38]
    elif columns == 4:
        fractions = [0.20, 0.22, 0.28, 0.30]

    def fill_row(cells, values, *, header=False):
        for column, (cell, value) in enumerate(zip(cells, values)):
            cell.width = Cm(total_cm * fractions[column])
            paragraph = cell.paragraphs[0]
            paragraph.paragraph_format.space_before = Pt(0)
            paragraph.paragraph_format.space_after = Pt(0)
            paragraph.paragraph_format.line_spacing = 1.5
            run = paragraph.add_run(str(value))
            _set_run_font(run, size, bold=header)

    header_row = table.rows[0]
    fill_row(header_row.cells, headers, header=True)
    for cell in header_row.cells:
        _shade_cell(cell, "D9E2F3")
    tr_pr = header_row._tr.get_or_add_trPr()
    repeat = OxmlElement("w:tblHeader")
    repeat.set(qn("w:val"), "true")
    tr_pr.append(repeat)
    for values in rows:
        values = (list(values) + [""] * columns)[:columns]
        row = table.add_row()
        fill_row(row.cells, values)
        cant_split = OxmlElement("w:cantSplit")
        row._tr.get_or_add_trPr().append(cant_split)
    spacer = doc.add_paragraph()
    spacer.paragraph_format.space_before = Pt(0)
    spacer.paragraph_format.space_after = Pt(2)
    spacer.paragraph_format.line_spacing = 1.5


def _add_code_block(doc, lines: list[str]) -> None:
    for line in lines:
        p = doc.add_paragraph()
        p.paragraph_format.left_indent = Cm(0.7)
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(0)
        p.paragraph_format.line_spacing = 1.5
        run = p.add_run(str(line))
        run.font.name = "Consolas"
        _set_run_font(run, 8.5)


def _add_diagram(doc, path: Path, caption: str) -> None:
    if not path.is_file():
        return
    try:
        from PIL import Image
        with Image.open(path) as image:
            width_px, height_px = image.size
        width_cm = 14.0
        height_cm = width_cm * height_px / max(1, width_px)
        if height_cm > 10.0:
            height_cm = 10.0
            width_cm = height_cm * width_px / max(1, height_px)
    except Exception:
        width_cm, height_cm = 14.0, None
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(4)
    p.paragraph_format.space_after = Pt(2)
    p.paragraph_format.line_spacing = 1.5
    if height_cm:
        p.add_run().add_picture(str(path), width=Cm(width_cm),
                                height=Cm(height_cm))
    else:
        p.add_run().add_picture(str(path), width=Cm(width_cm))
    cap = doc.add_paragraph()
    cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
    cap.paragraph_format.space_before = Pt(0)
    cap.paragraph_format.space_after = Pt(6)
    cap.paragraph_format.line_spacing = 1.5
    cap.paragraph_format.keep_together = True
    run = cap.add_run(caption)
    _set_run_font(run, 8.0, italic=True)


def _mermaid_caption(source: str, fallback: str = "Working diagram") -> str:
    for line in source.splitlines():
        match = re.match(r"%%\s*caption:\s*(.+)", line, re.IGNORECASE)
        if match:
            return match.group(1).strip()
    return fallback


def _md_clean(text: str) -> str:
    value = str(text or "")
    value = value.replace("**", "").replace("__", "")
    value = re.sub(r"`([^`]+)`", r"\1", value)
    return value


def _add_md_paragraph(doc, text: str, cache: Path, key: str,
                      size: float = 9.3, *, indent: float = 0.5,
                      bullet: bool = False, number: str = "",
                      heading: bool = False) -> None:
    paragraph = doc.add_paragraph()
    paragraph.paragraph_format.left_indent = Cm(indent)
    paragraph.paragraph_format.space_before = Pt(3 if heading else 0)
    paragraph.paragraph_format.space_after = Pt(0)
    paragraph.paragraph_format.line_spacing = 1.5
    if heading or str(text).rstrip().endswith(":"):
        paragraph.paragraph_format.keep_with_next = True
    if bullet:
        run = paragraph.add_run("• ")
        _set_run_font(run, size)
    if number:
        run = paragraph.add_run(f"{number} ")
        _set_run_font(run, size, bold=True)
    _add_rich_text(paragraph, _md_clean(text), cache, key, size=size,
                   bold=heading)


def _add_display_math(doc, latex: str, cache: Path, key: str,
                      size: float = 9.6) -> None:
    _render_display_block(doc, latex, cache, key, size=size,
                          line_spacing=1.5)


def _add_markdown_answer(doc, text: str, cache: Path, key: str,
                         *, label: str = "", size: float = 9.4,
                         diagram_paths: dict[str, Path] | None = None) -> None:
    diagram_paths = diagram_paths or {}
    lines = str(text or "").splitlines()
    index = 0
    if label:
        label_p = doc.add_paragraph()
        label_p.paragraph_format.left_indent = Cm(0.4)
        label_p.paragraph_format.space_before = Pt(3)
        label_p.paragraph_format.space_after = Pt(0)
        label_p.paragraph_format.line_spacing = 1.5
        label_p.paragraph_format.keep_with_next = True
        run = label_p.add_run(f"{label})")
        _set_run_font(run, 10, bold=True)
    def emit(value: str, *, indent: float = 0.4) -> None:
        value = value.strip()
        if not value:
            return
        bold_line = (value.startswith("**") and value.endswith("**")
                     and len(value) > 4)
        _add_md_paragraph(doc, value, cache, key, size=size, indent=indent,
                          heading=bold_line)

    pending_display: list[str] | None = None
    while index < len(lines):
        line = lines[index]
        stripped = line.strip()
        if pending_display is not None:
            if "$$" in line:
                before, after = line.split("$$", 1)
                pending_display.append(before)
                _add_display_math(doc, "\n".join(pending_display),
                                  cache, key, size=size)
                pending_display = None
                if after.strip():
                    emit(after)
            else:
                pending_display.append(line)
            index += 1
            continue
        if not stripped:
            index += 1
            continue
        if "$$" in line:
            before, after = line.split("$$", 1)
            if before.strip():
                emit(before)
            if "$$" in after:
                math, rest = after.split("$$", 1)
                _add_display_math(doc, math, cache, key, size=size)
                if rest.strip():
                    emit(rest)
            else:
                pending_display = [after]
            index += 1
            continue
        if stripped.startswith("```"):
            language = stripped[3:].strip().lower()
            block = []
            index += 1
            while index < len(lines) and not lines[index].strip().startswith(
                    "```"):
                block.append(lines[index])
                index += 1
            index += 1
            source = "\n".join(block).strip()
            if language == "mermaid":
                digest = hashlib.sha1(source.encode("utf-8")).hexdigest()[:16]
                path = diagram_paths.get(digest)
                if path is not None and Path(path).is_file():
                    _add_diagram(doc, Path(path), _mermaid_caption(source))
                else:
                    _add_code_block(doc, block)
            else:
                _add_code_block(doc, block)
            continue
        if "|" in line and index + 1 < len(lines) and _is_table_separator(
                lines[index + 1]):
            headers = [_md_math_text(_md_clean(cell))
                       for cell in _table_cells(line)]
            rows = []
            index += 2
            while index < len(lines):
                candidate = lines[index].strip()
                if not candidate or "|" not in candidate:
                    break
                rows.append([_md_math_text(_md_clean(cell))
                             for cell in _table_cells(candidate)])
                index += 1
            _add_markdown_table(doc, headers, rows, size=size - 0.8)
            continue
        heading = re.match(r"^(#{2,4})\s+(.*)$", stripped)
        if heading:
            _add_md_paragraph(doc, heading.group(2), cache, key,
                              size=size + 0.4, indent=0.4, heading=True)
            index += 1
            continue
        if re.fullmatch(r"-{3,}|\*{3,}", stripped):
            index += 1
            continue
        bullet = re.match(r"^[-*]\s+(.*)$", stripped)
        if bullet:
            _add_md_paragraph(doc, bullet.group(1), cache, key, size=size,
                              indent=0.7, bullet=True)
            index += 1
            continue
        numbered = re.match(r"^(\d+)[.)]\s+(.*)$", stripped)
        if numbered:
            _add_md_paragraph(doc, numbered.group(2), cache, key,
                              size=size, indent=0.7,
                              number=f"{numbered.group(1)}.")
            index += 1
            continue
        emit(stripped)
        index += 1


def _iter_mermaid_blocks(markdown: str):
    lines = str(markdown or "").splitlines()
    index = 0
    while index < len(lines):
        stripped = lines[index].strip()
        if not stripped.startswith("```"):
            index += 1
            continue
        language = stripped[3:].strip().lower()
        index += 1
        block = []
        while index < len(lines) and not lines[index].strip().startswith(
                "```"):
            block.append(lines[index])
            index += 1
        index += 1
        if language == "mermaid":
            yield "\n".join(block).strip()


def _collect_scheme_diagrams(plan: dict,
                             questions: dict[str, dict]) -> dict[str, str]:
    sources: dict[str, str] = {}
    for slot in plan.get("slots") or []:
        question = questions.get(slot["question_id"]) or {}
        answer = question.get("_answer") or {}
        for subpart in answer.get("subparts") or []:
            for source in _iter_mermaid_blocks(
                    str(subpart.get("answer") or "")):
                digest = hashlib.sha1(source.encode("utf-8")).hexdigest()[:16]
                sources[digest] = source
    return sources


def _escape_math_text(value: str) -> str:
    text = str(value or "")
    for old, new in (("\\", r"\textbackslash{}"), ("{", r"\{"),
                     ("}", r"\}"), ("&", r"\&"), ("%", r"\%"),
                     ("#", r"\#"), ("_", r"\_"), ("$", r"\$")):
        text = text.replace(old, new)
    return " ".join(text.split())


def _inline_line_latex(line: str) -> str:
    """Turn a plain line containing ``$...$`` groups into one math expression."""
    matches = list(re.finditer(r"\$([^$]+?)\$", line))
    if not matches:
        if re.search(r"\\[A-Za-z]+", line):
            return line
        return r"\text{" + _escape_math_text(line) + "}"
    chunks: list[str] = []
    position = 0
    for match in matches:
        before = line[position:match.start()].strip()
        if before:
            chunks.append(r"\text{" + _escape_math_text(before) + "}")
        chunks.append(match.group(1).strip())
        position = match.end()
    tail = line[position:].strip()
    if tail:
        chunks.append(r"\text{" + _escape_math_text(tail) + "}")
    return " ".join(chunk for chunk in chunks if chunk)


def _add_math_answer(doc, text: str, cache: Path, key: str, *,
                     label: str = "", size: float = 9.4) -> None:
    """Render a mathematics-notation-only answer (owner instruction 2026-12-30).

    Display ``$$...$$`` blocks and plain lines containing inline ``$...$``
    groups are rendered as native Word equations (OMML). No Markdown tables,
    code fences or diagrams are used.
    """
    if label:
        label_p = doc.add_paragraph()
        label_p.paragraph_format.left_indent = Cm(0.4)
        label_p.paragraph_format.space_before = Pt(3)
        label_p.paragraph_format.space_after = Pt(0)
        label_p.paragraph_format.line_spacing = 1.5
        label_p.paragraph_format.keep_with_next = True
        run = label_p.add_run(f"{label})")
        _set_run_font(run, 10, bold=True)
    raw = str(text or "").strip()
    if not raw:
        return
    parts = raw.split("$$")
    for index, part in enumerate(parts):
        if index % 2 == 1:
            latex = part.strip()
            if latex:
                _render_display_block(doc, latex, cache, key, size=size,
                                      line_spacing=1.5)
            continue
        for line in part.splitlines():
            line = line.strip()
            if not line:
                continue
            latex = _inline_line_latex(_md_clean(line))
            _render_display_block(doc, latex, cache, key, size=size,
                                  line_spacing=1.5)


def _add_scheme_question(doc, question: dict, number: int,
                         cache: Path) -> None:
    heading = doc.add_paragraph()
    heading.paragraph_format.space_before = Pt(8)
    heading.paragraph_format.space_after = Pt(1)
    heading.paragraph_format.line_spacing = 1.5
    heading.paragraph_format.keep_with_next = True
    if number == 1:
        heading.paragraph_format.page_break_before = True
    run = heading.add_run(f"QUESTION {number}")
    _set_run_font(run, 11, bold=True)
    source = doc.add_paragraph()
    source.paragraph_format.space_after = Pt(2)
    source.paragraph_format.line_spacing = 1.5
    run = source.add_run(
        f"Source: {question.get('source_paper')}  |  "
        f"{question.get('marks')} marks  |  model_unofficial")
    _set_run_font(run, 8.3, italic=True)
    answer = question.get("_answer") or {}
    subparts = {str(row.get("label") or "").lower(): row
                for row in answer.get("subparts") or []}
    parts = list(question.get("parts") or [])
    for part in parts:
        label = str(part.get("label") or "")
        sub = subparts.get(label.lower()) or {}
        _add_math_answer(
            doc, str(sub.get("answer") or "No answer."), cache,
            f"{question['id']}:{label}", label=label)
        if int(part.get("marks") or 0) > 0:
            _marks(doc, int(part.get("marks") or 0))
    if parts and sum(int(p.get("marks") or 0) for p in parts) == 0:
        if int(question.get("marks") or 0) > 0:
            _marks(doc, int(question.get("marks") or 0))


def build_scheme(plan: dict, out_dir: Path) -> Path:
    questions = _questions()
    target = out_dir / "scheme.docx"
    document = _scheme_document()
    for number, slot in enumerate(plan["slots"], start=1):
        question = questions[slot["question_id"]]
        _add_scheme_question(document, question, number, CACHE)
    document.save(str(target))
    return target


def _set_page_count(path: Path, marker: str, pages: int) -> bool:
    """Update the printed page count in body text, including VML text boxes."""
    document = docx.Document(str(path))
    changed = False
    for node in document.element.body.iter(qn("w:t")):
        text = node.text or ""
        if marker not in text:
            continue
        updated = re.sub(r"\b\d+\s+printed pages\b",
                         f"{pages} printed pages", text)
        if updated != text:
            node.text = updated
            changed = True
    if changed:
        document.save(str(path))
    return changed


def _pdf_text(path: Path) -> str:
    with pymupdf.open(str(path)) as document:
        return " ".join(" ".join(page.get_text().split())
                        for page in document)


def _docx_text(path: Path) -> str:
    with zipfile.ZipFile(path) as archive:
        parts = []
        for name in archive.namelist():
            if not (name.startswith("word/") and name.endswith(".xml")):
                continue
            xml = archive.read(name).decode("utf-8", errors="replace")
            for text in re.findall(r"<w:t(?:\s[^>]*)?>(.*?)</w:t>", xml,
                                   re.S):
                parts.append(html.unescape(text))
    return " ".join(" ".join(parts).split())


def _right_overflow(path: Path) -> list[str]:
    problems = []
    with pymupdf.open(str(path)) as document:
        for number, page in enumerate(document, start=1):
            width = page.rect.width
            for block in page.get_text("blocks"):
                x1 = float(block[2])
                if x1 > width - 4:
                    text = " ".join(str(block[4] or "").split())[:60]
                    problems.append(
                        f"page {number} right overflow {x1:.1f}>{width - 4:.1f}: "
                        f"{text}")
                    if len(problems) >= 5:
                        return problems
    return problems


def qa_seed(plan: dict, out_dir: Path) -> dict:
    questions = _questions()
    problems = []
    slots = plan.get("slots") or []
    if len(slots) != QUESTION_COUNT:
        problems.append(f"expected {QUESTION_COUNT} slots, found "
                        f"{len(slots)}")
    roles_seen = [slot.get("slot") for slot in slots]
    expected_slots = [f"Q{i}" for i in range(1, QUESTION_COUNT + 1)]
    if roles_seen != expected_slots:
        problems.append(f"slot order wrong: {roles_seen}")
    if len({row["question_id"] for row in slots}) != len(slots):
        problems.append("question repeated inside the seed")
    clusters = [row.get("duplicate_cluster") for row in slots]
    if len(set(clusters)) != len(clusters):
        problems.append("duplicate cluster repeated inside the seed")
    papers = {row["source_paper"] for row in slots}
    if len(papers) != QUESTION_COUNT:
        problems.append(f"expected {QUESTION_COUNT} distinct source papers: "
                        f"{len(papers)}")
    total = sum(int(row.get("marks") or 0) for row in slots)
    if total != int(plan.get("total_marks") or 0):
        problems.append("plan total marks mismatch")
    if total != int(TOTAL_MARKS):
        problems.append(f"seed total marks {total} != {TOTAL_MARKS}")
    for row in slots:
        qid = row["question_id"]
        question = questions.get(qid)
        if question is None:
            problems.append(f"{qid} is missing")
            continue
        if question.get("status") != "approved":
            problems.append(f"{qid} is not approved")
        answer = question.get("_answer") or {}
        if not answer.get("usable"):
            problems.append(f"{qid} has no usable answer")
        if int(question.get("marks") or 0) != int(row["marks"]):
            problems.append(f"{qid} mark mismatch with slot")
        parts = question.get("parts") or []
        part_sum = sum(int(p.get("marks") or 0) for p in parts)
        if part_sum not in (0, int(question.get("marks") or 0)):
            problems.append(f"{qid} part marks do not sum")
        expected_labels = [str(p.get("label") or "").lower()
                           for p in parts]
        answer_labels = [str(s.get("label") or "").lower()
                         for s in answer.get("subparts") or []]
        if expected_labels != answer_labels:
            problems.append(f"{qid} answer labels differ")
        points = answer.get("marking_points") or []
        point_total = sum(
            float(re.match(r"(\d+(?:\.\d+)?)", str(point)).group(1))
            for point in points
            if re.match(r"(\d+(?:\.\d+)?)", str(point)))
        if abs(point_total - int(question.get("marks") or 0)) > 1e-6:
            problems.append(f"{qid} marking points {point_total} != "
                            f"{question.get('marks')}")
        for aid in question.get("assets") or []:
            asset = _asset_by_id(question, aid)
            if asset is None:
                problems.append(f"{qid} asset {aid} missing")
                continue
            if asset.get("verdict") != "approved":
                problems.append(f"{qid} asset {aid} not approved")
            path = Path(str(asset.get("path") or ""))
            if not path.is_file():
                problems.append(f"{qid} asset file missing")
        labels = {str(info.get("new")) for info in
                  (row.get("asset_labels") or {}).values()}
        rewritten = _rewrite_slot_text(
            str(question.get("native_text") or ""), row)
        for match in re.finditer(r"\b(Figure|Table)\s+(\d+)\b", rewritten):
            ref = f"{match.group(1).title()} {int(match.group(2))}"
            if question.get("assets") and ref not in labels:
                problems.append(f"{qid} reference {ref} unresolved")
    paper = out_dir / "paper.docx"
    scheme = out_dir / "scheme.docx"
    for path in (paper, scheme):
        if not path.is_file():
            problems.append(f"{path.name} is missing")
    paper_pages = scheme_pages = 0
    if paper.is_file():
        document = docx.Document(str(paper))
        paper_all = _docx_text(paper)
        for marker in ("LINEAR ALGEBRA I", "MAT423",
                       "JANUARY 2027", "five (5) questions", "3 HOURS",
                       "END OF QUESTION PAPER"):
            if marker not in paper_all:
                problems.append(f"paper is missing: {marker}")
        headings = [p.text.strip() for p in document.paragraphs
                    if re.fullmatch(r"QUESTION\s+\d+", p.text.strip())]
        expected_headings = [f"QUESTION {i}"
                             for i in range(1, QUESTION_COUNT + 1)]
        if headings != expected_headings:
            problems.append(f"paper headings wrong: {headings}")
        for forbidden in FORBIDDEN + ("model_unofficial",):
            if forbidden in paper_all:
                problems.append(f"paper contains forbidden token: {forbidden}")
        paragraphs = document.paragraphs
        start = next((index for index, paragraph in enumerate(paragraphs)
                      if paragraph.text.strip() == "QUESTION 1"), None)
        body = (paragraphs[start:] if start is not None else [])
        unspaced = [paragraph.text.strip()[:60] for paragraph in body
                    if paragraph.text.strip()
                    and paragraph.paragraph_format.line_spacing != 1.5]
        if unspaced:
            problems.append("question paragraphs without 1.5 line spacing: "
                            + "; ".join(unspaced[:5]))
    if scheme.is_file():
        document = docx.Document(str(scheme))
        scheme_all = _docx_text(scheme)
        scheme_paras = "\n".join(p.text for p in document.paragraphs)
        for marker in ("LINEAR ALGEBRA I", "MAT423"):
            if marker not in scheme_all:
                problems.append(f"scheme is missing: {marker}")
        for marker in ("QUESTION 1", "QUESTION 5", "model_unofficial"):
            if marker not in scheme_paras:
                problems.append(f"scheme is missing: {marker}")
        if "Marking points" in scheme_all:
            problems.append("scheme still contains marking points")
        for forbidden in FORBIDDEN:
            if forbidden in scheme_all:
                problems.append(
                    f"scheme contains forbidden token: {forbidden}")
        paragraphs = document.paragraphs
        start = next((index for index, paragraph in enumerate(paragraphs)
                      if paragraph.text.strip() == "QUESTION 1"), None)
        body = paragraphs[start:] if start is not None else []
        unspaced = [paragraph.text.strip()[:60] for paragraph in body
                    if paragraph.text.strip()
                    and paragraph.paragraph_format.line_spacing != 1.5]
        for table in document.tables:
            for row in table.rows:
                for cell in row.cells:
                    for paragraph in cell.paragraphs:
                        if paragraph.text.strip() and (
                                paragraph.paragraph_format.line_spacing
                                != 1.5):
                            unspaced.append(paragraph.text.strip()[:60])
        if unspaced:
            problems.append("scheme paragraphs without 1.5 line spacing: "
                            + "; ".join(unspaced[:5]))
    if (out_dir / "paper.pdf").is_file():
        paper_pdf = out_dir / "paper.pdf"
        paper_pages = len(pymupdf.open(str(paper_pdf)))
        pdf_text = _pdf_text(paper_pdf)
        for marker in ("LINEAR ALGEBRA I", "MAT423",
                       "QUESTION 1", "QUESTION 5",
                       "END OF QUESTION PAPER"):
            if marker not in pdf_text:
                problems.append(f"paper PDF is missing: {marker}")
        if f"consists of {paper_pages} printed pages" not in pdf_text:
            problems.append("paper cover page count does not match PDF")
        for raw in ("$$", "\\frac", "\\begin", "\\end{", "\\operatorname",
                    "\\left", "**", "```", "[Table ", "[Figure ",
                    "[Maximum claim]", "[Allocated Resources]"):
            if raw in pdf_text:
                problems.append(f"paper PDF has raw markup: {raw}")
        problems.extend(_right_overflow(paper_pdf))
    if (out_dir / "scheme.pdf").is_file():
        scheme_pdf = out_dir / "scheme.pdf"
        scheme_pages = len(pymupdf.open(str(scheme_pdf)))
        pdf_text = _pdf_text(scheme_pdf)
        for marker in ("LINEAR ALGEBRA I", "MAT423", "MARKING SCHEME",
                       "MARKING SCHEME NOTES", "model_unofficial"):
            if marker not in pdf_text:
                problems.append(f"scheme PDF is missing: {marker}")
        if "Marking points" in pdf_text:
            problems.append("scheme PDF still contains marking points")
        if f"consists of {scheme_pages} printed pages" not in pdf_text:
            problems.append("scheme cover page count does not match PDF")
        for raw in ("$$", "\\frac", "\\begin", "\\end{", "\\operatorname",
                    "\\left", "**", "```"):
            if raw in pdf_text:
                problems.append(f"scheme PDF has raw markup: {raw}")
        problems.extend(_right_overflow(scheme_pdf))
    return {
        "seed": plan["seed"],
        "slots": len(slots),
        "pieces": {"Q": len(slots)},
        "total_marks": total,
        "distinct_papers": len(papers),
        "paper_pages": paper_pages,
        "scheme_pages": scheme_pages,
        "problems": problems,
    }


def build_seed(seed: int, out_dir: Path | None = None) -> dict:
    plans = build_plans(max(seed, 3))
    if len(plans) < seed:
        raise ValueError(f"only {len(plans)} seeds are feasible")
    plan = plans[seed - 1]
    target = Path(out_dir) if out_dir else OUT / f"seed_{seed:02d}"
    target.mkdir(parents=True, exist_ok=True)
    CACHE.mkdir(parents=True, exist_ok=True)
    save_json(target / "plan.json", plan)
    save_json(BANK / "plans" / f"seed_{seed:02d}.json", plan)
    paper = build_paper(plan, target)
    scheme = build_scheme(plan, target)
    paper_pdf = target / "paper.pdf"
    scheme_pdf = target / "scheme.pdf"
    export_pdf(paper, paper_pdf)
    paper_pages = len(pymupdf.open(str(paper_pdf)))
    if _set_page_count(paper, "This examination paper consists of",
                       paper_pages):
        export_pdf(paper, paper_pdf)
        paper_pages = len(pymupdf.open(str(paper_pdf)))
    export_pdf(scheme, scheme_pdf)
    scheme_pages = len(pymupdf.open(str(scheme_pdf)))
    if _set_page_count(scheme, "This marking scheme consists of",
                       scheme_pages):
        export_pdf(scheme, scheme_pdf)
        scheme_pages = len(pymupdf.open(str(scheme_pdf)))
    qa = qa_seed(plan, target)
    save_json(target / "qa.json", qa)
    topic_marks: Counter[str] = Counter()
    for slot in plan["slots"]:
        for topic in slot.get("topic_tags") or ["general"]:
            topic_marks[topic] += int(slot["marks"])
    meta = {
        "subject": SUBJECT,
        "seed": seed,
        "mode": "recycle",
        "model": "mat423-v2-recycle",
        "cost_usd": 0.0,
        "accepted": len(plan["slots"]),
        "placeholders": 0,
        "total_slots": len(plan["slots"]),
        "total_marks": plan["total_marks"],
        "has_practice_mode": False,
        "has_placeholders": False,
        "document_version": 2,
        "created": _now(),
        "year": 2026,
        "topic_marks": dict(sorted(topic_marks.items())),
        "summary": {"total_marks": plan["total_marks"]},
        "files": {
            "paper_docx": str(paper),
            "paper_pdf": str(paper_pdf),
            "scheme_docx": str(scheme),
            "scheme_pdf": str(scheme_pdf),
        },
    }
    save_json(target / "meta.json", meta)
    save_json(target / "evidence.json", {
        "plan": plan,
        "qa": qa,
        "paper_pages": paper_pages,
        "scheme_pages": scheme_pages,
    })
    return {"seed": seed, "path": str(target), "qa": qa,
            "paper_pages": paper_pages,
            "scheme_pages": scheme_pages}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--seeds", default="1-3")
    parser.add_argument("--out", type=Path, default=None)
    args = parser.parse_args()
    if "-" in args.seeds:
        first, last = args.seeds.split("-", 1)
        seeds = list(range(int(first), int(last) + 1))
    else:
        seeds = [int(value) for value in args.seeds.split(",")]
    results = [build_seed(seed, args.out) for seed in seeds]
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
