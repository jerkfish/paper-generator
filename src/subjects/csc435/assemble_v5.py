"""V5 CSC435 seed builder: recycled PART A objective + PART B structured papers.

Each seed has the current 2022-2026 CSC435 format:

    PART A   20 objective questions x 2 marks = 40 marks
    PART B   QUESTION 1  15 marks
             QUESTION 2  30 marks
             QUESTION 3  15 marks
    Total    100 marks, 3 HOURS

Owner formatting rules applied before seed generation and Gate B rework
(2026-12-23):
- paper question stems / Part B prompts: Java is reindented and rendered in
  shaded code blocks with VS Code Light+ syntax colours (Consolas 8.5pt);
- Part A code options and scheme code answers are plain black indented text
  (no code block or colour);
- Roman-number statements remain question prose, never code blocks;
- extracted tables are recreated as native Word tables (AutoFit Window), not
  embedded images; .txt / Notepad samples use Notepad-window style; CLI /
  console output uses dark monospaced code blocks;
- all question and answer paragraphs, code blocks, captions and tables use
  1.5 line spacing; scheme Part A shows ANSWER KEY then ANSWER SUMMARY
  (REASONS); answers are model_unofficial from V4; schemes omit marking-point
  lists.

Run:
    uv run python -m src.subjects.csc435.assemble_v5 --seeds 1-3
"""
from __future__ import annotations

import argparse
import hashlib
import html
import json
import re
import time
import zipfile
from collections import Counter, defaultdict, deque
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
from pygments.lexers import JavaLexer
from pygments.token import (
    Comment, Error, Keyword, Name, Number, Operator, Punctuation, String,
)

from src import config
from src.assemble.pdf_export import export_pdf
from src.bank.store import BankStore, load_json, save_json
from src.subjects.csc435 import roles
from src.subjects.csc435 import text_assets
from src.subjects.mat133.render_v5 import (
    _add_rich_text,
    _plain_math,
    _set_run_font,
)

SUBJECT = "CSC435"
TRACKING = config.TRACKING_DIR / "csc435"
BANK = TRACKING / "bank"
FORMAT = TRACKING / "format_profile.json"
PAPER_TEMPLATE = (config.subject_reference_dir(SUBJECT) /
                  "CSC435 TEMPLATE.docx")
SCHEME_TEMPLATE = config.subject_reference_dir(SUBJECT) / "CSC435 SCHEME.docx"
OUT = config.PROJECT_ROOT / "outputs" / "review" / "csc435_v2" / "seeds"
CACHE = OUT / "_math"
REUSE_CAP = roles.REUSE_CAP
FORBIDDEN = (
    "STA416", "MAT421", "CSC662", "needs_fix", "placeholder", "TODO",
    "data/reference", "Ground Truth", "<table", "<tr", "<td", "</",
    "&amp;", "&nbsp;", "```", "Marking points",
)
CODE_BG = "F6F8FA"
CODE_BORDER = "007ACC"
CODE_FONT = "Consolas"
CLI_BG = "1E1E1E"
CLI_FG = "D4D4D4"
CLI_PROMPT = "6A9955"
LINE_SPACING = 1.5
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
    "error": "FF0000",
}


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _export_pdf_with_retry(docx_path: Path, pdf_path: Path,
                           attempts: int = 3) -> None:
    """Export via Word, retrying transient COM/export failures."""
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


def _today() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


def _num(value) -> int | float:
    number = float(value or 0)
    return int(number) if abs(number - round(number)) < 1e-9 else number


def _fmt_marks(value) -> str:
    number = float(value or 0)
    if abs(number - round(number)) < 1e-9:
        return str(int(round(number)))
    return f"{number:g}"


def _strip_marks(text: str) -> str:
    return re.sub(r"\(\s*\d+(?:\.\d+)?\s*marks?\s*\)", "",
                  str(text or ""), flags=re.I).strip()


def clean_text(text: str) -> str:
    """Clean bank text while preserving placeholders and maths."""
    value = str(text or "").replace("\r", "\n")
    value = value.replace("\\_", "_").replace("\\*", "*")
    value = value.replace("\\-", "-").replace("\\#", "#")
    value = value.replace("\\[", "[").replace("\\]", "]")
    value = value.replace("\\$", "$")
    value = _strip_marks(value)
    value = re.sub(r"[ \t]+\n", "\n", value)
    value = re.sub(r"\n{3,}", "\n\n", value)
    return value.strip()


_DOLLAR_SENTINEL = "@@CSC435_DOLLAR@@"
_PROSE_DOLLAR_RE = re.compile(
    r"\b(the|and|is|are|or|of|to|in|be|may|with|for|this|that|which|"
    r"from|by|an|as|it|a|begin|letter|underscore|dollar|satisfies|"
    r"whereas|contains|invalid)\b", re.I)


def _looks_like_math(content: str) -> bool:
    """Return False for prose/currency spans wrapped by literal dollar signs."""
    value = str(content or "")
    if re.search(r"\\[A-Za-z]+", value):
        return True
    if _PROSE_DOLLAR_RE.search(value):
        return False
    if len(re.findall(r"[A-Za-z]{2,}", value)) >= 4:
        return False
    return True


def _protect_non_math_dollars(value: str) -> str:
    """Replace literal/non-math dollar delimiters with a safe sentinel.

    CSC435 Java identifiers may start with ``$`` (for example ``$num2``), and
    model answers sometimes mention two such identifiers in one paragraph.
    The shared rich-text helper treats any ``$...$`` pair as LaTeX maths, so
    protect prose dollar pairs and escaped dollars before calling it.
    """
    value = str(value or "").replace("\\$", _DOLLAR_SENTINEL)
    return re.sub(
        r"(?<!\$)\$([^$]+?)\$(?!\$)",
        lambda match: (
            match.group(0) if _looks_like_math(match.group(1))
            else _DOLLAR_SENTINEL + match.group(1) + _DOLLAR_SENTINEL),
        value)


def _rich_text(p, text: str, cache: Path, key: str, *,
               size: float = 10.5, bold: bool = False,
               italic: bool = False) -> None:
    protected = _protect_non_math_dollars(text)
    _add_rich_text(p, protected, cache, key, size=size, bold=bold,
                   italic=italic)
    if _DOLLAR_SENTINEL in protected:
        for run in p.runs:
            if _DOLLAR_SENTINEL in run.text:
                run.text = run.text.replace(_DOLLAR_SENTINEL, "$")


# ---------------------------------------------------------------------------
# bank loading and deterministic plan building
# ---------------------------------------------------------------------------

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


def _numeric_label(label: str) -> tuple[str, int] | None:
    match = re.match(r"(?i)^(figure|table)\s+(\d+)(?:\.\d+)?$",
                     str(label or "").strip())
    if not match:
        return None
    return match.group(1).title(), int(match.group(2))


def _old_number(label: str) -> float:
    match = re.match(r"(?i)^(figure|table)\s+(\d+(?:\.\d+)?)$",
                     str(label or "").strip())
    return float(match.group(2)) if match else 9999.0


def _caption_for_asset(asset: dict, new_label: str) -> str:
    old = str(asset.get("label") or "").strip()
    caption = " ".join(clean_text(asset.get("caption") or "").split())
    numeric = _numeric_label(old) is not None
    if not numeric:
        return caption or old
    if not caption or caption.lower() == old.lower():
        return new_label
    pattern = re.compile(rf"^{re.escape(old)}\s*[:\-–]?\s*", re.I)
    if pattern.match(caption):
        remainder = pattern.sub("", caption).strip()
        return f"{new_label}: {remainder}" if remainder else new_label
    return f"{new_label}: {caption}"


def _compute_asset_labels(slots: list[dict], questions: dict[str, dict]
                          ) -> None:
    """Assign sequential Figure/Table labels across the paper.

    Numeric Figure/Table assets are renumbered sequentially (figures and
    tables independently) in question appearance order, but within a question
    sorted by their original number so old Figure 1/2/3 relationships remain
    logical.  Custom-labelled .txt / Notepad assets keep their custom caption.
    """
    fig_counter = 0
    table_counter = 0
    for slot in slots:
        question = questions[slot["question_id"]]
        assets = list(question.get("_assets") or [])
        numeric = [a for a in assets
                   if _numeric_label(a.get("label")) is not None]
        numeric.sort(key=lambda a: (
            _numeric_label(a.get("label"))[0],
            _old_number(a.get("label")),
            assets.index(a)))
        assigned: dict[str, str] = {}
        for asset in numeric:
            old = str(asset.get("label") or "").strip()
            kind = _numeric_label(old)[0]
            if kind == "Table":
                table_counter += 1
                new = f"Table {table_counter}"
            else:
                fig_counter += 1
                new = f"Figure {fig_counter}"
            assigned[asset["id"]] = new
        labels = {}
        for asset in assets:
            aid = asset["id"]
            old = str(asset.get("label") or "").strip()
            new = assigned.get(aid, old)
            labels[aid] = {
                "old": old,
                "new": new,
                "text_block": text_assets.is_text_block_asset(asset),
                "caption": _caption_for_asset(asset, new),
                "kind": asset.get("kind"),
            }
        slot["asset_labels"] = labels
    first = slots[0] if slots else {}
    if first:
        first["asset_renumbering"] = "sequential"


@lru_cache(maxsize=8)
def build_plans(seed_count: int = 3) -> list[dict]:
    """Build deterministic 23-slot plans (20 Part A + 3 Part B)."""
    questions = _questions()
    part_a_ids = sorted(
        q["id"] for q in roles.part_a_pool(list(questions.values()))
        if q["id"] in questions
        and (questions[q["id"]].get("_answer") or {}).get("usable"))
    part_b_pools = roles.part_b_pools(list(questions.values()))
    usable_b: dict[str, list[str]] = {}
    for role in roles.PART_B_ORDER:
        usable_b[role] = sorted(
            q["id"] for q in part_b_pools.get(role) or []
            if q["id"] in questions
            and (questions[q["id"]].get("_answer") or {}).get("usable"))
    uses: Counter[str] = Counter()
    last_used: dict[str, int] = {}
    used_ids_any: set[str] = set()
    used_clusters_any: set[str] = set()
    plans: list[dict] = []
    for seed in range(1, int(seed_count) + 1):
        strict_new = seed <= 3
        chosen: list[dict] = []
        chosen_ids: set[str] = set()
        chosen_clusters: set[str] = set()
        paper_counts: Counter[str] = Counter()
        topic_counts: Counter[str] = Counter()

        def pick(candidates_ids: list[str], slot_key: str) -> dict:
            pool = []
            for qid in candidates_ids:
                question = questions[qid]
                if qid in chosen_ids:
                    continue
                cluster = str(question.get("duplicate_cluster")
                              or question.get("content_hash") or qid)
                if cluster in chosen_clusters:
                    continue
                if uses[qid] >= REUSE_CAP:
                    continue
                if strict_new and (qid in used_ids_any
                                   or cluster in used_clusters_any):
                    continue
                pool.append(qid)
            if not pool:
                return {}
            def score(qid: str):
                question = questions[qid]
                paper = str(question.get("source_paper") or "")
                tags = question.get("topic_tags") or ["general"]
                primary = str(tags[0] if tags else "general")
                return (
                    1 if paper_counts[paper] else 0,
                    1 if (strict_new and paper_counts[paper]) else 0,
                    uses[qid],
                    1 if last_used.get(qid) == seed - 1 else 0,
                    topic_counts[primary],
                    _tie(seed, slot_key, qid),
                )
            best = min(pool, key=score)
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
                "slot": slot_key,
                "part": "A" if slot_key.startswith("A") else "B",
                "role": (None if slot_key.startswith("A") else slot_key),
                "question_no": int(question.get("question_no") or 0),
                "question_id": best,
                "marks": _num(question.get("marks") or 0),
                "source_paper": question.get("source_paper"),
                "topic_tags": question.get("topic_tags") or [],
                "refs": question.get("refs") or [],
                "duplicate_cluster": cluster,
                "content_hash": question.get("content_hash"),
            }

        infeasible = False
        # Reserve Part B roles first so the three structured questions use
        # distinct source papers and are not displaced by objective slots.
        part_b_rows: dict[str, dict] = {}
        for role in roles.PART_B_ORDER:
            row = pick(usable_b.get(role, []), role)
            if not row:
                infeasible = True
                break
            part_b_rows[role] = row
        if infeasible:
            break
        for slot_key in [f"A{i}" for i in range(1, roles.PART_A_COUNT + 1)]:
            row = pick(part_a_ids, slot_key)
            if not row:
                infeasible = True
                break
            row["part"] = "A"
            row["role"] = None
            chosen.append(row)
        if infeasible:
            break
        for role in roles.PART_B_ORDER:
            chosen.append(part_b_rows[role])
        # Compute labels using a shallow question view.
        _compute_asset_labels(chosen, questions)
        # Move asset_renumbering to plan level.
        for row in chosen:
            row.pop("asset_renumbering", None)
        for row in chosen:
            qid = row["question_id"]
            uses[qid] += 1
            last_used[qid] = seed
        used_ids_any |= {row["question_id"] for row in chosen}
        used_clusters_any |= {row["duplicate_cluster"] for row in chosen}
        plans.append({
            "schema_version": 3,
            "subject": SUBJECT,
            "seed": seed,
            "selection": "current_format_recycle",
            "reuse_cap": REUSE_CAP,
            "asset_renumbering": "sequential",
            "slots": chosen,
            "part_a_questions": roles.PART_A_COUNT,
            "part_b_questions": 3,
            "total_marks": sum(_num(row["marks"]) for row in chosen),
            "distinct_papers": len({row["source_paper"] for row in chosen}),
            "topic_coverage": sorted({
                topic for row in chosen for topic in row["topic_tags"]}),
            "sources": sorted({row["source_paper"] for row in chosen}),
        })
    return plans


