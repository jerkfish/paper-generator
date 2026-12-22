"""Apply the first ITT400 bank review and prepare a needs-fix-only round 2.

The owner exported ``review_decisions (7).json`` from the Gate A review sheet:
425 questions approved and 2 flagged ``needs_fix`` with owner HTML recreations
for the line-encoding figures.  This module applies the decisions, stores and
renders the owner recreations, selects the native extracted tables where the
owner chose "use recreation", and regenerates ``review/index.html`` with only
the two needs-fix questions.  It never approves Gate A; the owner re-reviews
the fixes.

Run:
    uv run python -m src.subjects.itt400.review_apply \\
        --decisions "C:/path/to/review_decisions (7).json"
    uv run python -m src.subjects.itt400.review_apply --no-render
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
from src.bank.duplicates import cluster_duplicates, duplicate_map
from src.bank.quality import quality_band, quality_score
from src.bank.review import build_review_sheet
from src.bank.schema import question_content_hash
from src.bank.store import BankStore, load_json, save_json

SUBJECT = "ITT400"
TRACKING = config.TRACKING_DIR / "itt400"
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


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _today() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


def _sha256_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _owner_html(text: str) -> tuple[str, str]:
    raw = str(text or "")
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
                    page.wait_for_timeout(200)
                    # A fixed viewport can clip a long table or diagram;
                    # measure the rendered document and size the viewport.
                    metrics = page.evaluate(
                        "() => ({w: Math.max(document.body.scrollWidth, "
                        "document.documentElement.scrollWidth), "
                        "h: Math.max(document.body.scrollHeight, "
                        "document.documentElement.scrollHeight)})")
                    width = max(1200, min(int(metrics.get("w") or 0) + 40, 3000))
                    height = max(300, min(int(metrics.get("h") or 0) + 40, 8000))
                    page.set_viewport_size({"width": width, "height": height})
                    page.wait_for_timeout(150)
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


def _has_native_table(asset: dict) -> bool:
    if str(asset.get("kind") or "") != "table":
        return False
    table = asset.get("native_table") or {}
    return bool(table.get("rows") or asset.get("table_html"))


def _apply_asset(asset: dict, decision: dict) -> tuple[dict, str, str]:
    choice = str(decision.get("choice") or "")
    raw = str(decision.get("comment") or decision.get("notes") or "")
    owner_html, note = _owner_html(raw)
    plain = note or _plain_note(raw)
    asset = dict(asset)
    asset["review_choice_original"] = choice
    asset["reviewed_on"] = _today()
    if not asset.get("review_original_path") and asset.get("path"):
        asset["review_original_path"] = _asset_relative(asset)
    aid = str(asset["id"])
    if re.search(r"\b(delete|not related)\b", plain, re.I):
        asset["review_choice"] = choice
        asset["review_note_text"] = plain
        asset["verdict"] = "rejected"
        asset["selected_treatment"] = "deleted"
        asset["rejected_reason"] = plain or "owner: not related"
        return asset, "", plain
    if owner_html and choice != "use_recreation":
        choice = "use_recreation"
        mismatch = ("Owner supplied an HTML recreation; the choice field "
                    "read use_original, so the recreation was selected.")
        plain = f"{plain} {mismatch}".strip() if plain else mismatch
    asset["review_choice"] = choice
    plain = plain or ("owner HTML recreation applied."
                      if owner_html else "")
    asset["review_note_text"] = plain
    if choice == "use_recreation":
        if owner_html:
            asset["owner_recreation_html"] = f"{aid}.html"
            asset["owner_recreation_file"] = f"{aid}.png"
            asset["owner_recreation_sha256"] = _sha256_bytes(
                owner_html.encode("utf-8"))
            asset["selected_treatment"] = "html_recreation"
            asset["verdict"] = "pending"
            return asset, owner_html, plain
        if _has_native_table(asset):
            # For a table the review sheet's "Extracted" column is the
            # recreation.  Choosing use_recreation without HTML therefore
            # accepts the native extracted table.
            asset["selected_treatment"] = "native_table"
            asset["treatment"] = "native_table"
            asset["verdict"] = "approved"
            asset["review_note_text"] = (
                plain or "native extracted table selected as recreation.")
            return asset, "", asset["review_note_text"]
        asset["verdict"] = "pending"
        asset["selected_treatment"] = "needs_recreation"
        return asset, "", plain
    if choice == "use_original":
        asset["selected_treatment"] = "original_crop"
        asset["verdict"] = "pending" if plain else "approved"
        return asset, "", plain
    asset["verdict"] = "pending"
    return asset, "", plain


def _unsure_items(gate_approved: bool = False) -> list[dict]:
    items = [
        {"stage": "V2_bank",
         "item": ("No official ITT400 answer scheme was supplied; answers "
                  "must remain model_unofficial or solver_verified."),
         "blocking": False},
    ]
    if not gate_approved:
        items.insert(0, {
            "stage": "V2_bank",
            "item": "Gate A round 2 owner review pending (2 needs_fix questions).",
            "blocking": True,
        })
    return items


def _refresh(store: BankStore, *, gate_approved: bool = False,
             note: str = "") -> dict:
    questions = list(store.questions())
    assets = list(store.assets())
    previous_index = load_json(BANK / "index.json", {})
    duplicates = load_json(BANK / "duplicates.json", {})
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
    # Rebuild per-paper rows from the bank, keeping the canonical file order
    # and file names from the V2 build.
    file_by_paper = {
        str(row.get("paper")): str(row.get("file") or "")
        for row in previous_index.get("papers") or []
        if isinstance(row, dict)
    }
    by_paper: dict[str, dict] = {}
    for question in questions:
        paper = question["source_paper"]
        row = by_paper.setdefault(paper, {
            "paper": paper,
            "file": file_by_paper.get(paper, question.get("source_file", "")),
            "questions": 0, "part_a": 0, "part_b": 0, "part_c": 0,
            "marks": 0, "needs_fix": 0,
        })
        row["questions"] += 1
        part = str(question.get("part") or "").upper()
        if part in {"A", "B", "C"}:
            row[f"part_{part.lower()}"] += 1
        row["marks"] += int(question.get("marks") or 0)
        row["needs_fix"] += int(question["status"] == "needs_fix")
    paper_order = list(file_by_paper) or sorted(by_paper)
    papers = [by_paper[paper] for paper in paper_order if paper in by_paper]
    topics: dict[str, int] = {}
    for question in questions:
        for topic in question.get("topic_tags") or ["general"]:
            topics[topic] = topics.get(topic, 0) + 1
    unsure = _unsure_items(gate_approved)
    counts = {
        "papers": len(papers),
        "papers_expected": len(previous_index.get("papers") or papers),
        "papers_missing": max(
            0, len(previous_index.get("papers") or papers) - len(papers)),
        "questions": len(questions),
        **statuses,
        "part_a": sum(1 for q in questions if q.get("part") == "A"),
        "part_b": sum(1 for q in questions if q.get("part") == "B"),
        "part_c": sum(1 for q in questions if q.get("part") == "C"),
        "assets": len(active_assets),
        "rejected_assets": len(rejected_assets),
        "fallback_assets": sum(1 for a in active_assets
                               if a.get("treatment") == "page_crop_fallback"),
        "references": sum(len(q.get("refs") or []) for q in questions),
        "unresolved_references": sum(
            len(q.get("unresolved_refs") or []) for q in questions),
        "duplicate_clusters": sum(1 for row in duplicate_clusters
                                  if row["count"] > 1),
        "near_duplicate_pairs": len(duplicates.get("near") or []),
        "unsure": len(unsure),
        "marks_total": sum(float(q.get("marks") or 0) for q in questions),
    }
    index = {
        "schema_version": 2,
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
    approved = bool(gate_approved)
    approval_note = note or (
        "Gate A approved by owner on " + _today()
        + "; 427/427 bank questions approved." if approved else
        "Round 1 applied: 425/427 questions approved; 2 needs_fix "
        "recreations await round 2 owner review.")
    evidence = (
        ["data/tracking/itt400/bank/review/review_decisions_round2.json",
         "data/tracking/itt400/bank/review/review_apply_report_round2.json",
         "data/tracking/itt400/bank/review/round2.html",
         "data/tracking/itt400/bank/gate1_report.md"]
        if approved else
        ["data/tracking/itt400/bank/review/review_decisions.json",
         "data/tracking/itt400/bank/review/review_apply_report.json",
         "data/tracking/itt400/bank/review/index.html",
         "data/tracking/itt400/bank/review/ROUND2.md"])
    save_json(BANK / "approvals.json", {
        "subject": SUBJECT,
        "gate_a": {
            "status": "approved" if approved else "pending",
            "by": "owner" if approved else "",
            "on": _today() if approved else "",
            "evidence": evidence,
            "note": approval_note,
        },
        "by_qid": {},
    })
    build_review_sheet(
        store, REVIEW, subject=SUBJECT,
        title="ITT400 v2 bank — full review",
        filename="all.html", export_name="review_decisions_all.json")
    if approved:
        round2 = build_review_sheet(
            store, REVIEW, subject=SUBJECT,
            title="ITT400 v2 bank — Gate A approved",
            filename="index.html", export_name="review_decisions_final.json")
    else:
        round2 = build_review_sheet(
            store, REVIEW, subject=SUBJECT,
            title="ITT400 v2 bank — round 2: needs fix only",
            only_status={"needs_fix"}, filename="index.html",
            export_name="review_decisions_round2.json")
    _write_marks_csv(questions, REVIEW)
    report = {
        "schema_version": 2,
        "subject": SUBJECT,
        "generated_on": _now(),
        "gate": "A",
        "status": "approved" if approved else "pending",
        "review_round": 2,
        "counts": counts,
        "topics": index["topics"],
        "papers": papers,
        "missing_papers": [],
        "needs_fix": [{
            "id": q["id"], "source_paper": q["source_paper"],
            "part": q.get("part", ""), "marks": q["marks"],
            "reasons": q.get("parse_notes") or [],
            "assets": [
                {"id": aid,
                 "selected_treatment": asset_map.get(aid, {}).get(
                     "selected_treatment", ""),
                 "owner_recreation_file": asset_map.get(aid, {}).get(
                     "owner_recreation_file", "")}
                for aid in q.get("assets") or []],
        } for q in questions if q["status"] == "needs_fix"],
        "unsure": unsure,
        "review_sheet": str(round2),
        "full_review_sheet": str(REVIEW / "all.html"),
        "marks_csv": str(REVIEW / "marks.csv"),
        "questions_dir": str(store.questions_dir),
        "assets_dir": str(store.assets_dir),
        "owner_approval": {
            "required": True, "approved": approved,
            "by": "owner" if approved else "",
            "on": _today() if approved else "",
            "note": approval_note,
        },
    }
    save_json(BANK / "gate1_report.json", report)
    (BANK / "gate1_report.md").write_text(
        _gate_report_md(report, questions), encoding="utf-8")
    return {
        "questions": len(questions),
        **statuses,
        "assets": len(active_assets),
        "rejected_assets": len(rejected_assets),
        "index": str(BANK / "index.json"),
        "review_sheet": str(round2),
        "gate_a": report["status"],
        "counts": counts,
    }
    return {
        "questions": len(questions),
        **statuses,
        "assets": len(active_assets),
        "rejected_assets": len(rejected_assets),
        "index": str(BANK / "index.json"),
        "review_sheet": str(round2),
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


def _gate_report_md(report: dict, questions: list[dict]) -> str:
    counts = report["counts"]
    approved = report.get("status") == "approved"
    lines = [
        "# ITT400 v2 — Gate A bank review",
        "",
        f"Generated: {report['generated_on']}",
        ("Status: **approved by owner**" if approved else
         "Status: **pending owner approval (round 2 needs-fix review)**"),
        "",
        "## Counts",
        "",
        f"- Papers processed: {counts['papers']} of {counts['papers_expected']}",
        f"- Questions: {counts['questions']} "
        f"(Part A {counts['part_a']}, Part B {counts['part_b']}, "
        f"Part C {counts['part_c']})",
        f"- Status: {counts.get('approved', 0)} approved, "
        f"{counts['needs_fix']} needs_fix, {counts.get('rejected', 0)} rejected, "
        f"{counts.get('extracted', 0)} extracted",
        f"- Marks captured: {counts['marks_total']:.0f}",
        f"- Assets: {counts['assets']}",
        f"- References: {counts['references']} "
        f"({counts['unresolved_references']} unresolved)",
        f"- Exact duplicate clusters: {counts['duplicate_clusters']}",
        f"- Near-duplicate pairs (review aid): "
        f"{counts['near_duplicate_pairs']}",
        f"- Open unsure items: {counts['unsure']}",
        "",
        "## Papers",
        "",
        "| Paper | Questions | Part A | Part B | Part C | Marks | Needs fix |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for row in report["papers"]:
        lines.append(
            f"| {row['paper']} | {row['questions']} | {row['part_a']} | "
            f"{row['part_b']} | {row['part_c']} | {row['marks']} | "
            f"{row['needs_fix']} |")
    lines += ["", "## Needs fix (round 2)", ""]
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
        f"- Review sheet: `{report['review_sheet']}`",
        f"- Full review sheet: `{report.get('full_review_sheet', '')}`",
        f"- Marks table: `{report['marks_csv']}`",
        f"- Questions: `{report['questions_dir']}`",
        f"- Assets: `{report['assets_dir']}`",
        "- Owner decisions round 1: "
        "`data/tracking/itt400/bank/review/review_decisions.json`",
        "- Owner decisions round 2: "
        "`data/tracking/itt400/bank/review/review_decisions_round2.json`",
        "- Apply reports: "
        "`data/tracking/itt400/bank/review/review_apply_report.md`, "
        "`data/tracking/itt400/bank/review/review_apply_report_round2.md`",
        "",
        ("Gate A is **approved** by the owner on "
         f"{report['owner_approval']['on']}: all 427 questions approved, "
         "0 needs_fix, 0 rejected. The bank is ready for V3."
         if approved else
         "Round 1: 425/427 questions approved; 2 flagged needs_fix have owner "
         "HTML recreations rendered for visual check. Gate A is **not "
         "approved** until the owner approves the round 2 fixes."),
        "",
    ]
    return "\n".join(lines)


def _update_lifecycle(metadata: dict, *, gate_approved: bool = False) -> None:
    state = load_json(LIFECYCLE, {})
    if not state:
        return
    now = _now()
    today = _today()
    state["updated"] = now
    stage = state.setdefault("stages", {}).setdefault("V2_bank", {})
    evidence = list(stage.get("evidence") or [])
    for path in (
        "data/tracking/itt400/bank/review/review_decisions.json",
        "data/tracking/itt400/bank/review/review_decisions_round2.json",
        "data/tracking/itt400/bank/review/review_apply_report.json",
        "data/tracking/itt400/bank/review/review_apply_report.md",
        "data/tracking/itt400/bank/review/review_apply_report_round2.json",
        "data/tracking/itt400/bank/review/review_apply_report_round2.md",
        "data/tracking/itt400/bank/review/ROUND2.md",
        "data/tracking/itt400/bank/review/round2.html",
        "data/tracking/itt400/bank/review/all.html",
        "data/tracking/itt400/bank/review/owner_recreations/",
    ):
        if path not in evidence:
            evidence.append(path)
    stage["evidence"] = evidence
    gates = state.setdefault("gates", {})
    gate_a = gates.setdefault("A", {})
    gate_evidence = list(gate_a.get("evidence") or [])
    if gate_approved:
        for path in (
            "data/tracking/itt400/bank/review/review_decisions_round2.json",
            "data/tracking/itt400/bank/review/review_apply_report_round2.json",
            "data/tracking/itt400/bank/review/review_apply_report_round2.md",
            "data/tracking/itt400/bank/review/round2.html",
            "data/tracking/itt400/bank/gate1_report.md",
        ):
            if path not in gate_evidence:
                gate_evidence.append(path)
        gate_a["evidence"] = gate_evidence
        gate_a["status"] = "approved"
        gate_a["by"] = "owner"
        gate_a["on"] = today
        stage["status"] = "done"
        stage["blockers"] = []
        stage["notes"] = (
            "V2 bank built 2026-12-19 from 12 MinerU dossiers: 427 questions "
            f"(Part A {metadata.get('part_a', 330)}, Part B "
            f"{metadata.get('part_b', 66)}, Part C {metadata.get('part_c', 31)}); "
            "1200 marks; 7 assets; 6 references (0 unresolved); 25 exact "
            "duplicate clusters; 166 near-duplicate pairs. Owner round 1 "
            "review applied: 425 approved, 2 needs_fix; round 2 owner "
            f"approved the 2 recreated questions on {today}. Gate A approved: "
            "427/427 questions approved, 0 needs_fix, 0 rejected.")
        state["stop_reason"] = "Gate A approved; V3 format next."
    else:
        for path in (
            "data/tracking/itt400/bank/review/review_decisions.json",
            "data/tracking/itt400/bank/review/review_apply_report.md",
            "data/tracking/itt400/bank/review/ROUND2.md",
        ):
            if path not in gate_evidence:
                gate_evidence.append(path)
        gate_a["evidence"] = gate_evidence
        gate_a["status"] = "pending"
        gate_a["by"] = ""
        gate_a["on"] = ""
        stage["status"] = "in_progress"
        stage["blockers"] = [
            "Gate A owner approval pending: 2 round-2 needs_fix questions "
            "await owner visual review."]
        stage["notes"] = (
            "V2 bank built 2026-12-19 from 12 MinerU dossiers: 427 questions "
            f"(Part A {metadata.get('part_a', 330)}, Part B "
            f"{metadata.get('part_b', 66)}, Part C {metadata.get('part_c', 31)}); "
            "1200 marks; 7 assets; 6 references (0 unresolved); 25 exact "
            "duplicate clusters; 166 near-duplicate pairs. Owner round 1 "
            "review applied: 425 approved, 2 needs_fix with rendered HTML "
            "recreations awaiting round 2 visual review. Gate A owner "
            "approval pending.")
        state["stop_reason"] = (
            "Gate A owner approval pending: 2 round-2 needs_fix questions "
            "await owner visual review.")
    bank = state.setdefault("bank", {})
    bank.update({
        "questions": metadata["questions"],
        "approved": metadata.get("approved", 0),
        "needs_fix": metadata.get("needs_fix", 0),
        "rejected": metadata.get("rejected", 0),
        "assets": metadata.get("assets", 0),
        "duplicate_clusters": metadata.get("duplicate_clusters", 25),
    })
    save_json(LIFECYCLE, state)


def apply_decisions(decisions_path: Path = DECISIONS,
                    *, render: bool = True) -> dict:
    source_path = Path(decisions_path)
    payload = load_json(source_path, {})
    if str(payload.get("subject")) != SUBJECT:
        raise SystemExit("review decisions are not for ITT400")
    # Keep the owner's export in the private bank for audit.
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

    owner_html_by_asset: dict[str, str] = {}
    applied = []
    counts = {
        "approved": 0, "needs_fix": 0, "rejected": 0,
        "asset_recreation": 0, "asset_deleted": 0,
        "asset_use_original": 0, "asset_native_table": 0,
    }
    for qid, decision in decisions.items():
        question = dict(questions[qid])
        verdict = str(decision.get("verdict") or "").strip()
        if verdict not in {"approved", "needs_fix", "rejected"}:
            raise SystemExit(f"{qid}: invalid verdict {verdict!r}")
        comment = str(decision.get("comment")
                      or decision.get("notes") or "").strip()
        question["review_verdict"] = verdict
        question["review_notes"] = _plain_note(comment)
        question["review_note_text"] = question["review_notes"]
        question["reviewed_on"] = _today()
        question["review_round"] = 1
        asset_notes = []
        keep_assets = []
        for aid in list(question.get("assets") or []):
            asset = assets.get(aid)
            if asset is None:
                continue
            asset_decision = (decision.get("assets") or {}).get(aid) or {}
            asset, owner_html, _plain = _apply_asset(
                asset, asset_decision if isinstance(asset_decision, dict)
                else {"choice": str(asset_decision)})
            if owner_html:
                owner_html_by_asset[aid] = owner_html
                counts["asset_recreation"] += 1
                asset_notes.append(
                    f"{aid}: owner HTML recreation saved; rendered PNG awaits "
                    "round 2 visual check")
                if asset.get("review_choice_original") != "use_recreation":
                    asset_notes.append(
                        f"{aid}: recreation selected despite the use_original "
                        "choice field")
            elif asset.get("selected_treatment") == "native_table":
                counts["asset_native_table"] += 1
                asset_notes.append(
                    f"{aid}: native extracted table selected as recreation")
            elif asset.get("review_choice") == "use_original":
                counts["asset_use_original"] += 1
                if asset.get("verdict") == "approved":
                    asset_notes.append(f"{aid}: original crop approved")
            if asset.get("verdict") == "rejected":
                counts["asset_deleted"] += 1
                asset_notes.append(f"{aid}: unrelated asset deleted")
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
            # An approved question with an owner-selected recreation is
            # approved as a whole: the owner chose the replacement asset.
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
                "owner flagged needs_fix.")
            question["fix_note"] = fix_note + "."
            question["parse_notes"] = [question["fix_note"]]
            if not question["review_note_text"]:
                question["review_note_text"] = question["fix_note"]
                question["review_notes"] = question["fix_note"]
        save_json(store.question_path(qid), question)
        questions[qid] = question
        applied.append({
            "question_id": qid,
            "review_verdict": verdict,
            "status": question["status"],
            "note": question.get("fix_note") or question["review_note_text"],
        })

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
    counts["asset_recreation"] = sum(
        1 for a in assets.values() if a.get("owner_recreation_file"))
    counts["asset_deleted"] = sum(
        1 for a in assets.values() if a.get("verdict") == "rejected")
    counts["assets_approved"] = sum(
        1 for a in assets.values() if a.get("verdict") == "approved")
    counts["assets_pending"] = sum(
        1 for a in assets.values() if a.get("verdict") == "pending")

    for aid, document in owner_html_by_asset.items():
        _save_owner_html(aid, document)
    render_result = {"written": [], "failed": []}
    if render and owner_html_by_asset:
        render_result = render_owner_pngs(sorted(owner_html_by_asset))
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
            save_json(store.asset_path(asset["id"]), asset)
        for failed in render_result.get("failed") or []:
            asset = assets.get(str(failed.get("asset_id") or ""))
            if asset is not None:
                asset["verdict"] = "pending"
                asset["selected_treatment"] = "html_recreation_failed"
                save_json(store.asset_path(asset["id"]), asset)

    metadata = _refresh(store)
    _update_lifecycle(metadata)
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


def _report_md(report: dict) -> str:
    counts = report["counts"]
    lines = [
        "# ITT400 round 1 review — applied",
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
        f"- Asset recreations saved: {counts['asset_recreation']}",
        f"- Native tables selected as recreation: "
        f"{counts.get('asset_native_table', 0)}",
        f"- Original crops approved: {counts.get('asset_use_original', 0)}",
        f"- Assets deleted: {counts['asset_deleted']}",
        f"- Rendered recreations: {len(report['render'].get('written') or [])}",
        f"- Render failures: {len(report['render'].get('failed') or [])}",
        f"- Assets approved / pending: {counts.get('assets_approved', 0)} / "
        f"{counts.get('assets_pending', 0)}",
        "",
        "Gate A remains pending. Only the 2 needs-fix questions are shown in "
        "`review/index.html` for round 2.",
        "",
    ]
    return "\n".join(lines)


def _write_round2_md(applied: list[dict], counts: dict) -> None:
    rows = [row for row in applied if row["status"] == "needs_fix"]
    owner_approved = sum(
        1 for row in applied if row["review_verdict"] == "approved")
    flagged = sum(
        1 for row in applied if row["review_verdict"] == "needs_fix")
    lines = [
        "# ITT400 — round 2 review (needs fix only)",
        "",
        f"Round 1: {owner_approved} questions approved by the owner, "
        f"{flagged} flagged `needs_fix`.",
        f"After applying the fixes, {len(rows)} questions are in the round 2 "
        "sheet: the flagged questions with owner HTML recreations rendered.",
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
        "Open `data/tracking/itt400/bank/review/index.html` and export "
        "`review_decisions_round2.json` after reviewing the 2 recreations.",
        "",
    ]
    ROUND2_MD.write_text("\n".join(lines), encoding="utf-8")


def apply_round2(decisions_path: Path = DECISIONS) -> dict:
    """Approve the round 2 fixes and close Gate A for the ITT400 bank."""
    source_path = Path(decisions_path)
    payload = load_json(source_path, {})
    if str(payload.get("subject")) != SUBJECT:
        raise SystemExit("review decisions are not for ITT400")
    target = REVIEW / "review_decisions_round2.json"
    if source_path.resolve() != target.resolve():
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source_path, target)
    decisions = payload.get("questions") or {}
    store = BankStore(BANK)
    questions = {str(row["id"]): row for row in store.questions()}
    assets = {str(row["id"]): row for row in store.assets()}
    missing = sorted(set(decisions) - set(questions))
    if missing:
        raise SystemExit(f"decisions reference missing questions: {missing}")
    not_approved = [
        qid for qid, decision in decisions.items()
        if str(decision.get("verdict") or "") != "approved"]
    if not_approved:
        raise SystemExit(
            f"round 2 requires every verdict approved: {not_approved}")
    needs_fix = sorted(qid for qid, question in questions.items()
                       if question.get("status") != "approved")
    if set(decisions) != set(needs_fix):
        raise SystemExit(
            "round 2 must decide exactly the questions not yet approved: "
            f"expected {needs_fix}, got {sorted(decisions)}")

    # Preserve the reviewed round 2 sheet before index.html becomes the final
    # all-approved sheet.
    if (REVIEW / "index.html").is_file():
        (REVIEW / "round2.html").write_text(
            (REVIEW / "index.html").read_text(encoding="utf-8"),
            encoding="utf-8")

    for qid, decision in decisions.items():
        question = dict(questions[qid])
        comment = str(decision.get("comment")
                      or decision.get("notes") or "").strip()
        plain = _plain_note(comment)
        if (not plain or "awaiting round 2 visual check" in plain
                or "owner HTML recreation saved" in plain):
            plain = "Owner approved the round 2 recreation."
        if question.get("fix_note"):
            question["round1_fix_note"] = question["fix_note"]
        question.pop("fix_note", None)
        question["status"] = "approved"
        question["review_verdict"] = "approved"
        question["review_round"] = 2
        question["review_notes"] = plain
        question["review_note_text"] = plain
        question["reviewed_on"] = _today()
        question["parse_notes"] = []
        notes = list(question.get("review_asset_notes") or [])
        for aid, asset_decision in (decision.get("assets") or {}).items():
            asset = assets.get(aid)
            if asset is None:
                continue
            ad = (asset_decision if isinstance(asset_decision, dict)
                  else {"choice": str(asset_decision)})
            choice = str(ad.get("choice") or "")
            asset = dict(asset)
            asset["review_choice"] = choice
            asset["reviewed_on"] = _today()
            if choice == "use_recreation":
                path = Path(str(asset.get("path") or ""))
                owner_file = str(asset.get("owner_recreation_file") or "")
                if owner_file:
                    candidate = OWNER_DIR / owner_file
                    if candidate.is_file():
                        path = candidate
                if not path.is_file() or not owner_file:
                    raise SystemExit(
                        f"{aid}: recreation PNG is missing: {path}")
                asset["path"] = str(path)
                asset["sha256"] = _sha256_file(path)
                asset["verdict"] = "approved"
                asset["selected_treatment"] = "html_recreation"
                asset["treatment"] = "html_recreation"
                notes.append(f"{aid}: round 2 owner approved recreation")
            elif choice == "use_original":
                original = str(asset.get("review_original_path") or "")
                if original:
                    asset["path"] = str(
                        (BANK / original.replace("../", "", 1)).resolve())
                    if Path(asset["path"]).is_file():
                        asset["sha256"] = _sha256_file(Path(asset["path"]))
                asset["verdict"] = "approved"
                asset["selected_treatment"] = "original_crop"
                notes.append(f"{aid}: round 2 owner approved original crop")
            else:
                raise SystemExit(f"{aid}: invalid asset choice {choice!r}")
            save_json(store.asset_path(aid), asset)
            assets[aid] = asset
        if notes:
            question["review_asset_notes"] = list(dict.fromkeys(notes))
        save_json(store.question_path(qid), question)
        questions[qid] = question

    leftover = sorted(qid for qid, question in questions.items()
                      if question["status"] != "approved")
    if leftover:
        raise SystemExit(f"questions still not approved: {leftover}")

    note = ("Gate A approved by owner on " + _today()
            + "; 427/427 bank questions approved after round 2.")
    metadata = _refresh(store, gate_approved=True, note=note)
    _update_lifecycle(metadata, gate_approved=True)
    counts = {
        "approved": sum(1 for q in questions.values()
                        if q["status"] == "approved"),
        "needs_fix": sum(1 for q in questions.values()
                         if q["status"] == "needs_fix"),
        "rejected": sum(1 for q in questions.values()
                        if q["status"] == "rejected"),
        "assets_approved": sum(1 for a in assets.values()
                               if a.get("verdict") == "approved"),
        "assets_pending": sum(1 for a in assets.values()
                              if a.get("verdict") == "pending"),
        "round2_questions": len(decisions),
    }
    report = {
        "schema_version": 1,
        "subject": SUBJECT,
        "applied_on": _now(),
        "decisions_exported_on": payload.get("exported_on", ""),
        "decisions_file": str(target),
        "gate_a": "approved",
        "counts": counts,
        "questions": sorted(decisions),
        "bank": metadata,
    }
    save_json(REVIEW / "review_apply_report_round2.json", report)
    (REVIEW / "review_apply_report_round2.md").write_text(
        "\n".join([
            "# ITT400 round 2 review — applied",
            "",
            f"Applied: {report['applied_on']}",
            f"Owner decisions: `{report['decisions_file']}`",
            "",
            f"- Round 2 questions approved: {counts['round2_questions']}",
            f"- Questions approved: {counts['approved']}",
            f"- Needs fix: {counts['needs_fix']}",
            f"- Rejected: {counts['rejected']}",
            f"- Assets approved: {counts['assets_approved']}",
            f"- Assets pending: {counts['assets_pending']}",
            "",
            "Gate A is **approved**. The bank is ready for V3.",
            "",
        ]), encoding="utf-8")
    return report


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--decisions", type=Path, default=DECISIONS)
    parser.add_argument("--no-render", action="store_true")
    parser.add_argument("--round2", action="store_true")
    args = parser.parse_args()
    if args.round2:
        result = apply_round2(args.decisions)
        print(json.dumps({
            "counts": result["counts"],
            "bank": result["bank"],
            "gate_a": result["gate_a"],
        }, indent=2))
        return
    result = apply_decisions(args.decisions, render=not args.no_render)
    print(json.dumps({
        "counts": result["counts"],
        "bank": result["bank"],
        "render": result["render"],
        "gate_a": result["gate_a"],
    }, indent=2))


if __name__ == "__main__":
    main()
