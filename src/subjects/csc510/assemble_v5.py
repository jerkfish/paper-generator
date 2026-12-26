"""V5 assembly for CSC510 seeds 1-3.

Each seed follows the current CSC510 format profile:

* PART A — 15 objective questions, 2 marks each (30 marks);
* PART B — 4 structured questions from four distinct current-format source
  papers whose printed marks sum exactly to 70 marks (14-20 each);
* Total 100 marks, 3 HOURS.

Every slot is filled by an approved past-paper question and usable
notes-grounded answer; no question or duplicate cluster repeats inside a
seed; seeds 1-3 use distinct questions.  Assets are renumbered and inserted;
schemes carry the notes grounding citations or the owner-approved notes
fallback disclosure.

Run:
    uv run python -m src.subjects.csc510.assemble_v5 --seeds 1-3
"""
from __future__ import annotations

import argparse
import hashlib
import html
import json
import re
import random
import time
from collections import Counter
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path

import docx
import pymupdf
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_TAB_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Inches, Pt
from pygments import lex
from pygments.lexers import JavaLexer, PythonLexer
from pygments.token import (
    Comment, Error, Keyword, Name, Number, Operator, Punctuation, String,
)

from src import config
from src.assemble.pdf_export import export_pdf
from src.assemble.recycle import rewrite_references
from src.bank.store import BankStore, load_json, save_json
from src.subjects.csc510 import roles
from src.subjects.csc510.diagrams import render_sources
from src.subjects.mat133.render_v5 import (
    _marks_line,
    _omml_element,
    _set_run_font,
)

SUBJECT = "CSC510"
TRACKING = config.TRACKING_DIR / "csc510"
BANK = TRACKING / "bank"
FORMAT = TRACKING / "format_profile.json"
PAPER_TEMPLATE = config.subject_reference_dir("CSC510") / "CSC510 TEMPLATE.docx"
SCHEME_TEMPLATE = config.subject_reference_dir("CSC510") / "CSC510 SCHEME.docx"
OUT = config.PROJECT_ROOT / "outputs" / "review" / "csc510_v2" / "seeds"
CACHE = OUT / "_math"
DIAGRAMS_DIR = TRACKING / "diagrams" / "scheme"
REUSE_CAP = roles.REUSE_CAP
TARGET_MARKS = roles.TOTAL_MARKS
PART_B_COUNT = roles.PART_B_COUNT
PART_B_TOTAL = roles.PART_B_TOTAL
PART_A_COUNT = roles.PART_A_COUNT
CODE_BG = "F6F8FA"
CODE_BORDER = "007ACC"
CODE_FONT = "Consolas"
CODE_PALETTE = {
    "keyword": "0000FF",
    "control": "AF00DB",
    "type": "267F99",
    "function": "795E26",
    "variable": "001080",
    "string": "A31515",
    "number": "098658",
    "comment": "008000",
    "operator": "000000",
    "error": "000000",
}


def _export_pdf_with_retry(docx_path: Path, pdf_path: Path,
                           attempts: int = 3) -> None:
    last_error: Exception | None = None
    for attempt in range(attempts):
        try:
            export_pdf(docx_path, pdf_path)
            return
        except Exception as exc:
            last_error = exc
            if attempt + 1 < attempts:
                time.sleep(2.0)
    if last_error is not None:
        raise last_error


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _today() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


def _fmt_marks(value) -> str:
    number = float(value or 0)
    if abs(number - round(number)) < 1e-9:
        return str(int(round(number)))
    return f"{number:g}"


def _slot_specs() -> list[tuple[str, int, int, str]]:
    return [("A", number, roles.PART_A_MARKS, f"A{number}")
            for number in range(1, PART_A_COUNT + 1)]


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
    """Build deterministic approved-only plans for CSC510 seeds."""
    questions = _questions()
    plans = roles.build_plans(
        seed_count=seed_count, questions=list(questions.values()),
        require_usable_answers=True)
    for plan in plans:
        fig_n = 0
        table_n = 0
        for row in plan["slots"]:
            question = questions[row["question_id"]]
            labels, fig_n, table_n = _asset_label_info(
                question, fig_n, table_n)
            row["asset_labels"] = labels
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


JAVA_LINE_START_RE = re.compile(
    r"^(?:public|private|protected|abstract|final|static|class|interface|"
    r"extends|implements|enum|import|package|return|if|else|for|while|do|"
    r"switch|case|default|break|continue|try|catch|finally|throw|throws|new|"
    r"super|this|synchronized)\b")
JAVA_DECL_RE = re.compile(
    r"^(?:int|double|float|long|char|boolean|byte|short|String|void|"
    r"System\.out|System\.err)\b")


def _brace_delta(line: str) -> tuple[int, int]:
    opens = closes = 0
    in_string = False
    escaped = False
    in_char = False
    index = 0
    length = len(line)
    while index < length:
        char = line[index]
        nxt = line[index + 1] if index + 1 < length else ""
        if in_string:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                in_string = False
            index += 1
            continue
        if in_char:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == "'":
                in_char = False
            index += 1
            continue
        if char == "/" and nxt == "/":
            break
        if char == '"':
            in_string = True
            index += 1
            continue
        if char == "'":
            in_char = True
            index += 1
            continue
        if char == "{":
            opens += 1
        elif char == "}":
            closes += 1
        index += 1
    return opens, closes


