"""V5 assembly for ICT502 seeds 1-3.

Five approved questions per seed, 20 marks each, 100 marks total.  Every
question is a real approved past-paper question; no question repeats inside a
seed, reuse is capped at four across the three seeds, and seeds prefer five
distinct source papers and broad topic coverage.

Run:
    uv run python -m src.subjects.ict502.assemble_v5 --seeds 1-3
"""
from __future__ import annotations

import argparse
import functools
import hashlib
import html
import json
import re
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

import docx
import pymupdf
from docx.enum.section import WD_ORIENT, WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt

import src.subjects.csc404.assemble_v5 as render
from src import config
from src.assemble.pdf_export import export_pdf
from src.bank.store import BankStore, load_json, save_json
from src.subjects.ict502 import diagrams as ict502_diagrams
from src.subjects.mat133.render_v5 import (
    _add_rich_text,
    _marks_line,
    _set_run_font,
)

SUBJECT = "ICT502"
TRACKING = config.TRACKING_DIR / "ict502"
BANK = TRACKING / "bank"
PAPER_TEMPLATE = config.subject_reference_dir("ICT502") / "ICT502 TEMPLATE.docx"
SCHEME_TEMPLATE = config.subject_reference_dir("ICT502") / "ICT502 SCHEME.docx"
OUT = config.PROJECT_ROOT / "outputs" / "review" / "ict502_v2" / "seeds"
CACHE = OUT / "_math"
DIAGRAMS = TRACKING / "diagrams" / "index.json"
SCHEME_MD_DIR = TRACKING / "scheme_markdown"
PART_MARKER = re.compile(
    r"<!--\s*part:\s*([A-Za-z0-9]*)\s*-->", re.IGNORECASE)
ROLES = ("Q1", "Q2", "Q3", "Q4", "Q5")
REUSE_CAP = 4
TARGET_MARKS = 100
MIN_DISTINCT_PAPERS = 5

ROLE_TOPICS = {
    "Q1": ({"database_concepts", "data_warehouse", "file_system"},
           {"database_concepts", "data_warehouse"}),
    "Q2": ({"relational_model", "erd", "sql"},
           {"relational_model", "erd"}),
    "Q3": ({"transaction", "recovery", "concurrency_control"},
           {"transaction", "recovery"}),
    "Q4": ({"query_processing", "distributed_db"},
           {"distributed_db", "query_processing"}),
    "Q5": ({"database_development", "erd", "normalization", "data_warehouse"},
           {"database_development", "normalization"}),
}


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _today() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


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


def _candidate_pool(role: str, questions: dict[str, dict]) -> list[str]:
    strong, weak = ROLE_TOPICS[role]
    strong_ids = [qid for qid, q in questions.items()
                  if set(q.get("topic_tags") or []) & strong
                  and (q.get("_answer") or {}).get("usable")]
    weak_ids = [qid for qid, q in questions.items()
                if set(q.get("topic_tags") or []) & weak
                and (q.get("_answer") or {}).get("usable")]
    if strong_ids:
        return strong_ids
    if weak_ids:
        return weak_ids
    return [qid for qid, q in questions.items()
            if (q.get("_answer") or {}).get("usable")]


def build_plans(seed_count: int = 3) -> list[dict]:
    questions = _questions()
    uses: Counter[str] = Counter()
    paper_uses: Counter[str] = Counter()
    previous: set[str] = set()
    used_any: set[str] = set()
    plans = []
    for seed in range(1, seed_count + 1):
        pools = {role: _candidate_pool(role, questions) for role in ROLES}
        best: list[tuple] = []

        def search(index: int, chosen: list[tuple[str, str]],
                   papers: set[str], topics: set[str]) -> None:
            if index == len(ROLES):
                if len(papers) < MIN_DISTINCT_PAPERS:
                    return
                score = (
                    len(topics),
                    len(papers),
                    -sum(uses[qid] for _, qid in chosen),
                    -len(previous & {qid for _, qid in chosen}),
                    tuple(qid for _, qid in chosen),
                )
                if not best or score > best[0][0]:
                    best[:] = [(score, list(chosen))]
                return
            role = ROLES[index]
            for qid in sorted(
                    pools[role],
                    key=lambda value: (
                        uses[value],
                        paper_uses[questions[value]["source_paper"]],
                        1 if value in previous else 0,
                        value)):
                question = questions.get(qid)
                if question is None:
                    continue
                if uses[qid] >= REUSE_CAP:
                    continue
                # Seeds 1-3 are the Gate B set and must stay fully distinct.
                # Later seeds may recycle questions up to REUSE_CAP.
                if seed <= 3 and qid in used_any:
                    continue
                if any(qid == chosen_id for _, chosen_id in chosen):
                    continue
                if str(question["source_paper"]) in papers:
                    continue
                search(index + 1,
                       chosen + [(role, qid)],
                       papers | {str(question["source_paper"])},
                       topics | set(question.get("topic_tags") or []))
                if best and len(best[0][1]) == len(ROLES):
                    # keep searching for a better score but bound the work
                    pass

        search(0, [], set(), set())
        if not best:
            break
        chosen = best[0][1]
        slots = []
        for role, qid in chosen:
            question = questions[qid]
            uses[qid] += 1
            paper_uses[str(question["source_paper"])] += 1
            slots.append({
                "slot": role,
                "question_id": qid,
                "marks": int(question.get("marks") or 0),
                "source_paper": question["source_paper"],
                "topic_tags": question.get("topic_tags") or [],
            })
        plans.append({
            "schema_version": 3,
            "subject": SUBJECT,
            "seed": seed,
            "slots": slots,
            "total_marks": sum(slot["marks"] for slot in slots),
            "distinct_papers": len({slot["source_paper"] for slot in slots}),
            "topic_coverage": sorted({topic for slot in slots
                                      for topic in slot["topic_tags"]}),
            "reuse_cap": REUSE_CAP,
        })
        previous = {qid for _, qid in chosen}
        used_any |= previous
    return plans


