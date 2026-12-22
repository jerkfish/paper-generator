"""V5 assembly for ITT400 seeds 1-3.

Each seed follows the current ITT400 format profile:

* Part A — 30 objective questions, 1 mark each (30 marks);
* Part B — 6 structured questions with exact printed marks 7, 6, 6, 6, 8, 7
  (40 marks);
* Part C — 3 structured questions, 10 marks each (30 marks).

Total 100 marks.  Every slot is filled by an approved past-paper question
with exactly the slot's printed mark; no question or duplicate cluster repeats
inside a seed; seeds 1-3 use distinct questions.

Run:
    uv run python -m src.subjects.itt400.assemble_v5 --seeds 1-3
"""
from __future__ import annotations

import argparse
import hashlib
import html
import json
import re
import random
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
from src.subjects.itt400.diagrams import render_sources
from src.subjects.mat133.render_v5 import (
    _add_rich_text,
    _marks_line,
    _plain_math,
    _set_run_font,
)

SUBJECT = "ITT400"
TRACKING = config.TRACKING_DIR / "itt400"
BANK = TRACKING / "bank"
FORMAT = TRACKING / "format_profile.json"
PAPER_TEMPLATE = config.subject_reference_dir("ITT400") / "ITT400 TEMPLATE.docx"
SCHEME_TEMPLATE = config.subject_reference_dir("ITT400") / "ITT400 SCHEME.docx"
OUT = config.PROJECT_ROOT / "outputs" / "review" / "itt400_v2" / "seeds"
CACHE = OUT / "_math"
DIAGRAMS_DIR = TRACKING / "diagrams" / "scheme"
REUSE_CAP = 4
TARGET_MARKS = 100
PART_B_MARKS = [7, 6, 6, 6, 8, 7]
PART_C_COUNT = 3
PART_A_COUNT = 30


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _today() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


def _slot_specs() -> list[tuple[str, int, int, str]]:
    specs = []
    for number in range(1, PART_A_COUNT + 1):
        specs.append(("A", number, 1, f"A{number}"))
    for number, marks in enumerate(PART_B_MARKS, start=1):
        specs.append(("B", number, marks, f"B{number}"))
    for number in range(1, PART_C_COUNT + 1):
        specs.append(("C", number, 10, f"C{number}"))
    return specs


def _questions() -> dict[str, dict]:
    store = BankStore(BANK)
    assets = {str(row["id"]): row for row in store.assets()}
    answers = store.answers_by_question()
    rows = {}
    for question in store.questions():
        if question.get("status") != "approved":
            continue
        question = dict(question)
        question["_assets"] = [
            assets[aid] for aid in question.get("assets") or []
            if aid in assets and assets[aid].get("verdict") == "approved"]
        question["_answer"] = answers.get(question["id"])
        rows[question["id"]] = question
    return rows


def _tie(seed: int, slot: str, qid: str) -> str:
    return hashlib.sha1(f"{seed}:{slot}:{qid}".encode("utf-8")).hexdigest()


def _asset_label_info(question: dict, fig_n: int, table_n: int):
    """Assign renumbered figure/table labels for one question.

    Returns ``(labels, fig_n, table_n)`` where labels maps asset id to
    ``{"old": old_label, "new": new_label}``.
    """
    labels = {}
    for aid in question.get("assets") or []:
        asset = next((row for row in question.get("_assets") or []
                      if row["id"] == aid), None)
        if asset is None:
            continue
        old = str(asset.get("label") or asset.get("caption") or "").strip()
        if str(asset.get("kind")) == "table":
            table_n += 1
            new = f"Table {table_n}"
        else:
            fig_n += 1
            new = f"Figure {fig_n}"
        labels[aid] = {"old": old, "new": new}
    return labels, fig_n, table_n