def _is_paper_code_line(line: str) -> bool:
    stripped = str(line or "").strip()
    if not stripped:
        return False
    if "$" in stripped or "\\mathrm" in stripped or "\\{" in stripped:
        return False
    if stripped in {"{", "}", "};", ");", "...", "....",
                    "} else {", "} else", "} catch {", "} finally {"}:
        return True
    if stripped.startswith(("//", "/*", "*/", "/**")):
        return True
    if stripped.startswith("}") and stripped.endswith("{"):
        return True
    # Hoare assertions / post-condition braces are prose/maths, not code.
    if stripped.startswith("{") and ";" not in stripped:
        return False
    if (stripped.startswith("{") and not stripped.endswith("}")
            and ";" not in stripped):
        return False
    if JAVA_LINE_START_RE.match(stripped):
        return True
    if JAVA_DECL_RE.match(stripped):
        return bool(re.search(r"[;=\{\)]", stripped))
    if re.match(r"^(?:else|elif|except|finally|end-if|end-if;|endif|"
                r"end-while|end-for)\b", stripped):
        return True
    if stripped.endswith(":") and re.match(
            r"^(?:while|for|if|elif|else|def|class|try|except|finally)\b",
            stripped):
        return True
    if re.match(r"^[A-Za-z_]\w*\s*\([^;]*\)\s*;?\s*$", stripped):
        return True
    if stripped.endswith(";") and ("=" in stripped or "(" in stripped):
        return True
    if re.match(r"^[A-Za-z_]\w*(?:\[[^\]]*\])?\s*"
                r"(?:=|\+=|-=|\*=|/=|:=|\+\+|--)", stripped):
        return True
    return False


def _segment_paper_lines(lines: list[str]) -> list[tuple[str, object]]:
    segments: list[tuple[str, object]] = []
    prose: list[str] = []
    index = 0
    while index < len(lines):
        if not _is_paper_code_line(lines[index]):
            prose.append(lines[index])
            index += 1
            continue
        end = index + 1
        while end < len(lines):
            if not str(lines[end]).strip():
                look = end + 1
                while look < len(lines) and not str(lines[look]).strip():
                    look += 1
                if look < len(lines) and _is_paper_code_line(lines[look]):
                    end = look
                    continue
                break
            if _is_paper_code_line(lines[end]):
                end += 1
                continue
            break
        block = [str(item).rstrip() for item in lines[index:end]]
        while block and not block[-1].strip():
            block.pop()
        if prose:
            segments.append(("prose", prose))
            prose = []
        if block:
            segments.append(("code", block))
        index = end
    if prose:
        segments.append(("prose", prose))
    return segments


def _format_java_code(lines: list[str]) -> list[str]:
    formatted: list[str] = []
    depth = 0
    for raw in lines:
        stripped = str(raw).strip()
        if not stripped:
            if formatted and formatted[-1] != "":
                formatted.append("")
            continue
        opens, closes = _brace_delta(stripped)
        leading_closes = (len(re.match(r"^}+", stripped).group(0))
                          if re.match(r"^}+", stripped) else 0)
        indent_depth = max(0, depth - min(leading_closes, depth))
        if stripped.startswith("}") and opens and indent_depth == max(
                0, depth - 1):
            indent_depth = max(0, depth - 1)
        formatted.append("    " * indent_depth + stripped)
        depth = max(0, depth + opens - closes)
    while formatted and not formatted[-1]:
        formatted.pop()
    return formatted or [""]


def _format_generic_code(lines: list[str]) -> list[str]:
    formatted: list[str] = []
    depth = 0
    single_next = False
    for index, raw in enumerate(lines):
        stripped = str(raw).strip()
        if not stripped:
            if formatted and formatted[-1] != "":
                formatted.append("")
            continue
        use_single = single_next
        single_next = False
        is_else = bool(re.match(
            r"^(?:else|elif|except|finally)\b", stripped))
        is_end = bool(re.match(
            r"^(?:end-\w+|endif|endwhile|endfor|end\s+\w+)\b", stripped))
        leading_closes = (len(re.match(r"^}+", stripped).group(0))
                          if re.match(r"^}+", stripped) else 0)
        if is_else and not leading_closes and depth == 0:
            dedent = 0
            indent_depth = 0
            single_next = True
        else:
            dedent = leading_closes
            if (is_else or is_end) and not leading_closes:
                dedent += 1
            indent_depth = max(0, depth - dedent) + (1 if use_single else 0)
        formatted.append("    " * indent_depth + stripped)
        opens, closes = _brace_delta(stripped)
        new_depth = depth + opens - closes
        if is_else and depth > 0:
            new_depth = depth
        elif is_end:
            new_depth = max(0, depth - 1)
        next_nonblank = next(
            (str(lines[j]).strip() for j in range(index + 1, len(lines))
             if str(lines[j]).strip()), "")
        if stripped.endswith(":"):
            if not is_else and re.match(
                    r"^(?:while|for|if|def|class|try|else|elif|except|"
                    r"finally)\b", stripped):
                new_depth += 1
        elif (stripped.endswith(" then") or stripped.endswith("then;")
              or stripped.endswith(" do") or stripped == "do"):
            if not next_nonblank.startswith("{"):
                new_depth += 1
        elif re.match(r"^(?:if|for|while)\s*\(.*\)\s*;?\s*$",
                      stripped):
            single_next = True
        elif stripped == "else" and depth == 0:
            single_next = True
        depth = max(0, new_depth)
    while formatted and not formatted[-1]:
        formatted.pop()
    return formatted or [""]


def _paper_code_language(lines: list[str]) -> str:
    text = "\n".join(lines)
    if re.search(
            r"\b(?:public|private|protected)\s+(?:class|interface)\b|"
            r"\bpublic\s+static\s+void\b|System\.out|import\s+java\w*|"
            r"//\s*Java\b", text):
        return "java"
    if re.search(r"//\s*[Pp]ython\b|#\s*[Pp]ython\b|"
                 r"\bprint\s*\(|\bdef\s+\w+\s*\(", text):
        return "python"
    return "pseudocode"


def _format_paper_code(lines: list[str], language: str) -> list[str]:
    return _format_generic_code(lines)


def _token_style(ttype) -> tuple[str, bool]:
    if ttype in Comment:
        return CODE_PALETTE["comment"], True
    if ttype in String:
        return CODE_PALETTE["string"], False
    if ttype in Number:
        return CODE_PALETTE["number"], False
    if ttype in Keyword.Type:
        return CODE_PALETTE["type"], False
    if ttype in Keyword.Declaration or ttype in Keyword.Constant:
        return CODE_PALETTE["keyword"], False
    if ttype in Keyword:
        return CODE_PALETTE["control"], False
    if ttype in Name.Class or ttype in Name.Namespace or ttype in Name.Builtin:
        return CODE_PALETTE["type"], False
    if ttype in Name.Function or ttype in Name.Attribute:
        return CODE_PALETTE["function"], False
    if ttype in Name.Variable or ttype in Name:
        return CODE_PALETTE["variable"], False
    if ttype in Error:
        return CODE_PALETTE["error"], False
    if ttype in Operator or ttype in Punctuation:
        return CODE_PALETTE["operator"], False
    return "000000", False