def _asset_visible_lines(asset: dict) -> set[str]:
    name = str(asset.get("owner_recreation_html") or "")
    if not name:
        return set()
    path = BANK / "review" / "owner_recreations" / name
    if not path.is_file():
        return set()
    raw = path.read_text(encoding="utf-8")
    raw = re.sub(r"(?is)<(script|style).*?</\1>", " ", raw)
    raw = re.sub(r"(?i)</t[dh]>", " | ", raw)
    raw = re.sub(r"(?i)</tr>", "\n", raw)
    raw = re.sub(r"(?s)<[^>]+>", " ", raw)
    text = html.unescape(raw)
    return {" ".join(line.split()) for line in text.splitlines()
            if line.strip()}


def _stem_without_asset_duplicates(stem: str, assets: list[dict]) -> str:
    duplicate = set()
    for asset in assets:
        duplicate |= _asset_visible_lines(asset)
    kept = []
    for line in str(stem or "").splitlines():
        normalised = " ".join(line.split())
        if not normalised:
            kept.append(line)
            continue
        if normalised in duplicate:
            continue
        kept.append(line)
    return "\n".join(kept).strip()


def _asset_key(asset: dict) -> tuple[str, str]:
    text = " ".join([str(asset.get("label") or ""),
                     str(asset.get("caption") or "")])
    match = re.search(r"\b(Table|Figure)\s+(\d+(?:\.\d+)?)", text, re.I)
    if match:
        return match.group(1).title(), re.sub(r"\.0$", "", match.group(2))
    return "", ""


def _asset_matches_text(asset: dict, text: str) -> bool:
    kind, number = _asset_key(asset)
    if kind and re.search(
            rf"\b{kind}\s*{re.escape(number)}\b", text, re.I):
        return True
    label = str(asset.get("label") or "")
    if label and label.lower() in text.lower():
        return True
    caption = " ".join(str(asset.get("caption") or "").split())
    if caption:
        words = [word for word in re.findall(r"[A-Za-z]{4,}", caption)][:3]
        if words and all(word.lower() in text.lower() for word in words):
            return True
    return False


def _add_picture(doc, asset: dict, number: int) -> None:
    path = Path(str(asset.get("path") or ""))
    if not path.is_file():
        return
    try:
        from PIL import Image
        with Image.open(path) as image:
            width_px, height_px = image.size
        width_cm = 14.0
        height_cm = width_cm * height_px / max(1, width_px)
        if height_cm > 18.0:
            height_cm = 18.0
            width_cm = height_cm * width_px / max(1, height_px)
    except Exception:
        width_cm, height_cm = 14.0, None
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(10)
    p.paragraph_format.space_after = Pt(6)
    p.paragraph_format.keep_with_next = True
    if height_cm:
        p.add_run().add_picture(str(path), width=Cm(width_cm),
                                height=Cm(height_cm))
    else:
        p.add_run().add_picture(str(path), width=Cm(width_cm))
    label = str(asset.get("label") or asset.get("caption") or "").strip()
    if (not label or label == str(asset.get("id"))
            or label.startswith("A-ICT")
            or not re.match(r"^(Figure|Table)\s+\d", label, re.I)):
        return
    visible = _asset_visible_lines(asset)
    if visible and any(label.lower() in line.lower() for line in visible):
        return
    if not asset.get("owner_recreation_html"):
        # Original source crops usually include their printed caption.
        return
    cap = doc.add_paragraph()
    cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
    cap.paragraph_format.space_before = Pt(4)
    cap.paragraph_format.space_after = Pt(8)
    cap.paragraph_format.keep_together = True
    run = cap.add_run(label)
    _set_run_font(run, 8.5, italic=True)