@lru_cache(maxsize=8)
def build_plans(seed_count: int = 3) -> list[dict]:
    """Build deterministic approved-only plans for ``seed_count`` seeds."""
    questions = _questions()
    pools: dict[tuple[str, int], list[str]] = {}
    for qid, question in questions.items():
        if not (question.get("_answer") or {}).get("usable"):
            continue
        part = str(question.get("part") or "")
        marks = int(question.get("marks") or 0)
        pools.setdefault((part, marks), []).append(qid)
    for key in pools:
        pools[key].sort()
    specs = _slot_specs()
    for part, _number, marks, label in specs:
        if not pools.get((part, marks)):
            raise ValueError(f"no approved usable questions for slot {label}")

    uses: Counter[str] = Counter()
    last_used: dict[str, int] = {}
    used_any: set[str] = set()
    used_clusters_any: set[str] = set()
    plans = []
    for seed in range(1, int(seed_count) + 1):
        chosen: list[dict] = []
        chosen_ids: set[str] = set()
        chosen_clusters: set[str] = set()
        paper_counts: Counter[str] = Counter()
        topic_counts: Counter[str] = Counter()

        def pick(part: str, marks: int, slot_label: str,
                 strict_new: bool) -> dict:
            candidates = []
            for qid in pools.get((part, marks), []):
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
                if seed <= 3:
                    # Gate B seeds 1-3 keep their approved selection order.
                    return (
                        1 if last_used.get(qid) == seed - 1 else 0,
                        uses[qid],
                        paper_counts[paper],
                        topic_counts[primary],
                        -len(tags),
                        _tie(seed, slot_label, qid),
                    )
                # Later Library seeds prioritise covering source papers
                # first, then reuse/topic balance.
                return (
                    paper_counts[paper],
                    1 if last_used.get(qid) == seed - 1 else 0,
                    uses[qid],
                    topic_counts[primary],
                    -len(tags),
                    _tie(seed, slot_label, qid),
                )
            best = min(candidates, key=score)
            question = questions[best]
            cluster = str(question.get("duplicate_cluster")
                          or question.get("content_hash") or best)
            chosen_ids.add(best)
            chosen_clusters.add(cluster)
            paper_counts[str(question.get("source_paper") or "")] += 1
            for tag in question.get("topic_tags") or ["general"]:
                topic_counts[str(tag)] += 1
            return {
                "slot": slot_label,
                "part": part,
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

        strict_new = seed <= 3
        infeasible = False
        # Pick the scarce structured slots first so Part A fills around them.
        for part, _number, marks, label in specs:
            if part == "A":
                continue
            row = pick(part, marks, label, strict_new)
            if not row:
                infeasible = True
                break
            chosen.append(row)
        if infeasible:
            # The reuse cap is exhausted; the caller receives the seeds that
            # are feasible (Library size is min(20, feasible)).
            break
        # Part A slots: spread across topics and source papers.
        for part, _number, marks, label in specs:
            if part != "A":
                continue
            row = pick(part, marks, label, strict_new)
            if not row:
                infeasible = True
                break
            row["slot"] = label
            chosen.append(row)
        if infeasible:
            break
        order = {label: index
                 for index, (_part, _number, _marks, label)
                 in enumerate(specs)}
        chosen.sort(key=lambda row: order[row["slot"]])
        # Renumber figures and tables sequentially within the paper.
        fig_n = 0
        table_n = 0
        for row in chosen:
            question = questions[row["question_id"]]
            labels, fig_n, table_n = _asset_label_info(
                question, fig_n, table_n)
            row["asset_labels"] = labels
        for row in chosen:
            qid = row["question_id"]
            uses[qid] += 1
            last_used[qid] = seed
        used_any |= {row["question_id"] for row in chosen}
        used_clusters_any |= {row["duplicate_cluster"] for row in chosen}
        slots = chosen
        plans.append({
            "schema_version": 3,
            "subject": SUBJECT,
            "seed": seed,
            "slots": slots,
            "total_marks": sum(slot["marks"] for slot in slots),
            "distinct_papers": len({slot["source_paper"] for slot in slots}),
            "topic_coverage": sorted({
                topic for slot in slots for topic in slot["topic_tags"]}),
            "reuse_cap": REUSE_CAP,
            "sources": sorted({slot["source_paper"] for slot in slots}),
        })
    return plans


# ---------------------------------------------------------------------------
# paper rendering
# ---------------------------------------------------------------------------

def _mapping_for_slot(slot: dict) -> dict[str, str]:
    mapping = {}
    for info in (slot.get("asset_labels") or {}).values():
        match = re.match(r"(?i)^(figure|table)\s+(\d+)$",
                         str(info.get("old") or "").strip())
        if not match:
            continue
        key = f"{match.group(1).title()} {int(match.group(2))}"
        mapping[key] = info.get("new", key)
    return mapping


def _rewrite_slot_text(text: str, slot: dict) -> str:
    mapping = _mapping_for_slot(slot)
    return rewrite_references(text, mapping) if mapping else str(text or "")


def _asset_by_id(question: dict, aid: str) -> dict | None:
    for asset in question.get("_assets") or []:
        if asset.get("id") == aid:
            return asset
    return None


def _caption_for_asset(asset: dict, new_label: str) -> str:
    old = str(asset.get("label") or "").strip()
    caption = " ".join(str(asset.get("caption") or "").split())
    if not caption and not re.match(r"(?i)^(figure|table)\s+\d+$", old):
        return ""
    if not caption:
        return new_label
    if old and caption.lower().startswith(old.lower()):
        return new_label + caption[len(old):]
    if re.match(r"(?i)^(figure|table)\s+\d+$", caption):
        return re.sub(r"(?i)^(figure|table)\s+\d+", new_label, caption)
    return f"{new_label}: {caption}"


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


def _add_native_table(doc, table_data: dict, *,
                      font_size: float = 9.0) -> None:
    rows = table_data.get("rows") or []
    if not rows:
        return
    columns = max(sum(int(cell.get("colspan") or 1)
                      for cell in (row.get("cells") or []))
                  for row in rows)
    if columns <= 0:
        return
    table = doc.add_table(rows=len(rows), cols=columns)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    _set_table_borders(table)
    for r_index, row in enumerate(rows):
        col = 0
        for cell_data in row.get("cells") or []:
            if col >= columns:
                break
            colspan = max(1, int(cell_data.get("colspan") or 1))
            cell = table.cell(r_index, col)
            if colspan > 1 and col + colspan <= columns:
                cell = cell.merge(table.cell(r_index, col + colspan - 1))
            cell.text = ""
            paragraph = cell.paragraphs[0]
            paragraph.paragraph_format.space_before = Pt(1)
            paragraph.paragraph_format.space_after = Pt(1)
            run = paragraph.add_run(str(cell_data.get("text") or ""))
            _set_run_font(run, font_size, bold=(r_index == 0))
            if r_index == 0:
                _shade_cell(cell, "D9E2F3")
            col += colspan
    # Fixed equal widths within the text column.
    section = doc.sections[-1]
    total_cm = (section.page_width - section.left_margin
                - section.right_margin) / 360000
    width = Cm(min(total_cm * 0.95, 16.0) / columns)
    for row in table.rows:
        for cell in row.cells:
            cell.width = width
    spacer = doc.add_paragraph()
    spacer.paragraph_format.space_before = Pt(0)
    spacer.paragraph_format.space_after = Pt(2)
    spacer.paragraph_format.line_spacing = Pt(2)


def _add_asset(doc, asset: dict, info: dict, *,
               max_width_cm: float = 13.0,
               max_height_cm: float = 9.5) -> None:
    new_label = str(info.get("new") or asset.get("label") or "")
    caption = _caption_for_asset(asset, new_label)
    if (str(asset.get("kind")) == "table"
            and str(asset.get("treatment")) == "native_table"
            and asset.get("native_table")):
        if caption:
            cap = doc.add_paragraph()
            cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
            cap.paragraph_format.space_before = Pt(4)
            cap.paragraph_format.space_after = Pt(2)
            cap.paragraph_format.keep_with_next = True
            run = cap.add_run(caption)
            _set_run_font(run, 8.5, italic=True)
        _add_native_table(doc, asset["native_table"])
        return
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
        cap.paragraph_format.keep_together = True
        run = cap.add_run(caption)
        _set_run_font(run, 8.5, italic=True)


def _add_objective_question(doc, question: dict, slot: dict, number: int,
                            cache: Path) -> None:
    qid = str(question["id"])
    stem = str(question.get("stem") or "").strip()
    if not stem:
        stem = str(question.get("native_text") or "").strip()
        # Avoid duplicating the printed options inside the stem fallback.
        stem = re.split(r"\s+A\.\s", stem, maxsplit=1)[0].strip()
    stem = _rewrite_slot_text(stem, slot)
    if question.get("assets"):
        # The bank stem can end with the printed figure/table caption that
        # MinerU appended after the question sentence; the renderer adds the
        # caption under the renumbered asset instead.
        stem = re.sub(
            r"(?<=[.?!])\s+(?:Amplitude\s+)?(?:Figure|Table)\s+\d+\s*$",
            "", stem, flags=re.I).strip()
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.left_indent = Inches(0.32)
    pf.first_line_indent = Inches(-0.32)
    pf.space_before = Pt(4)
    pf.space_after = Pt(1)
    pf.line_spacing = 1.5
    pf.keep_together = True
    pf.keep_with_next = True
    run = p.add_run(f"{number}.\t")
    _set_run_font(run, 10.2, bold=True)
    _add_rich_text(p, stem, cache, qid, size=10.2)
    # Figures/tables referenced by the objective question.
    labels = slot.get("asset_labels") or {}
    for aid in question.get("assets") or []:
        asset = _asset_by_id(question, aid)
        if asset is not None:
            _add_asset(doc, asset, labels.get(aid) or {},
                       max_width_cm=11.5, max_height_cm=6.5)
    options = question.get("options") or {}
    keys = sorted(options.keys())
    for index, key in enumerate(keys):
        option_text = _rewrite_slot_text(str(options[key]), slot)
        opt = doc.add_paragraph()
        opf = opt.paragraph_format
        opf.left_indent = Inches(0.62)
        opf.first_line_indent = Inches(-0.3)
        opf.space_before = Pt(0)
        opf.space_after = Pt(0)
        opf.line_spacing = 1.5
        opf.keep_together = True
        opf.keep_with_next = index < len(keys) - 1
        run = opt.add_run(f"{key}.\t")
        _set_run_font(run, 10.2)
        _add_rich_text(opt, option_text, cache, qid, size=10.2)


def _strip_marks(text: str) -> str:
    value = re.sub(r"\(\s*\d+(?:\.\d+)?\s*marks?\s*\)", "",
                   str(text or ""), flags=re.I)
    return value.strip()


def _add_structured_question(doc, question: dict, slot: dict, number: int,
                             cache: Path) -> None:
    qid = str(question["id"])
    heading = doc.add_paragraph()
    heading.paragraph_format.space_before = Pt(8)
    heading.paragraph_format.space_after = Pt(3)
    heading.paragraph_format.line_spacing = 1.5
    heading.paragraph_format.keep_with_next = True
    run = heading.add_run(f"QUESTION {number}")
    _set_run_font(run, 11, bold=True)
    stem = _rewrite_slot_text(str(question.get("stem") or "").strip(), slot)
    if stem:
        paragraph = doc.add_paragraph()
        paragraph.paragraph_format.line_spacing = 1.5
        paragraph.paragraph_format.space_after = Pt(3)
        paragraph.paragraph_format.keep_with_next = True
        _add_rich_text(paragraph, _strip_marks(stem),
                       cache, qid, size=10.5)
    parts = list(question.get("parts") or [])
    if not parts:
        parts = [{
            "label": "",
            "marks": int(question.get("marks") or 0),
            "text": str(question.get("native_text") or ""),
        }]
    labels = slot.get("asset_labels") or {}
    part_assets: list[list[str]] = [[] for _ in parts]
    for aid in question.get("assets") or []:
        asset = _asset_by_id(question, aid)
        if asset is None:
            continue
        old = str(asset.get("label") or "").strip()
        target = None
        for index, part in enumerate(parts):
            part_text = str(part.get("text") or "")
            if old and old.lower() in part_text.lower():
                target = index
                break
        if target is None:
            target = len(parts) - 1
        part_assets[target].append(aid)
    for index, part in enumerate(parts):
        raw_text = _rewrite_slot_text(str(part.get("text") or ""), slot)
        lines = [_strip_marks(line) for line in raw_text.splitlines()]
        # Drop a caption line that the asset renderer will print itself.
        asset_label_names = set()
        for info in labels.values():
            for key in ("old", "new"):
                value = str(info.get(key) or "").strip().lower()
                if value:
                    asset_label_names.add(value)
        kept_lines = []
        for line in lines:
            match = re.match(
                r"^\s*(Figure|Table)\s+(\d+)\s*:?\s*", line, re.I)
            label_name = (f"{match.group(1).title()} "
                          f"{int(match.group(2))}".lower()
                          if match else "")
            if match and label_name in asset_label_names and (
                    line.strip().lower() == label_name
                    or ":" in line):
                continue
            kept_lines.append(line)
        lines = [line for line in kept_lines if line.strip()]
        label = str(part.get("label") or "")
        for line_index, line in enumerate(lines):
            p = doc.add_paragraph()
            pf = p.paragraph_format
            pf.left_indent = Inches(0.55 if line_index else 0.32)
            pf.first_line_indent = Inches(-0.32 if line_index == 0 else 0)
            pf.space_before = Pt(3 if line_index == 0 else 0)
            pf.space_after = Pt(0)
            pf.line_spacing = 1.5
            pf.keep_together = True
            pf.keep_with_next = True
            if line_index == 0 and label:
                run = p.add_run(f"{label})")
                _set_run_font(run, 10.5, bold=True)
                run = p.add_run("\t")
                _set_run_font(run, 10.5)
            _add_rich_text(p, line.strip(), cache, qid, size=10.5)
        for aid in part_assets[index]:
            asset = _asset_by_id(question, aid)
            if asset is not None:
                _add_asset(doc, asset, labels.get(aid) or {},
                           max_width_cm=12.0, max_height_cm=7.5)
        _marks_line(doc, int(part.get("marks") or 0))


def build_paper(plan: dict, out_dir: Path) -> Path:
    questions = _questions()
    target = out_dir / "paper.docx"
    document = docx.Document(str(PAPER_TEMPLATE))
    for part in ("A", "B", "C"):
        rows = [slot for slot in plan["slots"] if slot["part"] == part]
        marks = sum(int(slot["marks"]) for slot in rows)
        title = document.add_paragraph()
        title.alignment = WD_ALIGN_PARAGRAPH.CENTER
        title.paragraph_format.page_break_before = True
        title.paragraph_format.space_before = Pt(0)
        title.paragraph_format.space_after = Pt(8)
        title.paragraph_format.line_spacing = 1.5
        title.paragraph_format.keep_with_next = True
        run = title.add_run(f"PART {part} ({marks} MARKS)")
        _set_run_font(run, 11.5, bold=True)
        for number, slot in enumerate(rows, start=1):
            question = questions[slot["question_id"]]
            if part == "A":
                _add_objective_question(document, question, slot, number,
                                        CACHE)
            else:
                _add_structured_question(document, question, slot, number,
                                         CACHE)
    end = document.add_paragraph()
    end.alignment = WD_ALIGN_PARAGRAPH.CENTER
    end.paragraph_format.space_before = Pt(18)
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
        try:
            return _plain_math(match.group(1))
        except Exception:
            return match.group(1)
    return re.sub(r"\$([^$\n]+)\$", repl, str(text or ""))


def _add_md_inline(paragraph, text: str, size: float = 9.5,
                   *, bold: bool = False) -> None:
    for token in re.split(r"(\*\*.+?\*\*|`[^`]+`)", _md_math_text(text)):
        if not token:
            continue
        if token.startswith("**") and token.endswith("**"):
            run = paragraph.add_run(token[2:-2])
            _set_run_font(run, size, bold=True)
        elif token.startswith("`") and token.endswith("`"):
            run = paragraph.add_run(token[1:-1])
            _set_run_font(run, size - 0.5)
            run.font.name = "Consolas"
        else:
            run = paragraph.add_run(token)
            _set_run_font(run, size, bold=bold)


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
    if columns == 2:
        fractions = [0.34, 0.66]
    elif columns == 3:
        fractions = [0.24, 0.38, 0.38]
    elif columns == 4:
        fractions = [0.20, 0.22, 0.28, 0.30]
    elif columns == 5:
        fractions = [0.14, 0.19, 0.22, 0.22, 0.23]
    else:
        fractions = [1 / columns] * columns

    def fill_row(cells, values, *, header=False):
        for column, (cell, value) in enumerate(zip(cells, values)):
            cell.width = Cm(total_cm * fractions[column])
            paragraph = cell.paragraphs[0]
            paragraph.paragraph_format.space_before = Pt(0)
            paragraph.paragraph_format.space_after = Pt(0)
            paragraph.paragraph_format.line_spacing = 1.0
            _add_md_inline(paragraph, str(value), size, bold=header)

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
    for row in table.rows:
        for cell in row.cells:
            for paragraph in cell.paragraphs:
                paragraph.paragraph_format.space_after = Pt(0)
    spacer = doc.add_paragraph()
    spacer.paragraph_format.space_before = Pt(0)
    spacer.paragraph_format.space_after = Pt(0)
    spacer.paragraph_format.line_spacing = Pt(2)


def _add_code_block(doc, lines: list[str]) -> None:
    paragraph = doc.add_paragraph()
    pf = paragraph.paragraph_format
    pf.left_indent = Inches(0.4)
    pf.space_before = Pt(4)
    pf.space_after = Pt(4)
    pf.line_spacing = 1.0
    pf.keep_together = True
    run = paragraph.add_run()
    for index, line in enumerate(lines):
        if index:
            run.add_break()
        run.add_text(str(line))
    _set_run_font(run, 8.5)
    run.font.name = "Consolas"
    rpr = run._element.get_or_add_rPr()
    fonts = rpr.find(qn("w:rFonts"))
    if fonts is None:
        fonts = rpr.makeelement(qn("w:rFonts"), {})
        rpr.insert(0, fonts)
    for attr in ("w:ascii", "w:hAnsi", "w:cs"):
        fonts.set(qn(attr), "Consolas")


def _add_md_paragraph(doc, text: str, size: float = 9.3, *,
                      indent: float = 0.5, bullet: bool = False,
                      number: str = "", heading: bool = False) -> None:
    paragraph = doc.add_paragraph()
    paragraph.paragraph_format.left_indent = Cm(indent)
    paragraph.paragraph_format.space_before = Pt(3 if heading else 0)
    paragraph.paragraph_format.space_after = Pt(0)
    if heading or str(text).rstrip().endswith(":"):
        paragraph.paragraph_format.keep_with_next = True
    if bullet:
        run = paragraph.add_run("• ")
        _set_run_font(run, size)
    if number:
        run = paragraph.add_run(f"{number} ")
        _set_run_font(run, size, bold=True)
    _add_md_inline(paragraph, text, size, bold=heading)


def _add_diagram(doc, path: Path, caption: str) -> None:
    if not path.is_file():
        return
    try:
        from PIL import Image
        with Image.open(path) as image:
            width_px, height_px = image.size
        width_cm = 15.0
        height_cm = width_cm * height_px / max(1, width_px)
        if height_cm > 11.0:
            height_cm = 11.0
            width_cm = height_cm * width_px / max(1, height_px)
    except Exception:
        width_cm, height_cm = 15.0, None
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(4)
    p.paragraph_format.space_after = Pt(2)
    p.paragraph_format.keep_with_next = True
    if height_cm:
        p.add_run().add_picture(str(path), width=Cm(width_cm),
                                height=Cm(height_cm))
    else:
        p.add_run().add_picture(str(path), width=Cm(width_cm))
    cap = doc.add_paragraph()
    cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
    cap.paragraph_format.space_before = Pt(0)
    cap.paragraph_format.space_after = Pt(6)
    cap.paragraph_format.keep_together = True
    run = cap.add_run(caption)
    _set_run_font(run, 8.0, italic=True)


def _mermaid_caption(source: str, fallback: str = "Mermaid diagram") -> str:
    for line in source.splitlines():
        match = re.match(r"%%\s*caption:\s*(.+)", line, re.IGNORECASE)
        if match:
            return match.group(1).strip()
    return fallback


def _add_markdown_answer(doc, text: str, *, label: str = "",
                         size: float = 9.3,
                         diagram_paths: dict[str, Path] | None = None) -> None:
    diagram_paths = diagram_paths or {}
    lines = str(text or "").splitlines()
    index = 0
    if label:
        label_p = doc.add_paragraph()
        label_p.paragraph_format.left_indent = Cm(0.4)
        label_p.paragraph_format.space_before = Pt(3)
        label_p.paragraph_format.space_after = Pt(0)
        label_p.paragraph_format.keep_with_next = True
        run = label_p.add_run(f"{label})")
        _set_run_font(run, 10, bold=True)
    while index < len(lines):
        line = lines[index]
        stripped = line.strip()
        if not stripped:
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
            headers = [_md_math_text(cell)
                       for cell in _table_cells(line)]
            rows = []
            index += 2
            while index < len(lines):
                candidate = lines[index].strip()
                if not candidate or "|" not in candidate:
                    break
                rows.append([_md_math_text(cell)
                             for cell in _table_cells(candidate)])
                index += 1
            _add_markdown_table(doc, headers, rows, size=size - 0.8)
            continue
        heading = re.match(r"^(#{2,4})\s+(.*)$", stripped)
        if heading:
            _add_md_paragraph(doc, heading.group(2), size=size + 0.4,
                              indent=0.4, heading=True)
            index += 1
            continue
        if re.fullmatch(r"-{3,}|\*{3,}", stripped):
            index += 1
            continue
        bullet = re.match(r"^[-*]\s+(.*)$", stripped)
        if bullet:
            _add_md_paragraph(doc, bullet.group(1), size=size,
                              indent=0.7, bullet=True)
            index += 1
            continue
        numbered = re.match(r"^(\d+)[.)]\s+(.*)$", stripped)
        if numbered:
            _add_md_paragraph(doc, numbered.group(2), size=size,
                              indent=0.7, number=f"{numbered.group(1)}.")
            index += 1
            continue
        _add_md_paragraph(doc, stripped, size=size, indent=0.4)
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


def _add_scheme_objective(doc, question: dict, number: int,
                          cache: Path) -> None:
    answer = question.get("_answer") or {}
    sub = (answer.get("subparts") or [{}])[0]
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(4)
    p.paragraph_format.space_after = Pt(0)
    p.paragraph_format.keep_with_next = True
    run = p.add_run(f"{number}. ")
    _set_run_font(run, 9.5, bold=True)
    run = p.add_run("Answer: ")
    _set_run_font(run, 9.5, bold=True)
    run = p.add_run(str(sub.get("answer") or "No answer."))
    _set_run_font(run, 9.5, bold=True)
    explanation = " ".join(sub.get("working") or [])
    if explanation:
        ep = doc.add_paragraph()
        ep.paragraph_format.left_indent = Cm(0.55)
        ep.paragraph_format.space_before = Pt(0)
        ep.paragraph_format.space_after = Pt(0)
        _add_md_inline(ep, explanation, 8.8)
    for point in answer.get("marking_points") or []:
        bp = doc.add_paragraph()
        bp.paragraph_format.left_indent = Cm(0.55)
        bp.paragraph_format.space_before = Pt(0)
        bp.paragraph_format.space_after = Pt(0)
        run = bp.add_run("• ")
        _set_run_font(run, 8.5)
        _add_md_inline(bp, str(point), 8.5)
    sp = doc.add_paragraph()
    sp.paragraph_format.left_indent = Cm(0.55)
    sp.paragraph_format.space_before = Pt(0)
    sp.paragraph_format.space_after = Pt(2)
    run = sp.add_run(f"Source: {question.get('source_paper')}  |  "
                     f"1 mark  |  model_unofficial")
    _set_run_font(run, 7.8, italic=True)


def _add_scheme_structured(doc, question: dict, number: int,
                           cache: Path,
                           diagram_paths: dict[str, Path] | None = None
                           ) -> None:
    heading = doc.add_paragraph()
    heading.paragraph_format.space_before = Pt(8)
    heading.paragraph_format.space_after = Pt(1)
    heading.paragraph_format.keep_with_next = True
    run = heading.add_run(f"QUESTION {number}")
    _set_run_font(run, 11, bold=True)
    source = doc.add_paragraph()
    source.paragraph_format.space_after = Pt(2)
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
            doc, str(sub.get("answer") or "No answer."), label=label,
            diagram_paths=diagram_paths)
        _marks_line(doc, int(part.get("marks") or 0))
    points = answer.get("marking_points") or []
    if points:
        p = doc.add_paragraph()
        p.paragraph_format.space_before = Pt(2)
        p.paragraph_format.space_after = Pt(0)
        p.paragraph_format.keep_with_next = True
        run = p.add_run(
            "Marking points"
            + (" (part allocation)" if answer.get("marking_points_source")
               == "part_allocation" else "") + ":")
        _set_run_font(run, 8.8, bold=True)
        for point in points:
            bp = doc.add_paragraph()
            bp.paragraph_format.left_indent = Cm(0.55)
            bp.paragraph_format.space_before = Pt(0)
            bp.paragraph_format.space_after = Pt(0)
            bp.paragraph_format.keep_together = True
            run = bp.add_run("• ")
            _set_run_font(run, 8.6)
            _add_md_inline(bp, str(point), 8.6)


