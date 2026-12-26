"""V2 question bank for CSC510, built from the MinerU V1 dossiers.

CSC510 Discrete Structures papers:

* 2023-2026 papers use PART A (15 objective questions x 2 marks = 30) and
  PART B (four structured questions = 70 marks);
* 2014-2022 papers use structured QUESTION 1..N only.

The builder reads the paper-level MinerU ``content_list.json`` directly:

* skips headers, footers, page numbers, cover and watermark text;
* splits PART A objective questions and extracts A-D options;
* splits structured questions by ``QUESTION n`` and parts a), b) ... with
  nested roman i), ii) ... and attaches printed marks;
* keeps code, equations, tables and figures in reading order and links every
  table/figure asset to its question;
* never invents a missing mark: missing or ambiguous marks produce
  ``needs_fix`` / ``unsure`` records for Gate A review.

Run:
    uv run python -m src.subjects.csc510.bank_build
    uv run python -m src.subjects.csc510.bank_build --papers CSC510-2026-JUL
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
import shutil
from collections import Counter
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path

from PIL import Image

from src import config
from src.bank.duplicates import (cluster_duplicates, duplicate_map,
                                 near_duplicate_pairs)
from src.bank.quality import quality_band, quality_score
from src.bank.review import build_review_sheet
from src.bank.schema import normalize_text, question_content_hash
from src.bank.store import BankStore, load_json, save_json

SUBJECT = "CSC510"
TRACKING = config.TRACKING_DIR / "csc510"
BANK = TRACKING / "bank"
REGISTER = TRACKING / "papers_register.json"
NOTES_CORPUS = TRACKING / "notes" / "notes_corpus.json"
AUDIT_PATH = Path(__file__).with_name("mark_audit.json")

MONTH_CODE = {
    "JANUARY": "JAN", "FEBRUARY": "FEB", "MARCH": "MAR", "APRIL": "APR",
    "MAY": "MAY", "JUNE": "JUN", "JULY": "JUL", "AUGUST": "AUG",
    "SEPTEMBER": "SEP", "OCTOBER": "OCT", "NOVEMBER": "NOV", "DECEMBER": "DEC",
}
MARK_RE = re.compile(r"\(\s*(\d+(?:\.\d+)?)\s*marks?\s*\)", re.I)
TAG_RE = re.compile(r"\\tag\s*\{\s*(\d+(?:\.\d+)?)\s*marks?\s*\}", re.I)
NOISE_RE = re.compile(
    r"(?i)^\s*(CONFIDENTIAL|©?\s*Hak Cipta.*|("
    r"CS|CD|CSIJ|CDIJ)\s*/.*CSC510.*|TERBUKA|DO NOT TURN.*|"
    r"This (examination|question) paper.*|END OF QUESTION PAPER.*|"
    r"UNIT\s*:.*|COURSE\s*:.*|COURSE CODE\s*:.*)\s*$")
QUESTION_HEAD_RE = re.compile(r"(?m)^\s*QUESTION\s+(\d{1,2})\s*$")
END_RE = re.compile(r"(?i)\bEND\s+OF\s+QUESTION\s+PAPER\b")
PART_LABEL_RE = re.compile(r"^\s*\(?([a-h])[.)]\s*")
ROMAN_LABEL_RE = re.compile(
    r"^\s*\(?(i{1,3}|iv|v|vi{1,3}|vii|viii|ix|x)[.)]\s+", re.I)
ROMAN_VALUES = {"i": 1, "ii": 2, "iii": 3, "iv": 4, "v": 5, "vi": 6,
                "vii": 7, "viii": 8, "ix": 9, "x": 10}
OPTION_LABELS = ("A", "B", "C", "D")
QUESTION_START_RE = re.compile(r"^\s*(\d{1,2})[.)]\s*(.*)$", re.S)
PART_A_HEAD_RE = re.compile(r"(?i)^\s*PART\s+A\b.*?(\d+)?\s*marks?",
                            re.S)
PART_B_HEAD_RE = re.compile(r"(?i)^\s*PART\s+B\b")
PREAMBLE_RE = re.compile(
    r"(?i)^\s*(?:Answer\s+)?Question[s]?\s+(\d{1,2})"
    r"(?:\s*(?:until|to|and|-)\s*(?:Question\s+)?(\d{1,2}))?")
CIRCLED_LABELS = {
    "ⓐ": "a", "ⓑ": "b", "ⓒ": "c", "ⓓ": "d", "ⓔ": "e", "ⓕ": "f",
    "ⓖ": "g", "ⓗ": "h",
    "Ⓐ": "a", "Ⓑ": "b", "Ⓒ": "c", "Ⓓ": "d", "Ⓔ": "e", "Ⓕ": "f",
    "Ⓖ": "g", "Ⓗ": "h",
}
_LABEL_TOKEN = r"(?:[a-h]|i{1,3}|iv|v|vi{1,3}|vii|viii|ix|x)"
_QUAD = r"(?:\\quad|\\,|\\;|\\!)?\s*"
EQ_LABEL_PATTERNS = [
    # \text {b)} / \mathrm{c)} / \mathrm{ii.} -- punctuation inside the braces.
    re.compile(
        r"^\s*(?:\$\$)?\s*\\(?:text|mathrm|mathbf|textbf|mathit|mathsf)"
        r"\s*\{\s*\(?\s*(" + _LABEL_TOKEN + r")\s*[.)]\s*\}\s*[.)]?\s*"
        + _QUAD, re.I),
    # \mathbf {c}) -- punctuation outside the braces.
    re.compile(
        r"^\s*(?:\$\$)?\s*\\(?:text|mathrm|mathbf|textbf|mathit|mathsf)"
        r"\s*\{\s*\(?\s*(" + _LABEL_TOKEN + r")\s*\)?\s*\}\s*[.)]\s*"
        + _QUAD, re.I),
    # ⓑ) etc.
    re.compile(r"^\s*(?:\$\$)?\s*([ⓐ-ⓗⒶ-Ⓗ])\s*[.)]?\s*" + _QUAD),
    # Plain a) / (a) / a.
    re.compile(r"^\s*(?:\$\$)?\s*\(?\s*([a-h])\s*[.)]\s*" + _QUAD, re.I),
    # Plain i. / i) / (ii)
    re.compile(r"^\s*(?:\$\$)?\s*\(?\s*(i{1,3}|iv|v|vi{1,3}|vii|viii|ix|x)"
               r"\s*[.)]\s*" + _QUAD, re.I),
]
ARRAY_PREFIX_RE = re.compile(
    r"^\s*((?:\$\$)?\s*\\begin\s*\{array\}\s*\{[^{}]*\}\s*)", re.I)
ARRAY_LABEL_PATTERNS = [
    re.compile(
        r"^\s*\\(?:text|mathrm|mathbf|textbf|mathit|mathsf)"
        r"\s*\{\s*\(?\s*(" + _LABEL_TOKEN + r")\s*[.)]\s*\}\s*[.)]?\s*"
        + _QUAD, re.I),
    re.compile(r"^\s*\(?\s*([a-h]|i{1,3}|iv|v|vi{1,3}|vii|viii|ix|x)"
               r"\s*[.)]\s*" + _QUAD, re.I),
]
_HEADER_NOISE_RES = [
    re.compile(r"(?i)\bCONFIDENTIAL\b"),
    re.compile(r"(?i)©?\s*Hak\s+Cipta\s+Universiti\s+Teknologi\s+MARA"),
    re.compile(
        r"(?i)\b(?:CS|CD|CSIJ|CDIJ)\s*/\s*[A-Z]{3}\s*\d{2,4}\s*/\s*"
        r"[A-Z]{2,5}\s*\d+(?:\s*/\s*[A-Z]{2,5}\s*\d+)?"),
    re.compile(
        r"(?i)This\s+examination\s+paper\s+consists\s+of\s*\d+\s+printed\s+pages?"),
    re.compile(
        r"(?i)DO\s+NOT\s+TURN\s+THIS\s+PAGE\s+UNTIL\s+YOU\s+ARE\s+TOLD\s+TO\s+DO\s+SO"),
    re.compile(r"(?i)\b(?:TERBUKA|TERDJKA)\b"),
    re.compile(r"(?i)END\s+OF\s+QUESTION\s+PAPER"),
    re.compile(r"(?i)\[\s*NO\s+TEXT\s*\]"),
]

TOPIC_PATTERNS: dict[str, tuple[str, ...]] = {
    "propositional_logic": (
        r"\bproposition", r"\bnegation\b", r"\bconjunction\b",
        r"\bdisjunction\b", r"\bimplication\b", r"\bbiconditional\b",
        r"\btruth table", r"\btautology\b", r"\bcontrapositive\b",
        r"\bconverse\b", r"\binverse\b", r"\blogical connective",
        r"\bcompound proposition", r"\bsimple proposition\b",
    ),
    "logical_equivalences": (
        r"\blogically equivalent", r"\blogical equivalence",
        r"\bDe\s*Morgan", r"\bdistributive\b", r"\bidentity law",
        r"\bdomination law", r"\bCNF\b", r"\bDNF\b",
        r"\bconjunctive normal", r"\bdisjunctive normal",
    ),
    "predicate_logic": (
        r"\bpredicate", r"\bquantifier", r"\\forall\b", r"\\exists\b",
        r"\buniversal\b", r"\bexistential\b", r"\bnested quantifier",
        r"\buniverse\b", r"\bdomain\b",
    ),
    "rules_of_inference": (
        r"\brule[s]?\s+of\s+inference", r"\bmodus\s+ponens\b",
        r"\bmodus\s+tollens\b", r"\bhypothetical syllogism\b",
        r"\bdirect proof\b", r"\bindirect proof\b", r"\bproof\b",
        r"\bpremise", r"\bconclusion\b", r"\bcontradiction\b",
    ),
    "sets": (
        r"\bset\b", r"\bsets\b", r"\bsubset\b", r"\bcardinality\b",
        r"\bpower set\b", r"\bcartesian product\b", r"\bunion\b",
        r"\bintersection\b", r"\bcomplement\b", r"\bVenn\b",
        r"\bsymmetric difference\b", r"\bset operation", r"\bempty set\b",
    ),
    "relations": (
        r"\brelation\b", r"\breflexive\b", r"\bsymmetric\b",
        r"\btransitive\b", r"\bequivalence relation\b", r"\bpartial order\b",
        r"\btransitive closure\b", r"\bordered pair", r"\bdigraph\b",
        r"\breflexivity\b",
    ),
    "functions": (
        r"\bfunction\b", r"\binjective\b", r"\bsurjective\b",
        r"\bbijective\b", r"\bdomain\b", r"\bcodomain\b", r"\brange\b",
        r"\binverse function\b", r"\bcomposition\b", r"\bpre-image\b",
        r"\bimage\b",
    ),
    "grammars_automata": (
        r"\bgrammar\b", r"\bChomsky\b", r"\bregular expression\b",
        r"\bfinite[- ]state\b", r"\bautomaton\b", r"\bstate machine\b",
        r"\bderivation tree\b", r"\bproduction\b", r"\bcontext[- ]free\b",
        r"\bphrase structure\b", r"\blanguage\s+L\s*\(\s*G\s*\)",
        r"\bterminal symbol", r"\bnon-terminal",
    ),
    "program_correctness": (
        r"\bHoare\b", r"\bpre-?condition\b", r"\bpost-?condition\b",
        r"\bloop invariant\b", r"\bweakest pre", r"\bstrongest post",
        r"\bprogram segment\b", r"\bassertion\b", r"\bprogramme segment\b",
        r"\bpre condition\b", r"\bpost condition\b",
    ),
}


class _TableHTML(HTMLParser):
    def __init__(self):
        super().__init__()
        self.rows: list[list[dict]] = []
        self._row: list[dict] | None = None
        self._cell: list[str] | None = None
        self._attrs: dict = {}

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "tr":
            self._row = []
        elif tag in ("td", "th"):
            self._cell = []
            self._attrs = attrs
        elif tag == "br" and self._cell is not None:
            self._cell.append(" ")

    def handle_data(self, data):
        if self._cell is not None:
            self._cell.append(data)

    def handle_endtag(self, tag):
        if tag in ("td", "th") and self._cell is not None and self._row is not None:
            text = " ".join("".join(self._cell).split())
            colspan = 1
            try:
                colspan = max(1, int(self._attrs.get("colspan") or 1))
            except (TypeError, ValueError):
                colspan = 1
            self._row.append({"text": text, "colspan": colspan})
            self._cell = None
        elif tag == "tr" and self._row is not None:
            if any(cell["text"] for cell in self._row):
                self.rows.append(self._row)
            self._row = None


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _num(value):
    number = float(value or 0)
    return int(number) if abs(number - round(number)) < 1e-9 else number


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
        if not isinstance(row, dict) or row.get("duplicate_of") or row.get("is_duplicate"):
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
    status = load_json(TRACKING / "extraction_status.json", {})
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


def _clean_lines(text: str) -> list[str]:
    lines = []
    for raw in str(text or "").replace("\r", "\n").splitlines():
        line = raw.strip()
        if not line or NOISE_RE.match(line):
            continue
        lines.append(line)
    return lines


def _clean_header_footer(text: str) -> str:
    """Strip page furniture but keep printed marks or question text.

    MinerU sometimes classifies real content as a header (for example
    2022-FEB Q5 c) or merges a printed mark into a footer.  Removing the
    usual furniture first keeps those fragments available to the parser.
    """
    value = re.sub(r"</?[A-Za-z][^>]*>", " ", str(text or ""))
    for pattern in _HEADER_NOISE_RES:
        value = pattern.sub(" ", value)
    value = " ".join(value.split()).strip()
    if not value:
        return ""
    tokens = value.split()
    if len(tokens) == 1 and (
            len(tokens[0]) <= 1
            or re.fullmatch(r"[\d\W_]+", tokens[0])):
        return ""
    tokens = [
        token for token in tokens
        if not re.fullmatch(r"\d+", token)
        and not (len(token) <= 1 and re.fullmatch(r"[\W_]+", token))
    ]
    if not tokens:
        return ""
    return " ".join(tokens)


def load_blocks(paper_id: str) -> list[dict]:
    cache = _cache_dir(paper_id)
    if cache is None:
        raise FileNotFoundError(f"MinerU cache missing for {paper_id}")
    content = [p for p in cache.rglob("*content_list*.json")
               if p.is_file() and "v2" not in p.name.lower()]
    if not content:
        raise FileNotFoundError(f"MinerU content_list.json missing for {paper_id}")
    raw = load_json(content[0], [])
    if not isinstance(raw, list):
        raw = []
    blocks = []
    for index, block in enumerate(raw):
        if not isinstance(block, dict):
            continue
        kind = str(block.get("type") or "").lower()
        caption_text = ""
        if kind == "table":
            cap = []
            value = block.get("table_caption")
            if isinstance(value, list):
                cap = [str(v) for v in value if str(v or "").strip()]
            elif value:
                cap = [str(value)]
            caption_text = "\n".join(_clean_lines("\n".join(cap)))
            text = "\n".join(
                part for part in [caption_text,
                                  str(block.get("table_body")
                                      or block.get("html") or "")]
                if part)
        elif kind == "code":
            body = str(block.get("code_body") or block.get("content")
                       or block.get("text") or "")
            # Strip real HTML tags only; keep C/C++/logic operators like "< 5".
            text = re.sub(r"</?[A-Za-z][^>]*>", " ", body)
            text = "\n".join(
                line for line in text.splitlines()
                if not re.match(r"^\s*```", line))
        elif kind in ("image", "chart"):
            cap = []
            for key in ("image_caption", "chart_caption", "image_footnote",
                        "chart_footnote"):
                value = block.get(key)
                if isinstance(value, list):
                    cap.extend(str(v) for v in value if str(v or "").strip())
                elif value:
                    cap.append(str(value))
            text = "\n".join(cap)
            caption_text = "\n".join(_clean_lines(text))
        elif kind in ("header", "footer", "page_number"):
            text = _clean_header_footer(str(block.get("text") or ""))
            if not text:
                continue
            kind = "text"
            cleaned = text
            bbox = _bbox(block)
            blocks.append({
                "index": index,
                "type": kind,
                "page": int(block.get("page_idx", 0)) + 1,
                "page_idx": int(block.get("page_idx", 0)),
                "bbox": bbox,
                "y": bbox[1],
                "x": bbox[0],
                "text": cleaned,
                "raw": block,
            })
            continue
        else:
            text = str(block.get("text") or "")
        lines = _clean_lines(text)
        cleaned = "\n".join(lines)
        bbox = _bbox(block)
        blocks.append({
            "index": index,
            "type": kind,
            "page": int(block.get("page_idx", 0)) + 1,
            "page_idx": int(block.get("page_idx", 0)),
            "bbox": bbox,
            "y": bbox[1],
            "x": bbox[0],
            "text": cleaned,
            "caption": caption_text,
            "raw": block,
        })
    # Group rows with a small vertical tolerance so a label sitting on the
    # same visual line as an equation sorts before it (x order) instead of
    # depending on a 1-unit y difference.
    blocks.sort(key=lambda b: (b["page_idx"], int(round(b["y"] / 4.0)),
                               round(b["x"], 1), b["index"]))
    return blocks


def _strip_marks(text: str) -> tuple[str, list[float]]:
    marks: list[float] = []

    def repl(match):
        marks.append(float(match.group(1)))
        return " "

    value = TAG_RE.sub(repl, str(text or ""))
    value = MARK_RE.sub(repl, value)
    value = re.sub(r"[ \t]+", " ", value)
    return value.strip(), marks


def _topic_tags(text: str) -> list[str]:
    lowered = str(text or "").lower()
    scores: dict[str, int] = {}
    for topic, patterns in TOPIC_PATTERNS.items():
        score = 0
        for pattern in patterns:
            score += len(re.findall(pattern, lowered))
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


def _table_rows(html_text: str) -> list[dict]:
    parser = _TableHTML()
    try:
        parser.feed(html_text or "")
    except Exception:
        return []
    return [{"cells": row} for row in parser.rows]


def _next_asset_label(kind: str, counts: dict[str, int]) -> str:
    key = "table" if kind == "table" else "figure"
    counts[key] = counts.get(key, 0) + 1
    return f"{'Table' if key == 'table' else 'Figure'} {counts[key]}"


def _add_asset(store: BankStore, question_id: str, block: dict,
               cache: Path, asset_counts: dict[str, int],
               assets: list[dict], source_file: str = "") -> str | None:
    raw = block.get("raw") or {}
    kind = "table" if block["type"] == "table" else "figure"
    img_rel = str(raw.get("img_path") or "")
    src = cache / img_rel if img_rel else None
    if not src or not src.is_file():
        matches = list(cache.rglob(Path(img_rel).name)) if img_rel else []
        src = matches[0] if matches else None
    if not src or not src.is_file():
        return None
    label = _next_asset_label(kind, asset_counts)
    prefix = "T" if kind == "table" else "F"
    aid = (f"A-{question_id}-{prefix}"
           f"{asset_counts['table' if kind == 'table' else 'figure']}")
    target = store.assets_dir / f"{aid}.png"
    try:
        with Image.open(src) as image:
            image.convert("RGB").save(target, "PNG")
    except Exception:
        shutil.copy2(src, target)
    caption = str(block.get("caption") or "").strip()
    if not caption and kind != "table":
        caption = str(block.get("text") or "").strip()
    native_table = None
    if kind == "table":
        rows = _table_rows(str(raw.get("table_body") or raw.get("html") or ""))
        if rows:
            native_table = {"rows": rows}
    record = {
        "id": aid,
        "question_id": question_id,
        "kind": kind,
        "path": str(target),
        "review_path": f"../assets/{aid}.png",
        "review_original_path": f"../assets/{aid}.png",
        "source_paper": question_id.split("-Q")[0].rsplit("-A", 1)[0],
        "source_file": source_file,
        "source_page": block["page"],
        "page": block["page"],
        "bbox": block["bbox"],
        "dpi": 200,
        "sha256": hashlib.sha256(target.read_bytes()).hexdigest(),
        "caption": caption,
        "label": label,
        "treatment": "mineru_table_html" if kind == "table" else "mineru_image",
        "verdict": "pending",
        "provenance": {
            "parser": "mineru", "model": "vlm",
            "block_id": f"B{int(raw.get('_index', 0)) + 1:04d}",
            "page_idx": block["page_idx"],
        },
        "native_table": native_table,
    }
    assets.append(record)
    return aid


def _mask_math(text: str) -> str:
    """Mask characters inside $...$ math spans without changing length."""
    out = []
    in_math = False
    for ch in text:
        if ch == "$":
            in_math = not in_math
            out.append(ch)
        elif in_math and ch != "\n":
            out.append("x")
        else:
            out.append(ch)
    return "".join(out)


def _split_options(text: str) -> tuple[str, dict[str, str], list[str]]:
    """Split an objective question into stem and A-D option text."""
    lines = [line.strip() for line in str(text or "").splitlines()
             if line.strip()]
    cleaned = "\n".join(lines)
    masked = _mask_math(cleaned)
    # Prefer option labels that each start their own line.
    line_starts: dict[str, int] = {}
    offset = 0
    for line in masked.splitlines():
        match = re.match(r"^\s*([A-D])[.)]\s+", line)
        if match and match.group(1) not in line_starts:
            line_starts[match.group(1)] = offset + match.start(1)
        offset += len(line) + 1
    best = None
    if (all(letter in line_starts for letter in OPTION_LABELS)
            and all(line_starts[OPTION_LABELS[i]]
                    < line_starts[OPTION_LABELS[i + 1]]
                    for i in range(len(OPTION_LABELS) - 1))):
        best = tuple(line_starts[letter] for letter in OPTION_LABELS)
    # Find candidate label positions for A, B, C, D outside math spans and
    # outside parentheses, so expressions like "(A + B) \\* B" are not
    # mistaken for options.
    depth_at: list[int] = []
    depth = 0
    for ch in masked:
        depth_at.append(depth)
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth = max(0, depth - 1)
    positions: dict[str, list[int]] = {}
    for letter in OPTION_LABELS:
        pattern = re.compile(rf"(?:(?<=^)|(?<=\n)|(?<=\s)){letter}[.)]\s+")
        positions[letter] = [m.start() for m in pattern.finditer(masked)
                             if depth_at[m.start()] == 0]
    if best is None:
        for a in positions["A"]:
            for b in positions["B"]:
                if b <= a:
                    continue
                for c in positions["C"]:
                    if c <= b:
                        continue
                    for d in positions["D"]:
                        if d <= c:
                            continue
                        best = (a, b, c, d)
                        break
                    if best:
                        break
                if best:
                    break
            if best:
                break
    if best is None:
        missing = [letter for letter in OPTION_LABELS
                   if not positions.get(letter) and letter not in line_starts]
        return cleaned, {}, missing or list(OPTION_LABELS)
    a, b, c, d = best
    stem = cleaned[:a].strip()
    chunks = {
        "A": cleaned[a:b].strip(),
        "B": cleaned[b:c].strip(),
        "C": cleaned[c:d].strip(),
        "D": cleaned[d:].strip(),
    }
    options = {}
    for letter in OPTION_LABELS:
        value = re.sub(rf"^{letter}[.)]\s*", "", chunks[letter]).strip()
        options[letter] = value
    return stem, options, []


def _parse_objective(blocks: list[dict], paper: dict, cache: Path,
                     store: BankStore, all_assets: list[dict],
                     all_unsure: list[dict]) -> tuple[list[dict], dict]:
    paper_id = paper["paper_id"]
    start = None
    for i, b in enumerate(blocks):
        if b["page"] > 1 and b["type"] == "text" and any(
                re.match(r"(?i)^\s*PART\s+A\b", line)
                for line in b["text"].splitlines()):
            start = i
            break
    end = None
    for i, b in enumerate(blocks):
        if start is None or i <= start or b["type"] != "text":
            continue
        if any(re.match(r"(?i)^\s*PART\s+B\b", line)
               for line in b["text"].splitlines()) or QUESTION_HEAD_RE.search(b["text"]):
            end = i
            break
    if start is None:
        return [], {"part_a_found": False}
    if end is None:
        end = len(blocks)
    section = blocks[start:end]
    total_match = PART_A_HEAD_RE.search(section[0]["text"] if section else "")
    section_total = float(total_match.group(1)) if total_match and total_match.group(1) else None
    # Group numbered objective questions; preserve shared preambles.
    groups: dict[int, dict] = {}
    order: list[int] = []
    current: int | None = None
    pending_blocks: list[dict] = []
    pending_refs: list[int] = []

    def flush_pending() -> str:
        nonlocal pending_blocks, pending_refs
        if not pending_blocks:
            return ""
        texts = [b["text"] for b in pending_blocks if b["text"]]
        combined = "\n".join(texts).strip()
        refs = list(pending_refs)
        pending_blocks = []
        pending_refs = []
        if combined and refs:
            for number in refs:
                groups.setdefault(number, {
                    "number": number, "blocks": [], "preamble": [],
                    "assets": [], "preambles": []})
                if number not in order:
                    order.append(number)
                groups[number]["preambles"].append(combined)
            return ""
        return combined

    for block in section[1:]:
        text = block["text"].strip()
        if not text and block["type"] not in ("table", "image", "chart", "code"):
            continue
        first_line = text.splitlines()[0] if text else ""
        start_match = (QUESTION_START_RE.match(text)
                       if block["type"] == "text" else None)
        if start_match and 1 <= int(start_match.group(1)) <= 15:
            number = int(start_match.group(1))
            if number > (current or 0):
                generic_preamble = flush_pending()
                current = number
                if number not in groups:
                    groups[number] = {"number": number, "blocks": [],
                                      "preamble": [], "assets": [],
                                      "preambles": []}
                    order.append(number)
                if generic_preamble:
                    groups[number]["preambles"].append(generic_preamble)
                body = start_match.group(2).strip()
                if body:
                    groups[number]["blocks"].append({
                        **block, "text": body, "prefix": f"{number}.",
                    })
                else:
                    groups[number]["blocks"].append({**block,
                                                     "text": f"{number}."})
                continue
            if number == current and groups.get(number):
                body = start_match.group(2).strip()
                existing_lines = [line.strip()
                                  for b in groups[number]["blocks"]
                                  for line in b["text"].splitlines()]
                body_lines = body.splitlines()
                if body_lines and body_lines[0].strip() in existing_lines:
                    body = "\n".join(body_lines[1:]).strip()
                if body:
                    groups[number]["blocks"].append({**block, "text": body})
                continue
            # A lower/out-of-order number after the current question: treat as
            # continuation text only if no new question number is expected.
            continue
        pm = PREAMBLE_RE.match(first_line)
        if pm and block["type"] == "text":
            generic_preamble = flush_pending()
            if generic_preamble and current is not None:
                groups[current]["blocks"].append({
                    **block, "text": generic_preamble,
                    "prefix": groups[current]["blocks"][0].get("prefix")
                    if groups[current]["blocks"] else None,
                })
            a = int(pm.group(1))
            b = int(pm.group(2)) if pm.group(2) else a
            pending_refs = list(range(min(a, b), max(a, b) + 1))
            pending_blocks = [block]
            continue
        if pending_blocks:
            pending_blocks.append(block)
            continue
        if current is None:
            continue
        groups[current]["blocks"].append(block)
    generic_preamble = flush_pending()
    if generic_preamble and current is not None and current in groups:
        groups[current]["preambles"].append(generic_preamble)
    order = sorted(set(order) | set(groups))
    questions = []
    issues = []
    count = len(order)
    if section_total is None:
        per_question = 2.0
        marks_complete = False
        issues.append("PART A printed mark total not found; 2 marks inferred from current format")
        section_source = "format_inferred"
    elif count and section_total % count == 0:
        per_question = section_total / count
        marks_complete = True
        section_source = "printed"
    else:
        per_question = (section_total / count) if count else 2.0
        marks_complete = False
        issues.append(f"PART A printed total {section_total:g} not divisible by {count} questions")
        section_source = "section_total_div_count"
    if count != 15:
        issues.append(f"expected 15 PART A questions, found {count}")
    for number in order:
        group = groups.get(number)
        if not group:
            continue
        blocks_for_q = list(group.get("blocks") or [])
        preambles = list(group.get("preambles") or [])
        if not blocks_for_q:
            continue
        # Build original text in reading order.
        pieces = []
        for preamble in preambles:
            pieces.append(preamble)
        for block in blocks_for_q:
            if block["type"] == "text":
                pieces.append(block["text"])
            elif block["type"] == "code":
                pieces.append(block["text"])
            elif block["type"] == "table":
                pieces.append(block["text"])
            elif block["type"] in ("image", "chart") and block["text"]:
                pieces.append(block["text"])
            elif block["type"] == "equation" and block["text"]:
                pieces.append(block["text"])
        native_text = "\n".join(piece.strip() for piece in pieces if piece.strip()).strip()
        # Remove leading question number from native_text for parsing options.
        parse_text = native_text
        first_prefix = blocks_for_q[0].get("prefix")
        if first_prefix and parse_text.startswith(first_prefix):
            parse_text = parse_text[len(first_prefix):].strip()
        stem, options, missing_options = _split_options(parse_text)
        q_issues = list(issues)
        if missing_options:
            q_issues.append("missing objective option(s): " + ", ".join(missing_options))
        if not stem:
            q_issues.append("empty objective stem")
        qid = f"{paper_id}-A{number:02d}"
        asset_ids = []
        asset_counts: dict[str, int] = {}
        for block in blocks_for_q:
            if block["type"] in ("table", "image", "chart"):
                aid = _add_asset(store, qid, block, cache, asset_counts,
                                 all_assets, paper["file"])
                if aid:
                    asset_ids.append(aid)
        pages = sorted({b["page"] for b in blocks_for_q})
        marks_value = _num(per_question)
        question = {
            "id": qid,
            "source_paper": paper_id,
            "source_file": paper["file"],
            "pages": pages or [1],
            "part": "A",
            "question_no": number,
            "slot_hint": f"A{number:02d}",
            "marks": marks_value,
            "subpart_marks": [{
                "label": "objective", "marks": marks_value,
                "source": section_source,
            }],
            "marks_complete": marks_complete and not missing_options,
            "marks_basis": {
                "section_total": _num(section_total) if section_total is not None else None,
                "objective_count": count,
                "per_question": marks_value,
                "section_total_source": section_source,
            },
            "native_text": native_text,
            "native_text_blocks": [{
                "type": "text",
                "text": native_text,
                "normalised": normalize_text(native_text),
                "page": pages[0] if pages else 1,
                "bbox": blocks_for_q[0]["bbox"],
            }],
            "native_tables": [],
            "parts": [{
                "label": "objective",
                "text": native_text,
                "marks": marks_value,
                "marks_source": section_source,
                "notes": [],
                "subparts": [],
            }],
            "stem": stem,
            "options": options,
            "assets": asset_ids,
            "refs": [],
            "unresolved_refs": [],
            "topic_tags": _topic_tags(native_text),
            "duplicate_cluster": qid,
            "status": "needs_fix" if q_issues else "extracted",
            "quality_score": 0.0,
            "quality_band": "low",
            "content_hash": "",
            "parse_notes": q_issues,
            "review_notes": "; ".join(q_issues),
            "source": {"parser": "mineru", "model": "vlm"},
        }
        questions.append(question)
    return questions, {
        "part_a_found": True,
        "section_total": _num(section_total) if section_total is not None else None,
        "objective_count": count,
        "per_question": _num(per_question),
        "issues": issues,
    }


def _eq_label(text: str) -> tuple[str, str, str]:
    prefix = ""
    working = text
    array_match = ARRAY_PREFIX_RE.match(working)
    if array_match:
        candidate = working[array_match.end():]
        for pattern in ARRAY_LABEL_PATTERNS:
            match = pattern.match(candidate)
            if not match:
                continue
            raw_label = match.group(1)
            label = CIRCLED_LABELS.get(raw_label, raw_label.lower())
            rest = candidate[match.end():].strip()
            prefix = array_match.group(1)
            kind = "part" if label in "abcdefgh" else "roman"
            return kind, label, (prefix + rest).strip()
    for pattern in EQ_LABEL_PATTERNS:
        match = pattern.match(working)
        if not match:
            continue
        raw_label = match.group(1)
        label = CIRCLED_LABELS.get(raw_label, raw_label.lower())
        rest = working[match.end():].strip()
        kind = "part" if label in "abcdefgh" else "roman"
        return kind, label, rest
    return "", "", text


def _parse_structured(blocks: list[dict], paper: dict, cache: Path,
                      store: BankStore, all_assets: list[dict],
                      is_current: bool) -> tuple[list[dict], dict]:
    paper_id = paper["paper_id"]
    # Find first QUESTION heading.
    first_q = None
    for i, block in enumerate(blocks):
        if block["type"] == "text" and QUESTION_HEAD_RE.search(block["text"]):
            first_q = i
            break
    if first_q is None:
        return [], {"questions_found": 0, "error": "no QUESTION heading found"}
    section = []
    for block in blocks[first_q:]:
        if block["type"] == "text" and END_RE.search(block["text"]):
            break
        section.append(block)
    questions = []
    current: dict | None = None
    for block in section:
        if block["type"] == "text" and QUESTION_HEAD_RE.search(block["text"]):
            match = QUESTION_HEAD_RE.search(block["text"])
            number = int(match.group(1))
            if current is not None:
                questions.append(current)
            current = {
                "number": number,
                "blocks": [],
                "parts": [],
                "direct_marks": [],
                "parse_notes": [],
            }
            # Preserve any text on the same block after the heading line.
            rest = QUESTION_HEAD_RE.sub("", block["text"]).strip()
            rest_lines = [line for line in rest.splitlines() if line.strip()]
            if rest_lines:
                current["blocks"].append({**block, "text": "\n".join(rest_lines)})
            continue
        if current is None:
            continue
        # Also stop at a new END marker inside text.
        if block["type"] == "text" and END_RE.search(block["text"]):
            break
        current["blocks"].append(block)
    if current is not None:
        questions.append(current)
    parsed_questions = []
    for q in questions:
        qid = f"{paper_id}-Q{q['number']}"
        parts: list[dict] = []
        direct_marks: list[float] = []
        notes: list[str] = []
        current_part: dict | None = None
        current_sub: dict | None = None
        asset_blocks: list[dict] = []
        native_lines: list[str] = []
        pages: set[int] = set()

        def bind_part(label: str) -> dict:
            nonlocal current_part, current_sub
            # If the same label repeats immediately, keep the existing part
            # where it is clearly an OCR/duplicate heading; otherwise append.
            existing = next((p for p in parts if p["label"] == label), None)
            if existing is not None and current_part is not None and (
                    abs(len(native_lines) - current_part.get("_last_line", 0)) <= 2):
                current_part = existing
            else:
                existing = None
                current_part = {
                    "label": label, "intro": [], "marks": [],
                    "subs": [], "_last_line": len(native_lines),
                }
                parts.append(current_part)
            current_sub = None
            return current_part

        def bind_sub(label: str) -> dict:
            nonlocal current_part, current_sub
            if current_part is None:
                current_part = {
                    "label": "", "intro": [], "marks": [], "subs": [],
                    "_last_line": len(native_lines),
                }
                parts.append(current_part)
            existing = next((s for s in current_part["subs"]
                             if s["label"] == label), None)
            if existing is not None:
                current_sub = existing
            else:
                current_sub = {"label": label, "lines": [], "marks": []}
                current_part["subs"].append(current_sub)
            return current_sub

        def add_marks(values: list[float]) -> None:
            if not values:
                return
            if current_sub is not None:
                current_sub["marks"].extend(values)
            elif current_part is not None:
                current_part["marks"].extend(values)
            else:
                direct_marks.extend(values)

        for block in q["blocks"]:
            pages.add(block["page"])
            kind = block["type"]
            raw_text = block["text"]
            if kind in ("table", "image", "chart", "code"):
                asset_blocks.append(block)
                if kind == "code":
                    code_lines = raw_text.splitlines()
                    native_lines.extend(code_lines)
                    cleaned_code, code_marks = _strip_marks(raw_text)
                    add_marks(code_marks)
                    target = current_sub if current_sub is not None else current_part
                    if target is not None:
                        target.setdefault("lines", []).append(cleaned_code)
                    else:
                        q.setdefault("preamble", []).append(cleaned_code)
                elif kind == "table":
                    cap, marks = _strip_marks(raw_text.splitlines()[0] if raw_text else "")
                    add_marks(marks)
                    native_lines.append("[Table]")
                    target = current_sub if current_sub is not None else current_part
                    if target is not None:
                        target.setdefault("lines", []).append("[Table]")
                else:
                    cap, marks = _strip_marks(raw_text)
                    add_marks(marks)
                    native_lines.append(cap or "[Figure]")
                    target = current_sub if current_sub is not None else current_part
                    if target is not None:
                        target.setdefault("lines", []).append(cap or "[Figure]")
                continue
            if kind == "equation":
                latex, marks = _strip_marks(raw_text)
                label_kind, label, cleaned_eq = _eq_label(latex)
                if label_kind == "part":
                    bind_part(label)
                elif label_kind == "roman":
                    bind_sub(label)
                target = current_sub if current_sub is not None else current_part
                if cleaned_eq:
                    native_lines.append(cleaned_eq)
                    if target is not None:
                        target.setdefault("lines", []).append(cleaned_eq)
                    else:
                        q.setdefault("preamble", []).append(cleaned_eq)
                add_marks(marks)
                continue
            # text block: process line by line, preserving labels and marks.
            text = raw_text
            if not text:
                continue
            lines = text.splitlines()
            for line in lines:
                line_clean_marks, line_marks = _strip_marks(line)
                if line_clean_marks:
                    pm = PART_LABEL_RE.match(line_clean_marks)
                    rm = ROMAN_LABEL_RE.match(line_clean_marks)
                    if pm:
                        label = pm.group(1).lower()
                        bind_part(label)
                        body = line_clean_marks[pm.end():].strip()
                        if body:
                            current_part["intro"].append(body)
                    elif rm:
                        label = rm.group(1).lower()
                        bind_sub(label)
                        body = line_clean_marks[rm.end():].strip()
                        if body:
                            current_sub["lines"].append(body)
                    else:
                        target = current_sub if current_sub is not None else current_part
                        if target is not None:
                            target.setdefault("lines", []).append(line_clean_marks)
                        else:
                            q.setdefault("preamble", []).append(line_clean_marks)
                add_marks(line_marks)
                if line_clean_marks:
                    native_lines.append(line_clean_marks)
                else:
                    # preserve standalone mark lines in native text if desired
                    if line_marks:
                        native_lines.append(f"({'/'.join(str(_num(m)) for m in line_marks)} marks)")
                if current_part is not None:
                    current_part["_last_line"] = len(native_lines)
        # Build top-level part summary.
        parts_out = []
        for part in parts:
            # A mark line printed once after the final subpart usually carries
            # the total for the whole part, not the last subpart alone.  Move
            # it to part-level marks when every earlier subpart is unmarked.
            if (part["subs"] and not part["marks"]
                    and len(part["subs"]) > 1
                    and part["subs"][-1]["marks"]
                    and all(not sub["marks"] for sub in part["subs"][:-1])):
                part["marks"].extend(part["subs"][-1]["marks"])
                part["subs"][-1]["marks"] = []
            sub_total = sum(sum(s["marks"]) for s in part["subs"])
            direct_total = sum(part["marks"])
            total_part = direct_total + sub_total
            sub_list = []
            for sub in part["subs"]:
                sub_list.append({
                    "label": sub["label"],
                    "marks": _num(sum(sub["marks"])),
                    "text": "\n".join(sub.get("lines") or []),
                })
            text_lines = list(part.get("intro") or [])
            text_lines.extend(part.get("lines") or [])
            for sub in part["subs"]:
                text_lines.extend(sub.get("lines") or [])
            parts_out.append({
                "label": part["label"] or "answer",
                "marks": _num(total_part),
                "marks_source": "mineru_nested" if sub_total else "mineru_inline",
                "direct_marks": [_num(m) for m in part["marks"]],
                "text": "\n".join(text_lines),
                "subparts": sub_list,
            })
        question_direct = sum(direct_marks)
        if not parts_out:
            parts_out = [{
                "label": "answer",
                "marks": _num(question_direct),
                "marks_source": "mineru_inline",
                "direct_marks": [_num(m) for m in direct_marks],
                "text": "\n".join(q.get("preamble") or []),
                "subparts": [],
            }]
            question_direct = 0.0
        total_marks = sum(float(p["marks"]) for p in parts_out) + question_direct
        top_parts = []
        for p in parts_out:
            if p["label"] == "answer" and not p["subparts"]:
                label = "answer"
            else:
                label = p["label"]
            top_parts.append({
                "label": label,
                "marks": p["marks"],
                "source": p["marks_source"],
            })
        q_notes: list[str] = []
        if total_marks <= 0:
            q_notes.append("no marks found")
        for part in parts_out:
            if part["label"] not in ("answer",) and float(part["marks"]) <= 0:
                q_notes.append(f"part {part['label']} has no marks")
        labels = [p["label"] for p in parts_out]
        dupes = [label for label, count in Counter(labels).items() if count > 1]
        if dupes:
            q_notes.append("duplicate part label(s): " + ", ".join(dupes))
        native_text = "\n".join(native_lines).strip()
        if not native_text:
            q_notes.append("empty question text")
        # Assets.
        asset_ids = []
        asset_counts: dict[str, int] = {}
        for block in asset_blocks:
            if block["type"] in ("table", "image", "chart"):
                aid = _add_asset(store, qid, block, cache, asset_counts,
                                 all_assets, paper["file"])
                if aid:
                    asset_ids.append(aid)
            # code blocks are included in native text; not image assets
        q_obj = {
            "id": qid,
            "source_paper": paper_id,
            "source_file": paper["file"],
            "pages": sorted(pages) or [1],
            "part": "B",
            "question_no": q["number"],
            "slot_hint": f"Q{q['number']}",
            "marks": _num(total_marks),
            "subpart_marks": top_parts,
            "marks_complete": bool(total_marks > 0 and not q_notes),
            "native_text": native_text,
            "native_text_blocks": [{
                "type": "text",
                "text": native_text,
                "normalised": normalize_text(native_text),
                "page": min(pages) if pages else 1,
                "bbox": q["blocks"][0]["bbox"] if q["blocks"] else [0, 0, 0, 0],
            }],
            "native_tables": [],
            "parts": parts_out,
            "stem": "",
            "assets": asset_ids,
            "refs": [],
            "unresolved_refs": [],
            "topic_tags": _topic_tags(native_text),
            "duplicate_cluster": qid,
            "status": "needs_fix" if q_notes else "extracted",
            "quality_score": 0.0,
            "quality_band": "low",
            "content_hash": "",
            "parse_notes": q_notes,
            "review_notes": "; ".join(q_notes),
            "source": {
                "parser": "mineru", "model": "vlm",
                "era": "current" if is_current else "legacy_structured",
            },
        }
        parsed_questions.append(q_obj)
    return parsed_questions, {
        "questions_found": len(parsed_questions),
        "marks_total": _num(sum(float(q["marks"]) for q in parsed_questions)),
    }


def load_audit() -> dict:
    data = load_json(AUDIT_PATH, {})
    return data if isinstance(data, dict) else {}


def _part_total(part: dict) -> float:
    sub_total = sum(float(sub.get("marks") or 0)
                    for sub in part.get("subparts") or [])
    direct = sum(float(value) for value in part.get("direct_marks") or [])
    if part.get("subparts"):
        return sub_total + direct
    if part.get("direct_marks"):
        return direct
    return float(part.get("marks") or 0)


def _recompute_question(question: dict) -> None:
    parts = question.get("parts") or []
    if not parts:
        return
    top = []
    for part in parts:
        total = _num(_part_total(part))
        part["marks"] = total
        for sub in part.get("subparts") or []:
            sub["marks"] = _num(sub.get("marks") or 0)
        source = part.get("marks_source") or (
            "mineru_nested" if part.get("subparts") else "mineru_inline")
        top.append({
            "label": part.get("label") or "answer",
            "marks": total,
            "source": source,
        })
    question["subpart_marks"] = top
    question["marks"] = _num(sum(float(part["marks"]) for part in top))


def _apply_rewrite(question: dict, rewrite: dict) -> None:
    parts = []
    for source_part in rewrite.get("parts") or []:
        subs = []
        for source_sub in source_part.get("subparts") or []:
            subs.append({
                "label": str(source_sub.get("label") or ""),
                "marks": _num(source_sub.get("marks") or 0),
                "text": str(source_sub.get("text") or ""),
                "marks_source": "page_image_verified",
            })
        direct = [] if subs else [_num(source_part.get("marks") or 0)]
        parts.append({
            "label": str(source_part.get("label") or "answer"),
            "marks": _num(source_part.get("marks") or 0),
            "marks_source": "page_image_verified",
            "direct_marks": direct,
            "text": str(source_part.get("text") or ""),
            "subparts": subs,
        })
    native = str(rewrite.get("native_text")
                 or question.get("native_text") or "").strip()
    question["parts"] = parts
    question["native_text"] = native
    old_block = (question.get("native_text_blocks") or [{}])[0]
    question["native_text_blocks"] = [{
        "type": "text",
        "text": native,
        "normalised": normalize_text(native),
        "page": old_block.get("page", (question.get("pages") or [1])[0]),
        "bbox": old_block.get("bbox", [0, 0, 0, 0]),
    }]
    question["marks_complete"] = True
    question["parse_notes"] = []
    evidence = rewrite.get("evidence")
    if isinstance(evidence, list):
        evidence = ", ".join(str(item) for item in evidence)
    notes = list(question.get("audit_notes") or [])
    note = (f"question text and marks restored from source ({evidence})"
            + (f" - {rewrite.get('note')}" if rewrite.get("note") else ""))
    if note not in notes:
        notes.append(note)
    question["audit_notes"] = notes
    question["review_notes"] = "; ".join(notes)
    question["status"] = "extracted"
    question["stem"] = ""
    question["options"] = {}
    question["topic_tags"] = _topic_tags(native)
    _recompute_question(question)


def _apply_correction(question: dict, correction: dict) -> bool:
    label = str(correction.get("part") or "")
    sub_label = str(correction.get("subpart") or "")
    value = _num(correction.get("marks") or 0)
    part = next((item for item in question.get("parts") or []
                 if item.get("label") == label), None)
    if part is None or value <= 0:
        return False
    evidence = str(correction.get("evidence") or "")
    if sub_label:
        sub = next((item for item in part.get("subparts") or []
                    if item.get("label") == sub_label), None)
        if sub is None:
            return False
        sub["marks"] = value
        target = f"part {label}.{sub_label}"
    else:
        part["direct_marks"] = [value]
        target = f"part {label}"
    part["marks_source"] = "page_image_verified"
    notes = list(question.get("parse_notes") or [])
    for marker in correction.get("clear_notes") or []:
        notes = [note for note in notes if marker not in note]
    question["parse_notes"] = notes
    audit_notes = list(question.get("audit_notes") or [])
    note = (f"{target}: mark {value} verified from source ({evidence})"
            + (f" - {correction.get('note')}"
               if correction.get("note") else ""))
    if note not in audit_notes:
        audit_notes.append(note)
    question["audit_notes"] = audit_notes
    question["review_notes"] = "; ".join(notes + audit_notes)
    if question.get("status") in ("extracted", "needs_fix"):
        question["status"] = "needs_fix" if notes else "extracted"
    return True


def _apply_note(question: dict, entry: dict) -> None:
    note = str(entry.get("note") or "").strip()
    if not note:
        return
    notes = list(question.get("parse_notes") or [])
    if note not in notes:
        notes.append(note)
    question["parse_notes"] = notes
    audit_notes = list(question.get("audit_notes") or [])
    marker = f"source note recorded ({entry.get('evidence', '')})"
    if marker not in audit_notes:
        audit_notes.append(marker)
    question["audit_notes"] = audit_notes
    question["review_notes"] = "; ".join(notes + audit_notes)
    question["status"] = "needs_fix"
    question["marks_complete"] = False


def apply_audit(questions: list[dict], audit: dict) -> dict:
    by_id = {question["id"]: question for question in questions}
    applied = {"corrections": 0, "rewrites": 0, "notes": 0}
    for rewrite in audit.get("rewrites") or []:
        question = by_id.get(str(rewrite.get("question_id") or ""))
        if question is None:
            continue
        _apply_rewrite(question, rewrite)
        applied["rewrites"] += 1
    for correction in audit.get("corrections") or []:
        question = by_id.get(str(correction.get("question_id") or ""))
        if question is None:
            continue
        if _apply_correction(question, correction):
            applied["corrections"] += 1
    for entry in audit.get("question_notes") or []:
        question = by_id.get(str(entry.get("question_id") or ""))
        if question is None:
            continue
        _apply_note(question, entry)
        applied["notes"] += 1
    for question in questions:
        _recompute_question(question)
        notes = list(question.get("parse_notes") or [])
        if question.get("status") in ("extracted", "needs_fix"):
            question["status"] = "needs_fix" if notes else "extracted"
        question["marks_complete"] = bool(
            question.get("marks") and float(question["marks"]) > 1e-9
            and not notes
            and all(float(part.get("marks") or 0) > 0
                    for part in question.get("parts") or []))
    return applied


def parse_paper(paper: dict, store: BankStore,
                all_assets: list[dict]) -> tuple[list[dict], dict, list[dict]]:
    paper_id = paper["paper_id"]
    cache = _cache_dir(paper_id)
    blocks = load_blocks(paper_id)
    # Check format from headings on pages > 1.  Some VLM outputs omit the
    # explicit PART B heading; PART A still marks the current two-part format
    # and PART B then starts at the first QUESTION heading.
    has_part_a = any(
        b["page"] > 1 and b["type"] == "text" and any(
            re.match(r"(?i)^\s*PART\s+A\b", line)
            for line in b["text"].splitlines())
        for b in blocks)
    has_part_b = any(
        b["page"] > 1 and b["type"] == "text" and any(
            re.match(r"(?i)^\s*PART\s+B\b", line)
            for line in b["text"].splitlines())
        for b in blocks)
    is_current = bool(has_part_a or has_part_b)
    questions: list[dict] = []
    paper_info = {
        "paper": paper_id,
        "file": paper["file"],
        "pages": paper["pages"],
        "format": "current Part A + Part B" if is_current else "legacy structured",
    }
    unsure: list[dict] = []
    if is_current:
        obj_questions, obj_info = _parse_objective(blocks, paper, cache,
                                                   store, all_assets,
                                                   unsure)
        part_b_start = next(
            (i for i, b in enumerate(blocks)
             if b["type"] == "text" and (
                 any(re.match(r"(?i)^\s*PART\s+B\b", line)
                     for line in b["text"].splitlines())
                 or QUESTION_HEAD_RE.search(b["text"]))),
            None)
        if part_b_start is None:
            part_b_start = 0
        struct_questions, struct_info = _parse_structured(
            blocks[part_b_start:], paper, cache, store, all_assets,
            is_current=True)
        questions.extend(obj_questions)
        questions.extend(struct_questions)
        paper_info.update({
            "part_a": obj_info,
            "part_b": struct_info,
            "objective_questions": len(obj_questions),
            "structured_questions": len(struct_questions),
        })
    else:
        struct_questions, struct_info = _parse_structured(
            blocks, paper, cache, store, all_assets, is_current=False)
        questions.extend(struct_questions)
        paper_info.update({
            "structured_questions": len(struct_questions),
            "part_b": struct_info,
        })
    return questions, paper_info, unsure


def _write_marks_csv(questions: list[dict], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["paper", "question_id", "question_no", "part",
                         "marks", "status", "parts", "notes"])
        for q in questions:
            writer.writerow([
                q["source_paper"], q["id"], q["question_no"], q["part"],
                q["marks"], q["status"],
                ";".join(
                    f"{part.get('label', '')}={part.get('marks')}"
                    for part in q.get("subpart_marks") or []),
                "; ".join(q.get("parse_notes") or []),
            ])


def _write_paper_index(index: dict, review_dir: Path) -> Path:
    groups: dict[str, list[dict]] = {}
    for question in index.get("questions") or []:
        groups.setdefault(question["source_paper"], []).append(question)
    rows = []
    for paper, questions in sorted(groups.items()):
        links = ", ".join(
            f"<a href='index.html#{q['id']}'>{q['id']}</a>"
            for q in questions)
        marks = sum(float(q.get("marks") or 0) for q in questions)
        needs = sum(1 for q in questions if q.get("status") == "needs_fix")
        rows.append(
            f"<tr><td>{paper}</td><td>{len(questions)}</td>"
            f"<td>{_num(marks)}</td><td>{needs}</td><td>{links}</td></tr>")
    page = """<!doctype html>