# ---------------------------------------------------------------------------
# formatting and text segmentation
# ---------------------------------------------------------------------------

JAVA_START_RE = re.compile(
    r"^(?:public|private|protected|abstract|final|static|class|interface|"
    r"extends|implements|enum|import|package|return|if|else|for|while|do|"
    r"switch|case|default|break|continue|try|catch|finally|throw|throws|new|"
    r"super|this|synchronized)\b")
JAVA_DECL_RE = re.compile(
    r"^(?:int|double|float|long|char|boolean|byte|short|String|void|"
    r"System\.out|System\.err)\b")
CONTROL_CALL_RE = re.compile(
    r"^(?:if|else\s+if|for|while|switch|catch|synchronized)\s*\(")
CODE_ASSIGN_RE = re.compile(
    r"^[A-Za-z_][\w\[\]\s,\.]*\s*(?:=|\+\+|--|\+=|-=|\*=)\s*.+;\s*$")
CODE_CALL_RE = re.compile(
    r"^[A-Za-z_][\w\.]*\s*\([^)]*\)\s*;\s*$")


def _strip_code_noise(line: str) -> str:
    return line.strip()


def _is_code_line(line: str) -> bool:
    stripped = _strip_code_noise(line)
    if not stripped:
        return False
    # Roman-numbered statements (I., II., III., IV.) are question prose,
    # never a Java code block.
    if re.match(r"^[IVX]+[.)]\s+", stripped):
        return False
    if stripped.startswith(("//", "/*", "*", "*/", "/**")):
        return True
    if stripped in {"{", "}", "};", ")", ");", "...", "...."}:
        return True
    if stripped.startswith(("} else", "} catch", "} finally", "} //")):
        return True
    brace_part = re.sub(r"\$[^$]*\$", "", stripped)
    if "{" in brace_part or "}" in brace_part:
        # Braces inside LaTeX/maths or prose bullets are not code.
        if (not re.search(r"\\[{}]", brace_part)
                and not re.match(r"^[-*•]\s", stripped)
                and not stripped.startswith(
                    ("The ", "A ", "An ", "If ", "For ", "This ", "Given "))):
            return True
    if JAVA_START_RE.match(stripped):
        if stripped.startswith(("class ", "interface ", "enum ", "import ",
                                "package ")):
            return True
        if stripped.startswith(("if", "for", "while", "switch", "else",
                                "try", "catch", "finally", "return", "throw",
                                "new ", "this.", "super.")):
            return True
        return True
    if JAVA_DECL_RE.match(stripped):
        # Allow prose like "String b = ..." or "int x;" but not "String
        # value is..." (no semicolon/brace/assignment).
        return bool(re.search(r"[;=\{\[]|\)", stripped))
    if CONTROL_CALL_RE.match(stripped):
        return True
    code_part = re.sub(r"//.*$", "", stripped).rstrip()
    if code_part.endswith(";") and (
            CODE_ASSIGN_RE.match(code_part) or CODE_CALL_RE.match(code_part)
            or re.match(r"^[A-Za-z_][\w\[\]<>]*\s+\w+\s*=.*;$", code_part)
            or re.search(r"[A-Za-z_]\w*\s*\([^)]*\)", code_part)
            or code_part.startswith("print")):
        return True
    if re.match(r"^[A-Za-z_]\w*\s*\([^)]*\)\s*;?\s*$", stripped) and (
            stripped.endswith(";") or "=" in stripped):
        return True
    return False


def _brace_delta(line: str) -> tuple[int, int]:
    opens = closes = 0
    in_string = False
    escaped = False
    in_char = False
    in_line_comment = False
    in_block_comment = False
    index = 0
    length = len(line)
    while index < length:
        char = line[index]
        nxt = line[index + 1] if index + 1 < length else ""
        if in_line_comment:
            break
        if in_block_comment:
            if char == "*" and nxt == "/":
                in_block_comment = False
                index += 2
                continue
            index += 1
            continue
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
            in_line_comment = True
            break
        if char == "/" and nxt == "*":
            in_block_comment = True
            index += 2
            continue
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


def format_java_code(lines: list[str]) -> list[str]:
    """Re-indent Java code with four-space indentation (deterministic)."""
    formatted: list[str] = []
    depth = 0
    for raw in lines:
        stripped = str(raw).strip()
        if not stripped:
            if formatted and formatted[-1] != "":
                formatted.append("")
            continue
        opens, closes = _brace_delta(stripped)
        leading_closes = len(re.match(r"^}+", stripped).group(0)) if (
            re.match(r"^}+", stripped)) else 0
        indent_depth = max(0, depth - min(leading_closes, depth))
        # Lines like `} else {` close then reopen; indent at one level less.
        if stripped.startswith("}") and opens and indent_depth == max(
                0, depth - 1):
            indent_depth = max(0, depth - 1)
        formatted_line = "    " * indent_depth + stripped
        formatted.append(formatted_line)
        depth = max(0, depth + opens - closes)
    while formatted and not formatted[-1]:
        formatted.pop()
    return formatted or [""]


def _token_style(ttype) -> tuple[str, bool]:
    if ttype in Comment:
        return CODE_PALETTE["comment"], True
    if ttype in String:
        return CODE_PALETTE["string"], False
    if ttype in Number:
        return CODE_PALETTE["number"], False
    if ttype in Keyword.Type:
        return CODE_PALETTE["type"], False
    if ttype in Keyword.Declaration:
        return CODE_PALETTE["keyword"], False
    if ttype in Keyword.Constant:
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


def _highlight_java_lines(lines: list[str]) -> list[list[tuple[str, str, bool]]]:
    source = "\n".join(lines)
    tokens = list(lex(source, JavaLexer()))
    result: list[list[tuple[str, str, bool]]] = [[]]
    for ttype, value in tokens:
        color, italic = _token_style(ttype)
        pieces = str(value).split("\n")
        for index, piece in enumerate(pieces):
            if index > 0:
                result.append([])
            if piece:
                result[-1].append((piece, color, italic))
    # Pad to the number of source lines.
    while len(result) < len(lines):
        result.append([])
    return result[:len(lines)]


INPUT_OUTPUT_MARKER_RE = re.compile(
    r"(?:input|output|sample\s+output|expected\s+output|console)\s*(?:is|are)?\s*:?\s*$",
    re.I)
CLI_PROMPT_RE = re.compile(r"^\s*(?:>|\$|C:\\[^>]*>|javac?\s+\S|java\s+\S)")


def _is_list_line(line: str) -> bool:
    stripped = line.strip()
    return bool(re.match(r"^(?:[-*•]\s|\-|[IVX]+[.)]\s+)", stripped))


def _collect_code_block(lines: list[str], start: int) -> tuple[list[str], int]:
    """Collect a consecutive Java code block starting at ``start``."""
    block = [lines[start]]
    index = start + 1
    while index < len(lines):
        line = lines[index]
        stripped = line.strip()
        if not stripped:
            # Include a blank line only when more code follows immediately.
            look = index + 1
            while look < len(lines) and not lines[look].strip():
                look += 1
            if look < len(lines) and _is_code_line(lines[look]):
                block.append("")
                index += 1
                continue
            break
        if _is_code_line(line):
            block.append(line)
            index += 1
            continue
        # A line inside an open block that is plain punctuation or prose
        # comment is kept when braces are still open.
        opens = closes = 0
        for item in block:
            o, c = _brace_delta(item)
            opens += o
            closes += c
        if opens - closes > 0 and not re.match(
                r"^(?:[IVX]+[.)]|[a-fA-F]\)|[ivx]+\)|\d+\.|\(|\bWrite\b|\bAssume\b)",
                stripped):
            block.append(line)
            index += 1
            continue
        break
    return block, index


def _segments_for_text(text: str) -> list[tuple[str, str]]:
    """Split text into prose, java code and CLI output segments."""
    raw = str(text or "").replace("\r", "\n")
    lines = raw.splitlines()
    segments: list[tuple[str, str]] = []
    prose_buffer: list[str] = []
    index = 0

    def flush_prose() -> None:
        nonlocal prose_buffer
        if prose_buffer:
            joined = " ".join(part.strip() for part in prose_buffer
                              if part.strip())
            joined = re.sub(r"\s+", " ", joined).strip()
            if joined:
                segments.append(("prose", joined))
            prose_buffer = []

    while index < len(lines):
        line = lines[index]
        stripped = line.strip()
        if not stripped:
            flush_prose()
            index += 1
            continue
        if stripped == "$$":
            flush_prose()
            block = []
            index += 1
            while index < len(lines) and lines[index].strip() != "$$":
                block.append(lines[index].strip())
                index += 1
            if index < len(lines):
                index += 1
            latex = " ".join(block).strip()
            if latex:
                segments.append(("math", latex))
            continue
        notepad_match = re.match(r"^(.+?)\s+-\s+Notepad\s*$", stripped,
                                 re.I)
        if (notepad_match and index + 1 < len(lines)
                and lines[index + 1].strip().startswith(
                    "File Edit Format View Help")):
            flush_prose()
            title = stripped
            index += 2
            content = []
            while index < len(lines):
                candidate = lines[index]
                cstrip = candidate.strip()
                if not cstrip:
                    break
                if re.match(r"^Ln\s+\d+,\s*Col\s+\d+", cstrip, re.I):
                    index += 1
                    break
                if re.match(r"^(?:As a|Write a|Assuming|Based|The |a\)|b\)|"
                            r"\(|[-•]|\\-)", cstrip):
                    break
                if ";" not in cstrip and "," not in cstrip:
                    break
                content.append(candidate.rstrip())
                index += 1
            if content:
                segments.append(
                    ("notepad", title + "\n" + "\n".join(content)))
            continue
        if CLI_PROMPT_RE.match(line):
            flush_prose()
            cli = [line.rstrip()]
            index += 1
            while index < len(lines) and CLI_PROMPT_RE.match(lines[index]):
                cli.append(lines[index].rstrip())
                index += 1
            segments.append(("cli", "\n".join(cli)))
            continue
        if INPUT_OUTPUT_MARKER_RE.search(stripped):
            flush_prose()
            marker = stripped
            index += 1
            collected = []
            while index < len(lines):
                candidate = lines[index]
                cstrip = candidate.strip()
                if not cstrip:
                    break
                if INPUT_OUTPUT_MARKER_RE.search(cstrip):
                    break
                if _is_code_line(candidate):
                    break
                if re.match(r"^(?:[a-fA-F]\)|[ivx]+\)|\d+\.\s+\w)", cstrip):
                    break
                if len(cstrip) > 140:
                    break
                collected.append(candidate.rstrip())
                index += 1
                if len(collected) >= 4:
                    break
            if collected:
                segments.append(("prose", marker))
                segments.append(("cli", "\n".join(collected)))
                continue
            segments.append(("prose", marker))
            continue
        # Detect a Java code block.
        if _is_code_line(line):
            lookahead = index + 1
            while lookahead < len(lines) and (
                    not lines[lookahead].strip()
                    or _is_code_line(lines[lookahead])):
                lookahead += 1
            code_lines = [lines[j] for j in range(index, lookahead)
                          if lines[j].strip()]
            strong = bool(re.search(r"[{};]", stripped))
            if len(code_lines) >= 2 or strong:
                flush_prose()
                block, index = _collect_code_block(lines, index)
                cleaned = [item.rstrip() for item in block]
                while cleaned and not cleaned[-1].strip():
                    cleaned.pop()
                if cleaned:
                    segments.append(("code", "\n".join(cleaned)))
                continue
        if _is_list_line(stripped):
            flush_prose()
            segments.append(("prose", stripped))
            index += 1
            continue
        prose_buffer.append(line)
        index += 1
    flush_prose()
    return segments