def _highlight_paper_lines(lines: list[str],
                           language: str) -> list[list[tuple[str, str, bool]]]:
    lexer = JavaLexer() if language == "java" else PythonLexer()
    source = "\n".join(lines)
    result: list[list[tuple[str, str, bool]]] = [[]]
    for ttype, value in lex(source, lexer):
        color, italic = _token_style(ttype)
        for index, piece in enumerate(str(value).split("\n")):
            if index > 0:
                result.append([])
            if piece:
                result[-1].append((piece, color, italic))
    while len(result) < len(lines):
        result.append([])
    return result[:len(lines)]


def _set_paragraph_box(paragraph, *, fill: str, border: str,
                       left_indent: float = 0.45,
                       right_indent: float = 0.05) -> None:
    pf = paragraph.paragraph_format
    pf.left_indent = Inches(left_indent)
    pf.right_indent = Inches(right_indent)
    pf.space_before = Pt(0)
    pf.space_after = Pt(0)
    pf.line_spacing = 1.5
    p_pr = paragraph._p.get_or_add_pPr()
    shading = OxmlElement("w:shd")
    shading.set(qn("w:val"), "clear")
    shading.set(qn("w:color"), "auto")
    shading.set(qn("w:fill"), fill)
    p_pr.append(shading)
    borders = OxmlElement("w:pBdr")
    for edge, sz in (("left", 18), ("right", 6), ("top", 4), ("bottom", 4)):
        el = OxmlElement(f"w:{edge}")
        el.set(qn("w:val"), "single")
        el.set(qn("w:sz"), str(sz))
        el.set(qn("w:space"), "4")
        el.set(qn("w:color"), border)
        borders.append(el)
    p_pr.append(borders)


def _add_paper_code_block(doc, lines: list[str], *, language: str,
                          left_indent: float = 0.55) -> dict:
    stats = {"blocks": 1, "lines": 0, "syntax_runs": 0}
    if not lines:
        return stats
    formatted = _format_paper_code(lines, language)
    highlighted = _highlight_paper_lines(formatted, language)
    for index, text in enumerate(formatted):
        paragraph = doc.add_paragraph()
        _set_paragraph_box(paragraph, fill=CODE_BG, border=CODE_BORDER,
                           left_indent=left_indent)
        paragraph.paragraph_format.keep_together = True
        runs = highlighted[index] if index < len(highlighted) else []
        if not runs:
            run = paragraph.add_run(" ")
            _set_run_font(run, 8.5)
            run.font.name = CODE_FONT
        else:
            for chunk, color, italic in runs:
                run = paragraph.add_run(chunk)
                _set_run_font(run, 8.5)
                run.font.name = CODE_FONT
                run.font.color.rgb = docx.shared.RGBColor.from_string(color)
                run.italic = italic
                stats["syntax_runs"] += 1
        stats["lines"] += 1
    return stats


def _paper_code_stats(document) -> dict:
    blocks = lines = syntax_runs = 0
    previous = False
    palette = set(CODE_PALETTE.values())
    for paragraph in document.paragraphs:
        p_pr = paragraph._p.pPr
        shading = p_pr.find(qn("w:shd")) if p_pr is not None else None
        fill = shading.get(qn("w:fill")) if shading is not None else None
        is_code = fill == CODE_BG
        if is_code:
            lines += 1
            if not previous:
                blocks += 1
            for run in paragraph.runs:
                if run.font.color is not None and run.font.color.rgb is not None:
                    if str(run.font.color.rgb).upper() in palette:
                        syntax_runs += 1
        previous = is_code
    return {"blocks": blocks, "lines": lines, "syntax_runs": syntax_runs}


def _strip_html_tables(text: str) -> str:
    value = re.sub(r"(?is)<table\b.*?</table>", " ", str(text or ""))
    value = re.sub(r"[ \t]+\n", "\n", value)
    value = re.sub(r"\n{3,}", "\n\n", value)
    return value.strip()