def _add_question(doc, question: dict, number: int, cache: Path) -> None:
    heading = doc.add_paragraph()
    heading.paragraph_format.space_before = Pt(8)
    heading.paragraph_format.space_after = Pt(2)
    heading.paragraph_format.keep_with_next = True
    run = heading.add_run(f"QUESTION {number}")
    _set_run_font(run, 11, bold=True)
    parts = question.get("parts") or []
    assets = list(question.get("_assets") or [])
    stem = str(question.get("stem") or "")
    stem_lower = stem.lower()
    stem_assets = [asset for asset in assets
                   if _asset_matches_text(asset, stem)]
    if "schema" in stem_lower or "table" in stem_lower:
        for asset in assets:
            if asset in stem_assets:
                continue
            label = str(asset.get("label") or asset.get("caption") or "")
            if (asset.get("kind") == "table"
                    and (not label or label == str(asset.get("id"))
                         or label.startswith("A-ICT"))):
                stem_assets.append(asset)
            elif asset.get("kind") == "table" and "schema" in stem_lower:
                stem_assets.append(asset)
    stem = _stem_without_asset_duplicates(stem, stem_assets)
    stem = re.sub(r"\(\s*\d{1,3}\s*marks?\s*\)", "",
                  render._prep_text(stem), flags=re.I)
    if stem:
        render._para(doc, stem, cache=cache, key=question["id"], keep=True)
    for figure, asset in enumerate(stem_assets, start=1):
        _add_picture(doc, asset, figure)
    by_part: dict[int, list[dict]] = {}
    for asset in assets:
        if asset in stem_assets:
            continue
        target = None
        for index, part in enumerate(parts):
            if _asset_matches_text(asset, str(part.get("text") or "")):
                target = index
                break
        if target is None:
            for index, part in enumerate(parts):
                if re.search(r"\b(table|figure|schedule|timeline|schema"
                             r"|chart|diagram|graph|tree|cube)\b",
                             str(part.get("text") or ""), re.I):
                    target = index
                    break
        by_part.setdefault(target if target is not None else len(parts) - 1,
                           []).append(asset)
    for index, part in enumerate(parts):
        part = dict(part)
        part_assets = by_part.get(index, [])
        text = _stem_without_asset_duplicates(
            str(part.get("text") or ""), part_assets)
        text = re.sub(r"\(\s*\d{1,3}\s*marks?\s*\)", "",
                      render._prep_text(text), flags=re.I)
        part["text"] = text.strip()
        render._add_part_text_code(doc, part, cache, question["id"],
                                   str(part.get("label") or ""),
                                   keep_next=bool(part_assets))
        for figure, asset in enumerate(part_assets, start=1):
            _add_picture(doc, asset, figure)


SQL_RE = re.compile(
    r"\b(?:SELECT|FROM|WHERE|INSERT|UPDATE|DELETE|CREATE|ALTER|DROP|"
    r"JOIN|GROUP\s+BY|ORDER\s+BY|HAVING|VALUES|COMMIT|ROLLBACK|GRANT|"
    r"REVOKE|UNION|INTO|SET)\b", re.I)
SQL_START_RE = re.compile(
    r"^\s*(SELECT|INSERT|UPDATE|DELETE|CREATE|ALTER|DROP|WITH)\b", re.I)
SQL_CONT_RE = re.compile(
    r"\b(?:FROM|WHERE|JOIN|GROUP\s+BY|ORDER\s+BY|HAVING|VALUES|SET|INTO|"
    r"ON|TABLE|COMMIT|ROLLBACK)\b", re.I)


def _is_code_line(line: str) -> bool:
    text = line.strip()
    if not text:
        return False
    if text.startswith((" ", "\t")) and re.search(r"[|+→⋈σπγ]", text):
        return True
    if text.endswith(";") and SQL_RE.search(text):
        return True
    start = SQL_START_RE.match(text)
    if start:
        rest = text[start.end():]
        if re.search(r"\w\.\w|[*()]", rest) or SQL_CONT_RE.search(rest):
            return True
    if text.endswith(";") and re.search(r"[=<>()]", text):
        return True
    return False


def _is_code_continuation(line: str) -> bool:
    text = line.strip()
    if not text:
        return True
    if text in {")", ");", ")", "}", "},", "};", "("}:
        return True
    if text.startswith((")", "}", ",")) or text.startswith(("    ", "\t")):
        return True
    if re.match(r"^(FROM|WHERE|JOIN|GROUP\s+BY|ORDER\s+BY|HAVING|"
                r"VALUES|SET|INTO|ON|AND|OR|AS|DISTINCT|UNION)\b",
                text, re.I):
        return True
    return False


@functools.lru_cache(maxsize=None)
def _scheme_markdown(question_id: str, part: str) -> str:
    """Return authored scheme Markdown for a question part, if present."""
    path = SCHEME_MD_DIR / f"{question_id}.md"
    if not path.is_file():
        return ""
    text = path.read_text(encoding="utf-8")
    matches = list(PART_MARKER.finditer(text))
    for index, match in enumerate(matches):
        if match.group(1).lower() != part.lower():
            continue
        end = (matches[index + 1].start()
               if index + 1 < len(matches) else len(text))
        return text[match.end():end].strip()
    return ""


def _mermaid_caption(source: str, fallback: str = "Mermaid diagram") -> str:
    for line in source.splitlines():
        match = re.match(r"%%\s*caption:\s*(.+)", line, re.IGNORECASE)
        if match:
            return match.group(1).strip()
    return fallback


def _add_md_inline(paragraph, text: str, size: float = 9.5,
                   *, bold: bool = False) -> None:
    """Add bold/`code` inline Markdown to a paragraph."""
    for token in re.split(r"(\*\*.+?\*\*|`[^`]+`)", str(text)):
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


def _set_table_borders(table) -> None:
    borders = OxmlElement("w:tblBorders")
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        element = OxmlElement(f"w:{edge}")
        element.set(qn("w:val"), "single")
        element.set(qn("w:sz"), "4")
        element.set(qn("w:space"), "0")
        element.set(qn("w:color"), "808080")
        borders.append(element)
    table._tbl.tblPr.append(borders)


def _shade_cell(cell, fill: str) -> None:
    shading = OxmlElement("w:shd")
    shading.set(qn("w:val"), "clear")
    shading.set(qn("w:color"), "auto")
    shading.set(qn("w:fill"), fill)
    cell._tc.get_or_add_tcPr().append(shading)