# ---------------------------------------------------------------------------
# DOCX formatting helpers
# ---------------------------------------------------------------------------

def _set_cell_shading(element_pr, fill: str) -> None:
    shading = OxmlElement("w:shd")
    shading.set(qn("w:val"), "clear")
    shading.set(qn("w:color"), "auto")
    shading.set(qn("w:fill"), fill)
    element_pr.append(shading)


def _set_paragraph_box(paragraph, *, fill: str, border: str,
                       left_indent: float = 0.35,
                       right_indent: float = 0.05) -> None:
    pf = paragraph.paragraph_format
    pf.left_indent = Inches(left_indent)
    pf.right_indent = Inches(right_indent)
    pf.space_before = Pt(0)
    pf.space_after = Pt(0)
    pf.line_spacing = LINE_SPACING
    p_pr = paragraph._p.get_or_add_pPr()
    _set_cell_shading(p_pr, fill)
    borders = OxmlElement("w:pBdr")
    for edge, sz in (("left", 18), ("right", 6), ("top", 4), ("bottom", 4)):
        el = OxmlElement(f"w:{edge}")
        el.set(qn("w:val"), "single")
        el.set(qn("w:sz"), str(sz))
        el.set(qn("w:space"), "4")
        el.set(qn("w:color"), border)
        borders.append(el)
    p_pr.append(borders)


def _add_code_block(doc, lines: list[str], *, language: str = "java",
                    style: str = "code", caption: str = "",
                    size: float = 8.5) -> dict:
    """Render a shaded code block. Returns formatting statistics."""
    stats = {"blocks": 1, "lines": 0, "syntax_runs": 0}
    if not lines:
        return stats
    if style == "code" and language == "java":
        formatted = format_java_code(lines)
        highlighted = _highlight_java_lines(formatted)
        for index, line in enumerate(formatted):
            paragraph = doc.add_paragraph()
            _set_paragraph_box(paragraph, fill=CODE_BG, border=CODE_BORDER)
            runs = highlighted[index] if index < len(highlighted) else []
            if not runs:
                run = paragraph.add_run(" ")
                run.font.name = CODE_FONT
                run.font.size = Pt(size)
                run.font.color.rgb = docx.shared.RGBColor.from_string("000000")
            else:
                for text, color, italic in runs:
                    run = paragraph.add_run(text)
                    run.font.name = CODE_FONT
                    run.font.size = Pt(size)
                    run.font.color.rgb = docx.shared.RGBColor.from_string(color)
                    run.italic = italic
                    stats["syntax_runs"] += 1
            paragraph.paragraph_format.keep_together = True
            stats["lines"] += 1
    else:
        for line in lines:
            paragraph = doc.add_paragraph()
            _set_paragraph_box(paragraph, fill=CLI_BG, border=CODE_BORDER)
            text = str(line).expandtabs(4)
            prompt = bool(CLI_PROMPT_RE.match(text))
            run = paragraph.add_run(text if text else " ")
            run.font.name = CODE_FONT
            run.font.size = Pt(size)
            run.font.color.rgb = docx.shared.RGBColor.from_string(
                CLI_PROMPT if prompt else CLI_FG)
            paragraph.paragraph_format.keep_together = True
            stats["lines"] += 1
    if caption:
        cap = doc.add_paragraph()
        cap.paragraph_format.left_indent = Inches(0.35)
        cap.paragraph_format.space_before = Pt(1)
        cap.paragraph_format.space_after = Pt(5)
        cap.paragraph_format.line_spacing = LINE_SPACING
        cap.paragraph_format.keep_together = True
        run = cap.add_run(caption)
        _set_run_font(run, 8.3, italic=True)
    return stats


def _html_table_rows(raw_html: str) -> list[list[tuple[str, int]]]:
    rows: list[list[tuple[str, int]]] = []
    for table_html in re.findall(r"(?is)<table[^>]*>.*?</table>", raw_html):
        for row_html in re.findall(r"(?is)<tr[^>]*>(.*?)</tr>", table_html):
            cells: list[tuple[str, int]] = []
            for match in re.finditer(
                    r"(?is)<t[dh]([^>]*)>(.*?)</t[dh]>", row_html):
                attrs, body = match.group(1), match.group(2)
                span_match = re.search(r'colspan\s*=\s*["\']?(\d+)', attrs,
                                       flags=re.I)
                span = max(1, int(span_match.group(1))) if span_match else 1
                body = re.sub(r"(?i)<br\s*/?>", "\n", body)
                body = re.sub(r"(?s)<[^>]+>", "", body)
                text = html.unescape(body).strip("\n")
                text = "\n".join(line.rstrip() for line in text.splitlines())
                cells.append((text, span))
            if cells:
                rows.append(cells)
    return rows


def _table_rows_from_asset(asset: dict) -> list[list[tuple[str, int]]]:
    native = asset.get("native_table") or {}
    raw_rows = native.get("rows") or []
    rows: list[list[tuple[str, int]]] = []
    if raw_rows:
        for row in raw_rows:
            cells = []
            for cell in row.get("cells") or []:
                text = str(cell.get("text") or "")
                text = text.replace("\r\n", "\n").replace("\r", "\n")
                cells.append((text, max(1, int(cell.get("colspan") or 1))))
            if cells:
                rows.append(cells)
    if rows:
        return rows
    name = asset.get("owner_recreation_html")
    if name:
        path = (text_assets.BANK / "review" / "owner_recreations" /
                Path(str(name)).name)
        if path.is_file():
            return _html_table_rows(
                path.read_text(encoding="utf-8", errors="replace"))
    return []


def _add_native_table_asset(doc, asset: dict, caption: str) -> bool:
    """Recreate an approved extracted table as a native Word table."""
    rows = _table_rows_from_asset(asset)
    if not rows:
        return False
    columns = max(sum(span for _text, span in row) for row in rows)
    if columns < 1:
        return False
    table = doc.add_table(rows=len(rows), cols=columns)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    _autofit_table_window(table)
    _set_table_borders(table)
    margins = OxmlElement("w:tblCellMar")
    for edge, width in (("top", 30), ("bottom", 30),
                        ("left", 70), ("right", 70)):
        element = OxmlElement(f"w:{edge}")
        element.set(qn("w:w"), str(width))
        element.set(qn("w:type"), "dxa")
        margins.append(element)
    table._tbl.tblPr.append(margins)
    section = doc.sections[-1]
    total_cm = (section.page_width - section.left_margin
                - section.right_margin) / 360000
    font_size = 8.4 if columns <= 4 else 7.4
    for r_index, row in enumerate(rows):
        col = 0
        for text, span in row:
            if col >= columns:
                break
            cell = table.cell(r_index, col)
            if span > 1 and col + span - 1 < columns:
                cell = cell.merge(table.cell(r_index, col + span - 1))
            cell.width = Cm(total_cm * span / columns)
            lines = str(text).splitlines() or [""]
            while len(cell.paragraphs) < len(lines):
                cell.add_paragraph()
            for p_index, line in enumerate(lines):
                paragraph = cell.paragraphs[p_index]
                paragraph.alignment = (WD_ALIGN_PARAGRAPH.CENTER
                                       if r_index == 0
                                       else WD_ALIGN_PARAGRAPH.LEFT)
                pf = paragraph.paragraph_format
                pf.space_before = Pt(0)
                pf.space_after = Pt(0)
                pf.line_spacing = LINE_SPACING
                pf.keep_together = True
                run = paragraph.add_run(line if line.strip() else " ")
                _set_run_font(run, font_size, bold=(r_index == 0))
            if r_index == 0:
                _set_cell_shading(cell._tc.get_or_add_tcPr(), "D9E2F3")
            col += span
        tr_pr = table.rows[r_index]._tr.get_or_add_trPr()
        tr_pr.append(OxmlElement("w:cantSplit"))
        if r_index == 0:
            repeat = OxmlElement("w:tblHeader")
            repeat.set(qn("w:val"), "true")
            tr_pr.append(repeat)
    # Guarantee 1.5 spacing even in merged/empty cell paragraphs.
    for row in table.rows:
        for cell in row.cells:
            for paragraph in cell.paragraphs:
                paragraph.paragraph_format.line_spacing = LINE_SPACING
                paragraph.paragraph_format.space_before = Pt(0)
                paragraph.paragraph_format.space_after = Pt(0)
    if len(rows) <= 15:
        for row in table.rows[:-1]:
            for cell in row.cells:
                for paragraph in cell.paragraphs:
                    paragraph.paragraph_format.keep_with_next = True
    if caption:
        cap = doc.add_paragraph()
        cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
        cap.paragraph_format.space_before = Pt(2)
        cap.paragraph_format.space_after = Pt(5)
        cap.paragraph_format.line_spacing = LINE_SPACING
        cap.paragraph_format.keep_together = True
        run = cap.add_run(caption)
        _set_run_font(run, 8.3, italic=True)
    return True


def _notepad_title(asset: dict, info: dict) -> str:
    blob = " ".join(str(x or "") for x in (
        asset.get("label"), asset.get("caption"),
        info.get("caption"), info.get("new")))
    names = re.findall(r"[A-Za-z0-9_\-]+\.txt", blob)
    title = ""
    name = asset.get("owner_recreation_html")
    if name:
        path = (text_assets.BANK / "review" / "owner_recreations" /
                Path(str(name)).name)
        if path.is_file():
            raw = path.read_text(encoding="utf-8", errors="replace")
            match = re.search(r"(?is)<title[^>]*>(.*?)</title>", raw)
            if match:
                title = " ".join(html.unescape(match.group(1)).split())
            if not names:
                names = re.findall(r"[A-Za-z0-9_\-]+\.txt", title)
    if names:
        return f"{names[0]} - Notepad"
    if title:
        return title if "notepad" in title.lower() else f"{title} - Notepad"
    base = str(asset.get("label") or "File").strip()
    return base if "notepad" in base.lower() else f"{base} - Notepad"