def _add_objective_question(doc, question: dict, slot: dict, number: int,
                            cache: Path) -> None:
    qid = str(question["id"])
    stem = str(question.get("stem") or "").strip()
    if not stem:
        stem = str(question.get("native_text") or "").strip()
        # Avoid duplicating the printed options inside the stem fallback.
        stem = re.split(r"\s+A\.\s", stem, maxsplit=1)[0].strip()
    stem = _strip_html_tables(stem)
    stem = _rewrite_slot_text(stem, slot)
    if question.get("assets"):
        # The bank stem can end with the printed figure/table caption that
        # MinerU appended after the question sentence; the renderer adds the
        # caption under the renumbered asset instead.
        stem = re.sub(
            r"(?<=[.?!])\s+(?:Amplitude\s+)?(?:Figure|Table)\s+\d+\s*$",
            "", stem, flags=re.I).strip()
    first = True
    for kind, payload in _segment_paper_lines(stem.splitlines()):
        if kind == "code":
            if first:
                prefix = doc.add_paragraph()
                pf = prefix.paragraph_format
                pf.left_indent = Inches(0.32)
                pf.first_line_indent = Inches(-0.32)
                pf.space_before = Pt(4)
                pf.space_after = Pt(1)
                pf.line_spacing = 1.5
                run = prefix.add_run(f"{number}.\t")
                _set_run_font(run, 10.2, bold=True)
                first = False
            language = _paper_code_language(payload)
            _add_paper_code_block(doc, payload, language=language,
                                  left_indent=0.55)
            continue
        for line in payload:
            p = doc.add_paragraph()
            pf = p.paragraph_format
            pf.left_indent = Inches(0.32)
            if first:
                pf.first_line_indent = Inches(-0.32)
                pf.space_before = Pt(4)
            else:
                pf.first_line_indent = Inches(0)
                pf.space_before = Pt(1)
            pf.space_after = Pt(1)
            pf.line_spacing = 1.5
            pf.keep_together = True
            pf.keep_with_next = True
            if first:
                run = p.add_run(f"{number}.\t")
                _set_run_font(run, 10.2, bold=True)
                first = False
            _add_rich_text(p, line.strip(), cache, qid, size=10.2)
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
    stem = _strip_html_tables(
        _rewrite_slot_text(str(question.get("stem") or "").strip(), slot))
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
        raw_text = _fold_display_math(
            _rewrite_slot_text(str(part.get("text") or ""), slot))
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
        lines = [line for line in kept_lines
                 if line.strip() and line.strip() not in {"$", "$$"}]
        label = str(part.get("label") or "")
        if label.strip().lower() in {"answer", "whole", "whole question",
                                      "all"}:
            label = ""
        first_line = True
        for kind, payload in _segment_paper_lines(lines):
            if kind == "code":
                if first_line and label:
                    lp = doc.add_paragraph()
                    lpf = lp.paragraph_format
                    lpf.left_indent = Inches(0.32)
                    lpf.first_line_indent = Inches(-0.32)
                    lpf.space_before = Pt(3)
                    lpf.space_after = Pt(0)
                    lpf.line_spacing = 1.5
                    run = lp.add_run(f"{label})")
                    _set_run_font(run, 10.5, bold=True)
                    first_line = False
                language = _paper_code_language(payload)
                _add_paper_code_block(doc, payload, language=language,
                                      left_indent=0.55)
                first_line = False
                continue
            for line in payload:
                p = doc.add_paragraph()
                pf = p.paragraph_format
                pf.left_indent = Inches(0.55 if not first_line else 0.32)
                pf.first_line_indent = Inches(-0.32 if first_line else 0)
                pf.space_before = Pt(3 if first_line else 0)
                pf.space_after = Pt(0)
                pf.line_spacing = 1.5
                pf.keep_together = True
                pf.keep_with_next = True
                if first_line and label:
                    run = p.add_run(f"{label})")
                    _set_run_font(run, 10.5, bold=True)
                    run = p.add_run("\t")
                    _set_run_font(run, 10.5)
                _add_rich_text(p, line.strip(), cache, qid, size=10.5)
                first_line = False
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
    for part in ("A", "B"):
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
    value = _clean_math_escapes(text)

    def repl(match):
        latex = next(group for group in match.groups()
                     if group is not None)
        try:
            return _plain_math_csc(latex)
        except Exception:
            return latex

    return MATH_RE_CSC.sub(repl, value)


def _fold_display_math(text: str) -> str:
    """Collapse multi-line $$...$$ display math to one line per block."""
    value = str(text or "")

    def repl(match):
        inner = " ".join(match.group(1).split())
        return "$$" + inner + "$$"

    return re.sub(r"\$\$(.+?)\$\$", repl, value, flags=re.S)


def _clean_math_escapes(text: str) -> str:
    """Unescape Markdown escapes outside math and collapse display blocks."""
    value = _fold_display_math(text)
    parts = []
    position = 0
    math_re = re.compile(
        r"\$\$(.+?)\$\$|\$([^$\n]+?)\$|\\\((.+?)\\\)|\\\[(.+?)\\\]",
        re.S)
    for match in math_re.finditer(value):
        before = value[position:match.start()]
        parts.append(re.sub(r"\\([_\-*#])", r"\1", before))
        parts.append(match.group(0))
        position = match.end()
    parts.append(re.sub(r"\\([_\-*#])", r"\1", value[position:]))
    return "".join(parts)


def _plain_math_csc(latex: str) -> str:
    """Convert CSC510 LaTeX fragments to readable Unicode plain text."""
    value = str(latex or "")
    value = re.sub(r"\\begin\{array\}\{[^{}]*\}", "", value)
    value = re.sub(r"\\begin\{[^{}]*\}", "", value)
    value = re.sub(r"\\end\{[^{}]*\}", "", value)
    value = value.replace("\\\\", " ; ").replace("&", " ")
    value = re.sub(r"\\hline\b", "", value)
    value = re.sub(r"\\(?:left|right|big|Big|bigl|bigr|Bigl|Bigr)\b", "", value)
    value = re.sub(r"\\(?:quad|qquad)\b", " ", value)
    symbols = {
        r"\neg": "¬", r"\lnot": "¬", r"\land": "∧", r"\wedge": "∧",
        r"\lor": "∨", r"\vee": "∨", r"\rightarrow": "→",
        r"\to": "→", r"\Rightarrow": "⇒", r"\implies": "⇒",
        r"\Longrightarrow": "⇒", r"\leftrightarrow": "↔",
        r"\Leftrightarrow": "↔", r"\iff": "↔", r"\equiv": "≡",
        r"\neq": "≠", r"\ne": "≠", r"\leq": "≤", r"\le": "≤",
        r"\geq": "≥", r"\ge": "≥", r"\approx": "≈",
        r"\forall": "∀", r"\exists": "∃", r"\nexists": "∄",
        r"\in": "∈", r"\notin": "∉", r"\ni": "∋",
        r"\subseteq": "⊆", r"\subset": "⊂", r"\supseteq": "⊇",
        r"\supset": "⊃", r"\cup": "∪", r"\cap": "∩",
        r"\emptyset": "∅", r"\varnothing": "∅", r"\setminus": "∖",
        r"\times": "×", r"\cdot": "·", r"\div": "÷", r"\pm": "±",
        r"\infty": "∞", r"\mid": "|", r"\nmid": "∤",
        r"\sum": "Σ", r"\prod": "Π", r"\therefore": "∴",
        r"\because": "∵", r"\oplus": "⊕", r"\odot": "⊙",
        r"\mapsto": "↦", r"\circ": "∘", r"\sim": "∼",
        r"\simeq": "≃", r"\cong": "≅", r"\perp": "⊥",
        r"\parallel": "∥", r"\top": "⊤", r"\bot": "⊥",
        r"\square": "□", r"\blacksquare": "■", r"\checkmark": "✓",
        r"\pi": "π", r"\theta": "θ", r"\alpha": "α",
        r"\beta": "β", r"\gamma": "γ", r"\delta": "δ",
        r"\lambda": "λ", r"\mu": "μ", r"\sigma": "σ",
        r"\phi": "φ", r"\omega": "ω", r"\epsilon": "ε",
        r"\varepsilon": "ε", r"\subseteq": "⊆", r"\not\in": "∉",
        r"\ldots": "…", r"\dots": "…", r"\cdots": "…",
    }
    for old, new in sorted(symbols.items(), key=lambda item: -len(item[0])):
        value = re.sub(re.escape(old) + r"(?![A-Za-z])", new, value)
    value = re.sub(
        r"\\not\s*\\([A-Za-z]+)",
        lambda match: "¬" + symbols.get("\\" + match.group(1),
                                         match.group(1)),
        value)
    value = re.sub(
        r"\\(?:d|t)?frac\{([^{}]*)\}\{([^{}]*)\}",
        lambda match: f"({match.group(1)})/({match.group(2)})", value)
    value = re.sub(
        r"\\binom\{([^{}]*)\}\{([^{}]*)\}",
        lambda match: f"C({match.group(1)},{match.group(2)})", value)
    value = re.sub(
        r"\\sqrt\{([^{}]*)\}",
        lambda match: "√(" + match.group(1) + ")", value)
    value = re.sub(
        r"\\(?:text|mathrm|mathbf|mathit|operatorname|mathcal)\{([^{}]*)\}",
        r"\1", value)
    value = re.sub(
        r"\\mathbb\{([A-Za-z])\}",
        lambda match: {"Z": "ℤ", "N": "ℕ", "Q": "ℚ", "R": "ℝ",
                       "C": "ℂ"}.get(match.group(1), match.group(1)),
        value)
    value = re.sub(
        r"\\overline\{([^{}]*)\}",
        lambda match: match.group(1) + "\u0305", value)
    value = re.sub(
        r"\\underline\{([^{}]*)\}",
        lambda match: match.group(1) + "\u0332", value)
    value = re.sub(
        r"\\hat\{([^{}]*)\}",
        lambda match: match.group(1) + "\u0302", value)
    value = re.sub(
        r"\\bar\{([^{}]*)\}",
        lambda match: match.group(1) + "\u0304", value)
    value = value.replace(r"\{", "\x01").replace(r"\}", "\x02")
    value = value.replace(r"\%", "%").replace(r"\_", "_")
    value = value.replace(r"\&", "&").replace(r"\#", "#")
    value = value.replace(r"\$", "$").replace(r"\|", "‖")
    value = re.sub(r"\\[,;:! ]", " ", value)
    value = re.sub(r"\\[A-Za-z]+", "", value)
    value = value.replace("{", "").replace("}", "")
    value = value.replace("\x01", "{").replace("\x02", "}")
    value = re.sub(r"\s+", " ", value)
    value = re.sub(r"([¬∀∃]) ", r"\1", value)
    return value.strip()