def _add_markdown_table(doc, headers: list[str], rows: list[list[str]],
                        size: float = 8.5) -> None:
    columns = len(headers)
    table = doc.add_table(rows=1, cols=columns)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    _set_table_borders(table)
    margins = OxmlElement("w:tblCellMar")
    for edge, width in (("top", 30), ("bottom", 30),
                        ("left", 80), ("right", 80)):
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
        fractions = [0.22, 0.22, 0.28, 0.28]
    else:
        fractions = [1 / columns] * columns

    def fill_row(cells, values, *, header=False):
        for column, (cell, value) in enumerate(zip(cells, values)):
            cell.width = Cm(total_cm * fractions[column])
            paragraph = cell.paragraphs[0]
            paragraph.paragraph_format.space_before = Pt(0)
            paragraph.paragraph_format.space_after = Pt(0)
            paragraph.paragraph_format.line_spacing = 1.0
            run = paragraph.add_run(str(value).replace("**", "")
                                    .replace("`", ""))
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
    for row in table.rows:
        for cell in row.cells:
            for paragraph in cell.paragraphs:
                paragraph.paragraph_format.space_after = Pt(0)
    spacer = doc.add_paragraph()
    spacer.paragraph_format.space_before = Pt(0)
    spacer.paragraph_format.space_after = Pt(0)
    spacer.paragraph_format.line_spacing = Pt(2)


def _add_md_paragraph(doc, text: str, cache: Path, key: str,
                      size: float = 9.5, *, indent: float = 0.5,
                      bullet: bool = False, number: str = "",
                      heading: bool = False) -> None:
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


def _add_markdown_answer(doc, text: str, cache: Path, key: str,
                         label: str = "", size: float = 9.5,
                         diagram_paths: dict[str, Path] | None = None) -> None:
    diagram_paths = diagram_paths or {}
    lines = str(text or "").splitlines()
    index = 0
    if label:
        label_p = doc.add_paragraph()
        label_p.paragraph_format.left_indent = Cm(0.5)
        label_p.paragraph_format.space_before = Pt(2)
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
                    _add_diagram(doc, Path(path),
                                 _mermaid_caption(source))
                else:
                    render._add_code_block(doc, block)
            else:
                render._add_code_block(doc, block)
            continue
        if "|" in line and index + 1 < len(lines) and _is_table_separator(
                lines[index + 1]):
            headers = _table_cells(line)
            rows = []
            index += 2
            while index < len(lines):
                candidate = lines[index].strip()
                if not candidate or "|" not in candidate:
                    break
                rows.append(_table_cells(candidate))
                index += 1
            _add_markdown_table(doc, headers, rows, size=size - 0.5)
            continue
        heading = re.match(r"^(#{2,4})\s+(.*)$", stripped)
        if heading:
            _add_md_paragraph(doc, heading.group(2), cache, key,
                              size=size + 0.5, indent=0.5, heading=True)
            index += 1
            continue
        if re.fullmatch(r"-{3,}|\*{3,}", stripped):
            index += 1
            continue
        bullet = re.match(r"^[-*]\s+(.*)$", stripped)
        if bullet:
            _add_md_paragraph(doc, bullet.group(1), cache, key, size=size,
                              indent=0.8, bullet=True)
            index += 1
            continue
        numbered = re.match(r"^(\d+)[.)]\s+(.*)$", stripped)
        if numbered:
            _add_md_paragraph(doc, numbered.group(2), cache, key, size=size,
                              indent=0.8, number=f"{numbered.group(1)}.")
            index += 1
            continue
        _add_md_paragraph(doc, stripped, cache, key, size=size)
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


def _collect_scheme_diagrams(plan: dict, questions: dict[str, dict]
                             ) -> dict[str, str]:
    sources: dict[str, str] = {}
    for slot in plan.get("slots") or []:
        question = questions.get(slot["question_id"]) or {}
        for part in question.get("parts") or []:
            markdown = _scheme_markdown(question["id"],
                                        str(part.get("label") or ""))
            for source in _iter_mermaid_blocks(markdown):
                digest = hashlib.sha1(source.encode("utf-8")).hexdigest()[:16]
                sources[digest] = source
    return sources


def _add_answer_lines(doc, text: str, cache: Path, key: str,
                      label: str = "", size: float = 9.5) -> None:
    lines = str(text or "").splitlines() or [""]
    index = 0
    first = True
    while index < len(lines):
        line = lines[index]
        if _is_code_line(line):
            block = []
            while index < len(lines):
                candidate = lines[index]
                if not candidate.strip():
                    look = index + 1
                    while look < len(lines) and not lines[look].strip():
                        look += 1
                    if look < len(lines) and (
                            _is_code_line(lines[look])
                            or _is_code_continuation(lines[look])):
                        block.append("")
                        index += 1
                        continue
                    break
                if _is_code_line(candidate) or _is_code_continuation(
                        candidate):
                    block.append(candidate)
                    index += 1
                    continue
                break
            render._add_code_block(doc, block)
            first = False
            continue
        if line.strip():
            p = doc.add_paragraph()
            p.paragraph_format.left_indent = Cm(0.5)
            p.paragraph_format.space_before = Pt(2 if first else 0)
            p.paragraph_format.space_after = Pt(0)
            if first and label:
                run = p.add_run(f"{label}) ")
                _set_run_font(run, 10, bold=True)
            _add_rich_text(p, render._prep_text(line), cache, key, size=size)
            first = False
        index += 1