def _add_notepad_window(doc, title: str, lines: list[str], *,
                        caption: str = "") -> dict:
    """Render a .txt sample in a Notepad-window style (not console block)."""
    stats = {"lines": 0}
    if not lines:
        return stats
    title = str(title or "File - Notepad")
    if "notepad" not in title.lower():
        title = f"{title} - Notepad"
    table = doc.add_table(rows=4, cols=1)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    _autofit_table_window(table)
    tbl_pr = table._tbl.tblPr
    borders = OxmlElement("w:tblBorders")
    for edge in ("top", "left", "bottom", "right"):
        el = OxmlElement(f"w:{edge}")
        el.set(qn("w:val"), "single")
        el.set(qn("w:sz"), "12")
        el.set(qn("w:space"), "0")
        el.set(qn("w:color"), "000000")
        borders.append(el)
    inside = OxmlElement("w:insideH")
    inside.set(qn("w:val"), "single")
    inside.set(qn("w:sz"), "4")
    inside.set(qn("w:space"), "0")
    inside.set(qn("w:color"), "D7D7D7")
    borders.append(inside)
    tbl_pr.append(borders)
    margins = OxmlElement("w:tblCellMar")
    for edge, width in (("top", 20), ("bottom", 20),
                        ("left", 80), ("right", 80)):
        element = OxmlElement(f"w:{edge}")
        element.set(qn("w:w"), str(width))
        element.set(qn("w:type"), "dxa")
        margins.append(element)
    tbl_pr.append(margins)
    # Title bar
    title_cell = table.cell(0, 0)
    p = title_cell.paragraphs[0]
    p.paragraph_format.tab_stops.add_tab_stop(
        Cm(15.5), WD_TAB_ALIGNMENT.RIGHT)
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(0)
    p.paragraph_format.line_spacing = LINE_SPACING
    run = p.add_run(title)
    _set_run_font(run, 8.6, bold=True)
    run = p.add_run("\t—   □   ✕")
    _set_run_font(run, 8.6)
    # Menu bar
    menu_cell = table.cell(1, 0)
    p = menu_cell.paragraphs[0]
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(0)
    p.paragraph_format.line_spacing = LINE_SPACING
    run = p.add_run("File      Edit      Format      View      Help")
    _set_run_font(run, 8.4)
    # Editor content
    editor_cell = table.cell(2, 0)
    while len(editor_cell.paragraphs) < len(lines):
        editor_cell.add_paragraph()
    for index, line in enumerate(lines):
        p = editor_cell.paragraphs[index]
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(0)
        p.paragraph_format.line_spacing = LINE_SPACING
        p.paragraph_format.keep_together = True
        text = str(line).expandtabs(4)
        run = p.add_run(text if text else " ")
        run.font.name = CODE_FONT
        run.font.size = Pt(8.8)
        run.font.color.rgb = docx.shared.RGBColor.from_string("000000")
        stats["lines"] += 1
    # Status bar
    status_cell = table.cell(3, 0)
    _set_cell_shading(status_cell._tc.get_or_add_tcPr(), "F0F0F0")
    p = status_cell.paragraphs[0]
    p.paragraph_format.tab_stops.add_tab_stop(
        Cm(15.5), WD_TAB_ALIGNMENT.RIGHT)
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(0)
    p.paragraph_format.line_spacing = LINE_SPACING
    run = p.add_run("Ln 1, Col 1")
    _set_run_font(run, 7.5)
    run = p.add_run("\t100%    Windows (CRLF)    UTF-8")
    _set_run_font(run, 7.5)
    for r_index, row in enumerate(table.rows):
        tr_pr = row._tr.get_or_add_trPr()
        tr_pr.append(OxmlElement("w:cantSplit"))
        for cell in row.cells:
            for paragraph in cell.paragraphs:
                paragraph.paragraph_format.line_spacing = LINE_SPACING
                paragraph.paragraph_format.space_before = Pt(0)
                paragraph.paragraph_format.space_after = Pt(0)
                if r_index < 2:
                    paragraph.paragraph_format.keep_with_next = True
    if caption:
        cap = doc.add_paragraph()
        cap.paragraph_format.left_indent = Cm(0.15)
        cap.paragraph_format.space_before = Pt(2)
        cap.paragraph_format.space_after = Pt(6)
        cap.paragraph_format.line_spacing = LINE_SPACING
        cap.paragraph_format.keep_together = True
        run = cap.add_run(caption)
        _set_run_font(run, 8.3, italic=True)
    return stats


def _add_image_asset(doc, asset: dict, caption: str,
                     *, max_width_cm: float = 15.2,
                     max_height_cm: float = 17.5) -> bool:
    path = Path(str(asset.get("path") or ""))
    if not path.is_file():
        return False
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
    p.paragraph_format.space_before = Pt(4)
    p.paragraph_format.space_after = Pt(1)
    p.paragraph_format.line_spacing = LINE_SPACING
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
        cap.paragraph_format.space_after = Pt(5)
        cap.paragraph_format.line_spacing = LINE_SPACING
        cap.paragraph_format.keep_together = True
        run = cap.add_run(caption)
        _set_run_font(run, 8.3, italic=True)
    return True


def _marks(doc, marks, *, size: float = 9.5) -> None:
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(1)
    p.paragraph_format.line_spacing = LINE_SPACING
    p.paragraph_format.keep_together = True
    run = p.add_run(f"({_fmt_marks(marks)} marks)")
    _set_run_font(run, size, italic=True)


def _rewrite_references(text: str, mapping: dict[str, str]) -> str:
    pattern = re.compile(r"\b(Figure|Table)\s+(\d+(?:\.\d+)?)\b", re.I)

    def replace(match):
        old = f"{match.group(1).title()} {match.group(2)}"
        if old in mapping:
            return mapping[old]
        # Fall back to integer key for labels such as "Table 1.0" mapped
        # from "Table 1" if a source omitted the family suffix.
        int_old = f"{match.group(1).title()} {int(float(match.group(2)))}"
        return mapping.get(int_old, match.group(0))
    return pattern.sub(replace, str(text or ""))


# ---------------------------------------------------------------------------
# per-question asset renderer
# ---------------------------------------------------------------------------

SPECIAL_2019_JUN_Q4 = "CSC435-2019-JUN-Q4"


def _strip_inline_samples(text: str, question: dict) -> str:
    """Remove inline raw Notepad/.txt samples duplicated by an approved asset.

    Some bank stems/parts already contain the raw Notepad text that an
    approved .txt asset renders as a code block (for example
    2025-FEB-Q3 and 2023-FEB-Q3).  When at least two asset lines appear
    verbatim in the question text, drop the inline sample lines and Notepad
    chrome so the code block is shown once.
    """
    raw = str(text or "")
    if not raw or not question.get("_assets"):
        return raw
    sample_lines: set[str] = set()
    for asset in question.get("_assets") or []:
        if not text_assets.is_text_block_asset(asset):
            continue
        for line in text_assets.extract_text_lines(asset) or []:
            cleaned = line.strip()
            if len(cleaned) >= 12:
                sample_lines.add(cleaned)
    if not sample_lines:
        return raw

    def canon(value: str) -> str:
        return re.sub(r"\s+", "", str(value or "")).lower()

    sample_canon = {canon(line) for line in sample_lines}
    raw_lines = raw.splitlines()
    matched = sum(1 for line in raw_lines
                  if canon(line) in sample_canon and len(canon(line)) >= 8)
    if matched < 2:
        return raw
    kept = []
    removed_any = False
    for line in raw_lines:
        stripped = line.strip()
        drop = (canon(stripped) in sample_canon
                and len(canon(stripped)) >= 8) or bool(re.search(
                    r"- Notepad$|^File Edit Format View Help$|^● ● ● ",
                    stripped))
        if drop:
            removed_any = True
            continue
        if removed_any and kept and line.strip():
            kept.append("")
            removed_any = False
        kept.append(line)
    return "\n".join(kept)


class AssetRenderer:
    def __init__(self, doc, question: dict, slot: dict, cache: Path):
        self.doc = doc
        self.question = question
        self.slot = slot
        self.cache = cache
        self.qid = str(question["id"])
        self.assets = {a["id"]: a for a in question.get("_assets") or []}
        self.labels = slot.get("asset_labels") or {}
        self.rendered: set[str] = set()
        self.order = [a["id"] for a in question.get("_assets") or []
                      if a["id"] in self.assets]
        self.stats = {
            "code_blocks": 0,
            "code_lines": 0,
            "syntax_runs": 0,
            "cli_blocks": 0,
            "cli_lines": 0,
            "text_assets_notepad": 0,
            "text_asset_lines": 0,
            "inline_notepad_blocks": 0,
            "inline_notepad_lines": 0,
            "tables_recreated": 0,
            "images": 0,
            "placeholders": 0,
            "reference_insertions": 0,
        }
        all_text = "\n".join(
            [str(question.get("stem") or ""),
             str(question.get("native_text") or "")] + [
                str(part.get("text") or "") for part in
                question.get("parts") or []] + [
                str(sp.get("text") or "") for part in
                question.get("parts") or []
                for sp in part.get("subparts") or []])
        self.no_placeholder: set[str] = set()
        for aid in self.order:
            info = self.labels.get(aid) or {}
            old = info.get("old") or str(
                (self.assets.get(aid) or {}).get("label") or "")
            if f"[{old}]" not in all_text:
                self.no_placeholder.add(aid)
        # Queues keyed by new label (and custom old label, which equals new).
        self.queues: dict[str, deque] = defaultdict(deque)
        self.label_to_aid: dict[str, str] = {}
        for aid in self.order:
            info = self.labels.get(aid) or {}
            new = str(info.get("new") or "")
            old = str(info.get("old") or "")
            key = new.lower()
            self.queues[key].append(aid)
            self.label_to_aid[key] = aid
            if old.lower() != key:
                self.label_to_aid.setdefault(old.lower(), aid)
        self._new_to_aid = {
            (str(info.get("new") or "")).lower(): aid
            for aid, info in self.labels.items()}
        self._number_map: dict[str, str] = {}
        for aid, info in self.labels.items():
            old = str(info.get("old") or "")
            new = str(info.get("new") or "")
            if _numeric_label(old) and old.lower() != new.lower():
                self._number_map[old] = new
        self._special_t1_done = False

    def rewrite(self, raw: str) -> str:
        text = str(raw or "")
        if self.qid == SPECIAL_2019_JUN_Q4:
            info = self.labels
            t1 = next((aid for aid in info if aid.endswith("-T1")), "")
            t2 = next((aid for aid in info if aid.endswith("-T2")), "")
            t3 = next((aid for aid in info if aid.endswith("-T3")), "")
            n1 = str((info.get(t1) or {}).get("new") or "Table 1")
            n2 = str((info.get(t2) or {}).get("new") or "Table 2")
            n3 = str((info.get(t3) or {}).get("new") or "Table 3")
            # The first [Table 1] placeholder is the class table; all later
            # "Table 1" references refer to the television advertisement
            # table, and "Table 2" refers to the social-media table.
            first = (text.find("[Table 1]")
                     if not self._special_t1_done else -1)
            if first != -1:
                text = (text[:first] + "[__CSC435_T1__]" +
                        text[first + len("[Table 1]"):])
                self._special_t1_done = True
            text = _rewrite_references(
                text, {"Table 1": n2, "Table 2": n3})
            text = text.replace("[__CSC435_T1__]", f"[{n1}]")
            return text
        return _rewrite_references(text, self._number_map)

    def _lookup_placeholder(self, label: str) -> str | None:
        key = label.strip().lower()
        if key in self.queues and self.queues[key]:
            return self.queues[key].popleft()
        aid = self._new_to_aid.get(key) or self.label_to_aid.get(key)
        if aid and aid not in self.rendered:
            return aid
        return None

    def _asset_new_label(self, aid: str) -> str:
        info = self.labels.get(aid) or {}
        return str(info.get("new") or "")

    def _insert_referenced(self, text: str) -> None:
        """Insert a no-placeholder asset after the paragraph referencing it."""
        for aid in self.order:
            if aid in self.rendered or aid not in self.no_placeholder:
                continue
            new = self._asset_new_label(aid)
            if not _numeric_label(new):
                continue
            pattern = rf"\b{re.escape(new)}\b"
            if re.search(pattern, text, flags=re.I):
                self.render_asset(aid, reference=True)

    def _render_literal(self, text: str, *, prefix: str = "",
                        size: float = 10.5, base_indent: float = 0.0,
                        hanging: float = 0.0) -> bool:
        """Render a non-placeholder chunk; returns True if prefix used."""
        segments = _segments_for_text(text)
        prefix_used = False
        for kind, payload in segments:
            if kind == "prose":
                p = self.doc.add_paragraph()
                pf = p.paragraph_format
                pf.left_indent = Inches(base_indent)
                if prefix and not prefix_used:
                    pf.first_line_indent = Inches(-hanging) if hanging else 0
                    pf.space_before = Pt(3)
                    run = p.add_run(prefix)
                    _set_run_font(run, size, bold=True)
                    run = p.add_run("\t")
                    _set_run_font(run, size)
                    prefix_used = True
                else:
                    pf.space_before = Pt(0)
                pf.space_after = Pt(1)
                pf.line_spacing = LINE_SPACING
                pf.keep_together = True
                _rich_text(p, payload, self.cache, self.qid, size=size)
                self._insert_referenced(payload)
            elif kind == "code":
                lines = payload.splitlines()
                stats = _add_code_block(self.doc, lines, language="java",
                                        style="code")
                if not prefix_used and prefix:
                    # Place label as its own small paragraph before the block.
                    p = self.doc.add_paragraph()
                    p.paragraph_format.left_indent = Inches(base_indent)
                    p.paragraph_format.space_before = Pt(3)
                    p.paragraph_format.space_after = Pt(0)
                    p.paragraph_format.line_spacing = LINE_SPACING
                    p.paragraph_format.keep_with_next = True
                    run = p.add_run(prefix)
                    _set_run_font(run, size, bold=True)
                    prefix_used = True
                self.stats["code_blocks"] += stats["blocks"]
                self.stats["code_lines"] += stats["lines"]
                self.stats["syntax_runs"] += stats["syntax_runs"]
            elif kind == "notepad":
                title, _sep, body = payload.partition("\n")
                if not prefix_used and prefix:
                    p = self.doc.add_paragraph()
                    p.paragraph_format.left_indent = Inches(base_indent)
                    p.paragraph_format.space_before = Pt(3)
                    p.paragraph_format.space_after = Pt(0)
                    p.paragraph_format.line_spacing = LINE_SPACING
                    p.paragraph_format.keep_with_next = True
                    run = p.add_run(prefix)
                    _set_run_font(run, size, bold=True)
                    prefix_used = True
                stats = _add_notepad_window(
                    self.doc, title, body.splitlines())
                self.stats["inline_notepad_blocks"] += 1
                self.stats["inline_notepad_lines"] += stats["lines"]
            elif kind == "cli":
                lines = payload.splitlines()
                stats = _add_code_block(self.doc, lines, language="text",
                                        style="cli")
                if not prefix_used and prefix:
                    p = self.doc.add_paragraph()
                    p.paragraph_format.left_indent = Inches(base_indent)
                    p.paragraph_format.space_before = Pt(3)
                    p.paragraph_format.space_after = Pt(0)
                    p.paragraph_format.line_spacing = LINE_SPACING
                    p.paragraph_format.keep_with_next = True
                    run = p.add_run(prefix)
                    _set_run_font(run, size, bold=True)
                    prefix_used = True
                self.stats["cli_blocks"] += stats["blocks"]
                self.stats["cli_lines"] += stats["lines"]
            elif kind == "math":
                p = self.doc.add_paragraph()
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                p.paragraph_format.left_indent = Inches(base_indent)
                p.paragraph_format.space_before = Pt(2)
                p.paragraph_format.space_after = Pt(2)
                p.paragraph_format.line_spacing = LINE_SPACING
                p.paragraph_format.keep_together = True
                plain = _plain_math(payload)
                _add_rich_text(p, f"${payload}$", self.cache, self.qid,
                               size=size)
                # Keep a readable fallback if OMML rendering fails.
                if not plain:
                    run = p.add_run(payload)
                    _set_run_font(run, size)
        return prefix_used

    def render_text(self, raw: str, *, prefix: str = "",
                    size: float = 10.5, base_indent: float = 0.0,
                    hanging: float = 0.0) -> None:
        text = self.rewrite(clean_text(
            _strip_inline_samples(str(raw or ""), self.question)))
        labels = set()
        for aid in self.order:
            info = self.labels.get(aid) or {}
            for key in ("new", "old"):
                value = str(info.get(key) or "").strip()
                if value:
                    labels.add(value)
        if not labels:
            self._render_literal(text, prefix=prefix, size=size,
                                 base_indent=base_indent, hanging=hanging)
            return
        alternation = "|".join(
            re.escape(label) for label in sorted(labels, key=len,
                                                 reverse=True))
        placeholder_re = re.compile(rf"\[({alternation})\]", re.I)
        prefix_pending = prefix
        position = 0
        cursor = 0
        while True:
            match = placeholder_re.search(text, cursor)
            if not match:
                tail = text[position:]
                if tail:
                    used = self._render_literal(
                        tail, prefix=prefix_pending, size=size,
                        base_indent=base_indent, hanging=hanging)
                    if used:
                        prefix_pending = ""
                break
            chunk = text[position:match.start()]
            if chunk:
                used = self._render_literal(
                    chunk, prefix=prefix_pending, size=size,
                    base_indent=base_indent, hanging=hanging)
                if used:
                    prefix_pending = ""
            label = match.group(1)
            position = cursor = match.end()
            aid = self._lookup_placeholder(label)
            if aid is not None:
                if prefix_pending:
                    p = self.doc.add_paragraph()
                    p.paragraph_format.left_indent = Inches(base_indent)
                    p.paragraph_format.space_before = Pt(3)
                    p.paragraph_format.space_after = Pt(0)
                    p.paragraph_format.line_spacing = LINE_SPACING
                    p.paragraph_format.keep_with_next = True
                    run = p.add_run(prefix_pending)
                    _set_run_font(run, size, bold=True)
                    prefix_pending = ""
                self.stats["placeholders"] += 1
                self.render_asset(aid)
            else:
                # A known label already consumed; leave the literal text as-is.
                used = self._render_literal(
                    match.group(0), prefix=prefix_pending, size=size,
                    base_indent=base_indent, hanging=hanging)
                if used:
                    prefix_pending = ""

    def render_asset(self, aid: str, *, reference: bool = False) -> None:
        if aid in self.rendered:
            return
        asset = self.assets.get(aid)
        if asset is None:
            return
        self.rendered.add(aid)
        info = self.labels.get(aid) or {}
        caption = str(info.get("caption") or "")
        lines = (text_assets.extract_text_lines(asset)
                 if text_assets.is_text_block_asset(asset) else None)
        if lines:
            stats = _add_notepad_window(
                self.doc, _notepad_title(asset, info), lines,
                caption=caption)
            self.stats["text_assets_notepad"] += 1
            self.stats["text_asset_lines"] += stats["lines"]
        elif (asset.get("kind") == "table"
              and _add_native_table_asset(self.doc, asset, caption)):
            self.stats["tables_recreated"] += 1
        else:
            if _add_image_asset(self.doc, asset, caption):
                self.stats["images"] += 1
        if reference:
            self.stats["reference_insertions"] += 1

    def finish(self) -> None:
        for aid in self.order:
            if aid not in self.rendered:
                self.render_asset(aid)


