"""Apply the CSC520 Gate A bank review and prepare the round 2 sheet.

The owner exported ``review_decisions (8).json`` from the Gate A review sheet:
492 questions approved and 50 questions flagged ``needs_fix``.  Most needs_fix
questions have owner HTML recreations supplied on their assets; two assets have
no recreation text yet; one asset is merged into another recreation.  This
module applies the decisions, stores and renders the owner recreations,
updates the bank counts/reports and regenerates ``review/index.html`` with only
the needs-fix questions.  It never approves Gate A; the owner reviews the
rendered recreations in round 2.

Run:
    uv run python -m src.subjects.csc520.review_apply \
        --decisions "C:/path/to/review_decisions (8).json"
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import html
import json
import re
import shutil
from datetime import datetime, timezone
from pathlib import Path

from PIL import Image, ImageChops

from src import config
from src.bank.duplicates import (cluster_duplicates, duplicate_map,
                                 near_duplicate_pairs)
from src.bank.quality import quality_band, quality_score
from src.bank.review import build_review_sheet
from src.bank.schema import normalize_text, question_content_hash
from src.bank.store import BankStore, load_json, save_json

SUBJECT = "CSC520"
TRACKING = config.TRACKING_DIR / "csc520"
BANK = TRACKING / "bank"
REVIEW = BANK / "review"
OWNER_DIR = REVIEW / "owner_recreations"
DECISIONS = REVIEW / "review_decisions.json"
APPLY_REPORT = REVIEW / "review_apply_report.json"
APPLY_REPORT_MD = REVIEW / "review_apply_report.md"
ROUND2_MD = REVIEW / "ROUND2.md"
LIFECYCLE = config.PROJECT_ROOT / "subjects" / SUBJECT / "lifecycle_state.json"

HTML_RE = re.compile(r"<!DOCTYPE\s+html[\s\S]*?</html\s*>", re.I)
HTML_TAG_RE = re.compile(r"<html[\s\S]*?</html\s*>", re.I)
SVG_RE = re.compile(r"<svg[\s\S]*?</svg\s*>", re.I)
TAG_RE = re.compile(r"<[^>]+>")

# Owner comment on this asset says to ignore Figure 1, but the crop is the
# duration table needed by part a) iv).  Keep it for round 2 clarification
# instead of silently removing source data.
RETAIN_IGNORED_ASSETS: dict[str, str] = {}



def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _today() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


def _num(value):
    number = float(value or 0)
    if abs(number - round(number)) < 1e-9:
        return int(round(number))
    return round(number, 4)


def _sha256_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _owner_html(text: str) -> tuple[str, str]:
    raw = str(text or "").lstrip("\ufeff")
    match = (HTML_RE.search(raw) or HTML_TAG_RE.search(raw)
             or SVG_RE.search(raw))
    if not match:
        return "", raw.strip()
    document = match.group(0).strip()
    if document.lower().startswith("<svg"):
        document = (
            "<!doctype html><html><head><meta charset='utf-8'>"
            "<style>body{margin:0;background:#fff}svg{display:block}</style>"
            "</head><body>" + document + "</body></html>")
    note = (raw[:match.start()] + raw[match.end():]).strip()
    return document, note.strip()


def _plain_note(text: str) -> str:
    _, note = _owner_html(text)
    return re.sub(r"\s+", " ", html.unescape(TAG_RE.sub(" ", note))).strip()


def _save_owner_html(aid: str, document: str) -> Path:
    OWNER_DIR.mkdir(parents=True, exist_ok=True)
    path = OWNER_DIR / f"{aid}.html"
    path.write_text(document + "\n", encoding="utf-8")
    return path


def _trim_png(path: Path, padding: int = 12) -> None:
    if not path.is_file():
        return
    with Image.open(path) as source:
        image = source.convert("RGB")
    colour = image.getpixel((0, 0))
    background = Image.new("RGB", image.size, colour)
    diff = ImageChops.difference(image, background)
    box = diff.getbbox()
    if not box:
        return
    crop = image.crop(box)
    if padding:
        canvas = Image.new(
            "RGB", (crop.width + 2 * padding, crop.height + 2 * padding),
            colour)
        canvas.paste(crop, (padding, padding))
        canvas.save(path, "PNG")
    else:
        crop.save(path, "PNG")


def render_owner_pngs(asset_ids: list[str], *, force: bool = False) -> dict:
    written = []
    failed = []
    try:
        from playwright.sync_api import sync_playwright
    except ImportError as exc:  # pragma: no cover
        return {"written": [], "failed": [{"error": str(exc)}]}
    with sync_playwright() as playwright:
        try:
            browser = playwright.chromium.launch(
                channel="msedge", headless=True)
        except Exception:
            browser = playwright.chromium.launch(headless=True)
        try:
            page = browser.new_page(viewport={"width": 1200, "height": 1600},
                                    device_scale_factor=2)
            for aid in asset_ids:
                source = OWNER_DIR / f"{aid}.html"
                target = OWNER_DIR / f"{aid}.png"
                if not source.is_file():
                    failed.append({"asset_id": aid,
                                   "error": "owner HTML missing"})
                    continue
                if (not force and target.is_file()
                        and target.stat().st_mtime >= source.stat().st_mtime):
                    written.append(str(target))
                    continue
                try:
                    page.goto(source.resolve().as_uri())
                    page.wait_for_timeout(150)
                    metrics = page.evaluate(
                        "() => ({w: Math.max(document.body.scrollWidth, "
                        "document.documentElement.scrollWidth), "
                        "h: Math.max(document.body.scrollHeight, "
                        "document.documentElement.scrollHeight)})")
                    width = max(1200, min(int(metrics.get("w") or 0) + 40,
                                          3200))
                    height = max(300, min(int(metrics.get("h") or 0) + 40,
                                          10000))
                    page.set_viewport_size({"width": width, "height": height})
                    page.wait_for_timeout(120)
                    page.screenshot(path=str(target), full_page=False)
                    _trim_png(target)
                    written.append(str(target))
                except Exception as error:
                    failed.append({"asset_id": aid,
                                   "error": f"{type(error).__name__}: {error}"})
            page.close()
        finally:
            browser.close()
    return {"written": written, "failed": failed}


def _asset_relative(asset: dict) -> str:
    try:
        return "../" + Path(str(asset.get("path") or "")).relative_to(
            BANK).as_posix()
    except ValueError:
        return ""


def _delete_or_merge(asset: dict, plain: str) -> tuple[str, str]:
    """Return ('keep'|'delete'|'merge', reason) from an asset note."""
    aid = str(asset.get("id") or "")
    if not plain:
        return "keep", ""
    if aid in RETAIN_IGNORED_ASSETS:
        return "keep", plain
    if re.search(r"(?i)\b(delete|not related)\b", plain):
        return "delete", plain
    if re.search(r"(?i)(not\s+a?\s*figure|ignore\s+it)", plain):
        return "delete", plain
    if re.search(r"(?i)(?:table\s+\d+\s+and\s+\d+\s+are\s+in\s+1\s+recreation|"
                 r"tables?\s+\d+\s*&\s*\d+\s+in\s+one\s+recreation|"
                 r"in\s+1\s+recreation)", plain):
        return "merge", plain
    return "keep", plain


def _native_table_recreation(asset: dict) -> str:
    native = asset.get("native_table") or {}
    rows = native.get("rows") or []
    parts = ["<!DOCTYPE html>", "<html><head><meta charset='utf-8'>",
             f"<title>{html.escape(str(asset.get('label') or 'Table'))}</title>",
             "<style>body{font-family:Arial,sans-serif;margin:20px;}"
             "table{border-collapse:collapse;max-width:100%;}"
             "td{border:1px solid #000;padding:6px 10px;text-align:center;"
             "font-size:15px;}</style></head><body><table>"]
    for row in rows:
        parts.append("<tr>")
        for cell in row.get("cells") or []:
            colspan = int(cell.get("colspan") or 1)
            attr = f" colspan='{colspan}'" if colspan > 1 else ""
            parts.append(f"<td{attr}>{html.escape(str(cell.get('text') or ''))}</td>")
        parts.append("</tr>")
    parts.append("</table></body></html>")
    return "".join(parts)


def _apply_asset(asset: dict, decision: dict, question_verdict: str,
                 other_html_assets: set[str]) -> tuple[dict, str, bool, list[str]]:
    choice = str(decision.get("choice") or "use_original").strip()
    raw = str(decision.get("comment") or decision.get("notes") or "")
    owner_html, note = _owner_html(raw)
    plain = _plain_note(raw)
    if plain.startswith("```"):
        plain = ""
    asset = dict(asset)
    aid = str(asset["id"])
    asset["review_choice_original"] = choice
    asset["reviewed_on"] = _today()
    if not asset.get("review_original_path") and asset.get("path"):
        asset["review_original_path"] = _asset_relative(asset)
    notes: list[str] = []
    if (not owner_html and asset.get("native_table")
            and re.search(r"(?i)use\s+(?:the\s+)?extracted\s+table", plain)):
        owner_html = _native_table_recreation(asset)
        choice = "use_recreation"
        plain = (plain + " Recreation generated from the extracted native "
                 "table per owner instruction.").strip()
        notes.append(
            f"{aid}: generated HTML recreation from the extracted native "
            "table per owner instruction")
    action, reason = _delete_or_merge(asset, plain)
    if action == "delete":
        asset["review_choice"] = choice
        asset["review_note_text"] = reason
        asset["selected_treatment"] = "deleted"
        asset["verdict"] = "rejected"
        asset["rejected_reason"] = reason
        notes.append(f"{aid}: deleted ({reason})")
        return asset, "", False, notes
    if action == "merge":
        target = next((other for other in sorted(other_html_assets)
                       if other != aid), "")
        asset["review_choice"] = choice
        asset["review_note_text"] = reason
        asset["selected_treatment"] = "merged_recreation"
        asset["verdict"] = "rejected"
        asset["rejected_reason"] = reason
        if target:
            asset["merged_into"] = target
        notes.append(f"{aid}: covered by another recreation ({reason})")
        return asset, "", False, notes
    if aid in RETAIN_IGNORED_ASSETS and plain:
        asset["review_note_text"] = (
            f"{RETAIN_IGNORED_ASSETS[aid]} Owner note: {plain}")
        notes.append(f"{aid}: {RETAIN_IGNORED_ASSETS[aid]}")
        asset["review_choice"] = "use_original"
        asset["selected_treatment"] = "original_crop"
        asset["verdict"] = "approved"
        return asset, "", True, notes
    if owner_html and choice != "use_recreation":
        mismatch = (
            "Owner supplied an HTML recreation; recreation selected despite "
            "the use_original choice field.")
        plain = f"{plain} {mismatch}".strip() if plain else mismatch
        notes.append(f"{aid}: {mismatch}")
        choice = "use_recreation"
    asset["review_choice"] = choice
    asset["review_note_text"] = plain
    if choice == "use_recreation":
        if owner_html:
            asset["owner_recreation_html"] = f"{aid}.html"
            asset["owner_recreation_file"] = f"{aid}.png"
            asset["owner_recreation_sha256"] = _sha256_bytes(
                owner_html.encode("utf-8"))
            asset["selected_treatment"] = "html_recreation"
            asset["verdict"] = "pending"
            if not asset.get("review_note_text"):
                asset["review_note_text"] = (
                    "Owner HTML recreation saved; pending round 2 visual "
                    "approval.")
            notes.append(
                f"{aid}: owner HTML recreation saved; rendered PNG awaits "
                "round 2 visual check")
            return asset, owner_html, True, notes
        if question_verdict == "approved":
            msg = (
                "Owner selected use_recreation without HTML on an approved "
                "question; original crop retained.")
            asset["review_note_text"] = plain or msg
            asset["selected_treatment"] = "original_crop_fallback"
            asset["verdict"] = "approved"
            notes.append(f"{aid}: {msg}")
            return asset, "", True, notes
        msg = plain or (
            "Owner selected use_recreation but no HTML recreation was "
            "supplied.")
        asset["review_note_text"] = msg
        asset["selected_treatment"] = "needs_recreation"
        asset["verdict"] = "pending"
        notes.append(f"{aid}: recreation still needed ({msg})")
        return asset, "", True, notes
    if choice == "use_original":
        asset["selected_treatment"] = "original_crop"
        asset["verdict"] = "approved"
        if not asset.get("review_note_text"):
            asset["review_note_text"] = "Owner chose original crop."
        return asset, "", True, notes
    asset["verdict"] = "pending"
    asset["selected_treatment"] = "needs_review"
    asset["review_note_text"] = plain or f"Unrecognised choice {choice!r}."
    notes.append(f"{aid}: unrecognised review choice {choice!r}")
    return asset, "", True, notes


def _refresh(store: BankStore, *, render_info: dict | None = None,
             review_round: int = 1, next_review_round: int = 2,
             gate_approved: bool = False) -> dict:
    questions = list(store.questions())
    assets = list(store.assets())
    previous_index = load_json(BANK / "index.json", {})
    previous_duplicates = load_json(BANK / "duplicates.json", {})
    duplicate_clusters = cluster_duplicates(questions)
    duplicate_lookup = duplicate_map(questions)
    asset_map = {str(row["id"]): row for row in assets}
    for question in questions:
        question["duplicate_cluster"] = duplicate_lookup.get(
            question["id"], question["id"])
        question["content_hash"] = question_content_hash(question)
        linked = [asset_map[aid] for aid in question.get("assets") or []
                  if aid in asset_map
                  and asset_map[aid].get("verdict") != "rejected"]
        question["quality_score"] = quality_score(question, {
            row["id"]: row for row in linked})
        question["quality_band"] = quality_band(question["quality_score"])
        save_json(store.question_path(question["id"]), question)
    active_assets = [row for row in assets
                     if row.get("verdict") != "rejected"]
    rejected_assets = [row for row in assets
                       if row.get("verdict") == "rejected"]
    statuses = {
        "approved": sum(1 for q in questions if q["status"] == "approved"),
        "needs_fix": sum(1 for q in questions if q["status"] == "needs_fix"),
        "rejected": sum(1 for q in questions if q["status"] == "rejected"),
        "extracted": sum(1 for q in questions if q["status"] == "extracted"),
    }
    previous_by_paper = {
        str(row.get("paper")): dict(row)
        for row in previous_index.get("papers") or []
        if isinstance(row, dict)
    }
    by_paper: dict[str, dict] = {}
    for question in questions:
        paper = question["source_paper"]
        base = previous_by_paper.get(paper, {
            "paper": paper, "file": question.get("source_file", "")})
        row = by_paper.setdefault(paper, {
            **base,
            "paper": paper,
            "file": base.get("file", question.get("source_file", "")),
            "questions": 0, "marks": 0, "needs_fix": 0,
            "part_a_questions": 0, "part_b_questions": 0,
            "incomplete_source": bool(base.get("incomplete_source", False)),
            "printed_page_gaps": list(base.get("printed_page_gaps") or []),
        })
        row["questions"] += 1
        row["marks"] = _num(float(row.get("marks") or 0)
                            + float(question.get("marks") or 0))
        row["needs_fix"] += int(question["status"] == "needs_fix")
        if question.get("part") == "A":
            row["part_a_questions"] += 1
        else:
            row["part_b_questions"] += 1
    paper_order = list(previous_by_paper) or sorted(by_paper)
    papers = [by_paper[paper] for paper in paper_order if paper in by_paper]
    topics: dict[str, int] = {}
    for question in questions:
        for topic in question.get("topic_tags") or ["general"]:
            topics[topic] = topics.get(topic, 0) + 1
    near_pairs = near_duplicate_pairs(questions)
    save_json(BANK / "duplicates.json", {
        "exact": [c for c in duplicate_clusters if c["count"] > 1],
        "near": near_pairs,
    })
    needs_fix_questions = [q for q in questions
                           if q["status"] == "needs_fix"]
    unsure = []
    if not gate_approved:
        unsure.append({
            "stage": "V2_bank",
            "item": (
                f"Gate A round {next_review_round} owner review pending: "
                f"{len(needs_fix_questions)} needs_fix question(s) await "
                "owner review."),
            "blocking": True,
            "opened": _today(),
        })
        pending_marks = sorted(
            q["id"] for q in needs_fix_questions
            if q.get("part") == "A"
            and q.get("source_paper") == "CSC520-2023-FEB")
        if pending_marks:
            unsure.append({
                "stage": "V2_bank",
                "paper_id": "CSC520-2023-FEB",
                "question_ids": pending_marks,
                "item": (
                    "PART A mark total not printed on source; inferred 2 "
                    "marks per objective question awaits owner confirmation."),
                "blocking": True,
                "opened": _today(),
            })
    unsure.append({
        "stage": "V2_bank",
        "item": ("No official CSC520 answer scheme was supplied; answers "
                 "must remain model_unofficial or solver_verified."),
        "blocking": False,
        "opened": _today(),
    })
    counts = {
        "papers": len(papers),
        "papers_expected": len(previous_index.get("papers") or papers),
        "papers_missing": max(
            0, len(previous_index.get("papers") or papers) - len(papers)),
        "papers_incomplete": sum(1 for row in papers
                                 if row.get("incomplete_source")),
        "questions": len(questions),
        **statuses,
        "assets": len(active_assets),
        "rejected_assets": len(rejected_assets),
        "fallback_assets": sum(
            1 for a in active_assets
            if a.get("treatment") in ("page_crop_fallback", "page_crop_bbox")),
        "references": sum(len(q.get("refs") or []) for q in questions),
        "unresolved_references": sum(
            len(q.get("unresolved_refs") or []) for q in questions),
        "duplicate_clusters": sum(1 for row in duplicate_clusters
                                  if row["count"] > 1),
        "near_duplicate_pairs": len(near_pairs),
        "unsure": len(unsure),
        "marks_total": _num(sum(float(q.get("marks") or 0)
                                for q in questions)),
    }
    index = {
        "schema_version": previous_index.get("schema_version", 2),
        "subject": SUBJECT,
        "generated_on": _now(),
        "model": "vlm",
        "counts": counts,
        "topics": dict(sorted(topics.items())),
        "papers": papers,
        "missing_papers": [],
        "questions": [{
            "id": q["id"], "source_paper": q["source_paper"],
            "part": q["part"], "question_no": q["question_no"],
            "marks": q["marks"], "status": q["status"],
            "topic_tags": q["topic_tags"],
            "quality_score": q["quality_score"],
            "quality_band": q["quality_band"],
            "refs": q["refs"], "assets": q["assets"],
        } for q in questions],
    }
    save_json(BANK / "index.json", index)
    save_json(BANK / "unsure.json", {
        "subject": SUBJECT, "generated_on": _now(), "items": unsure})
    evidence = [
        "data/tracking/csc520/bank/review/review_decisions.json",
        "data/tracking/csc520/bank/review/review_apply_report.json",
        "data/tracking/csc520/bank/review/review_apply_report.md",
        "data/tracking/csc520/bank/review/ROUND2.md",
        "data/tracking/csc520/bank/review/all.html",
        "data/tracking/csc520/bank/review/index.html",
        "data/tracking/csc520/bank/review/owner_recreations/",
        "data/tracking/csc520/bank/approvals.json",
    ]
    if review_round >= 2:
        evidence += [
            f"data/tracking/csc520/bank/review/review_decisions_round{review_round}.json",
            f"data/tracking/csc520/bank/review/review_apply_report_round{review_round}.json",
            f"data/tracking/csc520/bank/review/review_apply_report_round{review_round}.md",
            f"data/tracking/csc520/bank/review/round{review_round}.html",
        ]
    if gate_approved:
        evidence.append("data/tracking/csc520/bank/gate1_report.md")
    if gate_approved:
        approval_note = (
            "Gate A approved by owner on " + _today()
            + f"; {len(questions)}/{len(questions)} bank questions approved, "
            "0 needs_fix, 0 rejected.")
    else:
        approval_note = (
            f"Round {review_round} applied on " + _today() + ": "
            f"{statuses['approved']}/{len(questions)} questions approved; "
            f"{statuses['needs_fix']} needs_fix questions await round "
            f"{next_review_round} owner review.")
    save_json(BANK / "approvals.json", {
        "subject": SUBJECT,
        "gate_a": {
            "status": "approved" if gate_approved else "pending",
            "by": "owner" if gate_approved else "",
            "on": _today() if gate_approved else "",
            "evidence": evidence,
            "note": approval_note,
        },
        "by_qid": {},
    })
    build_review_sheet(
        store, REVIEW, subject=SUBJECT,
        title="CSC520 v2 bank — full review",
        filename="all.html", export_name="review_decisions_all.json")
    if gate_approved:
        round_sheet = build_review_sheet(
            store, REVIEW, subject=SUBJECT,
            title="CSC520 v2 bank — Gate A approved",
            filename="index.html", export_name="review_decisions_final.json")
    else:
        round_sheet = build_review_sheet(
            store, REVIEW, subject=SUBJECT,
            title=f"CSC520 v2 bank — round {next_review_round}: needs fix only",
            only_status={"needs_fix"}, filename="index.html",
            export_name=f"review_decisions_round{next_review_round}.json")
    _write_marks_csv(questions, REVIEW)
    report = {
        "schema_version": 2,
        "subject": SUBJECT,
        "generated_on": _now(),
        "gate": "A",
        "status": "approved" if gate_approved else "pending",
        "review_round": review_round,
        "next_review_round": next_review_round,
        "counts": counts,
        "topics": index["topics"],
        "papers": papers,
        "missing_papers": [],
        "source_anomalies": [],
        "needs_fix": [{
            "id": q["id"], "source_paper": q["source_paper"],
            "part": q.get("part", ""), "marks": q["marks"],
            "reasons": q.get("parse_notes") or [],
            "assets": [{
                "id": aid,
                "selected_treatment": asset_map.get(aid, {}).get(
                    "selected_treatment", ""),
                "owner_recreation_file": asset_map.get(aid, {}).get(
                    "owner_recreation_file", ""),
            } for aid in q.get("assets") or []],
        } for q in needs_fix_questions],
        "unsure": unsure,
        "review_sheet": str(round_sheet),
        "full_review_sheet": str(REVIEW / "all.html"),
        "marks_csv": str(REVIEW / "marks.csv"),
        "questions_dir": str(store.questions_dir),
        "assets_dir": str(store.assets_dir),
        "owner_approval": {
            "required": True, "approved": gate_approved,
            "by": "owner" if gate_approved else "",
            "on": _today() if gate_approved else "",
            "note": approval_note,
        },
        "render": render_info or {},
    }
    save_json(BANK / "gate1_report.json", report)
    (BANK / "gate1_report.md").write_text(
        _gate_report_md(report), encoding="utf-8")
    return {
        "questions": len(questions),
        **statuses,
        "assets": len(active_assets),
        "rejected_assets": len(rejected_assets),
        "index": str(BANK / "index.json"),
        "review_sheet": str(round_sheet),
        "gate_a": report["status"],
        "counts": counts,
        "unsure": unsure,
    }


def _write_marks_csv(questions: list[dict], review_dir: Path) -> Path:
    path = review_dir / "marks.csv"
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["paper", "question_id", "part", "question_no",
                         "marks", "status", "parts", "notes"])
        for q in questions:
            writer.writerow([
                q["source_paper"], q["id"], q.get("part", ""),
                q.get("question_no", ""), q.get("marks", ""), q["status"],
                ";".join(f"{p.get('label', '')}={p.get('marks')}"
                         for p in q.get("parts") or []),
                "; ".join(q.get("parse_notes") or []),
            ])
    return path


def _gate_report_md(report: dict) -> str:
    counts = report["counts"]
    approved = report.get("status") == "approved"
    next_round = int(report.get("next_review_round") or 2)
    lines = [
        "# CSC520 v2 — Gate A bank review",
        "",
        f"Generated: {report['generated_on']}",
        ("Status: **approved by owner**" if approved else
         f"Status: **pending owner approval (round {next_round} needs-fix "
         "review)**"),
        "",
        "## Counts",
        "",
        f"- Papers processed: {counts['papers']} of {counts['papers_expected']}",
        f"- Questions: {counts['questions']}",
        f"- Status: {counts.get('approved', 0)} approved, "
        f"{counts['needs_fix']} needs_fix, "
        f"{counts.get('rejected', 0)} rejected, "
        f"{counts.get('extracted', 0)} extracted",
        f"- Marks captured: {counts['marks_total']}",
        f"- Assets: {counts['assets']} active "
        f"({counts.get('rejected_assets', 0)} deleted/merged, "
        f"{counts['fallback_assets']} page-crop fallbacks)",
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
    lines += ["", f"## Needs fix (round {next_round})", ""]
    if not report["needs_fix"]:
        lines.append("None.")
    for row in report["needs_fix"]:
        reasons = "; ".join(row["reasons"]) or "needs_fix"
        assets = ", ".join(
            f"{a['id']} ({a.get('selected_treatment') or 'pending'})"
            for a in row.get("assets") or [])
        lines.append(
            f"- `{row['id']}` ({row['source_paper']}, {row['marks']} marks): "
            f"{reasons}" + (f" Assets: {assets}." if assets else ""))
    lines += [
        "",
        "## Review",
        "",
        f"- Current review sheet: `{report['review_sheet']}`",
        f"- Full review sheet: `{report.get('full_review_sheet', '')}`",
        f"- Marks table: `{report['marks_csv']}`",
        f"- Questions: `{report['questions_dir']}`",
        f"- Assets: `{report['assets_dir']}`",
        "- Owner decisions round 1: "
        "`data/tracking/csc520/bank/review/review_decisions.json`",
        "- Apply report: "
        "`data/tracking/csc520/bank/review/review_apply_report.md`",
    ]
    if int(report.get("review_round") or 1) >= 2:
        rr = int(report["review_round"])
        lines += [
            f"- Owner decisions round {rr}: "
            f"`data/tracking/csc520/bank/review/review_decisions_round{rr}.json`",
            f"- Apply report round {rr}: "
            f"`data/tracking/csc520/bank/review/review_apply_report_round{rr}.md`",
            f"- Reviewed sheet snapshot round {rr}: "
            f"`data/tracking/csc520/bank/review/round{rr}.html`",
        ]
    lines += [
        "- Owner recreations: "
        "`data/tracking/csc520/bank/review/owner_recreations/`",
        "",
        ("Gate A is **approved** by the owner on "
         f"{report['owner_approval']['on']}: "
         f"{counts['approved']}/{counts['questions']} questions approved, "
         f"{counts['needs_fix']} needs_fix, {counts['rejected']} rejected. "
         "The bank is ready for V3."
         if approved else
         f"Round {report.get('review_round', 1)} decisions applied: "
         f"{counts['approved']}/{counts['questions']} questions approved; "
         f"{counts['needs_fix']} needs_fix remain in round {next_round} "
         "with rendered owner HTML recreations where supplied. Gate A is "
         "**not approved** until the owner approves the remaining "
         f"questions in round {next_round}."),
        "",
    ]
    return "\n".join(lines)


def _update_lifecycle(metadata: dict, *, review_round: int = 1,
                      next_review_round: int = 2,
                      gate_approved: bool = False) -> None:
    state = load_json(LIFECYCLE, {})
    if not state:
        return
    state["updated"] = _now()
    stage = state.setdefault("stages", {}).setdefault("V2_bank", {})
    evidence = list(stage.get("evidence") or [])
    for path in (
        "data/tracking/csc520/bank/review/review_decisions.json",
        "data/tracking/csc520/bank/review/review_apply_report.json",
        "data/tracking/csc520/bank/review/review_apply_report.md",
        "data/tracking/csc520/bank/review/ROUND2.md",
        "data/tracking/csc520/bank/review/all.html",
        "data/tracking/csc520/bank/review/owner_recreations/",
        "data/tracking/csc520/bank/approvals.json",
        "data/tracking/csc520/bank/gate1_report.md",
    ):
        if path not in evidence:
            evidence.append(path)
    stage["evidence"] = evidence
    if review_round >= 2:
        for path in (
            f"data/tracking/csc520/bank/review/review_decisions_round{review_round}.json",
            f"data/tracking/csc520/bank/review/review_apply_report_round{review_round}.json",
            f"data/tracking/csc520/bank/review/review_apply_report_round{review_round}.md",
            f"data/tracking/csc520/bank/review/round{review_round}.html",
        ):
            if path not in evidence:
                evidence.append(path)
    stage["evidence"] = evidence
    gates = state.setdefault("gates", {})
    gate_a = gates.setdefault("A", {})
    gate_evidence = list(gate_a.get("evidence") or [])
    for path in (
        "data/tracking/csc520/bank/review/review_decisions.json",
        "data/tracking/csc520/bank/review/review_apply_report.md",
        "data/tracking/csc520/bank/review/ROUND2.md",
        "data/tracking/csc520/bank/gate1_report.md",
    ):
        if path not in gate_evidence:
            gate_evidence.append(path)
    if review_round >= 2:
        for path in (
            f"data/tracking/csc520/bank/review/review_decisions_round{review_round}.json",
            f"data/tracking/csc520/bank/review/review_apply_report_round{review_round}.md",
            f"data/tracking/csc520/bank/review/round{review_round}.html",
        ):
            if path not in gate_evidence:
                gate_evidence.append(path)
    gate_a["evidence"] = gate_evidence
    if gate_approved:
        gate_a["status"] = "approved"
        gate_a["by"] = "owner"
        gate_a["on"] = _today()
        stage["status"] = "done"
        stage["blockers"] = []
        stage["notes"] = (
            "V2 bank built 2026-12-23 from 26 MinerU dossiers: 542 questions "
            "(430 PART A objective + 112 PART B structured), 2600 marks "
            "(100 per paper), 145 active assets, 1 exact duplicate cluster, "
            "25 near-duplicate pairs, 0 unresolved references. Owner round 1 "
            "review applied (492 approved, 50 needs_fix); owner round "
            f"{review_round} review applied on {_today()}: "
            f"{metadata.get('approved', 0)}/{metadata.get('questions', 542)} "
            "questions approved, 0 needs_fix, 0 rejected. Gate A approved.")
        state["stop_reason"] = "Gate A approved; V3 format next."
    else:
        gate_a["status"] = "pending"
        gate_a["by"] = ""
        gate_a["on"] = ""
        stage["status"] = "in_progress"
        stage["blockers"] = [
            f"Gate A round {next_review_round} owner approval pending: "
            f"{metadata.get('needs_fix', 0)} needs_fix question(s) remain."]
        stage["notes"] = (
            "V2 bank built 2026-12-23 from 26 MinerU dossiers: 542 questions "
            "(430 PART A objective + 112 PART B structured), 2600 marks "
            "(100 per paper), 145 active assets, 1 exact duplicate cluster, "
            "25 near-duplicate pairs, 0 unresolved references. Owner round 1 "
            "review applied (492 approved, 50 needs_fix); owner round "
            f"{review_round} review applied on {_today()}: "
            f"{metadata.get('approved', 0)}/{metadata.get('questions', 542)} "
            f"questions approved, {metadata.get('needs_fix', 0)} needs_fix "
            f"remain for round {next_review_round}. Gate A owner approval "
            "pending.")
        state["stop_reason"] = (
            f"Gate A round {next_review_round} owner review pending: "
            f"{metadata.get('needs_fix', 0)} needs_fix questions remain.")
    state["unsure"] = list(metadata.get("unsure") or [])
    bank = state.setdefault("bank", {})
    counts = metadata.get("counts") or {}
    bank.update({
        "questions": counts.get("questions", metadata.get("questions", 0)),
        "approved": counts.get("approved", metadata.get("approved", 0)),
        "needs_fix": counts.get("needs_fix", metadata.get("needs_fix", 0)),
        "rejected": counts.get("rejected", metadata.get("rejected", 0)),
        "assets": counts.get("assets", metadata.get("assets", 0)),
        "duplicate_clusters": counts.get("duplicate_clusters", 0),
    })
    save_json(LIFECYCLE, state)

def _report_md(report: dict) -> str:
    counts = report["counts"]
    lines = [
        "# CSC520 round 1 review — applied",
        "",
        f"Applied: {report['applied_on']}",
        f"Decisions exported: {report['decisions_exported_on']}",
        f"Owner decisions: `{report['decisions_file']}`",
        "",
        f"- Owner-approved questions: {counts.get('owner_approved', 0)}",
        f"- Bank-approved after round 1: {counts['approved']}",
        f"- Questions flagged needs_fix: "
        f"{counts.get('flagged_needs_fix', 0)}",
        f"- Questions in round 2: {counts['needs_fix']}",
        f"- Questions rejected: {counts['rejected']}",
        f"- Owner HTML recreations saved: {counts['asset_recreation_html']}",
        f"- Rendered recreations: {counts.get('asset_rendered', 0)}",
        f"- Render failures: {counts.get('asset_render_failed', 0)}",
        f"- Assets deleted/merged: {counts['asset_deleted']}",
        f"- Assets awaiting a recreation: "
        f"{counts.get('asset_needs_recreation', 0)}",
        f"- Assets approved / pending: {counts.get('assets_approved', 0)} / "
        f"{counts.get('assets_pending', 0)}",
        "",
        "Gate A remains **pending**. Only the needs-fix questions are shown in "
        "`review/index.html` for round 2.",
        "",
    ]
    return "\n".join(lines)


def _write_round2_md(applied: list[dict], counts: dict) -> None:
    rows = [row for row in applied if row["status"] == "needs_fix"]
    lines = [
        "# CSC520 — round 2 review (needs fix only)",
        "",
        f"Round 1: {counts.get('owner_approved', 0)} questions approved by "
        f"the owner, {counts.get('flagged_needs_fix', 0)} questions flagged "
        "`needs_fix`.",
        f"After applying the fixes, {len(rows)} questions are in the round 2 "
        "sheet. Owner HTML recreations have been rendered for review; any "
        "asset still missing recreation text is shown with `No recreation`.",
        "",
        "| Question | Review | What changed |",
        "|---|---|---|",
    ]
    for row in rows:
        note = str(row.get("note") or "").replace("|", "/")
        lines.append(
            f"| `{row['question_id']}` | {row['review_verdict']} | {note} |")
    lines += [
        "",
        "Open `data/tracking/csc520/bank/review/index.html` and export "
        "`review_decisions_round2.json` after reviewing the remaining "
        "questions and recreations.",
        "",
    ]
    ROUND2_MD.write_text("\n".join(lines), encoding="utf-8")


def apply_decisions(decisions_path: Path = DECISIONS,
                    *, render: bool = True) -> dict:
    source_path = Path(decisions_path)
    payload = load_json(source_path, {})
    if str(payload.get("subject")) != SUBJECT:
        raise SystemExit("review decisions are not for CSC520")
    if source_path.resolve() != DECISIONS.resolve():
        DECISIONS.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source_path, DECISIONS)
    decisions = payload.get("questions") or {}
    store = BankStore(BANK)
    questions = {str(row["id"]): row for row in store.questions()}
    assets = {str(row["id"]): row for row in store.assets()}
    missing = sorted(set(decisions) - set(questions))
    if missing:
        raise SystemExit(f"decisions reference missing questions: {missing}")
    if len(decisions) != len(questions):
        undecided = sorted(set(questions) - set(decisions))
        raise SystemExit(f"questions missing owner decisions: {undecided}")

    owner_html_by_asset: dict[str, str] = {}
    recreation_question_verdict: dict[str, str] = {}
    applied = []
    counts = {
        "approved": 0, "needs_fix": 0, "rejected": 0,
        "asset_recreation_html": 0, "asset_deleted": 0,
        "asset_use_original": 0, "asset_needs_recreation": 0,
    }
    for qid, decision in decisions.items():
        question = dict(questions[qid])
        verdict = str(decision.get("verdict") or "").strip()
        if verdict not in {"approved", "needs_fix", "rejected"}:
            raise SystemExit(f"{qid}: invalid verdict {verdict!r}")
        raw_comment = str(decision.get("comment")
                          or decision.get("notes") or "").strip()
        plain_q = _plain_note(raw_comment)
        if plain_q.startswith("```"):
            plain_q = ""
        question["review_verdict"] = verdict
        question["review_notes"] = plain_q
        question["review_note_text"] = plain_q
        question["reviewed_on"] = _today()
        question["review_round"] = 1
        decision_assets = decision.get("assets") or {}
        html_for_question = {
            aid for aid in question.get("assets") or []
            if _owner_html(str(
                (decision_assets.get(aid) or {}).get("comment")
                or (decision_assets.get(aid) or {}).get("notes") or ""))[0]
        }
        asset_notes: list[str] = []
        keep_assets: list[str] = []
        for aid in list(question.get("assets") or []):
            asset = assets.get(aid)
            if asset is None:
                continue
            ad_raw = decision_assets.get(aid) or {}
            ad = ad_raw if isinstance(ad_raw, dict) else {"choice": str(ad_raw)}
            asset, owner_html, keep, notes = _apply_asset(
                asset, ad, verdict, html_for_question)
            asset_notes.extend(notes)
            if owner_html:
                owner_html_by_asset[aid] = owner_html
                recreation_question_verdict[aid] = verdict
                counts["asset_recreation_html"] += 1
            elif asset.get("review_choice") == "use_original" \
                    and keep:
                counts["asset_use_original"] += 1
            if asset.get("selected_treatment") == "needs_recreation":
                counts["asset_needs_recreation"] += 1
            if not keep or asset.get("verdict") == "rejected":
                counts["asset_deleted"] += 1
            else:
                keep_assets.append(aid)
            save_json(store.asset_path(aid), asset)
            assets[aid] = asset
        if asset_notes:
            question["review_asset_notes"] = list(dict.fromkeys(asset_notes))
        question["assets"] = keep_assets
        question["unresolved_refs"] = [
            ref for ref in question.get("refs") or []
            if not any(str(assets.get(aid, {}).get("label", "")).lower()
                       == str(ref).lower() for aid in keep_assets)]
        if verdict == "approved":
            question["status"] = "approved"
            for aid in keep_assets:
                asset = assets.get(aid) or {}
                if (asset.get("owner_recreation_file")
                        and asset.get("review_choice") == "use_recreation"):
                    asset["verdict"] = "approved"
                    save_json(store.asset_path(aid), asset)
                    assets[aid] = asset
            if not question["review_note_text"] and asset_notes:
                question["review_note_text"] = "; ".join(asset_notes) + "."
                question["review_notes"] = question["review_note_text"]
        elif verdict == "rejected":
            question["status"] = "rejected"
        else:
            question["status"] = "needs_fix"
            fix_note = "; ".join(dict.fromkeys(asset_notes)) or (
                plain_q or "Owner flagged needs_fix.")
            question["fix_note"] = fix_note
            question["parse_notes"] = [fix_note]
            if not question["review_note_text"]:
                question["review_note_text"] = fix_note
                question["review_notes"] = fix_note
        save_json(store.question_path(qid), question)
        questions[qid] = question
        applied.append({
            "question_id": qid,
            "review_verdict": verdict,
            "status": question["status"],
            "note": question.get("fix_note") or question["review_note_text"],
        })

    for aid, document in owner_html_by_asset.items():
        _save_owner_html(aid, document)
    render_result = {"written": [], "failed": []}
    if render and owner_html_by_asset:
        render_result = render_owner_pngs(sorted(owner_html_by_asset),
                                          force=True)
        for written in render_result.get("written") or []:
            path = Path(written)
            asset = assets.get(path.stem)
            if asset is None:
                continue
            asset["path"] = str(path)
            asset["sha256"] = _sha256_file(path)
            asset["dpi"] = 200
            asset["owner_recreation_file"] = path.name
            asset["selected_treatment"] = "html_recreation"
            asset["treatment"] = "html_recreation"
            qverdict = recreation_question_verdict.get(asset["id"])
            asset["verdict"] = ("approved" if qverdict == "approved"
                                else "pending")
            save_json(store.asset_path(asset["id"]), asset)
        for failed in render_result.get("failed") or []:
            aid = str(failed.get("asset_id") or "")
            asset = assets.get(aid)
            if asset is not None:
                asset["verdict"] = "pending"
                asset["selected_treatment"] = "html_recreation_failed"
                asset["review_note_text"] = (
                    f"Owner HTML recreation render failed: "
                    f"{failed.get('error', '')}")
                save_json(store.asset_path(aid), asset)

    counts["approved"] = sum(1 for q in questions.values()
                             if q["status"] == "approved")
    counts["needs_fix"] = sum(1 for q in questions.values()
                              if q["status"] == "needs_fix")
    counts["rejected"] = sum(1 for q in questions.values()
                             if q["status"] == "rejected")
    counts["owner_approved"] = sum(
        1 for row in applied if row["review_verdict"] == "approved")
    counts["flagged_needs_fix"] = sum(
        1 for row in applied if row["review_verdict"] == "needs_fix")
    counts["asset_rendered"] = len(render_result.get("written") or [])
    counts["asset_render_failed"] = len(render_result.get("failed") or [])
    counts["assets_approved"] = sum(
        1 for a in assets.values() if a.get("verdict") == "approved"
        and a.get("verdict") != "rejected")
    counts["assets_pending"] = sum(
        1 for a in assets.values() if a.get("verdict") == "pending")

    metadata = _refresh(store, render_info=render_result,
                        review_round=1, next_review_round=2,
                        gate_approved=False)
    _update_lifecycle(metadata, review_round=1, next_review_round=2,
                      gate_approved=False)
    report = {
        "schema_version": 1,
        "subject": SUBJECT,
        "applied_on": _now(),
        "decisions_exported_on": payload.get("exported_on", ""),
        "decisions_file": str(DECISIONS),
        "counts": counts,
        "questions": applied,
        "render": render_result,
        "bank": metadata,
        "gate_a": "pending round 2 re-review",
    }
    save_json(APPLY_REPORT, report)
    APPLY_REPORT_MD.write_text(_report_md(report), encoding="utf-8")
    _write_round2_md(applied, counts)
    return report


def _plain_generated_note(text: str) -> bool:
    value = " ".join(str(text or "").split()).lower()
    if not value:
        return True
    phrases = (
        "pending round 2 visual approval",
        "rendered png awaits round 2 visual check",
        "owner chose original crop",
        "owner approved original crop",
        "owner approved round 2",
        "owner supplied an html recreation",
        "recreation selected despite",
        "owner html recreation saved",
        "recreation still needed",
        "owner selected use_recreation",
        "original crop retained",
        "owner asked to delete/ignore",
    )
    return any(phrase in value for phrase in phrases)


def apply_round(decisions_path: Path, round_number: int = 2,
                *, render: bool = True) -> dict:
    """Apply a later review round against the currently open questions."""
    source_path = Path(decisions_path)
    payload = load_json(source_path, {})
    if str(payload.get("subject")) != SUBJECT:
        raise SystemExit("review decisions are not for CSC520")
    decisions = payload.get("questions") or {}
    target_dir = REVIEW
    target_dir.mkdir(parents=True, exist_ok=True)
    decision_copy = REVIEW / f"review_decisions_round{round_number}.json"
    if source_path.resolve() != decision_copy.resolve():
        shutil.copyfile(source_path, decision_copy)
    store = BankStore(BANK)
    questions = {str(row["id"]): row for row in store.questions()}
    assets = {str(row["id"]): row for row in store.assets()}
    open_questions = sorted(qid for qid, question in questions.items()
                            if question.get("status") != "approved")
    if set(decisions) != set(open_questions):
        raise SystemExit(
            f"round {round_number} must decide exactly the questions not yet "
            f"approved: expected {open_questions}, got {sorted(decisions)}")
    current_index = REVIEW / "index.html"
    if current_index.is_file():
        (REVIEW / f"round{round_number}.html").write_text(
            current_index.read_text(encoding="utf-8"), encoding="utf-8")
    owner_html_by_asset: dict[str, str] = {}
    recreation_verdict: dict[str, str] = {}
    applied = []
    counts = {
        "approved": 0, "needs_fix": 0, "rejected": 0,
        "asset_recreation_html": 0, "asset_deleted": 0,
        "asset_needs_recreation": 0,
    }
    for qid, decision in decisions.items():
        question = dict(questions[qid])
        verdict = str(decision.get("verdict") or "").strip()
        if verdict not in {"approved", "needs_fix", "rejected"}:
            raise SystemExit(f"{qid}: invalid verdict {verdict!r}")
        raw_comment = str(decision.get("comment")
                          or decision.get("notes") or "").strip()
        plain_q = _plain_note(raw_comment)
        if plain_q.startswith("```") or _plain_generated_note(plain_q):
            plain_q = ""
        if question.get("fix_note"):
            question["round1_fix_note"] = question["fix_note"]
        question.pop("fix_note", None)
        question["review_verdict"] = verdict
        question["review_round"] = round_number
        question["reviewed_on"] = _today()
        decision_assets = decision.get("assets") or {}
        asset_notes = list(question.get("review_asset_notes") or [])
        for aid in list(question.get("assets") or []):
            asset = assets.get(aid)
            if asset is None:
                continue
            ad_raw = decision_assets.get(aid) or {}
            ad = ad_raw if isinstance(ad_raw, dict) else {"choice": str(ad_raw)}
            owner_html, _ = _owner_html(
                str(ad.get("comment") or ad.get("notes") or ""))
            if owner_html and not _plain_generated_note(
                    _plain_note(str(ad.get("comment") or ad.get("notes") or ""))):
                pass
            choice = str(ad.get("choice") or asset.get("review_choice")
                         or "use_original")
            asset = dict(asset)
            asset["reviewed_on"] = _today()
            if verdict == "approved":
                if owner_html:
                    owner_html_by_asset[aid] = owner_html
                    recreation_verdict[aid] = "approved"
                    asset["owner_recreation_html"] = f"{aid}.html"
                    asset["owner_recreation_file"] = f"{aid}.png"
                    asset["owner_recreation_sha256"] = _sha256_bytes(
                        owner_html.encode("utf-8"))
                    asset["review_choice"] = "use_recreation"
                    asset["selected_treatment"] = "html_recreation"
                    counts["asset_recreation_html"] += 1
                elif (asset.get("owner_recreation_file")
                      and asset.get("review_choice") == "use_recreation"
                      and (OWNER_DIR / asset["owner_recreation_file"]).is_file()):
                    path = OWNER_DIR / asset["owner_recreation_file"]
                    asset["path"] = str(path)
                    asset["sha256"] = _sha256_file(path)
                    asset["dpi"] = 200
                    asset["treatment"] = "html_recreation"
                    asset["selected_treatment"] = "html_recreation"
                    asset["verdict"] = "approved"
                    asset["review_note_text"] = (
                        "Owner approved the rendered recreation in round "
                        f"{round_number}.")
                elif choice == "use_recreation":
                    original = Path(str(asset.get("path") or ""))
                    if asset.get("review_original_path"):
                        original = (BANK / str(asset["review_original_path"])
                                    .replace("../", "", 1))
                    asset["review_choice_original"] = asset.get(
                        "review_choice_original", choice)
                    asset["review_choice"] = "use_original"
                    asset["selected_treatment"] = "original_crop_fallback"
                    asset["verdict"] = "approved"
                    asset["review_note_text"] = (
                        "Owner approved without recreation HTML; original "
                        "crop retained.")
                    if original.is_file():
                        asset["path"] = str(original)
                        asset["sha256"] = _sha256_file(original)
                else:
                    asset["review_choice"] = "use_original"
                    asset["selected_treatment"] = "original_crop"
                    asset["verdict"] = "approved"
                    existing = str(asset.get("review_note_text") or "")
                    if existing and "retained" in existing.lower():
                        asset["review_note_text"] = (
                            existing + f" Owner approved in round "
                            f"{round_number}.")
                    elif _plain_generated_note(existing):
                        asset["review_note_text"] = (
                            f"Owner approved original crop in round "
                            f"{round_number}.")
                    else:
                        asset["review_note_text"] = (
                            existing + f" Owner approved in round "
                            f"{round_number}.")
                save_json(store.asset_path(aid), asset)
                assets[aid] = asset
            elif verdict == "needs_fix":
                if owner_html:
                    owner_html_by_asset[aid] = owner_html
                    recreation_verdict[aid] = "needs_fix"
                    asset["owner_recreation_html"] = f"{aid}.html"
                    asset["owner_recreation_file"] = f"{aid}.png"
                    asset["owner_recreation_sha256"] = _sha256_bytes(
                        owner_html.encode("utf-8"))
                    asset["selected_treatment"] = "html_recreation"
                    counts["asset_recreation_html"] += 1
                if asset.get("selected_treatment") == "needs_recreation":
                    counts["asset_needs_recreation"] += 1
                asset["verdict"] = "pending"
                if not asset.get("owner_recreation_file"):
                    asset["selected_treatment"] = "needs_recreation"
                elif not asset.get("review_note_text"):
                    asset["review_note_text"] = (
                        f"Owner kept needs_fix in round {round_number}.")
                save_json(store.asset_path(aid), asset)
                assets[aid] = asset
            else:
                asset["verdict"] = "rejected"
                counts["asset_deleted"] += 1
                save_json(store.asset_path(aid), asset)
                assets[aid] = asset
        if verdict == "approved":
            # All approved questions must have active assets approved.
            for aid in question.get("assets") or []:
                asset = assets.get(aid)
                if asset is not None and asset.get("verdict") != "approved":
                    asset["verdict"] = "approved"
                    save_json(store.asset_path(aid), asset)
            question["status"] = "approved"
            question["parse_notes"] = []
            question["review_note_text"] = plain_q or (
                f"Owner approved in round {round_number}.")
            question["review_notes"] = question["review_note_text"]
        elif verdict == "rejected":
            question["status"] = "rejected"
        else:
            question["status"] = "needs_fix"
            previous_fix = str(question.get("round1_fix_note") or "")
            fix_note = plain_q or previous_fix or (
                f"Owner kept needs_fix in round {round_number}.")
            question["fix_note"] = fix_note
            question["parse_notes"] = [fix_note]
            question["review_note_text"] = plain_q or fix_note
            question["review_notes"] = question["review_note_text"]
            counts["asset_needs_recreation"] += sum(
                1 for aid in question.get("assets") or []
                if assets.get(aid, {}).get("selected_treatment")
                == "needs_recreation")
        save_json(store.question_path(qid), question)
        questions[qid] = question
        applied.append({
            "question_id": qid,
            "review_verdict": verdict,
            "status": question["status"],
            "note": question.get("fix_note") or question["review_note_text"],
        })
    for aid, document in owner_html_by_asset.items():
        _save_owner_html(aid, document)
    render_result = {"written": [], "failed": []}
    if render and owner_html_by_asset:
        render_result = render_owner_pngs(sorted(owner_html_by_asset),
                                          force=True)
        for written in render_result.get("written") or []:
            path = Path(written)
            asset = assets.get(path.stem)
            if asset is None:
                continue
            asset["path"] = str(path)
            asset["sha256"] = _sha256_file(path)
            asset["dpi"] = 200
            asset["owner_recreation_file"] = path.name
            asset["selected_treatment"] = "html_recreation"
            asset["treatment"] = "html_recreation"
            asset["verdict"] = ("approved"
                                if recreation_verdict.get(asset["id"])
                                == "approved" else "pending")
            save_json(store.asset_path(asset["id"]), asset)
        for failed in render_result.get("failed") or []:
            aid = str(failed.get("asset_id") or "")
            asset = assets.get(aid)
            if asset is not None:
                asset["verdict"] = "pending"
                asset["selected_treatment"] = "html_recreation_failed"
                save_json(store.asset_path(aid), asset)
    counts["approved"] = sum(1 for q in questions.values()
                             if q["status"] == "approved")
    counts["needs_fix"] = sum(1 for q in questions.values()
                              if q["status"] == "needs_fix")
    counts["rejected"] = sum(1 for q in questions.values()
                             if q["status"] == "rejected")
    counts["asset_rendered"] = len(render_result.get("written") or [])
    counts["asset_render_failed"] = len(render_result.get("failed") or [])
    counts["assets_approved"] = sum(
        1 for a in assets.values() if a.get("verdict") == "approved")
    counts["assets_pending"] = sum(
        1 for a in assets.values() if a.get("verdict") == "pending")
    gate_approved = all(q.get("status") == "approved"
                        for q in questions.values())
    metadata = _refresh(store, render_info=render_result,
                        review_round=round_number,
                        next_review_round=round_number + 1,
                        gate_approved=gate_approved)
    _update_lifecycle(metadata, review_round=round_number,
                      next_review_round=round_number + 1,
                      gate_approved=gate_approved)
    next_round = round_number + 1
    applied_report_path = REVIEW / f"review_apply_report_round{round_number}.json"
    applied_md_path = REVIEW / f"review_apply_report_round{round_number}.md"
    report = {
        "schema_version": 1,
        "subject": SUBJECT,
        "applied_on": _now(),
        "round": round_number,
        "decisions_exported_on": payload.get("exported_on", ""),
        "decisions_file": str(decision_copy),
        "counts": counts,
        "questions": applied,
        "render": render_result,
        "bank": metadata,
        "gate_a": "approved" if gate_approved else "pending",
    }
    save_json(applied_report_path, report)
    applied_md_path.write_text(
        _report_round_md(report, round_number), encoding="utf-8")
    rows = [row for row in applied if row["status"] == "needs_fix"]
    lines = [
        f"# CSC520 — round {next_round} review (needs fix only)",
        "",
        f"Round {round_number}: {counts['approved'] - (metadata.get('approved', 0) - counts['approved'])} questions approved in this round." if False else
        f"Round {round_number}: {sum(1 for row in applied if row['review_verdict'] == 'approved')} questions approved by the owner, {sum(1 for row in applied if row['review_verdict'] == 'needs_fix')} still needs_fix.",
        f"After applying round {round_number}, {len(rows)} question(s) remain in the round {next_round} sheet.",
        "",
        "| Question | Review | What changed |",
        "|---|---|---|",
    ]
    for row in rows:
        note = str(row.get("note") or "").replace("|", "/")
        lines.append(
            f"| `{row['question_id']}` | {row['review_verdict']} | {note} |")
    lines += [
        "",
        ("Gate A is approved; the bank is ready for V3."
         if gate_approved else
         f"Open `data/tracking/csc520/bank/review/index.html` and export "
         f"`review_decisions_round{next_round}.json` after reviewing the "
         f"remaining {len(rows)} question(s)."),
        "",
    ]
    (REVIEW / f"ROUND{next_round}.md").write_text(
        "\n".join(lines), encoding="utf-8")
    return report


def _report_round_md(report: dict, round_number: int) -> str:
    counts = report["counts"]
    lines = [
        f"# CSC520 round {round_number} review — applied",
        "",
        f"Applied: {report['applied_on']}",
        f"Decisions exported: {report['decisions_exported_on']}",
        f"Owner decisions: `{report['decisions_file']}`",
        "",
        f"- Questions approved in this round: "
        f"{sum(1 for row in report['questions'] if row['review_verdict'] == 'approved')}",
        f"- Questions still needs_fix: "
        f"{sum(1 for row in report['questions'] if row['status'] == 'needs_fix')}",
        f"- Bank approved / remaining needs_fix: "
        f"{report['bank'].get('approved', 0)} / "
        f"{report['bank'].get('needs_fix', 0)}",
        f"- Revised HTML recreations saved: "
        f"{counts.get('asset_recreation_html', 0)}",
        f"- Rendered recreations: {counts.get('asset_rendered', 0)}",
        f"- Render failures: {counts.get('asset_render_failed', 0)}",
        f"- Assets approved / pending: "
        f"{counts.get('assets_approved', 0)} / "
        f"{counts.get('assets_pending', 0)}",
        "",
        ("Gate A is approved; the bank is ready for V3."
         if report.get("gate_a") == "approved" else
         f"Gate A remains pending; the round {round_number + 1} sheet "
         "contains the remaining needs_fix question(s)."),
        "",
    ]
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--decisions", default=str(DECISIONS))
    parser.add_argument("--round2", action="store_true")
    parser.add_argument("--round", type=int, default=None)
    parser.add_argument("--no-render", action="store_true")
    args = parser.parse_args()
    round_number = args.round
    if args.round2 and round_number is None:
        round_number = 2
    if round_number and round_number >= 2:
        report = apply_round(Path(args.decisions), round_number,
                             render=not args.no_render)
    else:
        report = apply_decisions(Path(args.decisions),
                                 render=not args.no_render)
    render_info = report.get("render") or {}
    print(json.dumps({
        "counts": report["counts"],
        "render_written": len(render_info.get("written") or []),
        "render_failed": render_info.get("failed") or [],
        "bank": report["bank"],
        "gate_a": report["gate_a"],
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