def _add_diagram(doc, path: Path, caption: str) -> None:
    if not path.is_file():
        return
    try:
        from PIL import Image
        with Image.open(path) as image:
            width_px, height_px = image.size
        width_cm = 16.5
        height_cm = width_cm * height_px / max(1, width_px)
        if height_cm > 12.0:
            height_cm = 12.0
            width_cm = height_cm * width_px / max(1, height_px)
    except Exception:
        width_cm, height_cm = 16.5, None
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(8)
    p.paragraph_format.space_after = Pt(2)
    p.paragraph_format.keep_with_next = True
    if height_cm:
        p.add_run().add_picture(str(path), width=Cm(width_cm),
                                height=Cm(height_cm))
    else:
        p.add_run().add_picture(str(path), width=Cm(width_cm))
    cap = doc.add_paragraph()
    cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
    cap.paragraph_format.space_before = Pt(2)
    cap.paragraph_format.space_after = Pt(8)
    cap.paragraph_format.keep_together = True
    run = cap.add_run(caption)
    _set_run_font(run, 8.5, italic=True)


def _diagrams_for(question_id: str, part: str) -> list[dict]:
    index = load_json(DIAGRAMS, {})
    rows = (index.get("by_question") or {}).get(question_id) or []
    return [row for row in rows
            if str(row.get("part") or "").lower() == part.lower()]


def _add_scheme_question(doc, question: dict, number: int,
                         cache: Path,
                         diagram_paths: dict[str, Path] | None = None) -> None:
    heading = doc.add_paragraph()
    heading.paragraph_format.space_before = Pt(8)
    heading.paragraph_format.space_after = Pt(2)
    heading.paragraph_format.keep_with_next = True
    run = heading.add_run(f"QUESTION {number}")
    _set_run_font(run, 11, bold=True)
    source = doc.add_paragraph()
    run = source.add_run(
        f"Source: {question['source_paper']}  |  "
        f"{question.get('marks')} marks  |  model_unofficial")
    _set_run_font(run, 8.5, italic=True)
    answer = question.get("_answer") or {}
    subparts = {str(row.get("label") or "").lower(): row
                for row in answer.get("subparts") or []}
    for part in question.get("parts") or []:
        label = str(part.get("label") or "")
        sub = subparts.get(label.lower()) or {}
        markdown = _scheme_markdown(question["id"], label)
        if markdown:
            _add_markdown_answer(doc, markdown, cache, question["id"],
                                 label=label,
                                 diagram_paths=diagram_paths)
        else:
            _add_answer_lines(doc, str(sub.get("answer") or "No answer."),
                              cache, question["id"], label=label)
        diagrams = _diagrams_for(question["id"], label)
        if diagrams:
            note = doc.add_paragraph()
            run = note.add_run(
                "See the ERD appendix at the end of this scheme for the "
                "diagram.")
            _set_run_font(run, 8.5, italic=True)
        _marks_line(doc, int(part.get("marks") or 0))
        if not markdown:
            for line in sub.get("working") or []:
                _add_answer_lines(doc, str(line), cache, question["id"])
    points = answer.get("marking_points") or []
    if points:
        p = doc.add_paragraph()
        run = p.add_run(
            "Marking points"
            + (" (part allocation)" if answer.get("marking_points_source")
               == "part_allocation" else "") + ":")
        _set_run_font(run, 9, bold=True)
        for point in points:
            bp = doc.add_paragraph()
            bp.paragraph_format.left_indent = Cm(0.5)
            bp.paragraph_format.space_before = Pt(0)
            bp.paragraph_format.space_after = Pt(0)
            bp.paragraph_format.keep_together = True
            run = bp.add_run("• ")
            _set_run_font(run, 9)
            _add_rich_text(bp, str(point), cache, question["id"], size=9)


def _page_break(doc) -> None:
    paragraph = doc.add_paragraph()
    paragraph.add_run().add_break(WD_BREAK.PAGE)


def build_paper(plan: dict, out_dir: Path) -> Path:
    questions = _questions()
    target = out_dir / "paper.docx"
    document = docx.Document(str(PAPER_TEMPLATE))
    _page_break(document)
    for number, slot in enumerate(plan["slots"], start=1):
        _add_question(document, questions[slot["question_id"]], number, CACHE)
    document.save(str(target))
    return target


def _add_appendix_diagram(doc, path: Path, caption: str) -> None:
    if not path.is_file():
        return
    try:
        from PIL import Image
        with Image.open(path) as image:
            width_px, height_px = image.size
        width_cm = 18.5
        height_cm = width_cm * height_px / max(1, width_px)
        if height_cm > 14.0:
            height_cm = 14.0
            width_cm = height_cm * width_px / max(1, height_px)
    except Exception:
        width_cm, height_cm = 18.5, None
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
    cap.paragraph_format.space_before = Pt(2)
    cap.paragraph_format.space_after = Pt(4)
    run = cap.add_run(caption)
    _set_run_font(run, 9, italic=True)