def _add_math_csc(p, latex: str, cache: Path, key: str) -> None:
    if re.search(r"\\{1,2}begin\{(cases|array|aligned|align)\}", str(latex)):
        run = p.add_run(_plain_math_csc(latex))
        _set_run_font(run)
        return
    element = _omml_element(latex)
    if element is None:
        run = p.add_run(_plain_math_csc(latex))
        _set_run_font(run)
        return
    import copy
    p._p.append(copy.deepcopy(element))


MATH_RE_CSC = re.compile(
    r"\$\$(.+?)\$\$|\$([^$\n]+?)\$|\\\((.+?)\\\)|\\\[(.+?)\\\]",
    re.S)


STANDALONE_MATH_RE = re.compile(
    r"\\(?:mathrm|mathbf|text|mathit|operatorname|mathcal|mathbb|"
    r"forall|exists|neg|lnot|land|wedge|lor|vee|rightarrow|to|"
    r"Rightarrow|implies|leftrightarrow|Leftrightarrow|equiv|frac|"
    r"dfrac|tfrac|sqrt|in|notin|cup|cap|subseteq|subset|supseteq|"
    r"setminus|emptyset|varnothing|overline|underline|hat|bar|"
    r"times|cdot|pm|infty|mid|nmid|neq|ne|leq|le|geq|ge|sim|simeq|"
    r"therefore|because|ldots|dots|cdots|begin\{)")
PROSE_WORD_RE = re.compile(
    r"\b(the|and|or|is|are|be|for|with|without|from|into|that|this|"
    r"then|than|if|what|which|when|where|how|why|show|prove|find|"
    r"given|let|use|using|draw|write|state|explain|determine|"
    r"consider|suppose|define|describe|identify|justify|compute|"
    r"calculate|marks?|mark|answer|question|statement|function|"
    r"relation|set|sets|program|assignment|condition|pre|post|"
    r"true|false|valid|invalid|positive|integer|real|number|"
    r"table|figure|graph|tree|loop|while|else|end|print)\b",
    re.I)


def _add_rich_text(p, text: str, cache: Path, key: str,
                   size: float = 10.5, *, bold: bool = False,
                   italic: bool = False) -> None:
    """Add text with $...$ / $$...$$ maths as native Word equations."""
    value = _clean_math_escapes(text)
    value = value.replace("\\quad", " ").replace("\\\\", " ")
    if not value.strip() or value.strip() in {"$", "$$"}:
        return
    if ("$" not in value and "\\(" not in value and "\\[" not in value
            and STANDALONE_MATH_RE.search(value)
            and not PROSE_WORD_RE.search(value)):
        _add_math_csc(p, value.strip(), cache, key)
        return
    stripped = value.lstrip()
    if stripped.startswith("•"):
        while stripped.startswith("•"):
            stripped = stripped[1:].lstrip()
        value = stripped
        run = p.add_run("• ")
        _set_run_font(run, size, bold=bold, italic=italic)
    position = 0
    for match in MATH_RE_CSC.finditer(value):
        plain = value[position:match.start()]
        if plain:
            run = p.add_run(plain)
            _set_run_font(run, size, bold=bold, italic=italic)
        latex = next(group for group in match.groups()
                     if group is not None)
        _add_math_csc(p, latex, cache, key)
        position = match.end()
    tail = value[position:]
    if tail:
        run = p.add_run(tail)
        _set_run_font(run, size, bold=bold, italic=italic)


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
    lines = _fold_display_math(str(text or "")).splitlines()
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
        if not stripped or stripped in {"$", "$$"}:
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