# ---------------------------------------------------------------------------
# paper rendering
# ---------------------------------------------------------------------------

def _find_options(text: str) -> tuple[str, dict[str, str]]:
    """Return (stem, {A: text, ...}) for an objective question."""
    raw = clean_text(text)
    raw = re.sub(r"^\s*\d+\.\s*", "", raw, count=1)
    lines = raw.splitlines()
    # Try line-based options first (A. / A) / a)).
    matches = []
    for index, line in enumerate(lines):
        match = re.match(r"^\s*([A-Da-d])\s*[.)]\s*(.*)$", line)
        if match:
            matches.append((index, match))
    chosen = None
    if matches:
        by_letter: dict[str, tuple[int, re.Match]] = {}
        for index, match in matches:
            letter = match.group(1).upper()
            if letter not in by_letter:
                by_letter[letter] = (index, match)
        if all(letter in by_letter for letter in "ABCD"):
            indices = [by_letter[letter][0] for letter in "ABCD"]
            if indices == sorted(indices):
                chosen = by_letter
    if chosen:
        first_index = chosen["A"][0]
        stem = "\n".join(lines[:first_index]).strip()
        options: dict[str, str] = {}
        for letter in "ABCD":
            line_index, match = chosen[letter]
            text_parts = [match.group(2).strip()]
            next_index = ({"A": chosen["B"][0], "B": chosen["C"][0],
                           "C": chosen["D"][0], "D": len(lines)}[letter])
            if next_index > line_index + 1:
                continuation_lines = lines[line_index + 1:next_index]
                if letter == "D":
                    trimmed = []
                    for candidate in continuation_lines:
                        if re.match(
                                r"^(?:Questions?\s+number|Question\s+\d+|"
                                r"QUESTIONS?\s+\d+|.*\bbased on the "
                                r"following\b)",
                                candidate.strip(), re.I):
                            break
                        if re.match(r"^[A-Da-d]\s*[.)]\s+",
                                    candidate.strip()):
                            break
                        trimmed.append(candidate)
                    continuation_lines = trimmed
                continuation = "\n".join(continuation_lines).strip()
                if continuation:
                    text_parts.append(continuation)
            options[letter] = " ".join(text_parts).strip()
        return stem, options
    # Try inline options separated by whitespace: A. ... B. ... C. ... D. ...
    pattern = re.compile(r"(?<![A-Za-z0-9])([A-Da-d])\s*[.)]\s*")
    found = []
    for match in pattern.finditer(raw):
        letter = match.group(1).upper()
        if not found:
            if letter == "A":
                found.append(match)
        elif letter == chr(ord(found[-1].group(1).upper()) + 1):
            if letter <= "D":
                found.append(match)
        if len(found) == 4:
            break
    if len(found) == 4 and [m.group(1).upper() for m in found] == list("ABCD"):
        stem = raw[:found[0].start()].strip()
        options = {}
        for i, match in enumerate(found):
            end = found[i + 1].start() if i + 1 < len(found) else len(raw)
            options[match.group(1).upper()] = raw[match.end():end].strip()
        return stem, options
    return raw, {}


def _option_looks_code(text: str) -> bool:
    """Whether an option is an actual Java code fragment (not prose)."""
    value = str(text or "").strip()
    if not value:
        return False
    if "\n" in value:
        return bool(re.search(
            r"[{};]|^\s*(?:for|if|while|class|public|private|protected|"
            r"static|final|return|int|double|float|char|long|boolean|"
            r"String|void)\b", value, re.M))
    if ";" in value or "{" in value or "}" in value:
        return True
    if re.match(
            r"^(?:public|private|protected|class|interface|void|int|double|"
            r"float|char|long|boolean|String|System\.out|return|new|static)\b",
            value) and len(value.split()) > 1:
        return True
    return False


def _add_option(doc, letter: str, text: str, *, key: str,
                cache: Path, stats: dict) -> None:
    """Render a Part A option as plain text (no code block, no colour).

    Code fragments keep indentation formatting only; every option uses 1.5
    line spacing and a small gap after it.
    """
    raw_text = clean_text(text)
    if _option_looks_code(raw_text):
        lines = format_java_code(raw_text.splitlines())
        for line_index, line in enumerate(lines):
            p = doc.add_paragraph()
            pf = p.paragraph_format
            pf.left_indent = Inches(0.65 if line_index == 0 else 0.95)
            if line_index == 0:
                pf.first_line_indent = Inches(-0.3)
                run = p.add_run(f"{letter}.  ")
                _set_run_font(run, 10.5, bold=True)
            else:
                run = p.add_run("    ")
                _set_run_font(run, 10.5)
            run = p.add_run(line if line else " ")
            run.font.name = CODE_FONT
            run.font.size = Pt(9.2)
            run.font.color.rgb = docx.shared.RGBColor.from_string("000000")
            pf.space_before = Pt(0)
            pf.space_after = Pt(3 if line_index == len(lines) - 1 else 0)
            pf.line_spacing = LINE_SPACING
            pf.keep_together = True
        return
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.left_indent = Inches(0.65)
    pf.first_line_indent = Inches(-0.3)
    pf.space_before = Pt(0)
    pf.space_after = Pt(3)
    pf.line_spacing = LINE_SPACING
    pf.keep_together = True
    run = p.add_run(f"{letter}. ")
    _set_run_font(run, 10.5, bold=True)
    lines = raw_text.splitlines() or [raw_text]
    for index, line in enumerate(lines):
        if index:
            run = p.add_run()
            run.add_break()
        _rich_text(p, line, cache, f"{key}:{letter}", size=10.5)


def _add_objective_question(doc, question: dict, slot: dict, number: int,
                            cache: Path, renderer_stats: dict) -> None:
    renderer = AssetRenderer(doc, question, slot, cache)
    raw = question.get("native_text") or ""
    if not str(raw).strip() and question.get("parts"):
        raw = question["parts"][0].get("text") or ""
    stem, options = _find_options(raw)
    if stem:
        renderer.render_text(stem, prefix=f"{number}.", size=10.5,
                             base_indent=0.65, hanging=0.32)
    else:
        p = doc.add_paragraph()
        p.paragraph_format.line_spacing = LINE_SPACING
        run = p.add_run(f"{number}.")
        _set_run_font(run, 10.5, bold=True)
    for letter in "ABCD":
        text = options.get(letter)
        if text is None:
            continue
        _add_option(doc, letter, text, key=question["id"], cache=cache,
                    stats=renderer_stats)
    renderer.finish()
    for key, value in renderer.stats.items():
        renderer_stats[key] = renderer_stats.get(key, 0) + value


