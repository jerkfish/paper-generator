"""V5 STA416 seed builder: role-ordered four-question recycled papers.

Each seed has four approved STA416 questions in the printed past-paper role
order Q1-Q4:

    Q1 descriptive statistics (15 marks)
    Q2 correlation and regression (13 marks)
    Q3 discrete probability distributions (16 marks)
    Q4 continuous probability distributions (16 marks)

Marks are printed from the source questions and must match the current
four-question format (15, 13, 16 and 16; total 60 marks).  Assets are the
owner-approved HTML recreations rendered to PNG; answers are
model_unofficial.

Run:
    uv run python -m src.subjects.sta416.assemble_v5 --seeds 1-3
"""
from __future__ import annotations

import argparse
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
    _add_rich_text,
    _marks_line,
    _plain_math,
    _set_run_font,
)
from src.subjects.sta416 import roles
from src.subjects.sta416.diagrams import render_sources

SUBJECT = "STA416"
TRACKING = config.TRACKING_DIR / "sta416"
BANK = TRACKING / "bank"
FORMAT = TRACKING / "format_profile.json"
PAPER_TEMPLATE = (config.subject_reference_dir(SUBJECT) /
                  "STA416 TEMPLATE.docx")
SCHEME_TEMPLATE = config.subject_reference_dir(SUBJECT) / "STA416 SCHEME.docx"
OUT = config.PROJECT_ROOT / "outputs" / "review" / "sta416_v2" / "seeds"
CACHE = OUT / "_math"
DIAGRAMS_DIR = TRACKING / "diagrams" / "scheme"
REUSE_CAP = roles.REUSE_CAP
ROLE_ORDER = roles.ROLE_ORDER
FORBIDDEN = (
    "MAT421", "CALCULUS I", "CSC662", "COMPUTER SECURITY", "needs_fix",
    "placeholder", "TODO", "data/reference", "RULES OF DIFFERENTIATION",
    "TABLE OF INTEGRALS", "LIST OF FORMULAE", "LIST OF FORMULA",
    "SIGMA NOTATION", "Ground Truth", "FORMULA LIST", "APPENDIX 1",
    "<table", "<tr", "<td", "</", "&amp;", "&nbsp;",
)
APPENDIX_MARKERS = (
    "FORMULA LIST",
    "THE GROUND TRUTH IMAGE DISPLAYS",
    "RULES OF DIFFERENTIATION",
    "TABLE OF INTEGRALS",
    "LIST OF FORMULAE",
    "LIST OF FORMULA",
    "SIGMA NOTATION",
    "APPENDIX",
    "END OF QUESTION PAPER",
)


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _today() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