def _add_grounding_line(doc, question: dict) -> None:
    answer = question.get("_answer") or {}
    grounding = answer.get("notes_grounding") or {}
    mode = str(grounding.get("mode") or "notes")
    text = ""
    if mode == "notes_fallback":
        fallback = grounding.get("fallback") or {}
        topics = ", ".join(fallback.get("topics") or [])
        text = (
            "Notes grounding: owner-approved notes fallback (2026-12-26)"
            + (f" for {topics}" if topics else "")
            + " — topic not covered by the 8 supplied lecture notes; "
            "answer uses standard Discrete Structures reasoning and is not "
            "claimed to be directly grounded in the notes.")
    else:
        cites = grounding.get("citations") or []
        if cites:
            text = "Notes grounding: " + "; ".join(
                f"{row.get('note_title')} ({row.get('note_id')}), "
                f"slide/page {row.get('slide')}" for row in cites[:4])
        else:
            text = "Notes grounding: supplied CSC510 lecture notes corpus"
    p = doc.add_paragraph()
    p.paragraph_format.left_indent = Cm(0.4)
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(1)
    p.paragraph_format.line_spacing = 1.15
    run = p.add_run(text)
    _set_run_font(run, 7.8)
    run.italic = True


def _objective_key_entry(question: dict) -> tuple[str, str, str]:
    answer = question.get("_answer") or {}
    sub = (answer.get("subparts") or [{}])[0]
    letter = str(answer.get("answer_letter") or "").strip().upper()
    raw = str(sub.get("answer") or "").strip()
    if not letter:
        match = re.match(r"^\s*([A-Da-d])\b", raw)
        letter = match.group(1).upper() if match else "?"
    body = str(answer.get("answer_text") or "").strip()
    if not body:
        match = re.match(r"^\s*[A-Da-d]\s*[.):\-]?\s*(.*)$", raw, re.S)
        body = match.group(1).strip() if match else raw
    working = " ".join(str(item) for item in (sub.get("working") or [])
                       if str(item).strip()).strip()
    return letter, body, working


def _add_scheme_part_a(doc, rows: list[dict],
                       questions: dict[str, dict], cache: Path) -> None:
    entries = []
    for number, slot in enumerate(rows, start=1):
        question = questions[slot["question_id"]]
        letter, body, working = _objective_key_entry(question)
        entries.append((number, letter, body, working, question))
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(4)
    run = p.add_run("All Part A answers are model_unofficial (no official "
                    "CSC510 marking scheme was supplied).")
    _set_run_font(run, 8.6, italic=True)

    key_heading = doc.add_paragraph()
    key_heading.paragraph_format.space_before = Pt(4)
    key_heading.paragraph_format.space_after = Pt(2)
    key_heading.paragraph_format.keep_with_next = True
    run = key_heading.add_run("ANSWER KEY")
    _set_run_font(run, 10.5, bold=True)
    for start in range(0, len(entries), 5):
        p = doc.add_paragraph()
        pf = p.paragraph_format
        pf.left_indent = Inches(0.25)
        pf.space_before = Pt(0)
        pf.space_after = Pt(2)
        for offset in range(1, 5):
            pf.tab_stops.add_tab_stop(
                Inches(offset * 1.15), WD_TAB_ALIGNMENT.LEFT)
        group = entries[start:start + 5]
        for position, (number, letter, _body, _working,
                       _question) in enumerate(group):
            if position:
                run = p.add_run("\t")
                _set_run_font(run, 10.0, bold=True)
            run = p.add_run(f"{number}. {letter}")
            _set_run_font(run, 10.0, bold=True)

    summary_heading = doc.add_paragraph()
    summary_heading.paragraph_format.space_before = Pt(10)
    summary_heading.paragraph_format.space_after = Pt(3)
    summary_heading.paragraph_format.keep_with_next = True
    run = summary_heading.add_run("ANSWER EXPLANATIONS")
    _set_run_font(run, 10.5, bold=True)
    for number, letter, body, working, question in entries:
        p = doc.add_paragraph()
        pf = p.paragraph_format
        pf.left_indent = Inches(0.4)
        pf.first_line_indent = Inches(-0.4)
        pf.space_before = Pt(0)
        pf.space_after = Pt(2)
        pf.keep_with_next = True
        run = p.add_run(f"{number}. {letter} ")
        _set_run_font(run, 9.6, bold=True)
        if body:
            _add_md_inline(p, "— " + body, 9.6)
        if working:
            ep = doc.add_paragraph()
            ep.paragraph_format.left_indent = Inches(0.55)
            ep.paragraph_format.space_before = Pt(0)
            ep.paragraph_format.space_after = Pt(3)
            _add_md_inline(ep, working, 8.8)
        sp = doc.add_paragraph()
        sp.paragraph_format.left_indent = Inches(0.55)
        sp.paragraph_format.space_before = Pt(0)
        sp.paragraph_format.space_after = Pt(1)
        run = sp.add_run(f"Source: {question.get('source_paper')}  |  "
                         f"{_fmt_marks(question.get('marks'))} marks  |  "
                         "model_unofficial")
        _set_run_font(run, 7.8, italic=True)
        _add_grounding_line(doc, question)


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
    _add_grounding_line(doc, question)
    answer = question.get("_answer") or {}
    subparts = {str(row.get("label") or "").lower(): row
                for row in answer.get("subparts") or []}
    for part in question.get("parts") or []:
        label = str(part.get("label") or "")
        if label.strip().lower() in {"answer", "whole", "whole question",
                                      "all"}:
            label = ""
        sub = subparts.get(label.lower()) or {}
        _add_markdown_answer(
            doc, str(sub.get("answer") or "No answer."), label=label,
            diagram_paths=diagram_paths)
        marks_value = int(part.get("marks") or 0)
        if marks_value > 0:
            _marks_line(doc, marks_value)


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
    for part in ("A", "B"):
        rows = [slot for slot in plan["slots"] if slot["part"] == part]
        marks = sum(int(slot["marks"]) for slot in rows)
        title = document.add_paragraph()
        title.paragraph_format.page_break_before = True
        title.alignment = WD_ALIGN_PARAGRAPH.CENTER
        title.paragraph_format.space_before = Pt(0)
        title.paragraph_format.space_after = Pt(6)
        title.paragraph_format.keep_with_next = True
        run = title.add_run(f"PART {part} — MARKING SCHEME ({marks} MARKS)")
        _set_run_font(run, 11.5, bold=True)
        if part == "A":
            _add_scheme_part_a(document, rows, questions, CACHE)
        else:
            for number, slot in enumerate(rows, start=1):
                question = questions[slot["question_id"]]
                _add_scheme_structured(document, question, number, CACHE,
                                       diagram_paths=diagram_paths)
    _fix_header_page_numbers(document)
    document.save(str(target))
    return target