def _add_structured_question(doc, question: dict, slot: dict, number: int,
                             cache: Path, renderer_stats: dict) -> None:
    renderer = AssetRenderer(doc, question, slot, cache)
    heading = doc.add_paragraph()
    heading.paragraph_format.space_before = Pt(8)
    heading.paragraph_format.space_after = Pt(3)
    heading.paragraph_format.line_spacing = LINE_SPACING
    heading.paragraph_format.keep_with_next = True
    if number > 1:
        heading.paragraph_format.page_break_before = True
    run = heading.add_run(f"QUESTION {number}")
    _set_run_font(run, 11.5, bold=True)
    stem = clean_text(str(question.get("stem") or ""))
    if stem:
        renderer.render_text(stem, size=10.5)
    any_marks = False
    for part in question.get("parts") or []:
        label = str(part.get("label") or "")
        intro = clean_text(str(part.get("text") or ""))
        subparts = list(part.get("subparts") or [])
        if intro:
            renderer.render_text(
                intro, prefix=f"{label})" if label else "", size=10.5,
                base_indent=0.75, hanging=0.35)
        elif label:
            p = doc.add_paragraph()
            p.paragraph_format.left_indent = Inches(0.75)
            p.paragraph_format.space_before = Pt(3)
            p.paragraph_format.space_after = Pt(0)
            p.paragraph_format.line_spacing = LINE_SPACING
            p.paragraph_format.keep_with_next = True
            run = p.add_run(f"{label})")
            _set_run_font(run, 10.5, bold=True)
        printed_sub_marks = False
        for sub in subparts:
            sub_label = str(sub.get("label") or "")
            sub_text = clean_text(str(sub.get("text") or ""))
            renderer.render_text(
                sub_text, prefix=f"{sub_label})" if sub_label else "",
                size=10.5, base_indent=1.15, hanging=0.35)
            marks = _num(sub.get("marks") or 0)
            if float(marks) > 0:
                _marks(doc, marks)
                any_marks = True
                printed_sub_marks = True
        part_marks = _num(part.get("marks") or 0)
        if not subparts and float(part_marks) > 0:
            _marks(doc, part_marks)
            any_marks = True
        elif subparts and not printed_sub_marks and float(part_marks) > 0:
            _marks(doc, part_marks)
            any_marks = True
    if not any_marks:
        _marks(doc, question.get("marks") or 0)
    renderer.finish()
    for key, value in renderer.stats.items():
        renderer_stats[key] = renderer_stats.get(key, 0) + value


def _part_heading(doc, text: str, *, page_break: bool = True) -> None:
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(8)
    p.paragraph_format.space_after = Pt(6)
    p.paragraph_format.line_spacing = LINE_SPACING
    p.paragraph_format.keep_with_next = True
    if page_break:
        p.paragraph_format.page_break_before = True
    run = p.add_run(text)
    _set_run_font(run, 11.5, bold=True)


def _new_document(template: Path) -> docx.Document:
    document = docx.Document(str(template))
    if template == SCHEME_TEMPLATE:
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


def build_paper(plan: dict, out_dir: Path) -> tuple[Path, dict]:
    questions = _questions()
    target = out_dir / "paper.docx"
    document = _new_document(PAPER_TEMPLATE)
    stats = {
        "code_blocks": 0, "code_lines": 0, "syntax_runs": 0,
        "cli_blocks": 0, "cli_lines": 0, "text_assets_notepad": 0,
        "text_asset_lines": 0, "tables_recreated": 0, "images": 0,
        "placeholders": 0, "reference_insertions": 0,
    }
    _part_heading(document, f"PART A ({roles.PART_A_TOTAL} MARKS)",
                  page_break=True)
    part_a = [slot for slot in plan["slots"] if slot["part"] == "A"]
    part_b = [slot for slot in plan["slots"] if slot["part"] == "B"]
    for index, slot in enumerate(part_a, start=1):
        if index > 1:
            spacer = document.add_paragraph()
            spacer.paragraph_format.space_before = Pt(0)
            spacer.paragraph_format.space_after = Pt(0)
            spacer.paragraph_format.line_spacing = LINE_SPACING
        question = questions[slot["question_id"]]
        _add_objective_question(document, question, slot, index, CACHE, stats)
    _part_heading(document, "PART B (60 MARKS)", page_break=True)
    for index, slot in enumerate(part_b, start=1):
        question = questions[slot["question_id"]]
        _add_structured_question(document, question, slot, index, CACHE,
                                 stats)
    end = document.add_paragraph()
    end.alignment = WD_ALIGN_PARAGRAPH.CENTER
    end.paragraph_format.space_before = Pt(14)
    end.paragraph_format.space_after = Pt(0)
    end.paragraph_format.line_spacing = LINE_SPACING
    run = end.add_run("END OF QUESTION PAPER")
    _set_run_font(run, 10.5, bold=True)
    document.save(str(target))
    return target, stats


# ---------------------------------------------------------------------------
# scheme rendering
# ---------------------------------------------------------------------------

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


def _autofit_table_window(table) -> None:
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
    return (tbl_w is not None and tbl_w.get(qn("w:type")) == "pct"
            and tbl_w.get(qn("w:w")) == "5000"
            and layout is not None and layout.get(qn("w:type")) == "autofit")


def _add_markdown_table(doc, headers: list[str], rows: list[list[str]],
                        *, size: float = 8.4) -> None:
    columns = len(headers)
    table = doc.add_table(rows=1, cols=columns)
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

    def fill_row(cells, values, *, header=False):
        for column, (cell, value) in enumerate(zip(cells, values)):
            cell.width = Cm(total_cm / columns)
            paragraph = cell.paragraphs[0]
            paragraph.paragraph_format.space_before = Pt(0)
            paragraph.paragraph_format.space_after = Pt(0)
            paragraph.paragraph_format.line_spacing = LINE_SPACING
            run = paragraph.add_run(str(value))
            _set_run_font(run, size, bold=header)

    header_row = table.rows[0]
    fill_row(header_row.cells, headers, header=True)
    for cell in header_row.cells:
        _set_cell_shading(cell._tc.get_or_add_tcPr(), "D9E2F3")
    for values in rows:
        values = (list(values) + [""] * columns)[:columns]
        row = table.add_row()
        fill_row(row.cells, values)
        cant_split = OxmlElement("w:cantSplit")
        row._tr.get_or_add_trPr().append(cant_split)
    spacer = doc.add_paragraph()
    spacer.paragraph_format.space_before = Pt(0)
    spacer.paragraph_format.space_after = Pt(2)
    spacer.paragraph_format.line_spacing = LINE_SPACING


def _md_clean(text: str) -> str:
    value = str(text or "")
    value = value.replace("**", "").replace("__", "")
    value = re.sub(r"`([^`]+)`", r"\1", value)
    return value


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


def _add_md_paragraph(doc, text: str, cache: Path, key: str, *,
                      size: float = 9.5, indent: float = 0.45,
                      bullet: bool = False, number: str = "",
                      heading: bool = False) -> None:
    paragraph = doc.add_paragraph()
    paragraph.paragraph_format.left_indent = Cm(indent)
    paragraph.paragraph_format.space_before = Pt(3 if heading else 0)
    paragraph.paragraph_format.space_after = Pt(1)
    paragraph.paragraph_format.line_spacing = LINE_SPACING
    if heading or str(text).rstrip().endswith(":"):
        paragraph.paragraph_format.keep_with_next = True
    if bullet:
        run = paragraph.add_run("• ")
        _set_run_font(run, size)
    if number:
        run = paragraph.add_run(f"{number} ")
        _set_run_font(run, size, bold=True)
    _rich_text(paragraph, _md_clean(text), cache, key, size=size,
               bold=heading)


def _add_plain_code_block(doc, lines: list[str], *,
                           size: float = 9.0,
                           indent_in: float = 0.35) -> dict:
    """Format Java code by indentation only: no box, shading or colours."""
    stats = {"blocks": 1, "lines": 0}
    formatted = format_java_code(lines)
    for line in formatted:
        p = doc.add_paragraph()
        pf = p.paragraph_format
        pf.left_indent = Inches(indent_in)
        pf.space_before = Pt(0)
        pf.space_after = Pt(0)
        pf.line_spacing = LINE_SPACING
        pf.keep_together = True
        run = p.add_run(line if line else " ")
        run.font.name = CODE_FONT
        run.font.size = Pt(size)
        run.font.color.rgb = docx.shared.RGBColor.from_string("000000")
        stats["lines"] += 1
    return stats


def _looks_like_txt_sample_block(block: list[str]) -> bool:
    text = "\n".join(str(line) for line in block)
    if re.search(r"(?m)^\s*[=\-]{6,}\s*$", text):
        return True
    lines = [line.strip() for line in block if line.strip()]
    if len(lines) >= 3:
        # Title + column header + data rows with no interactive prompts.
        if (not any(re.match(r"(?i)^(?:enter|input|output|restaurant|"
                             r"product|address|average|category)\b", line)
                    for line in lines)
                and any(len(line.split()) >= 3 for line in lines[1:2])):
            return True
    return False


def _txt_filename_before(lines: list[str], index: int) -> str:
    before = "\n".join(lines[:index])
    names = re.findall(r"[A-Za-z0-9_\-]+\.txt", before)
    if names:
        return names[-1]
    names = re.findall(r"[A-Za-z0-9_\-]+\.txt",
                       "\n".join(str(x) for x in lines))
    return names[-1] if names else "Output.txt"


def _add_markdown_answer(doc, text: str, cache: Path, key: str, *,
                         label: str = "", size: float = 9.5,
                         stats: dict | None = None) -> None:
    stats = stats if stats is not None else {}
    lines = str(text or "").splitlines()
    if label:
        p = doc.add_paragraph()
        p.paragraph_format.left_indent = Cm(0.35)
        p.paragraph_format.space_before = Pt(3)
        p.paragraph_format.space_after = Pt(0)
        p.paragraph_format.line_spacing = LINE_SPACING
        p.paragraph_format.keep_with_next = True
        run = p.add_run(f"{label})")
        _set_run_font(run, 10, bold=True)
    index = 0
    prose: list[str] = []

    def flush_prose() -> None:
        nonlocal prose
        if prose:
            paragraph_text = " ".join(part.strip() for part in prose)
            paragraph_text = re.sub(r"\s+", " ", paragraph_text).strip()
            if paragraph_text:
                _add_md_paragraph(doc, paragraph_text, cache, key, size=size)
            prose = []

    while index < len(lines):
        line = lines[index]
        stripped = line.strip()
        if not stripped:
            flush_prose()
            index += 1
            continue
        if stripped.startswith("```"):
            flush_prose()
            fence_start = index
            language = stripped[3:].strip().lower()
            block = []
            index += 1
            while index < len(lines) and not lines[index].strip().startswith(
                    "```"):
                block.append(lines[index])
                index += 1
            index += 1
            if language in {"java", "js", "javascript", "c", "cpp", "c++",
                            "python", "py", "php", "sql"}:
                block_stats = _add_plain_code_block(doc, block, size=9.0)
                stats["plain_code_blocks"] = stats.get(
                    "plain_code_blocks", 0) + 1
                stats["plain_code_lines"] = stats.get(
                    "plain_code_lines", 0) + block_stats["lines"]
            elif _looks_like_txt_sample_block(block):
                filename = _txt_filename_before(lines, fence_start)
                nstats = _add_notepad_window(
                    doc, f"{filename} - Notepad", block)
                stats["notepad_blocks"] = stats.get("notepad_blocks", 0) + 1
                stats["notepad_lines"] = stats.get(
                    "notepad_lines", 0) + nstats["lines"]
            else:
                block_stats = _add_code_block(
                    doc, block, language="text", style="cli", size=8.5)
                stats["cli_blocks"] = stats.get("cli_blocks", 0) + 1
                stats["cli_lines"] = stats.get("cli_lines", 0) + block_stats["lines"]
            continue
        if stripped == "$$":
            flush_prose()
            block = []
            index += 1
            while index < len(lines) and lines[index].strip() != "$$":
                block.append(lines[index].strip())
                index += 1
            index += 1
            latex = " ".join(block).strip()
            if latex:
                p = doc.add_paragraph()
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                p.paragraph_format.space_before = Pt(2)
                p.paragraph_format.space_after = Pt(2)
                p.paragraph_format.line_spacing = LINE_SPACING
                _add_rich_text(p, f"${latex}$", cache, key, size=size)
            continue
        if stripped.startswith("$$") and stripped.endswith("$$") and len(
                stripped) > 4:
            flush_prose()
            latex = stripped[2:-2].strip()
            p = doc.add_paragraph()
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p.paragraph_format.space_before = Pt(2)
            p.paragraph_format.space_after = Pt(2)
            p.paragraph_format.line_spacing = LINE_SPACING
            _add_rich_text(p, f"${latex}$", cache, key, size=size)
            index += 1
            continue
        if "|" in stripped and index + 1 < len(lines) and _is_table_separator(
                lines[index + 1]):
            flush_prose()
            headers = [_md_clean(cell) for cell in _table_cells(stripped)]
            rows = []
            index += 2
            while index < len(lines):
                candidate = lines[index].strip()
                if not candidate or "|" not in candidate:
                    break
                rows.append([_md_clean(cell)
                             for cell in _table_cells(candidate)])
                index += 1
            _add_markdown_table(doc, headers, rows, size=size - 0.8)
            continue
        heading = re.match(r"^(#{2,4})\s+(.*)$", stripped)
        if heading:
            flush_prose()
            _add_md_paragraph(doc, heading.group(2), cache, key,
                              size=size + 0.4, indent=0.35, heading=True)
            index += 1
            continue
        if re.fullmatch(r"-{3,}|\*{3,}", stripped):
            flush_prose()
            index += 1
            continue
        bullet = re.match(r"^[-*]\s+(.*)$", stripped)
        if bullet:
            flush_prose()
            _add_md_paragraph(doc, bullet.group(1), cache, key, size=size,
                              indent=0.65, bullet=True)
            index += 1
            continue
        numbered = re.match(r"^(\d+)[.)]\s+(.*)$", stripped)
        if numbered:
            flush_prose()
            _add_md_paragraph(doc, numbered.group(2), cache, key,
                              size=size, indent=0.65,
                              number=f"{numbered.group(1)}.")
            index += 1
            continue
        prose.append(line)
        index += 1
    flush_prose()