<html><head><meta charset="utf-8">
<title>CSC510 bank — by paper</title>
<style>
body { font-family: Arial, sans-serif; margin: 2rem; }
table { border-collapse: collapse; }
td, th { border: 1px solid #aaa; padding: .3rem .5rem; }
</style></head><body>
<h1>CSC510 bank — by paper</h1>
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
        "# CSC510 — Gate A bank review",
        "",
        f"Generated: {report['generated_on']}",
        "Status: **pending owner approval**",
        "",
        "## Counts",
        "",
        f"- Papers processed: {counts['papers']} of {counts['papers_expected']}",
        f"- Questions: {counts['questions']} "
        f"({counts.get('objective_questions', 0)} objective PART A + "
        f"{counts.get('structured_questions', 0)} structured PART B/legacy)",
        f"- Status: {counts['extracted']} extracted, "
        f"{counts['needs_fix']} needs_fix, 0 rejected",
        f"- Marks captured: {counts['marks_total']}",
        f"- Assets: {counts['assets']}",
        f"- Exact duplicate clusters: {counts['duplicate_clusters']}",
        f"- Near-duplicate pairs (review aid): {counts['near_duplicate_pairs']}",
        f"- Open unsure items: {counts['unsure']}",
        "",
        "## Papers",
        "",
        "| Paper | Format | Questions | Marks | Needs fix |",
        "|---|---|---:|---:|---:|",
    ]
    for row in report["papers"]:
        lines.append(
            f"| {row['paper']} | {row.get('format', '')} | "
            f"{row['questions']} | {row['marks']} | {row['needs_fix']} |")
    lines += ["", "## Needs fix", ""]
    needs = report.get("needs_fix") or []
    if not needs:
        lines.append("None.")
    for row in needs[:300]:
        lines.append(
            f"- `{row['id']}` ({row['marks']} marks): "
            + "; ".join(row["reasons"]))
    if len(needs) > 300:
        lines.append(f"- … and {len(needs) - 300} more in `gate1_report.json`")
    audit = report.get("audit") or {}
    lines += [
        "",
        "## Source corrections (source-verified)",
        "",
        f"- Audit file: `{audit.get('source', '')}` "
        f"({audit.get('applied', {}).get('corrections', 0)} mark corrections, "
        f"{audit.get('applied', {}).get('rewrites', 0)} text/structure "
        "rewrites).",
    ]
    for item in audit.get("notes") or []:
        lines.append(f"- {item}")
    for item in audit.get("corrections") or []:
        part = str(item.get("part") or "")
        sub = str(item.get("subpart") or "")
        label = part + (f".{sub}" if sub else "")
        lines.append(
            f"- `{item.get('question_id')}` part {label}: "
            f"{item.get('marks')} marks from "
            f"`{item.get('evidence')}`."
            + (f" {item.get('note')}" if item.get("note") else ""))
    for item in audit.get("rewrites") or []:
        evidence = item.get("evidence")
        if isinstance(evidence, list):
            evidence = ", ".join(str(value) for value in evidence)
        lines.append(
            f"- `{item.get('question_id')}` rewrite from `{evidence}`: "
            f"{item.get('note', '')}")
    for item in audit.get("question_notes") or []:
        lines.append(
            f"- `{item.get('question_id')}` note from "
            f"`{item.get('evidence')}`: {item.get('note')}")
    lines += [
        "",
        "## Unsure items",
        "",
    ]
    for item in report.get("unsure") or []:
        marker = "blocking" if item.get("blocking") else "non-blocking"
        lines.append(
            f"- ({marker}) {item.get('item')}"
            + (f" [{item.get('paper')}]" if item.get("paper") else ""))
    lines += [
        "",
        "## Notes grounding requirement",
        "",
        "- Owner supplied 8 CSC510 lecture note files (5 PPTX, 3 PDF; 172 "
        "slides/pages) copied to `data/lecturedecks/CSC510/` and parsed with "
        "MinerU vlm.",
        "- Parsed notes corpus: `data/tracking/csc510/notes/notes_corpus.json` "
        f"({report.get('notes_chunks', 0)} grounding chunks); notes report: "
        "`data/tracking/csc510/V1_NOTES_REPORT.md`.",
        "- V4 answers must be grounded in this notes corpus (cite note title "
        "and slide/page) and remain `model_unofficial` unless independently "
        "`solver_verified`; no official CSC510 marking scheme was supplied.",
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
        "and record owner approval in `bank/approvals.json`.",
        "",
    ]
    return "\n".join(lines)