def _fix_header_page_numbers(document) -> None:
    """Widen fixed-width PAGE boxes so two-digit page numbers fit."""
    target_emu = 381000
    target_pt = 30.0
    seen: set[int] = set()
    for section in document.sections:
        header = section.header._element
        if id(header) in seen:
            continue
        seen.add(id(header))
        for anchor in header.iter(qn("wp:anchor")):
            if not any("PAGE" in (t.text or "")
                       for t in anchor.iter(qn("w:instrText"))):
                continue
            extent = anchor.find(qn("wp:extent"))
            if extent is None or int(extent.get("cx") or 0) >= target_emu:
                continue
            old_emu = int(extent.get("cx") or 0)
            extent.set("cx", str(target_emu))
            for alt_extent in anchor.iter(
                    "{http://schemas.openxmlformats.org/drawingml/2006/main}ext"):
                if alt_extent.get("cx") == str(old_emu):
                    alt_extent.set("cx", str(target_emu))
            holder = anchor.find(qn("wp:positionH"))
            offset = (holder.find(qn("wp:posOffset"))
                      if holder is not None else None)
            if offset is not None and offset.text:
                offset.text = str(int(offset.text)
                                  - (target_emu - old_emu) // 2)
            for paragraph in anchor.iter(qn("w:p")):
                if not any("PAGE" in (t.text or "")
                           for t in paragraph.iter(qn("w:instrText"))):
                    continue
                properties = paragraph.find(qn("w:pPr"))
                if properties is None:
                    properties = OxmlElement("w:pPr")
                    paragraph.insert(0, properties)
                align = properties.find(qn("w:jc"))
                if align is None:
                    align = OxmlElement("w:jc")
                    properties.append(align)
                align.set(qn("w:val"), "center")
        for shape in header.iter(
                "{urn:schemas-microsoft-com:vml}shape"):
            if not any("PAGE" in (t.text or "")
                       for t in shape.iter(qn("w:instrText"))):
                continue
            style = shape.get("style") or ""
            width = re.search(r"width:([\d.]+)pt", style)
            left = re.search(r"margin-left:([\d.]+)pt", style)
            if not width or float(width.group(1)) >= target_pt:
                continue
            if left:
                shift = (target_pt - float(width.group(1))) / 2
                style = style.replace(
                    left.group(0),
                    f"margin-left:{float(left.group(1)) - shift:.2f}pt")
            style = style.replace(width.group(0), f"width:{target_pt:g}pt")
            if "text-align:center" not in style:
                style = style.replace("position:absolute;",
                                      "position:absolute;text-align:center;")
            shape.set("style", style)


def build_scheme(plan: dict, out_dir: Path) -> Path:
    questions = _questions()
    target = out_dir / "scheme.docx"
    sources = _collect_scheme_diagrams(plan, questions)
    diagram_paths = (render_sources(sources, DIAGRAMS_DIR)
                     if sources else {})
    document = _scheme_document()
    for part in ("A", "B", "C"):
        rows = [slot for slot in plan["slots"] if slot["part"] == part]
        marks = sum(int(slot["marks"]) for slot in rows)
        title = document.add_paragraph()
        if part != "A":
            title.paragraph_format.page_break_before = True
        title.alignment = WD_ALIGN_PARAGRAPH.CENTER
        title.paragraph_format.space_before = Pt(2 if part == "A" else 0)
        title.paragraph_format.space_after = Pt(6)
        title.paragraph_format.keep_with_next = True
        run = title.add_run(f"PART {part} — MARKING SCHEME ({marks} MARKS)")
        _set_run_font(run, 11.5, bold=True)
        for number, slot in enumerate(rows, start=1):
            question = questions[slot["question_id"]]
            if part == "A":
                _add_scheme_objective(document, question, number, CACHE)
            else:
                _add_scheme_structured(document, question, number, CACHE,
                                       diagram_paths=diagram_paths)
    _fix_header_page_numbers(document)
    document.save(str(target))
    return target


def _set_page_count(path: Path, marker: str, pages: int) -> bool:
    document = docx.Document(str(path))
    changed = False
    for paragraph in document.paragraphs:
        if marker in paragraph.text:
            paragraph.text = f"{marker} {pages} printed pages"
            changed = True
            break
    if changed:
        document.save(str(path))
    return changed


# ---------------------------------------------------------------------------
# QA and seed building
# ---------------------------------------------------------------------------

def _pdf_text(path: Path) -> str:
    with pymupdf.open(str(path)) as document:
        return " ".join(" ".join(page.get_text().split())
                        for page in document)


def qa_seed(plan: dict, out_dir: Path) -> dict:
    questions = _questions()
    problems = []
    slots = plan.get("slots") or []
    if len(slots) != PART_A_COUNT + len(PART_B_MARKS) + PART_C_COUNT:
        problems.append(f"expected 36 slots, found {len(slots)}")
    by_part = Counter(slot["part"] for slot in slots)
    if dict(by_part) != {"A": 30, "B": 6, "C": 3}:
        problems.append(f"part slot counts wrong: {dict(by_part)}")
    if len({row["question_id"] for row in slots}) != len(slots):
        problems.append("question repeated inside the seed")
    clusters = [row.get("duplicate_cluster") for row in slots]
    if len(set(clusters)) != len(clusters):
        problems.append("duplicate cluster repeated inside the seed")
    if len({row["source_paper"] for row in slots}) < 8:
        problems.append("fewer than eight distinct source papers")
    total = sum(int(row.get("marks") or 0) for row in slots)
    if total != TARGET_MARKS:
        problems.append(f"marks total {total}, expected {TARGET_MARKS}")
    expected_b = PART_B_MARKS
    actual_b = [int(row["marks"]) for row in slots if row["part"] == "B"]
    if actual_b != expected_b:
        problems.append(f"Part B slot marks {actual_b} != {expected_b}")
    for row in slots:
        question = questions.get(row["question_id"])
        if question is None:
            problems.append(f"{row['question_id']} is missing")
            continue
        if question.get("status") != "approved":
            problems.append(f"{row['question_id']} is not approved")
        answer = question.get("_answer") or {}
        if not answer.get("usable"):
            problems.append(f"{row['question_id']} has no usable answer")
        if int(question.get("marks") or 0) != int(row["marks"]):
            problems.append(f"{row['question_id']} mark mismatch with slot")
        if question.get("part") != row["part"]:
            problems.append(f"{row['question_id']} part mismatch")
        if str(question.get("part")) in {"B", "C"}:
            parts = question.get("parts") or []
            if sum(int(part.get("marks") or 0) for part in parts) != int(
                    question.get("marks") or 0):
                problems.append(f"{row['question_id']} part marks do not sum")
            expected_labels = [str(part.get("label") or "").lower()
                               for part in parts]
            answer_labels = [str(sub.get("label") or "").lower()
                             for sub in answer.get("subparts") or []]
            if expected_labels != answer_labels:
                problems.append(f"{row['question_id']} answer labels differ")
            points = answer.get("marking_points") or []
            point_total = sum(int(re.match(r"(\d+)", str(point)).group(1))
                              for point in points
                              if re.match(r"(\d+)", str(point)))
            if point_total != int(question.get("marks") or 0):
                problems.append(f"{row['question_id']} marking points "
                                f"{point_total} != {question.get('marks')}")
        for aid in question.get("assets") or []:
            asset = _asset_by_id(question, aid)
            if asset is None:
                problems.append(f"{row['question_id']} asset {aid} missing")
                continue
            if asset.get("verdict") != "approved":
                problems.append(f"{row['question_id']} asset {aid} "
                                "not approved")
            path = Path(str(asset.get("path") or ""))
            if not path.is_file():
                problems.append(f"{row['question_id']} asset file missing")
        # Verify renumbered references resolve to inserted assets.
        labels = slot_label_set = {
            str(info.get("new")) for info in
            (row.get("asset_labels") or {}).values()}
        mapping = _mapping_for_slot(row)
        rewritten = _rewrite_slot_text(
            str(question.get("native_text") or ""), row)
        for match in re.finditer(r"\b(Figure|Table)\s+(\d+)\b", rewritten):
            ref = f"{match.group(1).title()} {int(match.group(2))}"
            if ref not in labels:
                # A reference may be phrased without an actual asset only if
                # the question had no asset; report unresolved inserted refs.
                if question.get("assets"):
                    problems.append(
                        f"{row['question_id']} reference {ref} unresolved")
    paper = out_dir / "paper.docx"
    scheme = out_dir / "scheme.docx"
    for path in (paper, scheme):
        if not path.is_file():
            problems.append(f"{path.name} is missing")
    paper_text = ""
    scheme_text = ""
    if paper.is_file():
        document = docx.Document(str(paper))
        paper_text = "\n".join(p.text for p in document.paragraphs)
        for table in document.tables:
            for row in table.rows:
                paper_text += "\n" + " | ".join(
                    cell.text for cell in row.cells)
        for marker in ("PART A (30 MARKS)", "PART B (40 MARKS)",
                       "PART C (30 MARKS)", "END OF QUESTION PAPER"):
            if marker not in paper_text:
                problems.append(f"paper is missing: {marker}")
        headings = [p.text.strip() for p in document.paragraphs
                    if re.fullmatch(r"QUESTION\s+\d+", p.text.strip())]
        if len(headings) != len(PART_B_MARKS) + PART_C_COUNT:
            problems.append(
                f"paper has {len(headings)} QUESTION headings, expected "
                f"{len(PART_B_MARKS) + PART_C_COUNT}")
        for forbidden in ("CSC662", "COMPUTER SECURITY", "needs_fix",
                          "placeholder", "TODO", "model_unofficial"):
            if forbidden in paper_text:
                problems.append(f"paper contains forbidden token: {forbidden}")
        # Owner Gate B condition: every question line uses 1.5 line spacing.
        space_paras = [
            p for p in document.paragraphs
            if re.match(r"^(?:\d+\.\s|[A-D]\.\s|QUESTION \d+$|[a-e]\)\s)",
                        p.text.strip())]
        if len(space_paras) < 39:
            problems.append(
                f"only {len(space_paras)} question paragraphs found for "
                "spacing check")
        unspaced = [p.text.strip()[:60] for p in space_paras
                    if p.paragraph_format.line_spacing != 1.5]
        if unspaced:
            problems.append(
                "question paragraphs without 1.5 line spacing: "
                + "; ".join(unspaced[:5]))
    if scheme.is_file():
        document = docx.Document(str(scheme))
        scheme_text = "\n".join(p.text for p in document.paragraphs)
        for marker in ("PART A — MARKING SCHEME (30 MARKS)",
                       "PART B — MARKING SCHEME (40 MARKS)",
                       "PART C — MARKING SCHEME (30 MARKS)",
                       "model_unofficial", "Marking points"):
            if marker not in scheme_text:
                problems.append(f"scheme is missing: {marker}")
        for forbidden in ("CSC662", "COMPUTER SECURITY", "needs_fix",
                          "placeholder", "TODO"):
            if forbidden in scheme_text:
                problems.append(f"scheme contains forbidden token: {forbidden}")
    paper_pages = scheme_pages = 0
    if (out_dir / "paper.pdf").is_file():
        paper_pdf = out_dir / "paper.pdf"
        paper_pages = len(pymupdf.open(str(paper_pdf)))
        pdf_text = _pdf_text(paper_pdf)
        for marker in ("PART A (30 MARKS)", "PART B (40 MARKS)",
                       "PART C (30 MARKS)", "END OF QUESTION PAPER"):
            if marker not in pdf_text:
                problems.append(f"paper PDF is missing: {marker}")
        if f"consists of {paper_pages} printed pages" not in pdf_text:
            problems.append("paper cover page count does not match PDF")
    if (out_dir / "scheme.pdf").is_file():
        scheme_pdf = out_dir / "scheme.pdf"
        scheme_pages = len(pymupdf.open(str(scheme_pdf)))
        pdf_text = _pdf_text(scheme_pdf)
        for marker in ("PART A — MARKING SCHEME", "PART B — MARKING SCHEME",
                       "PART C — MARKING SCHEME", "model_unofficial"):
            if marker not in pdf_text:
                problems.append(f"scheme PDF is missing: {marker}")
        if f"consists of {scheme_pages} printed pages" not in pdf_text:
            problems.append("scheme cover page count does not match PDF")
    return {
        "seed": plan["seed"],
        "slots": len(slots),
        "pieces": dict(by_part),
        "total_marks": total,
        "distinct_papers": len({row["source_paper"] for row in slots}),
        "paper_pages": paper_pages,
        "scheme_pages": scheme_pages,
        "problems": problems,
    }


FEASIBLE_SEEDS = 16


def build_seed(seed: int, out_dir: Path | None = None) -> dict:
    plans = build_plans(seed_count=max(seed, FEASIBLE_SEEDS))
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
        "model": "itt400-v2-exact-recycle",
        "cost_usd": 0.0,
        "accepted": len(plan["slots"]),
        "placeholders": 0,
        "total_slots": len(plan["slots"]),
        "total_marks": plan["total_marks"],
        "has_practice_mode": False,
        "has_placeholders": False,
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