def _objective_letter_and_body(question: dict) -> tuple[str, str]:
    answer = question.get("_answer") or {}
    subparts = answer.get("subparts") or []
    raw = str((subparts[0] if subparts else {}).get("answer") or "").strip()
    letter = str(answer.get("answer_letter") or "").strip().upper()
    match = re.match(r"^\s*([A-Da-d])\s*[.):\-]?\s*(.*)$", raw, re.S)
    if match:
        letter = letter or match.group(1).upper()
        body = match.group(2).strip()
    else:
        body = raw
    return letter or "?", body


def _add_scheme_part_a(doc, slots: list[dict], questions: dict[str, dict],
                       cache: Path, stats: dict) -> None:
    """Part A scheme: answer key first, then a reasons summary section."""
    entries = []
    for number, slot in enumerate(slots, start=1):
        question = questions[slot["question_id"]]
        letter, body = _objective_letter_and_body(question)
        entries.append((number, letter, body, question))
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(4)
    p.paragraph_format.line_spacing = LINE_SPACING
    run = p.add_run("All Part A answers are model_unofficial (no official "
                    "CSC435 marking scheme was supplied).")
    _set_run_font(run, 8.6, italic=True)

    key_heading = doc.add_paragraph()
    key_heading.paragraph_format.space_before = Pt(4)
    key_heading.paragraph_format.space_after = Pt(2)
    key_heading.paragraph_format.line_spacing = LINE_SPACING
    key_heading.paragraph_format.keep_with_next = True
    run = key_heading.add_run("ANSWER KEY")
    _set_run_font(run, 10.5, bold=True)
    for number, letter, _body, _question in entries:
        p = doc.add_paragraph()
        p.paragraph_format.left_indent = Inches(0.25)
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(1)
        p.paragraph_format.line_spacing = LINE_SPACING
        run = p.add_run(f"{number}. {letter}")
        _set_run_font(run, 10.0, bold=True)

    summary_heading = doc.add_paragraph()
    summary_heading.paragraph_format.space_before = Pt(10)
    summary_heading.paragraph_format.space_after = Pt(3)
    summary_heading.paragraph_format.line_spacing = LINE_SPACING
    summary_heading.paragraph_format.keep_with_next = True
    run = summary_heading.add_run("ANSWER SUMMARY (REASONS)")
    _set_run_font(run, 10.5, bold=True)
    for number, letter, body, question in entries:
        p = doc.add_paragraph()
        pf = p.paragraph_format
        pf.left_indent = Inches(0.4)
        pf.first_line_indent = Inches(-0.4)
        pf.space_before = Pt(0)
        pf.space_after = Pt(4)
        pf.line_spacing = LINE_SPACING
        run = p.add_run(f"{number}. {letter} ")
        _set_run_font(run, 9.8, bold=True)
        if body:
            run = p.add_run("— ")
            _set_run_font(run, 9.8)
            _rich_text(p, body, cache,
                       f"{question['id']}:objective", size=9.8)
        run = p.add_run(f"  (Source: {question.get('source_paper')})")
        _set_run_font(run, 8.2, italic=True)


def _add_scheme_structured(doc, question: dict, slot: dict, number: int,
                           cache: Path, stats: dict) -> None:
    heading = doc.add_paragraph()
    heading.paragraph_format.space_before = Pt(8)
    heading.paragraph_format.space_after = Pt(1)
    heading.paragraph_format.line_spacing = LINE_SPACING
    heading.paragraph_format.keep_with_next = True
    if number > 1:
        heading.paragraph_format.page_break_before = True
    run = heading.add_run(f"QUESTION {number}")
    _set_run_font(run, 11.5, bold=True)
    source = doc.add_paragraph()
    source.paragraph_format.space_after = Pt(2)
    source.paragraph_format.line_spacing = LINE_SPACING
    run = source.add_run(
        f"Source: {question.get('source_paper')}  |  "
        f"{_fmt_marks(question.get('marks'))} marks  |  model_unofficial")
    _set_run_font(run, 8.5, italic=True)
    answer = question.get("_answer") or {}
    subparts = {str(row.get("label") or "").lower(): row
                for row in answer.get("subparts") or []}
    any_marks = False
    for part in question.get("parts") or []:
        label = str(part.get("label") or "")
        sub = subparts.get(label.lower()) or {}
        _add_markdown_answer(
            doc, str(sub.get("answer") or "No answer."), cache,
            f"{question['id']}:{label}", label=label, size=9.5, stats=stats)
        marks = _num(part.get("marks") or 0)
        if float(marks) > 0:
            _marks(doc, marks)
            any_marks = True
    if not any_marks:
        _marks(doc, question.get("marks") or 0)


def build_scheme(plan: dict, out_dir: Path) -> tuple[Path, dict]:
    questions = _questions()
    target = out_dir / "scheme.docx"
    document = _new_document(SCHEME_TEMPLATE)
    stats = {
        "plain_code_blocks": 0, "plain_code_lines": 0,
        "cli_blocks": 0, "cli_lines": 0,
        "notepad_blocks": 0, "notepad_lines": 0,
    }
    _part_heading(document, "PART A — OBJECTIVE ANSWERS (40 MARKS)",
                  page_break=True)
    part_a = [slot for slot in plan["slots"] if slot["part"] == "A"]
    part_b = [slot for slot in plan["slots"] if slot["part"] == "B"]
    _add_scheme_part_a(document, part_a, questions, CACHE, stats)
    _part_heading(document, "PART B — STRUCTURED ANSWERS (60 MARKS)",
                  page_break=True)
    for index, slot in enumerate(part_b, start=1):
        question = questions[slot["question_id"]]
        _add_scheme_structured(document, question, slot, index, CACHE, stats)
    document.save(str(target))
    return target, stats


# ---------------------------------------------------------------------------
# page count, PDF QA and seed build
# ---------------------------------------------------------------------------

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
                        f"page {number} right overflow "
                        f"{x1:.1f}>{width - 4:.1f}: {text}")
                    if len(problems) >= 5:
                        return problems
    return problems


def _code_block_audit(doc) -> dict:
    """Inspect code paragraph formatting in a DOCX."""
    audit = {
        "code_paragraphs": 0,
        "cli_paragraphs": 0,
        "syntax_colored_runs": 0,
        "plain_monospace_paragraphs": 0,
    }
    for paragraph in doc.paragraphs:
        p_pr = paragraph._p.pPr
        fill = ""
        if p_pr is not None:
            shd = p_pr.find(qn("w:shd"))
            if shd is not None:
                fill = shd.get(qn("w:fill")) or ""
        has_code_font = any(
            (run.font.name == CODE_FONT) for run in paragraph.runs)
        if fill == CODE_BG:
            audit["code_paragraphs"] += 1
        elif fill == CLI_BG:
            audit["cli_paragraphs"] += 1
        elif has_code_font:
            audit["plain_monospace_paragraphs"] += 1
        if fill in {CODE_BG, CLI_BG}:
            for run in paragraph.runs:
                color = run.font.color.rgb
                if color is not None and str(color).upper() in set(
                        CODE_PALETTE.values()) | {CLI_FG, CLI_PROMPT}:
                    audit["syntax_colored_runs"] += 1
    return audit


def _rewritten_question_text(question: dict, slot: dict) -> str:
    """Return the question text with references rewritten to new labels."""
    renderer_info = slot.get("asset_labels") or {}
    mapping = {}
    for aid, info in renderer_info.items():
        old = str(info.get("old") or "")
        new = str(info.get("new") or "")
        if _numeric_label(old) and old.lower() != new.lower():
            mapping[old] = new
    if question["id"] == SPECIAL_2019_JUN_Q4:
        # Special duplicate-label question: only placement matters for QA.
        mapping = {}
    texts = [str(question.get("stem") or ""),
             str(question.get("native_text") or "")]
    for part in question.get("parts") or []:
        texts.append(str(part.get("text") or ""))
        for sp in part.get("subparts") or []:
            texts.append(str(sp.get("text") or ""))
    return _rewrite_references("\n".join(texts), mapping)