def _add_erd_appendix(doc, plan: dict) -> None:
    questions = _questions()
    entries = []
    for number, slot in enumerate(plan["slots"], start=1):
        question = questions.get(slot["question_id"]) or {}
        for part in question.get("parts") or []:
            for diagram in _diagrams_for(question.get("id", ""),
                                         str(part.get("label") or "")):
                entries.append((number, question, diagram))
    if not entries:
        return
    section = doc.add_section(WD_SECTION.NEW_PAGE)
    section.orientation = WD_ORIENT.LANDSCAPE
    section.page_width = Cm(29.7)
    section.page_height = Cm(21.0)
    section.left_margin = Cm(1.8)
    section.right_margin = Cm(1.8)
    section.top_margin = Cm(3.0)
    section.bottom_margin = Cm(1.6)
    section.header_distance = Cm(0.8)
    heading = doc.add_paragraph()
    run = heading.add_run("APPENDIX — ERD ANSWERS")
    _set_run_font(run, 14, bold=True)
    heading.paragraph_format.space_after = Pt(6)
    for index, (number, question, diagram) in enumerate(entries):
        if index:
            _page_break(doc)
        title = doc.add_paragraph()
        run = title.add_run(
            f"QUESTION {number} — {diagram.get('title') or 'ERD'}")
        _set_run_font(run, 11, bold=True)
        title.paragraph_format.space_after = Pt(2)
        source = doc.add_paragraph()
        run = source.add_run(
            f"Source: {question.get('source_paper', '')}  |  "
            f"part {diagram.get('part', '')}  |  model_unofficial")
        _set_run_font(run, 8.5, italic=True)
        _add_appendix_diagram(
            doc, Path(str(diagram.get("path") or "")),
            str(diagram.get("caption") or diagram.get("title") or "ERD"))
        attributes = diagram.get("attributes") or []
        if attributes:
            table = doc.add_table(rows=1, cols=2)
            from docx.oxml import OxmlElement
            from docx.oxml.ns import qn
            borders = OxmlElement("w:tblBorders")
            for edge in ("top", "left", "bottom", "right", "insideH",
                         "insideV"):
                element = OxmlElement(f"w:{edge}")
                element.set(qn("w:val"), "single")
                element.set(qn("w:sz"), "4")
                element.set(qn("w:space"), "0")
                element.set(qn("w:color"), "808080")
                borders.append(element)
            table._tbl.tblPr.append(borders)
            headers = ("Entity", "Attributes and keys")
            for cell, text in zip(table.rows[0].cells, headers):
                cell.text = ""
                shading = OxmlElement("w:shd")
                shading.set(qn("w:val"), "clear")
                shading.set(qn("w:color"), "auto")
                shading.set(qn("w:fill"), "EDEDED")
                cell._tc.get_or_add_tcPr().append(shading)
                run = cell.paragraphs[0].add_run(text)
                _set_run_font(run, 8.5, bold=True)
            for entity, attrs in attributes:
                cells = table.add_row().cells
                run = cells[0].paragraphs[0].add_run(str(entity))
                _set_run_font(run, 8.5, bold=True)
                run = cells[1].paragraphs[0].add_run(str(attrs))
                _set_run_font(run, 8.5)
            for row in table.rows:
                row.cells[0].width = Cm(4.6)
                row.cells[1].width = Cm(21.0)
            # Word needs a paragraph after the final table.  Keep it at 1 pt
            # (with a space so LibreOffice lays it out) so it cannot spill
            # onto an extra blank page.
            spacer = doc.add_paragraph()
            run = spacer.add_run(" ")
            run.font.size = Pt(1)
            spacer.paragraph_format.space_before = Pt(0)
            spacer.paragraph_format.space_after = Pt(0)
            spacer.paragraph_format.line_spacing = Pt(1)


def _fix_header_page_numbers(document) -> None:
    """Widen the template's fixed-width PAGE box so two-digit pages fit.

    The scheme template puts the PAGE field in a ~0.4 cm text box, so pages
    10 and 11 render clipped ("1(").  Widen the box symmetrically and centre
    the field; the cached value is left for the PDF engine to refresh.
    """
    import re

    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn

    target_emu = 381000  # 30 pt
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
            offset = holder.find(qn("wp:posOffset")) if holder is not None else None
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
    diagram_paths = (
        ict502_diagrams.render_sources(
            sources, TRACKING / "diagrams" / "scheme")
        if sources else {})
    document = docx.Document(str(SCHEME_TEMPLATE))
    # The owner's cover ends with a next-page section break; adding another
    # page break here produced a blank page before QUESTION 1.
    for number, slot in enumerate(plan["slots"], start=1):
        _add_scheme_question(document, questions[slot["question_id"]],
                             number, CACHE, diagram_paths=diagram_paths)
    _add_erd_appendix(document, plan)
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


