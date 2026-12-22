"""V2 question bank for ITT400, built from the MinerU V1 dossiers.

ITT400 papers have three parts:

* Part A: objective multiple-choice questions (20/30/40 questions, 1 mark each)
* Part B: structured short-answer questions
* Part C: structured problem/essay questions

The builder reads the paper-level MinerU ``full.md`` (the primary text source),
splits it into PART A/B/C and questions, and uses the normalised dossier only
for page mapping, figures/tables and asset crops.  Nothing is invented: a
question with unclear options, missing printed marks or unresolved structure is
kept as ``needs_fix`` for Gate A review.

Run:
    uv run python -m src.subjects.itt400.bank_build
    uv run python -m src.subjects.itt400.bank_build --papers ITT400-2019-DEC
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
from datetime import date, datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

from src import config
from src.bank.duplicates import (cluster_duplicates, duplicate_map,
                                 near_duplicate_pairs)
from src.bank.quality import quality_band, quality_score
from src.bank.review import build_review_sheet
from src.bank.schema import normalize_text, question_content_hash
from src.bank.store import BankStore, load_json, save_json

SUBJECT = "ITT400"
TRACKING = config.TRACKING_DIR / "itt400"
BANK = TRACKING / "bank"
REGISTER = TRACKING / "papers_register.json"
STATUS = TRACKING / "extraction_status.json"

MONTH_CODE = {
    "JANUARY": "JAN", "FEBRUARY": "FEB", "MARCH": "MAR", "APRIL": "APR",
    "MAY": "MAY", "JUNE": "JUN", "JULY": "JUL", "AUGUST": "AUG",
    "SEPTEMBER": "SEP", "OCTOBER": "OCT", "NOVEMBER": "NOV", "DECEMBER": "DEC",
}

PART_HEAD_RE = re.compile(
    r"(?mi)^\s*#{0,4}\s*PART\s+([ABC])\s*(?:\(([^)]*)\))?\s*$")
QUESTION_HEAD_RE = re.compile(r"(?mi)^\s*#{0,4}\s*QUESTION\s+(\d{1,2})\s*$")
QUESTION_NUM_RE = re.compile(r"(?m)^\s*(\d{1,3})\.\s+(?=\S)")
SUB_LABEL_RE = re.compile(r"(?m)^\s*([a-h])\s*\)\s*")
MARKS_RE = re.compile(
    r"(?:\(|\\tag\{)\s*(\d+(?:\.\d+)?)\s*marks?\s*(?:\)|\})", re.I)
NOISE_RE = re.compile(
    r"(?i)^\s*(CONFIDENTIAL|©?\s*Hak Cipta.*|CS\s*[/\\].*ITT400.*|"
    r"@?\s*Hak Cipta.*|END OF QUESTION PAPER.*)\s*$")
HEADER_RE = re.compile(r"(?i)\bPART\s+A\s*\((\d+)\s*MARKS?\)")

TOPIC_PATTERNS: dict[str, tuple[str, ...]] = {
    "data_communication": (
        r"\bdata communication", r"\bmessage\b", r"\bsender\b", r"\breceiver\b",
        r"\bprotocol", r"\btransmission medium\b", r"\bcomponents?\b"),
    "networks_topologies": (
        r"\btopolog", r"\blan\b", r"\bwan\b", r"\bman\b", r"\bmesh\b",
        r"\bstar\b", r"\bbus\b", r"\bring\b", r"\bhybrid topology\b",
        r"\bnetwork\b"),
    "osi_tcp_ip": (
        r"\bosi\b", r"\btcp/ip\b", r"\bseven\b.*\blayers?\b",
        r"\bfive\b.*\blayers?\b", r"\bapplication layer\b",
        r"\bpresentation layer\b", r"\bsession layer\b",
        r"\btransport layer\b", r"\bnetwork layer\b",
        r"\bdata link layer\b", r"\bphysical layer\b"),
    "signals": (
        r"\bsine wave\b", r"\bfrequency\b", r"\bperiod\b", r"\bphase\b",
        r"\bamplitude\b", r"\bbandwidth\b", r"\bbit rate\b", r"\bbaud\b",
        r"\bsignal\b", r"\bnoise\b", r"\battenuation\b", r"\bdistortion\b"),
    "encoding_modulation": (
        r"\bline coding\b", r"\bnrz\b", r"\brz\b", r"\bmanchester\b",
        r"\bami\b", r"\bpcm\b", r"\bqam\b", r"\bask\b", r"\bfsk\b",
        r"\bpsk\b", r"\bmodulation\b", r"\bdigital-to-analog\b",
        r"\banalog-to-digital\b"),
    "transmission_media": (
        r"\bguided\b", r"\bunguided\b", r"\btwisted[- ]pair\b",
        r"\bcoaxial\b", r"\bfiber[- ]optic\b", r"\boptical fiber\b",
        r"\bradio wave\b", r"\bmicrowave\b", r"\binfrared\b",
        r"\bpropagation\b", r"\bcable\b", r"\bantenna\b"),
    "multiplexing": (
        r"\btime[- ]division\b", r"\btime division multiplexing\b", r"\bfdm\b",
        r"\btdm\b", r"\bwdm\b", r"\bfdma\b", r"\bmux\b", r"\bmultiplex"),
    "error_control": (
        r"\berror detection\b", r"\berror correction\b", r"\bparity\b",
        r"\bcrc\b", r"\bchecksum\b", r"\bhamming\b", r"\bredundan",
        r"\bcyclic code\b", r"\bburst error\b"),
    "data_link_switching": (
        r"\bdata link\b", r"\bframe\b", r"\bethernet\b", r"\bmac\b",
        r"\bcsma\b", r"\bswitch\b", r"\bbridge\b", r"\brepeater\b",
        r"\bhub\b", r"\brouter\b", r"\bcircuit switching\b",
        r"\bpacket switching\b", r"\bmessage switching\b", r"\bvlans?\b"),
    "wireless": (
        r"\bwireless\b", r"\bwi[- ]?fi\b", r"\b802\.11\b", r"\bbluetooth\b",
        r"\bpiconet\b", r"\bscatternet\b", r"\baccess point\b", r"\bbss\b",
        r"\bess\b", r"\bcellular\b"),
    "ip_addressing": (
        r"\bipv4\b", r"\bip address\b", r"\bsubnet\b", r"\bcidr\b",
        r"\bclassful\b", r"\bclassless\b", r"\bnetwork address\b",
        r"\bbroadcast address\b", r"\bsubnet mask\b", r"\baddress block\b"),
    "network_security": (
        r"\bsecurity\b", r"\bencrypt", r"\bfirewall\b", r"\bunauthori[sz]ed\b",
        r"\bauthentication\b", r"\bdigital signature\b", r"\bmalware\b"),
}


class TableRows(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.rows: list[list[str]] = []
        self.row: list[str] | None = None
        self.cell: list[str] | None = None

    def handle_starttag(self, tag: str, attrs) -> None:
        if tag == "tr":
            self.row = []
        elif tag in ("td", "th"):
            self.cell = []
        elif tag == "br" and self.cell is not None:
            self.cell.append(" ")

    def handle_data(self, data: str) -> None:
        if self.cell is not None:
            self.cell.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag in ("td", "th") and self.cell is not None and self.row is not None:
            self.row.append(" ".join("".join(self.cell).split()))
            self.cell = None
        elif tag == "tr" and self.row is not None:
            self.rows.append(self.row)
            self.row = None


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
            "source_kind": str(row.get("source_kind") or ""),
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


def _load_json(path: Path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def _norm_key(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", text.lower()).strip()


def _page_texts(content_blocks: list[dict]) -> dict[int, str]:
    pages: dict[int, list[str]] = {}
    for block in content_blocks:
        if not isinstance(block, dict):
            continue
        if str(block.get("type") or "") not in {"text", "title", "list"}:
            continue
        text = str(block.get("text") or "")
        if not text.strip():
            continue
        page = int(block.get("page_idx") or 0)
        pages.setdefault(page, []).append(_norm_key(text))
    return {page: " ".join(parts) for page, parts in pages.items()}


def _find_pages(text: str, pages: dict[int, str]) -> list[int]:
    key = _norm_key(text)
    if not key:
        return []
    for size in (70, 45, 28, 18):
        probe = key[:size]
        hits = sorted(page + 1 for page, content in pages.items()
                      if probe and probe in content)
        if hits:
            return hits[:4]
    # fall back to a mid-string probe when the start has OCR noise
    if len(key) > 40:
        probe = key[20:50]
        hits = sorted(page + 1 for page, content in pages.items()
                      if probe and probe in content)
        if hits:
            return hits[:4]
    return []


def _clean_line(line: str) -> str:
    line = line.rstrip()
    if NOISE_RE.match(line):
        return ""
    line = re.sub(r"!\[[^\]]*\]\([^)]*\)", " ", line)
    line = line.replace("\\_", "_")
    return line.strip()


def _clean_text(text: str) -> str:
    lines = [_clean_line(line) for line in text.splitlines()]
    lines = [line for line in lines if line]
    return "\n".join(lines).strip()


def _strip_table_html(text: str) -> tuple[str, str]:
    match = re.search(r"(?is)<table\b.*?</table>", text)
    if not match:
        return text, ""
    table_html = match.group(0)
    text = text[:match.start()] + "\n" + text[match.end():]
    return text, table_html


def _table_native(table_html: str) -> dict | None:
    if not table_html:
        return None
    parser = TableRows()
    try:
        parser.feed(table_html)
    except Exception:
        return None
    rows = [row for row in parser.rows if any(cell.strip() for cell in row)]
    if not rows:
        return None
    width = max(len(row) for row in rows)
    return {"rows": [{"cells": [{"text": cell, "colspan": 1}
                                for cell in row + [""] * (width - len(row))]}
                     for row in rows]}


def _split_parts(md: str) -> dict[str, dict]:
    parts: dict[str, dict] = {}
    current: str | None = None
    for raw in md.splitlines():
        stripped = raw.strip()
        match = PART_HEAD_RE.match(stripped)
        if match:
            current = match.group(1).upper()
            parts[current] = {
                "header": match.group(2) or "",
                "lines": [],
            }
            continue
        if re.search(r"(?i)END OF QUESTION PAPER", stripped):
            current = None
            continue
        if current is not None:
            parts[current]["lines"].append(raw)
    return parts


def _topic_tags(text: str) -> list[str]:
    lowered = text.lower()
    scores: dict[str, int] = {}
    for topic, patterns in TOPIC_PATTERNS.items():
        score = sum(1 for pattern in patterns if re.search(pattern, lowered))
        if score:
            scores[topic] = score
    if not scores:
        return ["general"]
    ranked = sorted(scores.items(), key=lambda item: (-item[1], item[0]))
    tags = [ranked[0][0]]
    if len(ranked) > 1 and ranked[1][1] >= 2:
        tags.append(ranked[1][0])
    return tags


def _asset_map(cache: Path, paper_id: str) -> tuple[dict[str, dict], list[dict]]:
    """Return assets keyed by review id, plus ordered list."""
    normalized = _load_json(cache / "review" / "normalized.json", {})
    raw_assets = normalized.get("assets") or []
    mapped: dict[str, dict] = {}
    ordered: list[dict] = []
    for index, raw in enumerate(raw_assets, 1):
        raw_id = str(raw.get("asset_id") or f"A{index:03d}")
        aid = f"{paper_id}-{raw_id}"
        source_path = Path(str(raw.get("img_path") or ""))
        kind_raw = str(raw.get("kind") or "").lower()
        kind = {
            "image": "picture", "picture": "picture", "figure": "figure",
            "table": "table", "equation": "equation",
        }.get(kind_raw, "picture")
        label = str(raw.get("label") or raw.get("caption") or "").strip()
        if not label:
            label = f"{kind.title()} {index}"
        item = {
            "id": aid,
            "source_paper": paper_id,
            "source_asset_id": raw_id,
            "kind": kind,
            "label": label,
            "caption": str(raw.get("caption") or ""),
            "page": int(raw.get("page_idx") or 0) + 1,
            "bbox": raw.get("bbox") or [],
            "path": str(source_path),
            "verdict": "pending",
            "treatment": "original_crop",
        }
        mapped[aid] = item
        ordered.append(item)
    return mapped, ordered


def _copy_assets(store: BankStore, assets: list[dict],
                 unassigned: list[dict]) -> None:
    store.assets_dir.mkdir(parents=True, exist_ok=True)
    (store.root / "unassigned").mkdir(parents=True, exist_ok=True)
    for asset in assets:
        source = Path(str(asset.get("path") or ""))
        if not source.is_file():
            asset["verdict"] = "pending"
            asset["treatment"] = "missing_source"
            continue
        suffix = source.suffix.lower() or ".png"
        target = store.assets_dir / f"{asset['id']}{suffix}"
        try:
            shutil.copy2(source, target)
        except OSError:
            asset["treatment"] = "copy_failed"
            continue
        asset["path"] = str(target)
        if asset.get("question_id"):
            asset["review_original_path"] = f"../assets/{target.name}"
        else:
            unassigned_target = store.root / "unassigned" / target.name
            shutil.copy2(target, unassigned_target)
            asset["review_path"] = f"../unassigned/{target.name}"
            unassigned.append(asset)
        if asset.get("kind") == "table":
            native = _table_native(asset.get("table_html", ""))
            if native:
                asset["native_table"] = native
        store.save_asset(asset)


def _link_assets_to_block(block: str, assets: list[dict]) -> tuple[list[str], list[str]]:
    """Link assets that appear in this question block; return (asset_ids, refs)."""
    linked: list[str] = []
    raw_text = block
    # Images: MinerU full.md references images/<hash>.jpg
    for m in re.finditer(r"!\[[^\]]*\]\(([^)]+)\)", raw_text):
        target = Path(m.group(1)).name.lower()
        for asset in assets:
            source = Path(str(asset.get("path") or "")).name.lower()
            if source and source == target and asset["id"] not in linked:
                linked.append(asset["id"])
    # Tables: match the normalized table_html against the raw block
    compact_block = re.sub(r"\s+", "", raw_text).lower()
    for asset in assets:
        table_html = str(asset.get("table_html") or "")
        if not table_html:
            continue
        compact_table = re.sub(r"\s+", "", table_html).lower()
        if len(compact_table) > 40 and compact_table[:120] in compact_block:
            if asset["id"] not in linked:
                linked.append(asset["id"])
    if not linked:
        # Caption/label fallback: Figure 1 / Table 1
        for label in re.findall(r"(?i)\b(?:Figure|Table)\s+\d+\b", raw_text):
            key = normalize_text(label).lower()
            for asset in assets:
                if key in {normalize_text(asset.get("label")).lower(),
                           normalize_text(asset.get("caption")).lower()}:
                    if asset["id"] not in linked:
                        linked.append(asset["id"])
    refs = []
    for match in re.finditer(r"(?i)\b(Figure|Table)\s+(\d+)\b", raw_text):
        ref = f"{match.group(1).title()} {match.group(2)}"
        if ref not in refs:
            refs.append(ref)
    return linked, refs


def _question_base(paper_id: str, file: str, pages: list[int],
                   part: str, number: int, text: str, marks: int,
                   subparts: list[dict], stem: str, status: str,
                   notes: list[str], topic_text: str,
                   assets: list[str], refs: list[str]) -> dict:
    qid = f"{paper_id}-{part}{number}"
    blocks = [{
        "type": "text",
        "text": text,
        "normalised": normalize_text(text),
    }]
    question = {
        "id": qid,
        "source_paper": paper_id,
        "source_file": file,
        "pages": pages,
        "part": part,
        "slot": str(number),
        "question_no": number,
        "slot_hint": f"{part}{number}",
        "marks": marks,
        "subpart_marks": [
            {"label": p.get("label", ""), "marks": p.get("marks", 0),
             "source": "mineru"}
            for p in subparts
        ],
        "marks_complete": bool(subparts and all(
            p.get("marks", 0) > 0 for p in subparts)) if subparts else marks > 0,
        "stem": stem,
        "native_text": text,
        "native_text_blocks": blocks,
        "native_tables": [],
        "parts": subparts,
        "assets": assets,
        "refs": refs,
        "unresolved_refs": [],
        "topic_tags": _topic_tags(topic_text),
        "duplicate_cluster": "",
        "status": status,
        "quality_score": 0.0,
        "content_hash": "",
        "parse_notes": notes,
        "source": "mineru_vlm",
    }
    question["content_hash"] = question_content_hash(question)
    return question


def parse_part_a(part: dict, paper_id: str, file: str,
                 assets: list[dict], pages: dict[int, str],
                 unsure: list[dict]) -> list[dict]:
    text = "\n".join(part.get("lines") or [])
    header = part.get("header") or ""
    header_m = HEADER_RE.search(f"PART A ({header})")
    header_marks = int(header_m.group(1)) if header_m else None
    matches = list(QUESTION_NUM_RE.finditer(text))
    if not matches:
        unsure.append({
            "stage": "V2_bank", "paper_id": paper_id, "part": "A",
            "item": "No numbered Part A questions found in MinerU full.md.",
            "blocking": True,
        })
        return []
    questions: list[dict] = []
    numbers = [int(m.group(1)) for m in matches]
    sequential = numbers == list(range(1, len(numbers) + 1))
    expected_marks = 1
    marks_ok = True
    if header_marks is not None and matches:
        if header_marks == len(matches):
            expected_marks = 1
        elif header_marks % len(matches) == 0:
            expected_marks = header_marks // len(matches)
        else:
            marks_ok = False
    elif header_marks is None:
        marks_ok = False
    for idx, match in enumerate(matches):
        number = int(match.group(1))
        end = matches[idx + 1].start() if idx + 1 < len(matches) else len(text)
        raw = text[match.end():end].strip()
        linked, refs = _link_assets_to_block(raw, assets)
        table_html = ""
        raw, table_html = _strip_table_html(raw)
        if table_html:
            for asset in assets:
                if asset.get("kind") == "table" and (
                        asset["id"] in linked or not asset.get("table_html")):
                    asset["table_html"] = table_html
                    break
        compact = _clean_text(raw)
        notes: list[str] = []
        if not sequential:
            notes.append("Part A numbering is not sequential in MinerU text")
        if not marks_ok:
            notes.append("Part A header marks do not reconcile with question count")
        # Option splitter: A. / B. / C. / D., including inline options.
        opt_matches = list(re.finditer(
            r"(?:^|(?<=\s))([A-Da-d])[.)]\s*", raw, re.M))
        picked: list[re.Match[str]] = []
        expected = "ABCD"
        pos = 0
        for m in opt_matches:
            letter = m.group(1).upper()
            if letter == expected[pos]:
                picked.append(m)
                pos += 1
                if pos == 4:
                    break
        if len(picked) == 4:
            stem_raw = raw[:picked[0].start()].strip()
            opts: dict[str, str] = {}
            for i, letter in enumerate("ABCD"):
                start = picked[i].end()
                end = picked[i + 1].start() if i + 1 < len(picked) else len(raw)
                value = _clean_text(raw[start:end])
                # remove a trailing figure/table caption line from the option
                opts[letter] = re.sub(r"\s+", " ", value).strip()
            stem = re.sub(r"\s+", " ", _clean_text(stem_raw)).strip()
            if not stem or not all(opts[l] for l in "ABCD"):
                notes.append("Part A stem or option is empty")
        else:
            stem = re.sub(r"\s+", " ", compact).strip()
            opts = {}
            notes.append("Part A options A-D could not be parsed cleanly")
        # Strip markdown image syntax and HTML tables from displayed text
        display = _clean_text(raw)
        display = re.sub(r"\s+", " ", display).strip()
        if not display:
            notes.append("Part A text is empty")
        status = "needs_fix" if notes else "extracted"
        qpages = _find_pages(stem or display, pages)
        if not qpages:
            notes.append("page attribution not located in MinerU content list")
            status = "needs_fix"
            qpages = []
        q = _question_base(
            paper_id, file, qpages, "A", number,
            display, expected_marks, [], stem, status, notes,
            stem + " " + " ".join(opts.values()),
            linked, refs)
        q["options"] = opts
        q["unresolved_refs"] = _unresolved_for(linked, refs, assets)
        q["content_hash"] = question_content_hash(q)
        questions.append(q)
    if not sequential or not marks_ok:
        unsure.append({
            "stage": "V2_bank", "paper_id": paper_id, "part": "A",
            "item": ("Part A numbering/marks reconciliation issue: "
                     f"numbers={numbers[:3]}... count={len(numbers)}, "
                     f"header_marks={header_marks}."),
            "blocking": True,
        })
    return questions


def _unresolved_for(linked: list[str], refs: list[str],
                    assets: list[dict]) -> list[str]:
    labels = {normalize_text(a.get("label")).lower()
              for a in assets if a["id"] in linked}
    return [ref for ref in refs
            if normalize_text(ref).lower() not in labels]


def _ocr_part_marks(ocr: str, text: str, next_text: str | None = None,
                    is_last: bool = False) -> int | None:
    """Recover printed marks for a part from the local OCR corpus."""
    if not ocr or not text.strip():
        return None

    def find_pos(value: str) -> int:
        tokens = re.findall(r"[a-z0-9]+", value.lower())
        for size in (8, 6, 4):
            if len(tokens) < size:
                continue
            probe = r"[^a-z0-9]+".join(re.escape(t) for t in tokens[:size])
            match = re.search(probe, ocr, re.I)
            if match:
                return match.start()
        return -1

    start = find_pos(text)
    if start < 0:
        return None
    end = len(ocr)
    if next_text:
        nxt = find_pos(next_text)
        if nxt > start:
            end = nxt
    if not next_text or end == len(ocr):
        # stop at the next question/part heading, but do not stop at
        # END OF QUESTION PAPER because OCR often prints trailing marks after it
        heading = re.search(r"(?i)\b(?:QUESTION\s+\d+|PART\s+[ABC])\b",
                            ocr[start + 1:])
        if heading:
            end = start + 1 + heading.start()
    segment = ocr[start:end]
    values = [float(m.group(1)) for m in MARKS_RE.finditer(segment)]
    if not values:
        return None
    return int(round(sum(values)))


def parse_structured(part_key: str, part: dict, paper_id: str, file: str,
                     assets: list[dict], pages: dict[int, str],
                     unsure: list[dict], ocr_text: str = "") -> list[dict]:
    text = "\n".join(part.get("lines") or [])
    matches = list(QUESTION_HEAD_RE.finditer(text))
    if not matches:
        # fallback: some MinerU outputs put QUESTION n inline at line start
        matches = list(re.finditer(r"(?mi)^\s*QUESTION\s+(\d{1,2})\b",
                                   text))
    if not matches:
        if text.strip():
            unsure.append({
                "stage": "V2_bank", "paper_id": paper_id, "part": part_key,
                "item": "No QUESTION headings found in this part.",
                "blocking": True,
            })
        return []
    questions: list[dict] = []
    numbers = [int(m.group(1)) for m in matches]
    sequential = numbers == list(range(1, len(numbers) + 1))
    for idx, match in enumerate(matches):
        number = int(match.group(1))
        end = matches[idx + 1].start() if idx + 1 < len(matches) else len(text)
        raw = text[match.end():end].strip()
        linked, refs = _link_assets_to_block(raw, assets)
        cleaned = _clean_text(raw)
        cleaned, table_html = _strip_table_html(cleaned)
        if table_html:
            for asset in assets:
                if asset.get("kind") == "table" and (
                        asset["id"] in linked or not asset.get("table_html")):
                    asset["table_html"] = table_html
                    break
        # parse subparts
        label_matches = list(SUB_LABEL_RE.finditer(cleaned))
        subparts: list[dict] = []
        notes: list[str] = []
        if not sequential:
            notes.append(f"Part {part_key} question numbering is not sequential")
        if label_matches:
            stem = cleaned[:label_matches[0].start()].strip()
            for li, lm in enumerate(label_matches):
                label = lm.group(1).lower()
                lstart = lm.end()
                lend = (label_matches[li + 1].start()
                        if li + 1 < len(label_matches) else len(cleaned))
                body = cleaned[lstart:lend].strip()
                tokens = [float(m.group(1)) for m in MARKS_RE.finditer(body)]
                subparts.append({
                    "label": label,
                    "marks": 0,
                    "text": body,
                    "source": "mineru",
                    "_tokens": tokens,
                })
        else:
            stem = cleaned
            tokens = [float(m.group(1)) for m in MARKS_RE.finditer(cleaned)]
            subparts = [{
                "label": "",
                "marks": 0,
                "text": cleaned,
                "source": "mineru",
                "_tokens": tokens,
            }]
        # A marks line printed after the next label can drift into that part:
        # move its first token back to an unmarked previous part.
        for pi in range(1, len(subparts)):
            if not subparts[pi - 1]["_tokens"] and len(subparts[pi]["_tokens"]) > 1:
                subparts[pi - 1]["_tokens"].append(
                    subparts[pi]["_tokens"].pop(0))
        # recover missing marks from the local OCR corpus
        for pi, sp in enumerate(subparts):
            if not sp["_tokens"] and ocr_text:
                next_text = (subparts[pi + 1]["text"]
                             if pi + 1 < len(subparts) else None)
                recovered = _ocr_part_marks(
                    ocr_text, sp["text"], next_text,
                    is_last=(pi + 1 == len(subparts)))
                if recovered is not None:
                    sp["_tokens"] = [float(recovered)]
                    sp["source"] = "ocr_fallback"
        for sp in subparts:
            tokens = sp.pop("_tokens", [])
            marks = int(round(sum(tokens))) if tokens else 0
            sp["marks"] = marks
            if marks <= 0:
                label_note = sp["label"] or ""
                notes.append(
                    f"Part {part_key}{number}{label_note}: no printed marks")
        total = int(sum(int(p["marks"]) for p in subparts))
        if total <= 0:
            notes.append("Question has no positive printed marks")
        status = "needs_fix" if notes else "extracted"
        search_text = stem or SUB_LABEL_RE.sub("", cleaned, count=1)
        qpages = _find_pages(search_text, pages)
        if not qpages:
            notes.append("page attribution not located in MinerU content list")
            status = "needs_fix"
        q = _question_base(
            paper_id, file, qpages, part_key, number,
            cleaned, total, subparts, stem, status, notes,
            cleaned, linked, refs)
        q["unresolved_refs"] = _unresolved_for(linked, refs, assets)
        q["content_hash"] = question_content_hash(q)
        questions.append(q)
    if not sequential:
        unsure.append({
            "stage": "V2_bank", "paper_id": paper_id, "part": part_key,
            "item": f"Part {part_key} question numbering is not sequential: {numbers}",
            "blocking": True,
        })
    return questions


def _normalized_questions(cache: Path) -> tuple[list[dict], list[dict]]:
    normalized = _load_json(cache / "review" / "normalized.json", {})
    return list(normalized.get("questions") or []), list(normalized.get("assets") or [])


def _page_for_structured(norm_questions: list[dict], part: str, number: int,
                         pages: dict[int, str], text: str) -> list[int]:
    # normalized dossier orders Part B questions first, then Part C with -2
    for q in norm_questions:
        qid = str(q.get("question_id") or "")
        num = int(q.get("number") or 0)
        if num != number:
            continue
        suffix = qid.endswith("-2")
        if (part == "B" and not suffix) or (part == "C" and suffix):
            page = int(q.get("page_idx") or 0) + 1
            if page > 0:
                hits = _find_pages(text, pages)
                return sorted(set([page] + hits))[:4]
    return _find_pages(text, pages)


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
    unassigned_extra: list[dict] = []
    papers_done: list[dict] = []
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
        full_path = cache / "full.md"
        if not full_path.is_file():
            full_paths = list(cache.glob("full.md"))
            if not full_paths:
                all_unsure.append({
                    "stage": "V2_bank", "paper_id": paper_id,
                    "item": "MinerU full.md missing in dossier.",
                    "blocking": True,
                })
                continue
            full_path = full_paths[0]
        md = full_path.read_text(encoding="utf-8", errors="replace")
        content_blocks = _load_json(
            Path(str(_load_json(cache / "review" / "normalized.json", {}).get(
                "content_list") or "")), [])
        pages = _page_texts(content_blocks)
        ocr_path = TRACKING / "paper_text" / f"{Path(paper['file']).stem}.txt"
        ocr_text = (ocr_path.read_text(encoding="utf-8", errors="replace")
                    if ocr_path.is_file() else "")
        norm_questions, raw_assets = _normalized_questions(cache)
        asset_by_id, asset_list = _asset_map(cache, paper_id)
        # attach table HTML from normalized assets
        for asset, raw in zip(asset_list, raw_assets):
            asset["table_html"] = str(raw.get("table_html") or "")
        for a in asset_by_id.values():
            a.setdefault("table_html", "")
        sections = _split_parts(md)
        paper_questions: list[dict] = []
        for key in ("A", "B", "C"):
            if key not in sections:
                all_unsure.append({
                    "stage": "V2_bank", "paper_id": paper_id, "part": key,
                    "item": f"PART {key} heading missing from MinerU full.md.",
                    "blocking": True,
                })
                continue
            if key == "A":
                paper_questions += parse_part_a(
                    sections[key], paper_id, paper["file"], asset_list,
                    pages, all_unsure)
            else:
                qs = parse_structured(
                    key, sections[key], paper_id, paper["file"], asset_list,
                    pages, all_unsure, ocr_text=ocr_text)
                # refine structured page attribution from normalized dossier
                for q in qs:
                    hits = _page_for_structured(
                        norm_questions, key, int(q["question_no"]),
                        pages, q.get("native_text") or "")
                    if hits:
                        q["pages"] = hits
                        if q["status"] == "needs_fix" and \
                                any("page attribution" in n for n in q["parse_notes"]):
                            q["parse_notes"] = [
                                n for n in q["parse_notes"]
                                if "page attribution" not in n]
                            if not q["parse_notes"]:
                                q["status"] = "extracted"
                            q["content_hash"] = question_content_hash(q)
                paper_questions += qs
        # link assets from normalized question_index as a fallback
        for q in paper_questions:
            for asset in asset_list:
                if asset.get("question_id") == q["id"] and asset["id"] not in q["assets"]:
                    q["assets"].append(asset["id"])
        # assets assigned by normalized question_index mapping
        for raw in raw_assets:
            raw_id = str(raw.get("asset_id") or "")
            aid = f"{paper_id}-{raw_id}" if raw_id else ""
            asset = asset_by_id.get(aid)
            if not asset:
                continue
            qidx = raw.get("question_index")
            if qidx is None:
                continue
            # map normalized question index to our B/C qid
            nq = norm_questions[qidx] if isinstance(qidx, int) and 0 <= qidx < len(norm_questions) else None
            if not nq:
                continue
            num = int(nq.get("number") or 0)
            part = "C" if str(nq.get("question_id") or "").endswith("-2") else "B"
            qid = f"{paper_id}-{part}{num}"
            target = next((q for q in paper_questions if q["id"] == qid), None)
            for q in paper_questions:
                if q["id"] != qid and aid in q["assets"]:
                    q["assets"].remove(aid)
            if target and aid not in target["assets"]:
                target["assets"].append(aid)
        # ensure assets are linked before saving and compute unresolved refs
        for q in paper_questions:
            q["unresolved_refs"] = _unresolved_for(
                q["assets"], q["refs"], asset_list)
            q["content_hash"] = question_content_hash(q)
            for aid in q["assets"]:
                if aid in asset_by_id:
                    asset_by_id[aid]["question_id"] = q["id"]
        # copy/refresh assets
        for asset in asset_list:
            if asset["id"] not in asset_by_id:
                continue
            if asset.get("question_id"):
                asset["review_original_path"] = f"../assets/{Path(asset['path']).name}"
        _copy_assets(store, asset_list, unassigned_extra)
        all_assets.extend(asset_list)
        all_questions.extend(paper_questions)
        papers_done.append({
            "paper": paper_id,
            "file": paper["file"],
            "questions": len(paper_questions),
            "part_a": sum(1 for q in paper_questions if q["part"] == "A"),
            "part_b": sum(1 for q in paper_questions if q["part"] == "B"),
            "part_c": sum(1 for q in paper_questions if q["part"] == "C"),
            "marks": sum(int(q.get("marks") or 0) for q in paper_questions),
            "needs_fix": sum(1 for q in paper_questions
                             if q["status"] == "needs_fix"),
        })
    # duplicates
    exact_clusters = [c for c in cluster_duplicates(all_questions)
                      if c["count"] > 1]
    dup_map = duplicate_map(all_questions)
    for q in all_questions:
        q["duplicate_cluster"] = dup_map.get(q["id"], "")
    near_pairs = near_duplicate_pairs(all_questions)
    # quality + save
    asset_lookup = {a["id"]: a for a in all_assets}
    for q in all_questions:
        q["quality_score"] = quality_score(q, asset_lookup)
        q["quality_band"] = quality_band(q["quality_score"])
        q["duplicate_cluster"] = dup_map.get(q["id"], "")
        store.save_question(q)
    # remove stale question/asset files not in this build
    qids = {q["id"] for q in all_questions}
    aids = {a["id"] for a in all_assets}
    for path in store.questions_dir.glob("*.json"):
        if path.stem not in qids:
            path.unlink()
    for path in store.assets_dir.glob("*.json"):
        if path.stem not in aids:
            path.unlink()
    # unsure list from needs_fix questions
    for q in all_questions:
        if q["status"] == "needs_fix":
            all_unsure.append({
                "stage": "V2_bank", "paper_id": q["source_paper"],
                "question_id": q["id"], "part": q["part"],
                "item": "; ".join(q.get("parse_notes") or []) or "needs_fix",
                "blocking": True,
            })
    for item in unassigned_extra:
        all_unsure.append({
            "stage": "V2_bank", "paper_id": item["source_paper"],
            "asset_id": item["id"], "item": "Asset not linked to a question",
            "path": item.get("path", ""), "blocking": False,
        })
    all_unsure.extend([
        {"stage": "V2_bank", "item": "Gate A owner review pending.",
         "blocking": True},
        {"stage": "V2_bank", "item": "No official ITT400 answer scheme was supplied; answers must remain model_unofficial or solver_verified.",
         "blocking": False},
    ])
    statuses = Counter(q["status"] for q in all_questions)
    counts = {
        "papers": len(papers_done),
        "papers_expected": len(all_papers),
        "papers_missing": len(all_papers) - len(papers_done),
        "questions": len(all_questions),
        "extracted": statuses.get("extracted", 0),
        "needs_fix": statuses.get("needs_fix", 0),
        "approved": 0,
        "rejected": 0,
        "part_a": sum(1 for q in all_questions if q["part"] == "A"),
        "part_b": sum(1 for q in all_questions if q["part"] == "B"),
        "part_c": sum(1 for q in all_questions if q["part"] == "C"),
        "assets": len(all_assets),
        "fallback_assets": sum(1 for a in all_assets
                               if a.get("treatment") == "page_crop_fallback"),
        "references": sum(len(q.get("refs") or []) for q in all_questions),
        "unresolved_references": sum(
            len(q.get("unresolved_refs") or []) for q in all_questions),
        "duplicate_clusters": len(exact_clusters),
        "near_duplicate_pairs": len(near_pairs),
        "unsure": len(all_unsure),
        "marks_total": sum(float(q.get("marks") or 0) for q in all_questions),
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
    # markdown/csv review aids
    marks_csv = BANK / "review" / "marks.csv"
    marks_csv.parent.mkdir(parents=True, exist_ok=True)
    with marks_csv.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(["paper", "question_id", "part", "question_no",
                         "marks", "status", "parts", "notes"])
        for q in all_questions:
            writer.writerow([
                q["source_paper"], q["id"], q["part"], q["question_no"],
                q["marks"], q["status"],
                ";".join(f"{p.get('label', '')}={p.get('marks')}"
                         for p in q.get("parts") or []),
                "; ".join(q.get("parse_notes") or []),
            ])
    # review sheet
    extra_assets = []
    for item in unassigned_extra:
        extra_assets.append({
            "id": item["id"],
            "label": item.get("label") or item["id"],
            "kind": item.get("kind") or "picture",
            "page": item.get("page") or "",
            "treatment": "unassigned",
            "review_path": item.get("review_path", ""),
            "verdict": "pending",
            "source_paper": item.get("source_paper", ""),
        })
    review = build_review_sheet(
        store, store.review_dir, subject=SUBJECT,
        title="ITT400 v2 question bank", extra_assets=extra_assets)
    # gate report
    report = {
        "schema_version": 2,
        "subject": SUBJECT,
        "generated_on": _now(),
        "gate": "A",
        "status": "pending",
        "counts": counts,
        "topics": index["topics"],
        "papers": papers_done,
        "missing_papers": index["missing_papers"],
        "needs_fix": [{
            "id": q["id"], "source_paper": q["source_paper"],
            "part": q["part"], "marks": q["marks"],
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
    lines = [
        "# ITT400 v2 — Gate A bank review",
        "",
        f"Generated: {report['generated_on']}",
        "Status: **pending owner approval**",
        "",
        "## Counts",
        "",
        f"- Papers processed: {counts['papers']} of {counts['papers_expected']}",
        f"- Questions: {counts['questions']} "
        f"(Part A {counts['part_a']}, Part B {counts['part_b']}, Part C {counts['part_c']})",
        f"- Status: {counts['extracted']} extracted, {counts['needs_fix']} needs_fix, 0 rejected",
        f"- Marks captured: {counts['marks_total']:.0f}",
        f"- Assets: {counts['assets']}",
        f"- References: {counts['references']} "
        f"({counts['unresolved_references']} unresolved)",
        f"- Exact duplicate clusters: {counts['duplicate_clusters']}",
        f"- Near-duplicate pairs (review aid): {counts['near_duplicate_pairs']}",
        f"- Open unsure items: {counts['unsure']}",
        "",
        "## Papers",
        "",
        "| Paper | Questions | Part A | Part B | Part C | Marks | Needs fix |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for row in papers_done:
        lines.append(
            f"| {row['paper']} | {row['questions']} | {row['part_a']} | "
            f"{row['part_b']} | {row['part_c']} | {row['marks']} | "
            f"{row['needs_fix']} |")
    lines += ["", "## Needs fix", ""]
    if not report["needs_fix"]:
        lines.append("None.")
    for row in report["needs_fix"][:200]:
        lines.append(f"- `{row['id']}` ({row['part']}, {row['marks']} marks): "
                     + "; ".join(row["reasons"]))
    if len(report["needs_fix"]) > 200:
        lines.append(f"- … and {len(report['needs_fix']) - 200} more in `gate1_report.json`")
    lines += [
        "",
        "## Review",
        "",
        f"- Review sheet: `{review}`",
        f"- Marks table: `{marks_csv}`",
        f"- Questions: `{store.questions_dir}`",
        f"- Assets: `{store.assets_dir}`",
        "",
        "Gate A is **not approved**. Review the sheet, correct marks/assets and "
        "record the owner approval in `bank/approvals.json`.",
        "",
    ]
    (BANK / "gate1_report.md").write_text("\n".join(lines), encoding="utf-8")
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