def qa_seed(plan: dict, out_dir: Path) -> dict:
    questions = _questions()
    problems = []
    slots = plan.get("slots") or []
    part_a = [slot for slot in slots if slot.get("part") == "A"]
    part_b = [slot for slot in slots if slot.get("part") == "B"]
    if len(slots) != 23:
        problems.append(f"expected 23 slots, found {len(slots)}")
    if len(part_a) != roles.PART_A_COUNT:
        problems.append(f"expected 20 PART A slots, found {len(part_a)}")
    if len(part_b) != 3:
        problems.append(f"expected 3 PART B slots, found {len(part_b)}")
    if [slot.get("role") for slot in part_b] != list(roles.PART_B_ORDER):
        problems.append(f"PART B role order wrong: "
                        f"{[slot.get('role') for slot in part_b]}")
    if len({row["question_id"] for row in slots}) != len(slots):
        problems.append("question repeated inside the seed")
    clusters = [row.get("duplicate_cluster") for row in slots]
    if len(set(clusters)) != len(clusters):
        problems.append("duplicate cluster repeated inside the seed")
    if len({row.get("source_paper") for row in slots}) < 21:
        problems.append(
            "fewer than 21 distinct source papers in seed: "
            f"{len({row.get('source_paper') for row in slots})}")
    total = sum(float(row.get("marks") or 0) for row in slots)
    if abs(total - roles.TOTAL_MARKS) > 1e-9:
        problems.append(f"plan total marks {total} != {roles.TOTAL_MARKS}")
    for slot in slots:
        qid = slot["question_id"]
        question = questions.get(qid)
        if question is None:
            problems.append(f"{qid} is missing")
            continue
        if question.get("status") != "approved":
            problems.append(f"{qid} is not approved")
        answer = question.get("_answer") or {}
        if not answer.get("usable"):
            problems.append(f"{qid} has no usable answer")
        if abs(float(question.get("marks") or 0)
               - float(slot.get("marks") or 0)) > 1e-9:
            problems.append(f"{qid} mark mismatch with slot")
        expected_labels = [str(part.get("label") or "").lower()
                           for part in question.get("parts") or []]
        answer_labels = [str(sub.get("label") or "").lower()
                         for sub in answer.get("subparts") or []]
        if expected_labels != answer_labels:
            problems.append(f"{qid} answer labels differ")
        points = answer.get("marking_points") or []
        point_total = sum(float(re.match(r"(\d+(?:\.\d+)?)", str(point)).group(1))
                          for point in points
                          if re.match(r"(\d+(?:\.\d+)?)", str(point)))
        if abs(point_total - float(question.get("marks") or 0)) > 1e-9:
            problems.append(
                f"{qid} marking points {point_total} != "
                f"{question.get('marks')}")
        if slot["part"] == "A":
            if float(question.get("marks") or 0) != roles.PART_A_MARKS:
                problems.append(f"{qid} is not a 2-mark objective question")
        else:
            expected = roles.PART_B_MARKS.get(slot.get("role"))
            if expected is not None and abs(
                    float(question.get("marks") or 0) - expected) > 1e-9:
                problems.append(
                    f"{qid} marks {question.get('marks')} != role {expected}")
        for aid in question.get("assets") or []:
            asset = next((a for a in question.get("_assets") or []
                          if a["id"] == aid), None)
            if asset is None:
                problems.append(f"{qid} asset {aid} missing")
                continue
            if asset.get("verdict") != "approved":
                problems.append(f"{qid} asset {aid} not approved")
            if not Path(str(asset.get("path") or "")).is_file():
                problems.append(f"{qid} asset file missing: {aid}")
        labels = {str(info.get("new")) for info in
                  (slot.get("asset_labels") or {}).values()}
        rewritten = _rewritten_question_text(question, slot)
        for match in re.finditer(r"\b(Figure|Table)\s+(\d+(?:\.\d+)?)\b",
                                 rewritten):
            ref = f"{match.group(1).title()} {match.group(2)}"
            if question.get("assets") and ref not in labels:
                # A decimal source family label (Table 3.0) resolves to its
                # integer renumbered label.
                alt = f"{match.group(1).title()} {int(float(match.group(2)))}"
                if alt not in labels and ref not in {
                        str(i.get("old")) for i in
                        (slot.get("asset_labels") or {}).values()}:
                    problems.append(f"{qid} reference {ref} unresolved")
    paper = out_dir / "paper.docx"
    scheme = out_dir / "scheme.docx"
    paper_audit = scheme_audit = {}
    for path in (paper, scheme):
        if not path.is_file():
            problems.append(f"{path.name} is missing")
    formatting = {}
    if paper.is_file():
        document = docx.Document(str(paper))
        paper_all = _docx_text(paper)
        for marker in ("OBJECT-ORIENTED PROGRAMMING", "CSC435",
                       "FEBRUARY 2026", "PART A (20 Questions)",
                       "PART B (3 Questions)", "3 HOURS",
                       "PART A (40 MARKS)", "PART B (60 MARKS)",
                       "END OF QUESTION PAPER"):
            if marker not in paper_all:
                problems.append(f"paper is missing: {marker}")
        headings = [p.text.strip() for p in document.paragraphs
                    if re.fullmatch(r"QUESTION\s+\d+", p.text.strip())]
        if headings != ["QUESTION 1", "QUESTION 2", "QUESTION 3"]:
            problems.append(f"PART B headings wrong: {headings}")
        for forbidden in FORBIDDEN + ("model_unofficial",):
            if forbidden in paper_all:
                problems.append(f"paper contains forbidden token: {forbidden}")
        paragraphs = document.paragraphs
        start = next((index for index, paragraph in enumerate(paragraphs)
                      if paragraph.text.strip().startswith("PART A (40")),
                     None)
        body = paragraphs[start:] if start is not None else []
        unspaced = [paragraph.text.strip()[:60] for paragraph in body
                    if paragraph.text.strip()
                    and paragraph.paragraph_format.line_spacing
                    != LINE_SPACING]
        for table in document.tables:
            if not _table_autofit_window(table):
                problems.append("paper table is not AutoFit Window")
            for row in table.rows:
                for cell in row.cells:
                    for paragraph in cell.paragraphs:
                        if paragraph.text.strip() and (
                                paragraph.paragraph_format.line_spacing
                                != LINE_SPACING):
                            unspaced.append(paragraph.text.strip()[:60])
        if unspaced:
            problems.append("question paragraphs/tables without 1.5 line "
                            "spacing: " + "; ".join(unspaced[:5]))
        paper_audit = _code_block_audit(document)
        if paper_audit["code_paragraphs"] < 1:
            problems.append("paper has no shaded Java code block paragraphs")
        if paper_audit["syntax_colored_runs"] < 1:
            problems.append("paper has no syntax-coloured code runs")
        if any(asset.get("kind") == "table"
               for slot in slots
               for asset in (questions.get(slot["question_id"]) or {}).get(
                   "_assets") or []):
            if not document.tables:
                problems.append("paper has table assets but no native tables")
        if any(text_assets.is_text_block_asset(asset)
               for slot in slots
               for asset in (questions.get(slot["question_id"]) or {}).get(
                   "_assets") or []):
            if "Notepad" not in paper_all:
                problems.append("paper is missing Notepad-style sample windows")
        formatting["paper"] = paper_audit
    if scheme.is_file():
        document = docx.Document(str(scheme))
        scheme_all = _docx_text(scheme)
        scheme_paras = "\n".join(p.text for p in document.paragraphs)
        for marker in ("OBJECT-ORIENTED PROGRAMMING", "CSC435"):
            if marker not in scheme_all:
                problems.append(f"scheme is missing: {marker}")
        for marker in ("PART A — OBJECTIVE ANSWERS (40 MARKS)",
                       "ANSWER KEY", "ANSWER SUMMARY (REASONS)",
                       "PART B — STRUCTURED ANSWERS (60 MARKS)",
                       "QUESTION 1", "QUESTION 3", "model_unofficial"):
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
                      if paragraph.text.strip().startswith("PART A —")),
                     None)
        body = paragraphs[start:] if start is not None else []
        unspaced = [paragraph.text.strip()[:60] for paragraph in body
                    if paragraph.text.strip()
                    and paragraph.paragraph_format.line_spacing
                    != LINE_SPACING]
        for table in document.tables:
            if not _table_autofit_window(table):
                problems.append("scheme table is not AutoFit Window")
            for row in table.rows:
                for cell in row.cells:
                    for paragraph in cell.paragraphs:
                        if paragraph.text.strip() and (
                                paragraph.paragraph_format.line_spacing
                                != LINE_SPACING):
                            unspaced.append(paragraph.text.strip()[:60])
        if unspaced:
            problems.append("scheme paragraphs/tables without 1.5 line "
                            "spacing: " + "; ".join(unspaced[:5]))
        scheme_audit = _code_block_audit(document)
        if scheme_audit["code_paragraphs"] > 0:
            problems.append(
                "scheme code answers must be plain indented text, not "
                "code blocks")
        formatting["scheme"] = scheme_audit
    paper_pages = scheme_pages = 0
    if (out_dir / "paper.pdf").is_file():
        paper_pdf = out_dir / "paper.pdf"
        paper_pages = len(pymupdf.open(str(paper_pdf)))
        pdf_text = _pdf_text(paper_pdf)
        for marker in ("OBJECT-ORIENTED PROGRAMMING", "CSC435",
                       "PART A (40 MARKS)", "PART B (60 MARKS)",
                       "QUESTION 1", "QUESTION 3",
                       "END OF QUESTION PAPER"):
            if marker not in pdf_text:
                problems.append(f"paper PDF is missing: {marker}")
        if f"consists of {paper_pages} printed pages" not in pdf_text:
            problems.append("paper cover page count does not match PDF")
        markup_text = re.sub(r"/\*.*?\*/", " ", pdf_text, flags=re.S)
        markup_text = re.sub(r"//[^\n]*", " ", markup_text)
        for raw in ("$$", "\\frac", "\\begin", "\\end{", "\\operatorname",
                    "\\left", "```", "<table", "<tr", "<td",
                    "&nbsp;", "&amp;"):
            if raw in markup_text:
                problems.append(f"paper PDF has raw markup: {raw}")
        if re.search(r"(?:[A-Za-z0-9]\*\*|\*\*[A-Za-z0-9])", markup_text):
            problems.append("paper PDF has raw markup: **")
        problems.extend(_right_overflow(paper_pdf))
    if (out_dir / "scheme.pdf").is_file():
        scheme_pdf = out_dir / "scheme.pdf"
        scheme_pages = len(pymupdf.open(str(scheme_pdf)))
        pdf_text = _pdf_text(scheme_pdf)
        for marker in ("PART A — OBJECTIVE ANSWERS (40 MARKS)",
                       "ANSWER KEY", "ANSWER SUMMARY (REASONS)",
                       "PART B — STRUCTURED ANSWERS (60 MARKS)",
                       "model_unofficial"):
            if marker not in pdf_text:
                problems.append(f"scheme PDF is missing: {marker}")
        if "Marking points" in pdf_text:
            problems.append("scheme PDF still contains marking points")
        if f"consists of {scheme_pages} printed pages" not in pdf_text:
            problems.append("scheme cover page count does not match PDF")
        markup_text = re.sub(r"/\*.*?\*/", " ", pdf_text, flags=re.S)
        markup_text = re.sub(r"//[^\n]*", " ", markup_text)
        for raw in ("$$", "\\frac", "\\begin", "\\end{", "\\operatorname",
                    "\\left", "```", "<table", "<tr", "<td",
                    "&nbsp;", "&amp;"):
            if raw in markup_text:
                problems.append(f"scheme PDF has raw markup: {raw}")
        if re.search(r"(?:[A-Za-z0-9]\*\*|\*\*[A-Za-z0-9])", markup_text):
            problems.append("scheme PDF has raw markup: **")
        problems.extend(_right_overflow(scheme_pdf))
    return {
        "seed": plan["seed"],
        "slots": len(slots),
        "part_a_slots": len(part_a),
        "part_b_slots": len(part_b),
        "total_marks": _num(total),
        "distinct_papers": len({row["source_paper"] for row in slots}),
        "paper_pages": paper_pages,
        "scheme_pages": scheme_pages,
        "formatting": formatting,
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
    paper, paper_stats = build_paper(plan, target)
    scheme, scheme_stats = build_scheme(plan, target)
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
    qa["render_stats"] = {"paper": paper_stats, "scheme": scheme_stats}
    save_json(target / "qa.json", qa)
    topic_marks: Counter[str] = Counter()
    for slot in plan["slots"]:
        for topic in slot.get("topic_tags") or ["general"]:
            topic_marks[topic] += int(slot["marks"])
    meta = {
        "subject": SUBJECT,
        "seed": seed,
        "mode": "recycle",
        "model": "csc435-v2-role-recycle",
        "cost_usd": 0.0,
        "accepted": len(plan["slots"]),
        "placeholders": 0,
        "total_slots": len(plan["slots"]),
        "total_marks": plan["total_marks"],
        "has_practice_mode": False,
        "has_placeholders": False,
        "document_version": 2,
        "playbook_version": "3.0",
        "created": _now(),
        "year": 2026,
        "topic_marks": dict(sorted(topic_marks.items())),
        "summary": {"total_marks": plan["total_marks"]},
        "paper_pages": paper_pages,
        "scheme_pages": scheme_pages,
        "files": {
            "paper_docx": str(paper),
            "paper_pdf": str(paper_pdf),
            "scheme_docx": str(scheme),
            "scheme_pdf": str(scheme_pdf),
        },
        "document_versions": {
            "2": {
                "label": "v2",
                "playbook_version": "3.0",
                "built": _now(),
                "files": {
                    "paper_docx": str(paper),
                    "paper_pdf": str(paper_pdf),
                    "scheme_docx": str(scheme),
                    "scheme_pdf": str(scheme_pdf),
                },
            },
        },
        "formatting": {
            "line_spacing": LINE_SPACING,
            "code_theme": "VS Code Light+ (paper question code only)",
            "code_font": CODE_FONT,
            "code_blocks": paper_stats.get("code_blocks", 0),
            "code_lines": paper_stats.get("code_lines", 0),
            "syntax_colored_runs": {
                "paper": paper_stats.get("syntax_runs", 0),
                "scheme": 0,
            },
            "cli_code_blocks": {
                "paper": paper_stats.get("cli_blocks", 0),
                "scheme": scheme_stats.get("cli_blocks", 0),
            },
            "plain_code_blocks": {
                "paper": 0,
                "scheme": scheme_stats.get("plain_code_blocks", 0),
            },
            "plain_code_lines": scheme_stats.get("plain_code_lines", 0),
            "notepad_windows": {
                "paper": paper_stats.get("text_assets_notepad", 0),
                "scheme": scheme_stats.get("notepad_blocks", 0),
            },
            "notepad_lines": {
                "paper": paper_stats.get("text_asset_lines", 0),
                "scheme": scheme_stats.get("notepad_lines", 0),
            },
            "tables_recreated": paper_stats.get("tables_recreated", 0),
            "images": paper_stats.get("images", 0),
        },
    }
    save_json(target / "meta.json", meta)
    save_json(target / "evidence.json", {
        "plan": plan,
        "qa": qa,
        "paper_pages": paper_pages,
        "scheme_pages": scheme_pages,
        "render_stats": {"paper": paper_stats, "scheme": scheme_stats},
    })
    return {"seed": seed, "path": str(target), "qa": qa,
            "paper_pages": paper_pages, "scheme_pages": scheme_pages}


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