def qa_seed(plan: dict, out_dir: Path) -> dict:
    questions = _questions()
    problems = []
    slots = plan.get("slots") or []
    if len(slots) != 5:
        problems.append(f"expected 5 slots, found {len(slots)}")
    if len({row["question_id"] for row in slots}) != len(slots):
        problems.append("question repeated inside the seed")
    if len({row["source_paper"] for row in slots}) < MIN_DISTINCT_PAPERS:
        problems.append("fewer than five distinct source papers")
    total = sum(int(row.get("marks") or 0) for row in slots)
    if total != TARGET_MARKS:
        problems.append(f"marks total {total}, expected {TARGET_MARKS}")
    for row in slots:
        question = questions.get(row["question_id"])
        if question is None:
            problems.append(f"{row['question_id']} is missing")
            continue
        if question.get("status") != "approved":
            problems.append(f"{row['question_id']} is not approved")
        if not (question.get("_answer") or {}).get("usable"):
            problems.append(f"{row['question_id']} has no usable answer")
        if int(question.get("marks") or 0) != int(row["marks"]):
            problems.append(f"{row['question_id']} mark mismatch")
        if sum(int(part.get("marks") or 0)
               for part in question.get("parts") or []) != int(
                   question.get("marks") or 0):
            problems.append(f"{row['question_id']} part marks do not sum")
    paper = out_dir / "paper.docx"
    scheme = out_dir / "scheme.docx"
    for path in (paper, scheme):
        if not path.is_file():
            problems.append(f"{path.name} is missing")
    if paper.is_file():
        xml = docx.Document(str(paper)).element.xml
        if xml.count("QUESTION ") < 5:
            problems.append("paper has fewer than 5 QUESTION headings")
    if scheme.is_file():
        xml = docx.Document(str(scheme)).element.xml
        if "model_unofficial" not in xml:
            problems.append("scheme lacks the model_unofficial label")
    paper_pdf = out_dir / "paper.pdf"
    scheme_pdf = out_dir / "scheme.pdf"
    for path in (paper_pdf, scheme_pdf):
        if not path.is_file():
            continue
        with pymupdf.open(str(path)) as pdf:
            text = "\n".join(page.get_text() for page in pdf)
            if text.count("QUESTION ") < 5:
                problems.append(f"{path.name} has fewer than 5 questions")
            if path == paper_pdf and "model_unofficial" in text:
                problems.append("paper leaks the model provenance label")
            if path == scheme_pdf and "Marking points" not in text:
                problems.append("scheme has no marking points")
            erd_expected = any(
                _diagrams_for(str(row["question_id"]), "a")
                or _diagrams_for(str(row["question_id"]), "c")
                for row in slots)
            if path == scheme_pdf and erd_expected:
                if "APPENDIX — ERD ANSWERS" not in text:
                    problems.append("scheme is missing the ERD appendix")
                if "Attributes and keys" not in text:
                    problems.append("ERD appendix is missing the attribute table")
                if not any(page.rect.width > page.rect.height for page in pdf):
                    problems.append("ERD appendix has no landscape page")
            for page_number, page in enumerate(pdf, start=1):
                width, height = page.rect.width, page.rect.height
                for block in page.get_text("blocks"):
                    x0, y0, x1, y1 = block[:4]
                    if x1 > width - 12 or y1 > height - 12:
                        problems.append(
                            f"{path.name} page {page_number} has text "
                            "outside the printable area")
                        break
    if paper.is_file():
        document = docx.Document(str(paper))
        expected_assets = sum(len(questions[row["question_id"]].get(
            "_assets") or []) for row in slots)
        if len(document.inline_shapes) < expected_assets:
            problems.append(
                f"paper inserted {len(document.inline_shapes)} images for "
                f"{expected_assets} assets")
    scheme_md = out_dir / "scheme.md"
    if scheme_md.is_file():
        markdown = scheme_md.read_text(encoding="utf-8")
        if "ASCII DIAGRAM" in markdown.upper():
            problems.append("scheme.md still contains an ASCII diagram")
        if "|---" not in markdown:
            problems.append("scheme.md has no GFM table")
        if "```mermaid" not in markdown:
            problems.append("scheme.md has no Mermaid fence")
    return {
        "seed": plan["seed"],
        "slots": len(slots),
        "total_marks": total,
        "distinct_papers": len({row["source_paper"] for row in slots}),
        "topic_coverage": plan.get("topic_coverage") or [],
        "problems": problems,
    }


def build_scheme_markdown(plan: dict, out_dir: Path) -> Path:
    """Write the GFM/Mermaid source of the scheme's answers."""
    questions = _questions()
    lines = [
        f"# ICT502 — Seed {plan['seed']} marking scheme", "",
        "Five questions, 20 marks each, **100 marks** total.",
        "All answers are `model_unofficial`.", "",
    ]
    for number, slot in enumerate(plan["slots"], start=1):
        question = questions.get(slot["question_id"]) or {}
        answer = question.get("_answer") or {}
        subparts = {str(row.get("label") or "").lower(): row
                    for row in answer.get("subparts") or []}
        lines += [
            f"## QUESTION {number}", "",
            f"Source: `{question.get('source_paper', '')}` · "
            f"{question.get('marks', 0)} marks · `model_unofficial`", "",
        ]
        for part in question.get("parts") or []:
            label = str(part.get("label") or "")
            sub = subparts.get(label.lower()) or {}
            markdown = _scheme_markdown(question["id"], label)
            marks = part.get("marks", 0)
            if isinstance(marks, float) and marks.is_integer():
                marks = int(marks)
            lines += [f"### Part {label})", ""]
            lines.append(markdown if markdown
                         else str(sub.get("answer") or "No answer."))
            lines += ["", f"*{marks} marks*", ""]
        points = answer.get("marking_points") or []
        if points:
            lines += ["**Marking points**", ""]
            lines += [f"- {point}" for point in points]
            lines.append("")
    path = out_dir / "scheme.md"
    path.write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")
    return path