def clean_text(text: str) -> str:
    """Remove appendix/other-page contamination and figure placeholders."""
    value = str(text or "").replace("\r", "\n")
    cut = len(value)
    for marker in APPENDIX_MARKERS:
        pattern = (r"(?im)^\s*(?:#+\s*)?"
                   + re.escape(marker))
        match = re.search(pattern, value)
        if match:
            cut = min(cut, match.start())
    value = value[:cut]
    # Drop MinerU placeholder captions; figures are inserted from assets.
    value = re.sub(r"\[\s*(?:Figure|Table)\s+\d+\s*\]", "", value,
                   flags=re.I)
    value = re.sub(r"[ \t]+\n", "\n", value)
    value = re.sub(r"\n{3,}", "\n\n", value)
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
    """Build deterministic role-ordered plans for ``seed_count`` seeds."""
    questions = _questions()
    pools = roles.role_pools([
        *questions.values()])
    # Only approved questions with a usable model answer are selectable.
    usable_pools: dict[str, list[str]] = {}
    for role in ROLE_ORDER:
        ids = []
        for question in pools.get(role) or []:
            row = questions.get(str(question["id"]))
            if row is None:
                continue
            if not (row.get("_answer") or {}).get("usable"):
                continue
            ids.append(str(question["id"]))
        usable_pools[role] = sorted(ids)
    uses: Counter[str] = Counter()
    last_used: dict[str, int] = {}
    used_any: set[str] = set()
    used_clusters_any: set[str] = set()
    used_papers_any: set[str] = set()
    plans: list[dict] = []
    for seed in range(1, int(seed_count) + 1):
        chosen: list[dict] = []
        chosen_ids: set[str] = set()
        chosen_clusters: set[str] = set()
        paper_counts: Counter[str] = Counter()
        topic_counts: Counter[str] = Counter()
        strict_new = seed <= 3

        def pick(role: str) -> dict:
            candidates = []
            for qid in usable_pools.get(role, []):
                question = questions[qid]
                if qid in chosen_ids:
                    continue
                cluster = str(question.get("duplicate_cluster")
                              or question.get("content_hash") or qid)
                if cluster in chosen_clusters:
                    continue
                if uses[qid] >= REUSE_CAP:
                    continue
                if strict_new and (qid in used_any
                                   or cluster in used_clusters_any):
                    continue
                candidates.append(qid)
            if not candidates:
                return {}
            def score(qid: str):
                question = questions[qid]
                paper = str(question.get("source_paper") or "")
                tags = question.get("topic_tags") or ["general"]
                primary = str(tags[0] if tags else "general")
                return (
                    1 if paper_counts[paper] else 0,
                    1 if (strict_new and paper in used_papers_any) else 0,
                    1 if last_used.get(qid) == seed - 1 else 0,
                    uses[qid],
                    topic_counts[primary],
                    -len(tags),
                    _tie(seed, role, qid),
                )
            best = min(candidates, key=score)
            question = questions[best]
            cluster = str(question.get("duplicate_cluster")
                          or question.get("content_hash") or best)
            chosen_ids.add(best)
            chosen_clusters.add(cluster)
            paper = str(question.get("source_paper") or "")
            paper_counts[paper] += 1
            for tag in question.get("topic_tags") or ["general"]:
                topic_counts[str(tag)] += 1
            return {
                "slot": role,
                "role": role,
                "part": "Q",
                "question_no": int(question.get("question_no") or 0),
                "question_id": best,
                "marks": int(question.get("marks") or 0),
                "source_paper": question.get("source_paper"),
                "topic_tags": question.get("topic_tags") or [],
                "assets": question.get("assets") or [],
                "refs": question.get("refs") or [],
                "duplicate_cluster": cluster,
                "content_hash": question.get("content_hash"),
            }

        infeasible = False
        for role in ROLE_ORDER:
            row = pick(role)
            if not row:
                infeasible = True
                break
            chosen.append(row)
        if infeasible:
            break
        # Renumber figures and tables sequentially only when no approved
        # recreation bakes the old label into the image.
        slot_assets = []
        for row in chosen:
            question = questions[row["question_id"]]
            row["asset_labels"] = {}
            for aid in question.get("assets") or []:
                asset = _asset_by_id(question, aid)
                if asset is not None:
                    slot_assets.append((row, aid, asset))
        baked_any = any(_has_baked_label(asset)
                        for _row, _aid, asset in slot_assets)
        if baked_any:
            for row, aid, asset in slot_assets:
                old = str(asset.get("label")
                          or asset.get("caption") or "").strip()
                row["asset_labels"][aid] = {"old": old, "new": old}
        else:
            fig_n = 0
            table_n = 0
            for row, aid, asset in slot_assets:
                old = str(asset.get("label")
                          or asset.get("caption") or "").strip()
                if str(asset.get("kind")) == "table":
                    table_n += 1
                    new = f"Table {table_n}"
                else:
                    fig_n += 1
                    new = f"Figure {fig_n}"
                row["asset_labels"][aid] = {"old": old, "new": new}
        for row in chosen:
            qid = row["question_id"]
            uses[qid] += 1
            last_used[qid] = seed
        used_any |= {row["question_id"] for row in chosen}
        used_clusters_any |= {row["duplicate_cluster"] for row in chosen}
        used_papers_any |= {str(row["source_paper"]) for row in chosen}
        plans.append({
            "schema_version": 3,
            "subject": SUBJECT,
            "seed": seed,
            "selection": "role_order_marks_exact",
            "reuse_cap": REUSE_CAP,
            "asset_renumbering": (
                "preserved_baked_labels" if baked_any else "sequential"),
            "slots": chosen,
            "total_marks": sum(int(row["marks"]) for row in chosen),
            "distinct_papers": len({row["source_paper"] for row in chosen}),
            "topic_coverage": sorted({
                topic for row in chosen for topic in row["topic_tags"]}),
            "sources": sorted({row["source_paper"] for row in chosen}),
        })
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
    raw = re.sub(r"<(style|script)[^>]*>.*?</\1>", " ", raw,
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
    if _has_baked_label(asset):
        return ""
    old = str(asset.get("label") or "").strip()
    caption = " ".join(str(asset.get("caption") or "").split())
    if not caption and not re.match(r"(?i)^(figure|table)\s+\d+$", old):
        return ""
    if not caption:
        return new_label
    if old and caption.lower() == old.lower():
        return f"{new_label}: {old}"
    if old and caption.lower().startswith(old.lower()):
        return new_label + caption[len(old):]
    if re.match(r"(?i)^(figure|table)\s+\d+$", caption):
        return re.sub(r"(?i)^(figure|table)\s+\d+", new_label, caption)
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


def _split_cases(latex: str) -> tuple[str, list[list[str]]] | None:
    """Return ``(prefix, rows)`` for a LaTeX cases/array expression."""
    match = re.search(r"\\begin\{(array|cases)\}", str(latex or ""))
    if not match:
        return None
    env = match.group(1)
    prefix = str(latex)[:match.start()].strip()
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


def _split_display_lines(latex: str, max_chars: int = 85) -> list[str]:
    """Break a long display equation at top-level ``=`` signs."""
    value = " ".join(str(latex or "").split())
    if len(value) <= max_chars:
        return [value]
    parts = _split_top_level_equals(value)
    if len(parts) <= 1:
        return [value]
    lines = [parts[0]]
    for part in parts[1:]:
        candidate = lines[-1] + " = " + part
        if len(candidate) <= max_chars or not lines[-1].strip():
            lines[-1] = candidate
        else:
            lines.append("= " + part)
    return lines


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
    for row in re.split(r"\\\\", body):
        cells = [cell.strip() for cell in row.split("&")]
        line = " ".join(cell for cell in cells if cell).strip()
        if line:
            lines.append(line)
    return lines or None


def _autofit_table_window(table) -> None:
    """Set Word AutoFit Window: 100% text width with autofit layout."""
    table.autofit = True
    tbl_pr = table._tbl.tblPr
    tbl_w = tbl_pr.find(qn("w:tblW"))
    if tbl_w is None:
        tbl_w = OxmlElement("w:tblW")
        tbl_pr.insert(0, tbl_w)
    tbl_w.set(qn("w:type"), "pct")
    tbl_w.set(qn("w:w"), "5000")
    layout = tbl_pr.find(qn("w:tblLayout"))
    if layout is None:
        layout = OxmlElement("w:tblLayout")
        tbl_pr.append(layout)
    layout.set(qn("w:type"), "autofit")


def _table_autofit_window(table) -> bool:
    tbl_pr = table._tbl.tblPr
    tbl_w = tbl_pr.find(qn("w:tblW"))
    layout = tbl_pr.find(qn("w:tblLayout"))
    return (tbl_w is not None
            and tbl_w.get(qn("w:type")) == "pct"
            and tbl_w.get(qn("w:w")) == "5000"
            and layout is not None
            and layout.get(qn("w:type")) == "autofit")


def _add_array_table(doc, prefix: str, rows: list[list[str]], cache: Path,
                     key: str, *, size: float = 10.5,
                     line_spacing: float = 1.5) -> None:
    """Render a multi-column display array (e.g. a stem-and-leaf key)."""
    if prefix:
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.line_spacing = line_spacing
        _add_rich_text(p, "$" + _case_math(prefix) + "$", cache, key,
                       size=size)
    columns = max(len(row) for row in rows)
    table = doc.add_table(rows=len(rows), cols=columns)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    _autofit_table_window(table)
    for r_index, row in enumerate(rows):
        for c_index in range(columns):
            cell = table.cell(r_index, c_index)
            paragraph = cell.paragraphs[0]
            paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
            paragraph.paragraph_format.space_before = Pt(0)
            paragraph.paragraph_format.space_after = Pt(0)
            paragraph.paragraph_format.line_spacing = 1.5
            if c_index < len(row):
                value = _case_math(row[c_index])
                if value:
                    _add_rich_text(paragraph, "$" + value + "$", cache, key,
                                   size=size)
    spacer = doc.add_paragraph()
    spacer.paragraph_format.space_before = Pt(0)
    spacer.paragraph_format.space_after = Pt(2)
    spacer.paragraph_format.line_spacing = line_spacing


def _render_display_block(doc, latex: str, cache: Path, key: str,
                          *, size: float = 10.5,
                          line_spacing: float = 1.5) -> None:
    latex = _unwrap_arrays(latex)
    parsed_cases = _split_cases(latex)
    if parsed_cases:
        prefix, case_rows = parsed_cases
        if max((len(row) for row in case_rows), default=0) > 2:
            _add_array_table(doc, prefix, case_rows, cache, key, size=size,
                             line_spacing=line_spacing)
            return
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
        line_size = size if len(line) <= 78 else max(
            6.2, size * 78 / max(1, len(line)))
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


def _old_labels_in(text: str, assets: list[dict]) -> list[str]:
    found = []
    for asset in assets:
        old = str(asset.get("label") or "").strip()
        if not old:
            continue
        match = re.match(r"(?i)^(figure|table)\s+(\d+)$", old)
        if match:
            pattern = rf"\b{match.group(1)}\s+{int(match.group(2))}\b"
            hit = bool(re.search(pattern, text, flags=re.I))
        else:
            hit = f"[{old}]" in text
        if hit and asset["id"] not in found:
            found.append(asset["id"])
    return found


def _strip_asset_placeholders(text: str, assets: list[dict]) -> str:
    value = str(text or "")
    for asset in assets:
        old = str(asset.get("label") or "").strip()
        if old:
            value = value.replace(f"[{old}]", "")
    return value


def _html_table_rows(table_html: str) -> list[list[tuple[str, int]]]:
    rows: list[list[tuple[str, int]]] = []
    for row_html in re.findall(r"<tr[^>]*>([\s\S]*?)</tr>",
                               table_html, flags=re.I):
        cells = []
        for match in re.finditer(
                r"<t[dh]([^>]*)>([\s\S]*?)</t[dh]>", row_html, flags=re.I):
            attrs, body = match.group(1), match.group(2)
            span_match = re.search(r'colspan\s*=\s*["\']?(\d+)', attrs,
                                   flags=re.I)
            span = max(1, int(span_match.group(1))) if span_match else 1
            body = re.sub(r"<br\s*/?>", " ", body, flags=re.I)
            body = re.sub(r"<[^>]+>", "", body)
            text = " ".join(html.unescape(body).split())
            cells.append((text, span))
        if cells:
            rows.append(cells)
    return rows


def _add_html_table(doc, table_html: str, cache: Path, key: str) -> None:
    rows = _html_table_rows(table_html)
    if not rows:
        return
    columns = max(sum(span for _text, span in row) for row in rows)
    table = doc.add_table(rows=len(rows), cols=columns)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    _autofit_table_window(table)
    _set_table_borders(table)
    margins = OxmlElement("w:tblCellMar")
    for edge, width in (("top", 25), ("bottom", 25),
                        ("left", 60), ("right", 60)):
        element = OxmlElement(f"w:{edge}")
        element.set(qn("w:w"), str(width))
        element.set(qn("w:type"), "dxa")
        margins.append(element)
    table._tbl.tblPr.append(margins)
    section = doc.sections[-1]
    total_cm = (section.page_width - section.left_margin
                - section.right_margin) / 360000
    font_size = 8.4 if columns <= 4 else 7.8
    for r_index, row_cells in enumerate(rows):
        col = 0
        for text, span in row_cells:
            if col >= columns:
                break
            cell = table.cell(r_index, col)
            if span > 1 and col + span - 1 < columns:
                cell = cell.merge(table.cell(r_index, col + span - 1))
            cell.width = Cm(total_cm * span / columns)
            paragraph = cell.paragraphs[0]
            paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
            paragraph.paragraph_format.space_before = Pt(0)
            paragraph.paragraph_format.space_after = Pt(0)
            paragraph.paragraph_format.line_spacing = 1.5
            if text:
                _add_rich_text(paragraph, text, cache, key, size=font_size)
            if r_index == 0:
                _shade_cell(cell, "D9E2F3")
            col += span
        tr_pr = table.rows[r_index]._tr.get_or_add_trPr()
        cant_split = OxmlElement("w:cantSplit")
        tr_pr.append(cant_split)
    spacer = doc.add_paragraph()
    spacer.paragraph_format.space_before = Pt(0)
    spacer.paragraph_format.space_after = Pt(2)
    spacer.paragraph_format.line_spacing = 1.5


def _add_question_text_with_tables(doc, text: str, cache: Path, key: str,
                                   *, prefix: str = "", size: float = 10.5,
                                   line_spacing: float = 1.5) -> None:
    pieces = re.split(r"(<table[\s\S]*?</table>)", str(text or ""),
                      flags=re.I)
    first = True
    for piece in pieces:
        if not piece.strip():
            continue
        if piece.lstrip().lower().startswith("<table"):
            if first and prefix:
                p = doc.add_paragraph()
                p.paragraph_format.left_indent = Inches(0.55)
                p.paragraph_format.first_line_indent = Inches(-0.32)
                p.paragraph_format.space_before = Pt(2)
                p.paragraph_format.space_after = Pt(0)
                p.paragraph_format.line_spacing = line_spacing
                p.paragraph_format.keep_with_next = True
                run = p.add_run(prefix)
                _set_run_font(run, size, bold=True)
            _add_html_table(doc, piece.strip(), cache, key)
        else:
            _add_question_text(doc, piece, cache, key,
                               prefix=prefix if first else "",
                               size=size, line_spacing=line_spacing)
        first = False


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

    def render_text(raw: str, prefix: str = "") -> None:
        cleaned = _strip_asset_placeholders(
            _rewrite_slot_text(raw, slot), assets)
        _add_question_text_with_tables(doc, cleaned, cache, qid,
                                       prefix=prefix)
        insert_assets(raw)

    stem = str(question.get("stem") or "")
    if clean_text(stem):
        render_text(stem)
    for part in question.get("parts") or []:
        label = str(part.get("label") or "")
        intro = clean_text(str(part.get("text") or ""))
        subparts = list(part.get("subparts") or [])
        if subparts:
            if intro:
                render_text(intro, prefix=f"{label})" if label else "")
            elif label:
                p = doc.add_paragraph()
                p.paragraph_format.line_spacing = 1.5
                run = p.add_run(f"{label})")
                _set_run_font(run, 10.5, bold=True)
            for sub in subparts:
                sub_text = clean_text(str(sub.get("text") or ""))
                sub_label = str(sub.get("label") or "")
                render_text(sub_text,
                            prefix=f"{sub_label})" if sub_label else "")
                if int(sub.get("marks") or 0) > 0:
                    _marks(doc, int(sub["marks"]))
            if all(int(sub.get("marks") or 0) <= 0 for sub in subparts):
                _marks(doc, int(part.get("marks") or 0))
        else:
            if intro:
                render_text(intro, prefix=f"{label})" if label else "")
            elif label:
                p = doc.add_paragraph()
                p.paragraph_format.line_spacing = 1.5
                run = p.add_run(f"{label})")
                _set_run_font(run, 10.5, bold=True)
            _marks(doc, int(part.get("marks") or 0))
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
    _autofit_table_window(table)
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


def _promote_long_inline_math(text: str, threshold: int = 60) -> str:
    """Move long inline math segments into display blocks safely.

    Parses ``$...$`` pairs left to right so prose between two inline math
    segments is never mistaken for math; lines in tables/fences are skipped.
    """
    out = []
    in_fence = False
    for line in str(text or "").splitlines():
        stripped = line.strip()
        if stripped.startswith("```"):
            in_fence = not in_fence
            out.append(line)
            continue
        if in_fence or "|" in line or "$" not in line:
            out.append(line)
            continue
        pieces: list[str] = []
        index = 0
        length = len(line)
        while index < length:
            if line[index] != "$":
                pieces.append(line[index])
                index += 1
                continue
            if line.startswith("$$", index):
                end = line.find("$$", index + 2)
                if end == -1:
                    pieces.append(line[index:])
                    break
                pieces.append(line[index:end + 2])
                index = end + 2
                continue
            end = line.find("$", index + 1)
            if end == -1:
                pieces.append(line[index:])
                break
            math = line[index + 1:end]
            if len(math) >= threshold:
                pieces.append("\n\n$$\n" + math + "\n$$\n\n")
            else:
                pieces.append(line[index:end + 1])
            index = end + 1
        out.append("".join(pieces))
    return "\n".join(out)


def _add_markdown_answer(doc, text: str, cache: Path, key: str,
                         *, label: str = "", size: float = 9.4,
                         diagram_paths: dict[str, Path] | None = None) -> None:
    diagram_paths = diagram_paths or {}
    text = _promote_long_inline_math(str(text or ""))
    lines = text.splitlines()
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


def _add_scheme_question(doc, question: dict, number: int, cache: Path,
                         diagram_paths: dict[str, Path] | None = None
                         ) -> None:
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
    for part in question.get("parts") or []:
        label = str(part.get("label") or "")
        sub = subparts.get(label.lower()) or {}
        _add_markdown_answer(
            doc, str(sub.get("answer") or "No answer."), cache,
            f"{question['id']}:{label}", label=label,
            diagram_paths=diagram_paths)
        _marks(doc, int(part.get("marks") or 0))


def build_scheme(plan: dict, out_dir: Path) -> Path:
    questions = _questions()
    target = out_dir / "scheme.docx"
    sources = _collect_scheme_diagrams(plan, questions)
    diagram_paths = (render_sources(sources, DIAGRAMS_DIR)
                     if sources else {})
    document = _scheme_document()
    for number, slot in enumerate(plan["slots"], start=1):
        question = questions[slot["question_id"]]
        _add_scheme_question(document, question, number, CACHE,
                             diagram_paths=diagram_paths)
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
    if len(slots) != 4:
        problems.append(f"expected 4 slots, found {len(slots)}")
    roles_seen = [slot.get("slot") for slot in slots]
    if roles_seen != list(ROLE_ORDER):
        problems.append(f"role order wrong: {roles_seen}")
    if len({row["question_id"] for row in slots}) != len(slots):
        problems.append("question repeated inside the seed")
    clusters = [row.get("duplicate_cluster") for row in slots]
    if len(set(clusters)) != len(clusters):
        problems.append("duplicate cluster repeated inside the seed")
    papers = {row["source_paper"] for row in slots}
    if len(papers) < 4:
        problems.append(f"fewer than four distinct source papers: {len(papers)}")
    total = sum(int(row.get("marks") or 0) for row in slots)
    if total != int(plan.get("total_marks") or 0):
        problems.append("plan total marks mismatch")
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
        if sum(int(p.get("marks") or 0) for p in parts) != int(
                question.get("marks") or 0):
            problems.append(f"{qid} part marks do not sum")
        expected_labels = [str(p.get("label") or "").lower()
                           for p in parts]
        answer_labels = [str(s.get("label") or "").lower()
                         for s in answer.get("subparts") or []]
        if expected_labels != answer_labels:
            problems.append(f"{qid} answer labels differ")
        points = answer.get("marking_points") or []
        point_total = sum(int(re.match(r"(\d+)", str(point)).group(1))
                          for point in points
                          if re.match(r"(\d+)", str(point)))
        if point_total != int(question.get("marks") or 0):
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
        for marker in ("APPLIED PROBABILITY AND STATISTICS", "STA416", "FEBRUARY 2026",
                       "four (4) questions", "2 HOURS",
                       "END OF QUESTION PAPER"):
            if marker not in paper_all:
                problems.append(f"paper is missing: {marker}")
        headings = [p.text.strip() for p in document.paragraphs
                    if re.fullmatch(r"QUESTION\s+\d+", p.text.strip())]
        if headings != ["QUESTION 1", "QUESTION 2", "QUESTION 3",
                        "QUESTION 4"]:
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
        for table in document.tables:
            if not _table_autofit_window(table):
                problems.append("paper table is not AutoFit Window")
            for row in table.rows:
                for cell in row.cells:
                    for paragraph in cell.paragraphs:
                        if paragraph.text.strip() and (
                                paragraph.paragraph_format.line_spacing
                                != 1.5):
                            unspaced.append(paragraph.text.strip()[:60])
        if unspaced:
            problems.append("question paragraphs/tables without 1.5 line "
                            "spacing: " + "; ".join(unspaced[:5]))
    if scheme.is_file():
        document = docx.Document(str(scheme))
        scheme_all = _docx_text(scheme)
        scheme_paras = "\n".join(p.text for p in document.paragraphs)
        for marker in ("APPLIED PROBABILITY AND STATISTICS", "STA416"):
            if marker not in scheme_all:
                problems.append(f"scheme is missing: {marker}")
        for marker in ("QUESTION 1", "QUESTION 4", "model_unofficial"):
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
            if not _table_autofit_window(table):
                problems.append("scheme table is not AutoFit Window")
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
        for marker in ("APPLIED PROBABILITY AND STATISTICS", "STA416", "QUESTION 1", "QUESTION 4",
                       "END OF QUESTION PAPER"):
            if marker not in pdf_text:
                problems.append(f"paper PDF is missing: {marker}")
        if f"consists of {paper_pages} printed pages" not in pdf_text:
            problems.append("paper cover page count does not match PDF")
        for raw in ("$$", "\\frac", "\\begin", "\\end{", "\\operatorname",
                    "\\left", "**", "```", "<table", "<tr", "<td",
                    "&nbsp;", "&amp;"):
            if raw in pdf_text:
                problems.append(f"paper PDF has raw markup: {raw}")
        problems.extend(_right_overflow(paper_pdf))
    if (out_dir / "scheme.pdf").is_file():
        scheme_pdf = out_dir / "scheme.pdf"
        scheme_pages = len(pymupdf.open(str(scheme_pdf)))
        pdf_text = _pdf_text(scheme_pdf)
        for marker in ("APPLIED PROBABILITY AND STATISTICS", "STA416", "MARKING SCHEME",
                       "MARKING SCHEME NOTES", "model_unofficial"):
            if marker not in pdf_text:
                problems.append(f"scheme PDF is missing: {marker}")
        if "Marking points" in pdf_text:
            problems.append("scheme PDF still contains marking points")
        if f"consists of {scheme_pages} printed pages" not in pdf_text:
            problems.append("scheme cover page count does not match PDF")
        for raw in ("$$", "\\frac", "\\begin", "\\end{", "\\operatorname",
                    "\\left", "**", "```", "<table", "<tr", "<td",
                    "&nbsp;", "&amp;"):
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
        "model": "sta416-v2-role-recycle",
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