def build(paper_ids: list[str] | None = None) -> dict:
    papers = load_papers()
    wanted = {p.upper() for p in paper_ids or []}
    if wanted:
        papers = [p for p in papers if p["paper_id"].upper() in wanted]
    store = BankStore(BANK).ensure()
    # Clear stale bank questions/assets before a clean rebuild.
    for folder in (store.questions_dir, store.assets_dir):
        for path in list(folder.glob("*")):
            if path.is_file() and path.suffix in {".json", ".png", ".jpg"}:
                path.unlink()
    all_questions: list[dict] = []
    all_assets: list[dict] = []
    paper_rows: list[dict] = []
    all_unsure: list[dict] = []
    for paper in papers:
        questions, info, unsure = parse_paper(paper, store, all_assets)
        paper_rows.append(info)
        all_unsure.extend(unsure)
        all_questions.extend(questions)
    audit = load_audit()
    applied_audit = apply_audit(all_questions, audit)
    by_paper: dict[str, list[dict]] = {}
    for question in all_questions:
        by_paper.setdefault(question["source_paper"], []).append(question)
    for row in paper_rows:
        questions_for_paper = by_paper.get(row["paper"], [])
        total = sum(float(question.get("marks") or 0)
                    for question in questions_for_paper)
        row["questions"] = len(questions_for_paper)
        row["marks"] = _num(total)
        row["needs_fix"] = sum(1 for question in questions_for_paper
                               if question.get("status") == "needs_fix")
        row["marks_total_mismatch"] = abs(total - 100.0) > 1e-9
        if row["marks_total_mismatch"]:
            all_unsure.append({
                "stage": "V2_bank", "paper": row["paper"],
                "item": f"Parsed question marks total {_num(total)} != 100 "
                        "after source-verified audit corrections; marks need "
                        "Gate A review (not invented).",
                "blocking": False,
            })
    # Duplicate clusters and final status/quality.
    exact_clusters = [row for row in cluster_duplicates(all_questions)
                      if row["count"] > 1]
    duplicate_lookup = duplicate_map(all_questions)
    asset_lookup = {asset["id"]: asset for asset in all_assets}
    for question in all_questions:
        question["duplicate_cluster"] = duplicate_lookup.get(
            question["id"], question["id"])
        question["content_hash"] = question_content_hash(question)
        question["quality_score"] = quality_score(question, asset_lookup)
        question["quality_band"] = quality_band(question["quality_score"])
        store.save_question(question)
    for asset in all_assets:
        paper_qid = asset["question_id"]
        asset["source_paper"] = next(
            (q["source_paper"] for q in all_questions
             if q["id"] == paper_qid), asset["source_paper"])
        store.save_asset(asset)
    near_pairs = near_duplicate_pairs(all_questions)
    # Unsure items.
    notes_corpus = load_json(NOTES_CORPUS, {})
    notes_chunks = int(notes_corpus.get("chunk_count") or 0)
    all_unsure.extend(audit.get("unsure") or [])
    all_unsure.extend([
        {"stage": "V2_bank", "item": "Gate A owner review pending.",
         "blocking": True},
        {"stage": "V2_bank", "item": "No official CSC510 marking scheme was "
         "supplied; answers must remain model_unofficial or solver_verified "
         "and notes-grounded.", "blocking": False},
        {"stage": "V2_bank", "item": (
            "Lecture notes coverage gap: the 8 supplied notes cover "
            "propositional/predicate logic, logical equivalences, rules of "
            "inference, sets, relations and functions, but some past-paper "
            "questions assess grammars/automata and Hoare-triple program "
            "correctness not present in those notes. Answers for those "
            "topics cannot be based on the supplied notes unless the owner "
            "supplies additional notes or accepts a noted fallback."),
         "blocking": True},
    ])
    statuses = Counter(q["status"] for q in all_questions)
    counts = {
        "papers": len(paper_rows),
        "papers_expected": len(load_papers()),
        "papers_missing": len(load_papers()) - len(paper_rows),
        "papers_incomplete": sum(1 for row in paper_rows
                                 if row.get("marks_total_mismatch")),
        "questions": len(all_questions),
        "objective_questions": sum(1 for q in all_questions
                                   if q.get("part") == "A"),
        "structured_questions": sum(1 for q in all_questions
                                    if q.get("part") != "A"),
        "extracted": statuses.get("extracted", 0),
        "needs_fix": statuses.get("needs_fix", 0),
        "approved": 0,
        "rejected": 0,
        "assets": len(all_assets),
        "references": sum(len(q.get("refs") or []) for q in all_questions),
        "unresolved_references": sum(
            len(q.get("unresolved_refs") or []) for q in all_questions),
        "duplicate_clusters": len(exact_clusters),
        "near_duplicate_pairs": len(near_pairs),
        "unsure": len(all_unsure),
        "marks_total": _num(sum(float(q.get("marks") or 0)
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
        "notes": {
            "manifest": "data/tracking/csc510/notes_manifest.json",
            "corpus": "data/tracking/csc510/notes/notes_corpus.json",
            "notes_count": int(notes_corpus.get("notes_count") or 0),
            "chunk_count": notes_chunks,
        },
        "papers": paper_rows,
        "missing_papers": [],
        "questions": [{
            "id": q["id"], "source_paper": q["source_paper"],
            "part": q["part"], "question_no": q["question_no"],
            "slot_hint": q.get("slot_hint"),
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
    audit_summary = {
        "source": "src/subjects/csc510/mark_audit.json",
        "applied": applied_audit,
        "notes": audit.get("notes") or [],
        "corrections": audit.get("corrections") or [],
        "rewrites": [{
            "question_id": item.get("question_id"),
            "evidence": item.get("evidence"),
            "note": item.get("note"),
        } for item in audit.get("rewrites") or []],
        "question_notes": audit.get("question_notes") or [],
        "unsure": audit.get("unsure") or [],
    }
    save_json(BANK / "corrections.json", audit_summary)
    save_json(BANK / "approvals.json", {
        "subject": SUBJECT,
        "gate_a": {"status": "pending", "by": "", "on": "", "evidence": []},
        "by_qid": {},
    })
    save_json(BANK / "answers.json", {"by_qid": {}})
    marks_csv = BANK / "review" / "marks.csv"
    _write_marks_csv(all_questions, marks_csv)
    _write_paper_index(index, store.review_dir)
    review = build_review_sheet(
        store, store.review_dir, subject=SUBJECT,
        title="CSC510 question bank")
    report = {
        "schema_version": 2,
        "subject": SUBJECT,
        "generated_on": _now(),
        "gate": "A",
        "status": "pending",
        "counts": counts,
        "topics": index["topics"],
        "notes": index["notes"],
        "notes_chunks": notes_chunks,
        "audit": audit_summary,
        "papers": paper_rows,
        "missing_papers": [],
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
    (BANK / "gate1_report.md").write_text(_gate_report_md(report),
                                          encoding="utf-8")
    # V2 report.
    lines = [
        "# CSC510 V2 — question bank",
        "",
        f"Generated: {report['generated_on']}",
        "",
        f"- Papers processed: {counts['papers']} of "
        f"{counts['papers_expected']}.",
        f"- Questions: **{counts['questions']}** "
        f"({counts['objective_questions']} objective PART A; "
        f"{counts['structured_questions']} structured PART B/legacy).",
        f"- Status: **{counts['extracted']} extracted, "
        f"{counts['needs_fix']} needs_fix, 0 rejected, 0 approved** "
        "(Gate A pending).",
        f"- Marks captured: **{counts['marks_total']}**.",
        f"- Assets: **{counts['assets']}** (MinerU images/tables linked to "
        "questions; verdict pending Gate A review).",
        f"- Exact duplicate clusters: {counts['duplicate_clusters']}; "
        f"near-duplicate pairs: {counts['near_duplicate_pairs']}.",
        f"- Notes grounding corpus: {notes_corpus.get('notes_count', 0)} "
        f"notes parsed by MinerU vlm, {notes_chunks} chunks.",
        "",
        "## Paper breakdown",
        "",
        "| Paper | Format | Questions | Marks | Needs fix |",
        "|---|---|---:|---:|---:|",
    ]
    for row in paper_rows:
        lines.append(
            f"| {row['paper']} | {row.get('format', '')} | "
            f"{row['questions']} | {row['marks']} | {row['needs_fix']} |")
    lines += [
        "",
        "## Notes grounding",
        "",
        "- Owner-supplied lecture notes (8 files: 5 PPTX, 3 PDF; 172 "
        "slides/pages) were parsed through MinerU vlm as the answer source.",
        "- Corpus: `data/tracking/csc510/notes/notes_corpus.json`; readable "
        "version `notes_corpus.md`; extraction report "
        "`data/tracking/csc510/V1_NOTES_REPORT.md`.",
        "- V4 answers must cite note titles and slide/page numbers and remain "
        "`model_unofficial` unless independently `solver_verified`.",
        "",
        "## Source corrections (source-verified)",
        "",
        f"- Audit file: `src/subjects/csc510/mark_audit.json` "
        f"({applied_audit.get('corrections', 0)} mark corrections, "
        f"{applied_audit.get('rewrites', 0)} text/structure rewrites).",
        "- Details and evidence paths are in "
        "`data/tracking/csc510/bank/gate1_report.md`; rendered source pages "
        "are under `data/tracking/csc510/page_checks/`.",
        "- One question remains `needs_fix`: `CSC510-2014-JUN-Q2` parts c) "
        "and d) share a single printed (6 marks) after d); no split was "
        "invented and Gate A owner direction is required.",
        "",
        "## Gate A",
        "",
        "- Review sheet: `data/tracking/csc510/bank/review/index.html`",
        "- By paper: `data/tracking/csc510/bank/review/index_by_paper.html`",
        "- Marks table: `data/tracking/csc510/bank/review/marks.csv`",
        "- Gate report: `data/tracking/csc510/bank/gate1_report.md` / "
        "`.json`",
        "- Bank index: `data/tracking/csc510/bank/index.json`",
        "",
        "**Gate A is pending owner review.** No answers, templates or seeds "
        "are built yet.",
        "",
    ]
    (TRACKING / "V2_REPORT.md").write_text("\n".join(lines),
                                           encoding="utf-8")
    return {"counts": counts, "review": str(review),
            "report": str(BANK / "gate1_report.md")}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--papers", nargs="*", default=None)
    args = parser.parse_args()
    result = build(args.papers)
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