def build_seed(seed: int, out_dir: Path | None = None,
               plan: dict | None = None) -> dict:
    if plan is None:
        plans = build_plans(seed_count=seed)
        if len(plans) < seed:
            raise ValueError(f"only {len(plans)} seeds are feasible")
        plan = plans[seed - 1]
    target = Path(out_dir) if out_dir else OUT / f"seed_{seed:02d}"
    target.mkdir(parents=True, exist_ok=True)
    CACHE.mkdir(parents=True, exist_ok=True)
    save_json(target / "plan.json", plan)
    paper = build_paper(plan, target)
    scheme = build_scheme(plan, target)
    scheme_md = build_scheme_markdown(plan, target)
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
    topic_marks: dict[str, int] = {}
    for slot in plan.get("slots") or []:
        for topic in slot.get("topic_tags") or ["other"]:
            topic_marks[topic] = topic_marks.get(topic, 0) + int(
                slot.get("marks") or 0)
    meta = {
        "subject": SUBJECT,
        "seed": seed,
        "mode": "recycle",
        "model": "ict502-v3-role-recycle",
        "cost_usd": 0.0,
        "accepted": len(plan["slots"]),
        "placeholders": 0,
        "total_slots": len(plan["slots"]),
        "total_marks": plan["total_marks"],
        "has_practice_mode": False,
        "has_placeholders": True,
        "created": _now(),
        "year": 2026,
        "topic_marks": topic_marks,
        "summary": {"total_marks": plan["total_marks"]},
        "files": {
            "paper_docx": str(paper),
            "paper_pdf": str(paper_pdf),
            "scheme_docx": str(scheme),
            "scheme_pdf": str(scheme_pdf),
            "scheme_md": str(scheme_md),
        },
        "document_versions": {
            "2": {
                "label": "v2",
                "playbook_version": "3.0",
                "built": datetime.now(timezone.utc).timestamp(),
                "files": {
                    "paper_docx": str(paper),
                    "paper_pdf": str(paper_pdf),
                    "scheme_docx": str(scheme),
                    "scheme_pdf": str(scheme_pdf),
                },
            },
        },
    }
    save_json(target / "meta.json", meta)
    save_json(target / "evidence.json", {
        "plan": plan,
        "qa": qa,
        "paper_pages": paper_pages,
        "scheme_pages": scheme_pages,
        "scheme_md": str(scheme_md),
    })
    return {"seed": seed, "path": str(target), "qa": qa,
            "paper_pages": paper_pages,
            "scheme_pages": scheme_pages}


def build_library(seed_count: int = 20) -> dict:
    """Build the V6 Library cache and its manifests."""
    plans = build_plans(seed_count=seed_count)
    if len(plans) != seed_count:
        raise ValueError(
            f"only {len(plans)} seeds are feasible, requested {seed_count}")
    root = config.WEB_CACHE_DIR / SUBJECT
    root.mkdir(parents=True, exist_ok=True)
    rows = []
    reuse: Counter[str] = Counter()
    for plan in plans:
        seed = int(plan["seed"])
        target = root / f"seed_{seed:02d}"
        result = build_seed(seed, target, plan=plan)
        question_ids = [slot["question_id"] for slot in plan["slots"]]
        reuse.update(question_ids)
        rows.append({
            "seed": seed,
            "path": str(target),
            "paper_pdf": str(target / "paper.pdf"),
            "scheme_pdf": str(target / "scheme.pdf"),
            "scheme_md": str(target / "scheme.md"),
            "paper_pages": result["paper_pages"],
            "scheme_pages": result["scheme_pages"],
            "total_marks": plan["total_marks"],
            "distinct_papers": plan["distinct_papers"],
            "questions": question_ids,
            "qa": result["qa"]["problems"],
        })
    max_reuse = max(reuse.values(), default=0)
    if max_reuse > REUSE_CAP:
        raise ValueError(
            f"reuse cap exceeded: {max_reuse} > {REUSE_CAP}")
    manifest = {
        "schema_version": 3,
        "subject": SUBJECT,
        "title": "Database Engineering",
        "generated_on": _now(),
        "seed_cap": seed_count,
        "seed_count": len(rows),
        "total_papers": len(rows),
        "total_marks": sum(row["total_marks"] for row in rows),
        "reuse_cap": REUSE_CAP,
        "max_reuse": max_reuse,
        "reuse": dict(sorted(reuse.items())),
        "seeds": rows,
    }
    save_json(root / "manifest.json", manifest)
    save_json(root / "library_manifest.json", manifest)
    save_json(root / "reuse_report.json", {
        "schema_version": 1,
        "subject": SUBJECT,
        "reuse_cap": REUSE_CAP,
        "max_reuse": max_reuse,
        "counts": dict(sorted(reuse.items())),
    })
    lines = [
        "# ICT502 — V6 Library manifest", "",
        f"- Seeds: **{len(rows)}**",
        f"- Papers: **{len(rows)}** · 100 marks each · "
        f"{manifest['total_marks']} marks total",
        f"- Reuse cap: **{REUSE_CAP}** · maximum use: **{max_reuse}**",
        "", "| Seed | Paper pages | Scheme pages | Marks | Distinct papers | Questions | QA |",
        "|---:|---:|---:|---:|---:|---|---|",
    ]
    for row in rows:
        questions = ", ".join(f"`{qid}`" for qid in row["questions"])
        qa = "clean" if not row["qa"] else "; ".join(row["qa"])
        lines.append(
            f"| {row['seed']} | {row['paper_pages']} | "
            f"{row['scheme_pages']} | {row['total_marks']} | "
            f"{row['distinct_papers']} | {questions} | {qa} |")
    (root / "library_manifest.md").write_text(
        "\n".join(lines) + "\n", encoding="utf-8")
    return {
        "path": str(root),
        "seeds": len(rows),
        "total_marks": manifest["total_marks"],
        "max_reuse": max_reuse,
        "qa_problems": [row["seed"] for row in rows if row["qa"]],
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--seeds", default="1-3")
    parser.add_argument("--out", type=Path, default=None)
    parser.add_argument("--library", action="store_true")
    args = parser.parse_args()
    if args.library:
        print(json.dumps(build_library(20), indent=2))
        return
    if "-" in args.seeds:
        first, last = args.seeds.split("-", 1)
        seeds = list(range(int(first), int(last) + 1))
    else:
        seeds = [int(value) for value in args.seeds.split(",")]
    results = [build_seed(seed, args.out) for seed in seeds]
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