def _set_page_count(path: Path, marker: str, pages: int) -> bool:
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
    expected_slots = PART_A_COUNT + PART_B_COUNT
    if len(slots) != expected_slots:
        problems.append(f"expected {expected_slots} slots, found {len(slots)}")
    by_part = Counter(slot["part"] for slot in slots)
    if dict(by_part) != {"A": PART_A_COUNT, "B": PART_B_COUNT}:
        problems.append(f"part slot counts wrong: {dict(by_part)}")
    if len({row["question_id"] for row in slots}) != len(slots):
        problems.append("question repeated inside the seed")
    clusters = [row.get("duplicate_cluster") for row in slots]
    if len(set(clusters)) != len(clusters):
        problems.append("duplicate cluster repeated inside the seed")
    total = sum(int(row.get("marks") or 0) for row in slots)
    if total != TARGET_MARKS:
        problems.append(f"marks total {total}, expected {TARGET_MARKS}")
    a_marks = sum(int(row["marks"]) for row in slots if row["part"] == "A")
    b_marks = sum(int(row["marks"]) for row in slots if row["part"] == "B")
    if a_marks != roles.PART_A_TOTAL:
        problems.append(f"Part A marks {a_marks} != {roles.PART_A_TOTAL}")
    if b_marks != PART_B_TOTAL:
        problems.append(f"Part B marks {b_marks} != {PART_B_TOTAL}")
    b_rows = [row for row in slots if row["part"] == "B"]
    if len({row["source_paper"] for row in b_rows}) != PART_B_COUNT:
        problems.append("Part B structured questions do not come from four "
                        "distinct source papers")
    if len({row["source_paper"] for row in slots}) < 8:
        problems.append("fewer than eight distinct source papers")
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
        if str(answer.get("provenance")) != "model_unofficial":
            problems.append(f"{row['question_id']} provenance is not "
                            "model_unofficial")
        grounding = answer.get("notes_grounding") or {}
        mode = str(grounding.get("mode") or "")
        if mode == "notes":
            if not grounding.get("citations"):
                problems.append(f"{row['question_id']} notes answer has no "
                                "citations")
        elif mode == "notes_fallback":
            fallback = grounding.get("fallback") or {}
            if not fallback.get("approved"):
                problems.append(f"{row['question_id']} fallback is not "
                                "owner-approved")
        else:
            problems.append(f"{row['question_id']} has invalid grounding "
                            f"mode {mode!r}")
        if int(question.get("marks") or 0) != int(row["marks"]):
            problems.append(f"{row['question_id']} mark mismatch with slot")
        if question.get("part") != row["part"]:
            problems.append(f"{row['question_id']} part mismatch")
        if row["part"] == "B":
            parts = question.get("parts") or []
            if sum(int(part.get("marks") or 0) for part in parts) != int(
                    question.get("marks") or 0):
                problems.append(f"{row['question_id']} part marks do not sum")
            expected_labels = []
            for part in parts:
                label = str(part.get("label") or "").strip().lower()
                if label in {"answer", "whole", "whole question", "all"}:
                    label = ""
                expected_labels.append(label)
            answer_labels = [str(sub.get("label") or "").strip().lower()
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
        else:
            points = answer.get("marking_points") or []
            point_total = sum(int(re.match(r"(\d+)", str(point)).group(1))
                              for point in points
                              if re.match(r"(\d+)", str(point)))
            if point_total != int(question.get("marks") or 0):
                problems.append(f"{row['question_id']} objective marking "
                                f"points {point_total} != {question.get('marks')}")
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
        labels = {str(info.get("new")) for info in
                  (row.get("asset_labels") or {}).values()}
        mapping = _mapping_for_slot(row)
        rewritten = _rewrite_slot_text(
            str(question.get("native_text") or ""), row)
        for match in re.finditer(r"\b(Figure|Table)\s+(\d+)\b", rewritten):
            ref = f"{match.group(1).title()} {int(match.group(2))}"
            if ref not in labels and question.get("assets"):
                problems.append(
                    f"{row['question_id']} reference {ref} unresolved")
    paper = out_dir / "paper.docx"
    scheme = out_dir / "scheme.docx"
    for path in (paper, scheme):
        if not path.is_file():
            problems.append(f"{path.name} is missing")
    paper_text = ""
    scheme_text = ""
    code_stats = {"blocks": 0, "lines": 0, "syntax_runs": 0}
    if paper.is_file():
        document = docx.Document(str(paper))
        paper_text = "\n".join(p.text for p in document.paragraphs)
        for table in document.tables:
            for row in table.rows:
                paper_text += "\n" + " | ".join(
                    cell.text for cell in row.cells)
        for marker in ("PART A (30 MARKS)", "PART B (70 MARKS)",
                       "END OF QUESTION PAPER"):
            if marker not in paper_text:
                problems.append(f"paper is missing: {marker}")
        headings = [p.text.strip() for p in document.paragraphs
                    if re.fullmatch(r"QUESTION\s+\d+", p.text.strip())]
        if len(headings) != PART_B_COUNT:
            problems.append(
                f"paper has {len(headings)} QUESTION headings, expected "
                f"{PART_B_COUNT}")
        for forbidden in ("CSC662", "ITT400", "CSC435", "MAT421", "STA416",
                          "COMPUTER SECURITY", "needs_fix", "placeholder",
                          "TODO", "model_unofficial", "<table", "&amp;",
                          "&nbsp;", "```", "data/reference", "$",
                          "\\neg", "\\rightarrow", "\\wedge",
                          "\\land", "\\lor", "\\forall", "\\exists",
                          "\\frac", "\\begin{", "\\_"):
            if forbidden in paper_text:
                problems.append(f"paper contains forbidden token: {forbidden}")
        space_paras = [
            p for p in document.paragraphs
            if re.match(r"^(?:\d+\.\s|[A-D]\.\s|QUESTION \d+$|[a-e]\)\s)",
                        p.text.strip())]
        if len(space_paras) < 19:
            problems.append(
                f"only {len(space_paras)} question paragraphs found for "
                "spacing check")
        unspaced = [p.text.strip()[:60] for p in space_paras
                    if p.paragraph_format.line_spacing != 1.5]
        if unspaced:
            problems.append(
                "question paragraphs without 1.5 line spacing: "
                + "; ".join(unspaced[:5]))
        code_stats = _paper_code_stats(document)
        if code_stats["lines"] < 1:
            problems.append("paper has no formatted code block")
        if code_stats["syntax_runs"] < 1:
            problems.append("paper code block has no syntax-coloured runs")
        for p in document.paragraphs:
            p_pr = p._p.pPr
            shading = p_pr.find(qn("w:shd")) if p_pr is not None else None
            fill = shading.get(qn("w:fill")) if shading is not None else None
            if fill != CODE_BG:
                continue
            for run in p.runs:
                if run.text.strip() and run.font.name != CODE_FONT:
                    problems.append(
                        "code block run is not Consolas: "
                        + run.text[:40])
                    break
    if scheme.is_file():
        document = docx.Document(str(scheme))
        scheme_text = "\n".join(p.text for p in document.paragraphs)
        for marker in ("PART A — MARKING SCHEME (30 MARKS)",
                       "PART B — MARKING SCHEME (70 MARKS)",
                       "model_unofficial", "Notes grounding:",
                       "ANSWER KEY", "ANSWER EXPLANATIONS"):
            if marker not in scheme_text:
                problems.append(f"scheme is missing: {marker}")
        key_block = ""
        if "ANSWER KEY" in scheme_text and "ANSWER EXPLANATIONS" in scheme_text:
            key_block = scheme_text.split("ANSWER KEY", 1)[1].split(
                "ANSWER EXPLANATIONS", 1)[0]
        key_entries = re.findall(r"\b\d+\.\s*[A-D]\b", key_block)
        if len(key_entries) != PART_A_COUNT:
            problems.append(
                f"scheme ANSWER KEY has {len(key_entries)} entries, expected "
                f"{PART_A_COUNT}")
        for forbidden in ("CSC662", "ITT400", "CSC435", "MAT421", "STA416",
                          "COMPUTER SECURITY", "needs_fix", "placeholder",
                          "TODO", "$", "\\neg", "\\rightarrow",
                          "\\wedge", "\\land", "\\lor", "\\forall",
                          "\\exists", "\\frac", "\\begin{", "\\_",
                          "Marking points"):
            if forbidden in scheme_text:
                problems.append(f"scheme contains forbidden token: {forbidden}")
    paper_pages = scheme_pages = 0
    if (out_dir / "paper.pdf").is_file():
        paper_pdf = out_dir / "paper.pdf"
        paper_pages = len(pymupdf.open(str(paper_pdf)))
        pdf_text = _pdf_text(paper_pdf)
        for marker in ("PART A (30 MARKS)", "PART B (70 MARKS)",
                       "END OF QUESTION PAPER", "DISCRETE STRUCTURES",
                       "CSC510", "JULY 2026", "CS/JUL 2026/CSC510",
                       "INSTRUCTIONS TO CANDIDATES",
                       "DO NOT TURN THIS PAGE UNTIL YOU ARE TOLD TO DO SO"):
            if marker not in pdf_text:
                problems.append(f"paper PDF is missing: {marker}")
        if f"consists of {paper_pages} printed pages" not in pdf_text:
            problems.append("paper cover page count does not match PDF")
    if (out_dir / "scheme.pdf").is_file():
        scheme_pdf = out_dir / "scheme.pdf"
        scheme_pages = len(pymupdf.open(str(scheme_pdf)))
        pdf_text = _pdf_text(scheme_pdf)
        for marker in ("PART A — MARKING SCHEME", "PART B — MARKING SCHEME",
                       "model_unofficial", "Notes grounding:",
                       "ANSWER KEY", "ANSWER EXPLANATIONS",
                       "DISCRETE STRUCTURES", "CSC510", "JULY 2026",
                       "CS/JUL 2026/CSC510", "MARKING SCHEME NOTES"):
            if marker not in pdf_text:
                problems.append(f"scheme PDF is missing: {marker}")
        if f"consists of {scheme_pages} printed pages" not in pdf_text:
            problems.append("scheme cover page count does not match PDF")
    return {
        "seed": plan["seed"],
        "slots": len(slots),
        "pieces": dict(by_part),
        "total_marks": total,
        "part_a_marks": a_marks,
        "part_b_marks": b_marks,
        "distinct_papers": len({row["source_paper"] for row in slots}),
        "paper_pages": paper_pages,
        "scheme_pages": scheme_pages,
        "code_blocks": code_stats.get("blocks", 0),
        "code_block_lines": code_stats.get("lines", 0),
        "code_syntax_runs": code_stats.get("syntax_runs", 0),
        "problems": problems,
    }


FEASIBLE_SEEDS = 20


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
    _export_pdf_with_retry(paper, paper_pdf)
    paper_pages = len(pymupdf.open(str(paper_pdf)))
    if _set_page_count(paper, "This examination paper consists of",
                       paper_pages):
        _export_pdf_with_retry(paper, paper_pdf)
        paper_pages = len(pymupdf.open(str(paper_pdf)))
    _export_pdf_with_retry(scheme, scheme_pdf)
    scheme_pages = len(pymupdf.open(str(scheme_pdf)))
    if _set_page_count(scheme, "This marking scheme consists of",
                       scheme_pages):
        _export_pdf_with_retry(scheme, scheme_pdf)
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
        "model": "csc510-v2-notes-recycle",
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
