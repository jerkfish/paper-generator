"""Apply the CSC510 Gate A round 1 review decisions and prepare round 2.

The owner exported ``review_decisions (10).json``: 255 approved, 12 needs_fix.
The owner also gave two explicit instructions on 2026-12-26:

* accept the joint attribution for ``CSC510-2014-JUN-Q2`` (parts c and d share
  the printed 6 marks; bank attributes it to d, c stays 0);
* approve the notes fallback for topics absent from the 8 supplied note files.

This module applies the decisions, stores and renders the 8 owner HTML
recreations, removes the 4 spurious watermark figures the owner said to
ignore, clears the resolved unsure items, updates the bank reports/lifecycle,
and regenerates ``review/index.html`` with only the remaining needs-fix
questions.  It never approves Gate A; the owner reviews round 2.

Run:
    uv run python -m src.subjects.csc510.review_apply \
        --decisions "C:/path/to/review_decisions (10).json"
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

SUBJECT = "CSC510"
TRACKING = config.TRACKING_DIR / "csc510"
BANK = TRACKING / "bank"
REVIEW = BANK / "review"
OWNER_DIR = REVIEW / "owner_recreations"
DECISIONS = REVIEW / "review_decisions.json"
OWNER_DECISIONS_SRC = Path(__file__).with_name("owner_decisions.json")
OWNER_DECISIONS_COPY = REVIEW / "owner_decisions_round1.json"
APPLY_REPORT = REVIEW / "review_apply_report.json"
APPLY_REPORT_MD = REVIEW / "review_apply_report.md"
ROUND2_MD = REVIEW / "ROUND2.md"
LIFECYCLE = config.PROJECT_ROOT / "subjects" / SUBJECT / "lifecycle_state.json"
SUBJECT_JSON = config.PROJECT_ROOT / "subjects" / SUBJECT / "subject.json"
AUDIT = Path(__file__).with_name("mark_audit.json")

HTML_RE = re.compile(r"<!DOCTYPE\s+html[\s\S]*?</html\s*>", re.I)
HTML_TAG_RE = re.compile(r"<html[\s\S]*?</html\s*>", re.I)
SVG_RE = re.compile(r"<svg[\s\S]*?</svg\s*>", re.I)
TAG_RE = re.compile(r"<[^>]+>")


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


def _delete_or_keep(raw: str) -> tuple[str, str]:
    """Return ('delete'|'keep', plain_note) from an asset owner note."""
    plain = _plain_note(raw)
    if plain.startswith("```"):
        plain = ""
    if re.search(
            r"(?i)(not\s+a?\s*figure|ignore\s+(?:it|this|ths|the\s+figure)|"
            r"\bdelete\b)", plain):
        return "delete", plain
    return "keep", plain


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
        try:
            asset["review_original_path"] = "../" + Path(
                str(asset["path"])).relative_to(BANK).as_posix()
        except ValueError:
            pass
    notes: list[str] = []
    action, reason = _delete_or_keep(raw)
    if action == "delete":
        asset["review_choice"] = choice
        asset["review_note_text"] = reason
        asset["selected_treatment"] = "deleted"
        asset["verdict"] = "rejected"
        asset["rejected_reason"] = reason
        notes.append(f"{aid}: deleted ({reason})")
        return asset, "", False, notes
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
        if "extracted table" in plain.lower():
            asset["selected_treatment"] = "native_table"
        else:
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


def _clean_figure_placeholders(question: dict, removed: int) -> None:
    if removed <= 0:
        return
    text = str(question.get("native_text") or "")
    lines = text.splitlines()
    kept: list[str] = []
    left = removed
    for line in lines:
        if left > 0 and line.strip() == "[Figure]":
            left -= 1
            continue
        kept.append(line)
    while kept and not kept[-1].strip():
        kept.pop()
    new_text = "\n".join(kept).strip()
    if new_text == text:
        return
    question["native_text"] = new_text
    blocks = question.get("native_text_blocks") or []
    if blocks:
        blocks[0]["text"] = new_text
        blocks[0]["normalised"] = normalize_text(new_text)
        question["native_text_blocks"] = blocks
    else:
        question["native_text_blocks"] = [{
            "type": "text", "text": new_text,
            "normalised": normalize_text(new_text),
            "page": (question.get("pages") or [1])[0],
            "bbox": [0, 0, 0, 0],
        }]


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


def _write_paper_index(questions: list[dict], path: Path) -> None:
    groups: dict[str, list[dict]] = {}
    for question in questions:
        groups.setdefault(question["source_paper"], []).append(question)
    rows = []
    for paper, items in sorted(groups.items()):
        links = ", ".join(
            f"<a href='all.html#{q['id']}'>{q['id']}</a>"
            for q in items)
        marks = sum(float(q.get("marks") or 0) for q in items)
        needs = sum(1 for q in items if q.get("status") == "needs_fix")
        approved = sum(1 for q in items if q.get("status") == "approved")
        rows.append(
            f"<tr><td>{paper}</td><td>{len(items)}</td>"
            f"<td>{_num(marks)}</td><td>{approved}</td>"
            f"<td>{needs}</td><td>{links}</td></tr>")
    page = """<!doctype html>
<html><head><meta charset="utf-8">
<title>CSC510 bank — by paper</title>
<style>
body { font-family: Arial, sans-serif; margin: 2rem; }
table { border-collapse: collapse; }
td, th { border: 1px solid #aaa; padding: .3rem .5rem; }
</style></head><body>
<h1>CSC510 bank — by paper</h1>
<p><a href="index.html">Open the round 2 review sheet</a> ·
<a href="all.html">Open the full bank sheet</a></p>
<table><tr><th>Paper</th><th>Questions</th><th>Marks</th>
<th>Approved</th><th>Needs fix</th><th>Questions</th></tr>
""" + "\n".join(rows) + """
</table></body></html>
"""
    path.write_text(page, encoding="utf-8")


def _gate_report_md(report: dict) -> str:
    counts = report["counts"]
    audit = report.get("audit") or {}
    approved = report.get("status") == "approved"
    status_line = (
        "Status: **approved by owner (2026-12-26)**"
        if approved else
        "Status: **pending owner approval — round 2 re-review**")
    lines = [
        "# CSC510 — Gate A bank review",
        "",
        f"Generated: {report['generated_on']}",
        status_line,
        "",
        "## Counts",
        "",
        f"- Papers processed: {counts['papers']} of {counts['papers_expected']}",
        f"- Questions: {counts['questions']} "
        f"({counts.get('objective_questions', 0)} objective PART A + "
        f"{counts.get('structured_questions', 0)} structured PART B/legacy)",
        f"- Status: **{counts['approved']} approved, "
        f"{counts['needs_fix']} needs_fix, {counts['rejected']} rejected, "
        f"{counts.get('extracted', 0)} extracted**",
        f"- Marks captured: {counts['marks_total']}",
        f"- Active assets: {counts['assets']}; rejected assets: "
        f"{counts.get('rejected_assets', 0)}",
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
    needs_heading = "Needs fix" if approved else "Needs fix — round 2"
    lines += ["", f"## {needs_heading}", ""]
    needs = report.get("needs_fix") or []
    if not needs:
        lines.append("None.")
    for row in needs[:300]:
        lines.append(
            f"- `{row['id']}` ({row['marks']} marks): "
            + "; ".join(row["reasons"]))
    if len(needs) > 300:
        lines.append(f"- … and {len(needs) - 300} more in `gate1_report.json`")
    lines += [
        "",
        "## Owner resolutions (2026-12-26)",
        "",
    ]
    for item in report.get("owner_resolutions") or []:
        lines.append(f"- {item}")
    if approved:
        approval = report.get("owner_approval") or {}
        lines += [
            "",
            "## Owner approval",
            "",
            f"- Gate A status: **approved** by **{approval.get('by', 'owner')}** "
            f"on **{approval.get('on', '')}**.",
            f"- Note: {approval.get('note', '')}",
        ]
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
            f"{item.get('marks')} marks from `{item.get('evidence')}`."
            + (f" {item.get('note')}" if item.get("note") else ""))
    for item in audit.get("rewrites") or []:
        evidence = item.get("evidence")
        if isinstance(evidence, list):
            evidence = ", ".join(str(value) for value in evidence)
        lines.append(
            f"- `{item.get('question_id')}` rewrite from `{evidence}`: "
            f"{item.get('note', '')}")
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
        "- Owner approved the notes fallback on 2026-12-26: answers for "
        "grammars/automata and Hoare-triple program correctness (not present "
        "in the 8 supplied notes) may be model_unofficial with an explicit "
        "notes-fallback disclosure and must not claim direct note grounding.",
        "- Answers remain `model_unofficial` unless independently "
        "`solver_verified`; no official CSC510 marking scheme was supplied.",
        "",
        "## Review",
        "",
        (f"- Final bank sheet (Gate A approved): `{report['review_sheet']}`"
         if approved else
         f"- Round 2 sheet (needs fix only): `{report['review_sheet']}`"),
        f"- Full bank sheet: `{report.get('all_review_sheet', '')}`",
        f"- By paper: `{BANK / 'review' / 'index_by_paper.html'}`",
        f"- Marks table: `{report['marks_csv']}`",
        f"- Decisions: `{report.get('decisions_file', '')}`",
        f"- Apply report: `{report.get('apply_report', '')}`",
        f"- Owner recreations: `{OWNER_DIR}`",
        "",
        ("Gate A is **approved** by owner on 2026-12-26; V3 format has not "
         "started." if approved else
         "Gate A is **not approved**. Review the round 2 sheet and exported "
         "decisions before continuing."),
        "",
    ]
    return "\n".join(lines)


def _copy_owner_decisions() -> dict:
    owner = load_json(OWNER_DECISIONS_SRC, {})
    if str(owner.get("subject")) != SUBJECT:
        raise SystemExit("owner_decisions.json is not for CSC510")
    save_json(OWNER_DECISIONS_COPY, owner)
    return owner


def _update_subject_fallback(owner: dict) -> None:
    subject = load_json(SUBJECT_JSON, {})
    fallback = owner.get("notes_fallback") or {}
    if not fallback.get("approved"):
        return
    answers = subject.setdefault("answers", {})
    answers["fallback"] = fallback
    notes = subject.setdefault("notes", {})
    notes["fallback_approved"] = True
    notes["fallback_approved_on"] = fallback.get("approved_on", "")
    notes["fallback"] = fallback
    save_json(SUBJECT_JSON, subject)


def apply_decisions(decisions_path: Path, *, render: bool = True) -> dict:
    source_path = Path(decisions_path)
    payload = load_json(source_path, {})
    if str(payload.get("subject")) != SUBJECT:
        raise SystemExit("review decisions are not for CSC510")
    owner = _copy_owner_decisions()
    _update_subject_fallback(owner)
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

    joint = (owner.get("joint_attribution_acceptance") or {})
    joint_qid = str(joint.get("question_id") or "")
    owner_html_by_asset: dict[str, str] = {}
    recreation_question_verdict: dict[str, str] = {}
    applied: list[dict] = []
    counts = {
        "decisions": len(decisions),
        "owner_approved": 0,
        "owner_needs_fix": 0,
        "owner_rejected": 0,
        "owner_override_approved": 0,
        "asset_recreation_html": 0,
        "asset_deleted": 0,
        "asset_use_original": 0,
        "asset_needs_recreation": 0,
    }
    for qid, decision in decisions.items():
        question = dict(questions[qid])
        exported_verdict = str(decision.get("verdict") or "").strip()
        if exported_verdict not in {"approved", "needs_fix", "rejected"}:
            raise SystemExit(f"{qid}: invalid verdict {exported_verdict!r}")
        raw_comment = str(decision.get("comment")
                          or decision.get("notes") or "").strip()
        plain_q = _plain_note(raw_comment)
        if plain_q.startswith("```"):
            plain_q = ""
        verdict = exported_verdict
        if qid == joint_qid:
            verdict = "approved"
            counts["owner_override_approved"] += 1
            question["owner_resolution"] = {
                **joint,
                "recorded_on": owner.get("recorded_on", _today()),
            }
            question["owner_joint_attribution"] = {
                "shared_marks": 6,
                "attributed_to": "d",
                "unallocated_parts": ["c"],
                "accepted_on": owner.get("recorded_on", _today()),
            }
            question["original_review_comment"] = plain_q
            question["parse_notes"] = []
            question["marks_complete"] = True
        if exported_verdict == "approved":
            counts["owner_approved"] += 1
        elif exported_verdict == "needs_fix":
            counts["owner_needs_fix"] += 1
        else:
            counts["owner_rejected"] += 1
        question["review_verdict_exported"] = exported_verdict
        question["review_verdict"] = verdict
        question["reviewed_on"] = _today()
        question["review_round"] = 1
        if qid != joint_qid and plain_q:
            question["review_note_text"] = plain_q
            question["review_notes"] = plain_q
        if qid == joint_qid:
            resolution = (
                "Owner accepted joint attribution (2026-12-26): parts c) and "
                "d) share one printed (6 marks) after d); bank attributes the "
                "joint 6 marks to d) and c) stays 0; no split invented.")
            question["review_note_text"] = resolution
            question["review_notes"] = resolution

        decision_assets = decision.get("assets") or {}
        html_for_question = {
            aid for aid in question.get("assets") or []
            if _owner_html(str(
                (decision_assets.get(aid) or {}).get("comment")
                or (decision_assets.get(aid) or {}).get("notes")
                or ""))[0]
        }
        asset_notes: list[str] = []
        keep_assets: list[str] = []
        removed_figures = 0
        kept_figures = 0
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
            elif asset.get("review_choice") == "use_original" and keep:
                counts["asset_use_original"] += 1
            if asset.get("selected_treatment") == "needs_recreation":
                counts["asset_needs_recreation"] += 1
            if not keep or asset.get("verdict") == "rejected":
                counts["asset_deleted"] += 1
                if asset.get("kind") == "figure":
                    removed_figures += 1
            else:
                keep_assets.append(aid)
                if asset.get("kind") == "figure":
                    kept_figures += 1
            save_json(store.asset_path(aid), asset)
            assets[aid] = asset
        if removed_figures and kept_figures == 0:
            _clean_figure_placeholders(question, removed_figures)
        if asset_notes:
            question["review_asset_notes"] = list(dict.fromkeys(asset_notes))
        question["assets"] = keep_assets

        if verdict == "approved":
            question["status"] = "approved"
            question["parse_notes"] = []
            for aid in keep_assets:
                asset = assets.get(aid) or {}
                if (asset.get("owner_recreation_file")
                        and asset.get("review_choice") == "use_recreation"):
                    asset["verdict"] = "approved"
                    save_json(store.asset_path(aid), asset)
                    assets[aid] = asset
            if qid != joint_qid and not question.get("review_note_text") \
                    and asset_notes:
                question["review_note_text"] = "; ".join(asset_notes) + "."
                question["review_notes"] = question["review_note_text"]
        elif verdict == "rejected":
            question["status"] = "rejected"
        else:
            question["status"] = "needs_fix"
            pieces = [part for part in [plain_q, *asset_notes] if part]
            fix_note = "; ".join(dict.fromkeys(pieces)) or (
                plain_q or "Owner flagged needs_fix.")
            question["fix_note"] = fix_note
            question["parse_notes"] = [fix_note]
            question["review_note_text"] = fix_note
            question["review_notes"] = fix_note
        question["unresolved_refs"] = []
        save_json(store.question_path(qid), question)
        questions[qid] = question
        applied.append({
            "question_id": qid,
            "owner_exported_verdict": exported_verdict,
            "review_verdict": verdict,
            "status": question["status"],
            "note": question.get("fix_note") or question.get(
                "review_note_text") or "",
        })

    for aid, document in owner_html_by_asset.items():
        _save_owner_html(aid, document)
    render_result: dict = {"written": [], "failed": []}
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

    counts["asset_rendered"] = len(render_result.get("written") or [])
    counts["asset_render_failed"] = len(render_result.get("failed") or [])
    metadata = _refresh(store, owner=owner, applied=applied, counts=counts,
                        render_result=render_result, payload=payload)
    report = {
        "schema_version": 1,
        "subject": SUBJECT,
        "applied_on": _now(),
        "decisions_exported_on": payload.get("exported_on", ""),
        "decisions_file": "data/tracking/csc510/bank/review/review_decisions.json",
        "owner_decisions_file": "src/subjects/csc510/owner_decisions.json",
        "counts": counts,
        "questions": applied,
        "render": render_result,
        "bank": metadata,
        "gate_a": "pending round 2 re-review",
    }
    save_json(APPLY_REPORT, report)
    APPLY_REPORT_MD.write_text(_apply_report_md(report), encoding="utf-8")
    _write_round2_md(applied, counts)
    return report


def _apply_report_md(report: dict) -> str:
    counts = report["counts"]
    lines = [
        "# CSC510 round 1 review — applied",
        "",
        f"Applied: {report['applied_on']}",
        f"Decisions exported: {report['decisions_exported_on']}",
        f"Owner decisions: `{report['decisions_file']}`",
        "",
        f"- Owner decisions: {counts['decisions']} total — "
        f"{counts['owner_approved']} approved, "
        f"{counts['owner_needs_fix']} needs_fix, "
        f"{counts['owner_rejected']} rejected.",
        f"- Explicit owner override: {counts['owner_override_approved']} "
        "question approved (`CSC510-2014-JUN-Q2`, joint attribution accepted).",
        f"- Bank after round 1: **{report['bank']['approved']} approved, "
        f"{report['bank']['needs_fix']} needs_fix, "
        f"{report['bank']['rejected']} rejected, "
        f"{report['bank']['extracted']} extracted**.",
        f"- Owner HTML recreations saved: {counts['asset_recreation_html']}",
        f"- Rendered recreations: {counts['asset_rendered']} "
        f"(failures: {counts['asset_render_failed']})",
        f"- Spurious watermark figures deleted: {counts['asset_deleted']}",
        f"- Assets: {report['bank']['assets']} active, "
        f"{report['bank']['rejected_assets']} rejected "
        f"({report['bank']['assets_approved']} approved, "
        f"{report['bank']['assets_pending']} pending round 2).",
        "",
        "Gate A remains **pending**. Only the needs-fix questions are shown in "
        "`review/index.html` for round 2; the full bank is in `review/all.html`.",
        "",
    ]
    return "\n".join(lines)


def _write_round2_md(applied: list[dict], counts: dict) -> None:
    rows = [row for row in applied if row["status"] == "needs_fix"]
    lines = [
        "# CSC510 — round 2 review (needs fix only)",
        "",
        f"Round 1: {counts.get('owner_approved', 0)} approved, "
        f"{counts.get('owner_needs_fix', 0)} needs_fix, "
        f"{counts.get('owner_rejected', 0)} rejected; "
        f"{counts.get('owner_override_approved', 0)} explicit owner override "
        "(`CSC510-2014-JUN-Q2` joint attribution accepted).",
        "",
        f"After applying fixes, **{len(rows)} questions** remain in the round 2 "
        "sheet. Owner HTML recreations were rendered to PNG for review; four "
        "spurious TERBUKA watermark figures were removed per owner notes.",
        "",
        "| Question | Owner round 1 | Current | What changed |",
        "|---|---|---|---|",
    ]
    for row in rows:
        note = str(row.get("note") or "").replace("|", "/")
        lines.append(
            f"| `{row['question_id']}` | "
            f"{row['owner_exported_verdict']} | {row['status']} | {note} |")
    lines += [
        "",
        "Open `data/tracking/csc510/bank/review/index.html` and export "
        "`review_decisions_round2.json` after reviewing the remaining "
        "questions and rendered recreations.",
        "",
    ]
    ROUND2_MD.write_text("\n".join(lines), encoding="utf-8")


def _refresh(store: BankStore, *, owner: dict, applied: list[dict],
             counts: dict, render_result: dict, payload: dict) -> dict:
    questions = list(store.questions())
    assets = list(store.assets())
    previous_index = load_json(BANK / "index.json", {})
    previous_report = load_json(BANK / "gate1_report.json", {})
    asset_map = {str(row["id"]): row for row in assets}
    for question in questions:
        linked = [asset_map[aid] for aid in question.get("assets") or []
                  if aid in asset_map
                  and asset_map[aid].get("verdict") != "rejected"]
        question["quality_score"] = quality_score(question, {
            row["id"]: row for row in linked})
        question["quality_band"] = quality_band(question["quality_score"])
        question["content_hash"] = question_content_hash(question)
        save_json(store.question_path(question["id"]), question)
    active_assets = [row for row in assets
                     if row.get("verdict") != "rejected"]
    rejected_assets = [row for row in assets
                       if row.get("verdict") == "rejected"]
    counts["bank_approved"] = sum(1 for q in questions
                                  if q["status"] == "approved")
    counts["bank_needs_fix"] = sum(1 for q in questions
                                   if q["status"] == "needs_fix")
    counts["bank_rejected"] = sum(1 for q in questions
                                  if q["status"] == "rejected")
    counts["bank_extracted"] = sum(1 for q in questions
                                   if q["status"] == "extracted")
    counts["assets_approved"] = sum(1 for a in active_assets
                                    if a.get("verdict") == "approved")
    counts["assets_pending"] = sum(1 for a in active_assets
                                   if a.get("verdict") == "pending")
    duplicate_clusters = [row for row in cluster_duplicates(questions)
                          if row["count"] > 1]
    duplicate_lookup = duplicate_map(questions)
    for question in questions:
        question["duplicate_cluster"] = duplicate_lookup.get(
            question["id"], question["id"])
    near_pairs = near_duplicate_pairs(questions)
    save_json(BANK / "duplicates.json", {
        "exact": duplicate_clusters, "near": near_pairs})

    needs_fix_questions = [q for q in questions
                           if q["status"] == "needs_fix"]
    unsure = [
        {
            "stage": "V2_bank",
            "question_ids": sorted(q["id"] for q in needs_fix_questions),
            "item": (
                f"Gate A round 2 owner review pending: "
                f"{len(needs_fix_questions)} needs_fix question(s) remain "
                "(8 owner HTML recreations rendered; 4 spurious watermark "
                "figures removed)."),
            "blocking": True,
            "opened": _today(),
        },
        {
            "stage": "V2_bank",
            "item": (
                "No official CSC510 marking scheme was supplied; answers must "
                "remain model_unofficial or solver_verified and notes-grounded "
                "under the approved fallback for uncovered topics."),
            "blocking": False,
            "opened": _today(),
        },
    ]
    save_json(BANK / "unsure.json", {
        "subject": SUBJECT, "generated_on": _now(), "items": unsure})

    previous_by_paper = {
        str(row.get("paper")): dict(row)
        for row in previous_index.get("papers") or []
        if isinstance(row, dict)
    }
    by_paper: dict[str, list[dict]] = {}
    for question in questions:
        by_paper.setdefault(question["source_paper"], []).append(question)
    paper_rows = []
    for paper in sorted(previous_by_paper or by_paper):
        base = previous_by_paper.get(paper, {"paper": paper})
        items = by_paper.get(paper, [])
        row = dict(base)
        row.update({
            "paper": paper,
            "questions": len(items),
            "marks": _num(sum(float(q.get("marks") or 0) for q in items)),
            "needs_fix": sum(1 for q in items
                             if q.get("status") == "needs_fix"),
            "approved": sum(1 for q in items
                            if q.get("status") == "approved"),
        })
        row.pop("marks_total_mismatch", None)
        if abs(float(row["marks"]) - 100.0) > 1e-9:
            row["marks_total_mismatch"] = True
        paper_rows.append(row)
    topics: dict[str, int] = {}
    for question in questions:
        for topic in question.get("topic_tags") or ["general"]:
            topics[topic] = topics.get(topic, 0) + 1
    previous_notes = previous_index.get("notes") or {}
    index_counts = {
        "papers": len(paper_rows),
        "papers_expected": int(previous_index.get("counts", {}).get(
            "papers_expected", len(paper_rows))),
        "papers_missing": int(previous_index.get("counts", {}).get(
            "papers_missing", 0)),
        "papers_incomplete": sum(1 for row in paper_rows
                                 if row.get("marks_total_mismatch")),
        "questions": len(questions),
        "objective_questions": sum(1 for q in questions
                                   if q.get("part") == "A"),
        "structured_questions": sum(1 for q in questions
                                    if q.get("part") != "A"),
        "approved": counts["bank_approved"],
        "needs_fix": counts["bank_needs_fix"],
        "rejected": counts["bank_rejected"],
        "extracted": counts["bank_extracted"],
        "assets": len(active_assets),
        "rejected_assets": len(rejected_assets),
        "references": sum(len(q.get("refs") or []) for q in questions),
        "unresolved_references": 0,
        "duplicate_clusters": len(duplicate_clusters),
        "near_duplicate_pairs": len(near_pairs),
        "unsure": len(unsure),
        "marks_total": _num(sum(float(q.get("marks") or 0)
                                for q in questions)),
    }
    index = {
        "schema_version": previous_index.get("schema_version", 2),
        "subject": SUBJECT,
        "generated_on": _now(),
        "model": previous_index.get("model", "vlm"),
        "counts": index_counts,
        "topics": dict(sorted(topics.items())),
        "notes": previous_notes,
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
        } for q in questions],
    }
    save_json(BANK / "index.json", index)
    _write_marks_csv(questions, REVIEW / "marks.csv")
    _write_paper_index(questions, REVIEW / "index_by_paper.html")

    all_sheet = build_review_sheet(
        store, REVIEW, subject=SUBJECT,
        title="CSC510 question bank (full)", filename="all.html")
    round2_sheet = build_review_sheet(
        store, REVIEW, subject=SUBJECT,
        title="CSC510 question bank — round 2 (needs fix only)",
        only_status={"needs_fix"}, filename="index.html")

    joint = owner.get("joint_attribution_acceptance") or {}
    fallback = owner.get("notes_fallback") or {}
    owner_resolutions = []
    if joint:
        owner_resolutions.append(
            f"`{joint.get('question_id')}`: owner decision — "
            f"{joint.get('decision')} ({joint.get('detail')}).")
    if fallback.get("approved"):
        owner_resolutions.append(
            "Lecture notes coverage gap fallback approved by owner on "
            f"{fallback.get('approved_on')}: {fallback.get('rule')}")
    unsure_text = [
        {"stage": "V2_bank", "item": item["item"],
         "blocking": bool(item.get("blocking"))}
        for item in unsure
    ]
    gate_report = dict(previous_report)
    gate_report.update({
        "schema_version": 2,
        "subject": SUBJECT,
        "generated_on": _now(),
        "gate": "A",
        "status": "pending",
        "review_round": 1,
        "next_review_round": 2,
        "counts": index_counts,
        "topics": index["topics"],
        "notes": previous_notes,
        "notes_chunks": int(previous_notes.get("chunk_count") or 0),
        "audit": previous_report.get("audit") or {},
        "papers": paper_rows,
        "missing_papers": [],
        "needs_fix": [{
            "id": q["id"], "source_paper": q["source_paper"],
            "question_no": q["question_no"], "marks": q["marks"],
            "reasons": q.get("parse_notes") or [],
        } for q in needs_fix_questions],
        "unsure": unsure_text,
        "owner_resolutions": owner_resolutions,
        "notes_fallback": fallback,
        "review_sheet": str(round2_sheet),
        "all_review_sheet": str(all_sheet),
        "marks_csv": str(REVIEW / "marks.csv"),
        "questions_dir": str(store.questions_dir),
        "assets_dir": str(store.assets_dir),
        "decisions_file": "data/tracking/csc510/bank/review/review_decisions.json",
        "apply_report": "data/tracking/csc510/bank/review/review_apply_report.md",
        "owner_recreations_dir": str(OWNER_DIR),
        "owner_approval": {
            "required": True, "approved": False,
            "by": "", "on": "", "note": "Round 1 applied; round 2 pending.",
        },
    })
    save_json(BANK / "gate1_report.json", gate_report)
    (BANK / "gate1_report.md").write_text(_gate_report_md(gate_report),
                                          encoding="utf-8")
    _write_v2_report(index, gate_report, owner)
    approvals = {
        "subject": SUBJECT,
        "gate_a": {
            "status": "pending", "by": "", "on": "",
            "evidence": [
                "data/tracking/csc510/bank/review/review_decisions.json",
                "data/tracking/csc510/bank/review/owner_decisions_round1.json",
                "data/tracking/csc510/bank/review/review_apply_report.md",
                "data/tracking/csc510/bank/review/ROUND2.md",
            ],
        },
        "review_round": 1,
        "by_qid": {q["id"]: q["status"] for q in questions},
        "owner_resolutions": owner_resolutions,
        "notes_fallback": fallback,
    }
    save_json(BANK / "approvals.json", approvals)
    _update_lifecycle(owner, index_counts, unsure, applied, counts,
                      round2_sheet)
    metadata = {
        "questions": len(questions),
        "approved": counts["bank_approved"],
        "needs_fix": counts["bank_needs_fix"],
        "rejected": counts["bank_rejected"],
        "extracted": counts["bank_extracted"],
        "assets": len(active_assets),
        "rejected_assets": len(rejected_assets),
        "assets_approved": counts["assets_approved"],
        "assets_pending": counts["assets_pending"],
        "duplicate_clusters": len(duplicate_clusters),
        "near_duplicate_pairs": len(near_pairs),
        "unsure": unsure_text,
        "review_sheet": str(round2_sheet),
        "all_review_sheet": str(all_sheet),
        "owner_recreations": sorted(
            a["id"] for a in assets if a.get("owner_recreation_file")),
    }
    return metadata


def _write_v2_report(index: dict, gate_report: dict, owner: dict) -> None:
    counts = index["counts"]
    approved = gate_report.get("status") == "approved"
    lines = [
        f"# CSC510 V2 — question bank "
        f"({'Gate A approved' if approved else 'Gate A round 1 applied'})",
        "",
        f"Generated: {_now()}",
        "",
        f"- Papers processed: {counts['papers']} of "
        f"{counts['papers_expected']}.",
        f"- Questions: **{counts['questions']}** "
        f"({counts['objective_questions']} objective PART A; "
        f"{counts['structured_questions']} structured PART B/legacy).",
        (f"- Status: **{counts['approved']} approved, "
         f"{counts['needs_fix']} needs_fix, {counts['rejected']} rejected, "
         f"{counts['extracted']} extracted** (Gate A approved by owner "
         "2026-12-26)." if approved else
         f"- Status after Gate A round 1: **{counts['approved']} approved, "
         f"{counts['needs_fix']} needs_fix, {counts['rejected']} rejected, "
         f"{counts['extracted']} extracted** (Gate A round 2 pending)."),
        f"- Marks captured: **{counts['marks_total']}**.",
        (f"- Assets: **{counts['assets']} active** (all approved after Gate A "
         f"round 2); **{counts['rejected_assets']} rejected** spurious "
         "watermark figures." if approved else
         f"- Assets: **{counts['assets']} active** "
         f"(4 approved originals/native tables; 8 pending round 2 rendered "
         f"recreations); **{counts['rejected_assets']} rejected** spurious "
         "watermark figures."),
        f"- Exact duplicate clusters: {counts['duplicate_clusters']}; "
        f"near-duplicate pairs: {counts['near_duplicate_pairs']}.",
        f"- Notes grounding corpus: {index['notes'].get('notes_count', 0)} "
        f"notes parsed by MinerU vlm, {index['notes'].get('chunk_count', 0)} "
        "chunks; owner approved the notes fallback on 2026-12-26.",
        "",
        "## Paper breakdown",
        "",
        "| Paper | Format | Questions | Marks | Approved | Needs fix |",
        "|---|---|---:|---:|---:|---:|",
    ]
    for row in index["papers"]:
        lines.append(
            f"| {row['paper']} | {row.get('format', '')} | "
            f"{row['questions']} | {row['marks']} | "
            f"{row.get('approved', 0)} | {row['needs_fix']} |")
    joint = owner.get("joint_attribution_acceptance") or {}
    fallback = owner.get("notes_fallback") or {}
    lines += [
        "",
        "## Gate A round 1 (applied 2026-12-26)",
        "",
        "- Owner exported 267 decisions: 255 approved, 12 needs_fix, "
        "0 rejected.",
        f"- Explicit override approved `{joint.get('question_id', '')}`: "
        f"{joint.get('decision', '')} (joint 6 marks attributed to d; c = 0).",
        "- 8 owner HTML recreations saved and rendered to PNG for round 2 "
        "visual review.",
        "- 4 spurious TERBUKA watermark figures marked rejected/removed from "
        "their questions.",
        f"- Notes fallback approved: {fallback.get('rule', '')}",
        ("- Round 2 review approved by owner on 2026-12-26: 11/11 remaining "
         "questions approved; all 267 questions approved; 12 active assets "
         "approved (8 rendered recreations + 4 native table/original crops); "
         "4 watermark assets rejected." if approved else
         "- 11 questions remain `needs_fix` for round 2."),
        "",
        "## Notes grounding",
        "",
        "- Owner-supplied lecture notes (8 files: 5 PPTX, 3 PDF; 172 "
        "slides/pages) were parsed through MinerU vlm as the answer source.",
        "- Corpus: `data/tracking/csc510/notes/notes_corpus.json`; readable "
        "version `notes_corpus.md`; extraction report "
        "`data/tracking/csc510/V1_NOTES_REPORT.md`.",
        "- V4 answers must cite note titles and slide/page numbers and remain "
        "`model_unofficial` unless independently `solver_verified`; topics "
        "absent from the notes use the owner-approved disclosed fallback.",
        "",
        ("## Gate A — approved (2026-12-26)" if approved else
         "## Gate A round 2 (pending)"),
        "",
        ("- Final bank sheet (Gate A approved): "
         "`data/tracking/csc510/bank/review/index.html`" if approved else
         "- Round 2 sheet (needs fix only): "
         "`data/tracking/csc510/bank/review/index.html`"),
        "- Full bank sheet: `data/tracking/csc510/bank/review/all.html`",
        "- By paper: `data/tracking/csc510/bank/review/index_by_paper.html`",
        "- Marks table: `data/tracking/csc510/bank/review/marks.csv`",
        "- Round 2 snapshot: `data/tracking/csc510/bank/review/round2.html`",
        "- Round 2 summary: `data/tracking/csc510/bank/review/ROUND2.md`",
        "- Round 1 apply report: `data/tracking/csc510/bank/review/review_apply_report.md`",
        "- Round 2 apply report: `data/tracking/csc510/bank/review/review_apply_report_round2.md`",
        "- Gate report: `data/tracking/csc510/bank/gate1_report.md` / `.json`",
        "- Bank index: `data/tracking/csc510/bank/index.json`",
        "",
        ("**Gate A is approved by owner on 2026-12-26.** No answers, templates "
         "or seeds are built yet (V3 format next)." if approved else
         "**Gate A is pending round 2 owner review.** No answers, templates or "
         "seeds are built yet."),
        "",
    ]
    (TRACKING / "V2_REPORT.md").write_text("\n".join(lines),
                                           encoding="utf-8")


def _update_lifecycle(owner: dict, counts: dict, unsure: list[dict],
                      applied: list[dict], apply_counts: dict,
                      round2_sheet: Path) -> None:
    state = load_json(LIFECYCLE, {})
    if not state:
        return
    state["updated"] = _now()
    v2 = state.setdefault("stages", {}).setdefault("V2_bank", {})
    v2["status"] = "in_progress"
    evidence = list(v2.get("evidence") or [])
    for path in (
        "data/tracking/csc510/bank/review/review_decisions.json",
        "data/tracking/csc510/bank/review/owner_decisions_round1.json",
        "src/subjects/csc510/owner_decisions.json",
        "data/tracking/csc510/bank/review/review_apply_report.json",
        "data/tracking/csc510/bank/review/review_apply_report.md",
        "data/tracking/csc510/bank/review/ROUND2.md",
        "data/tracking/csc510/bank/review/index.html",
        "data/tracking/csc510/bank/review/all.html",
        "data/tracking/csc510/bank/review/index_by_paper.html",
        "data/tracking/csc510/bank/review/owner_recreations/",
        "data/tracking/csc510/bank/gate1_report.md",
        "data/tracking/csc510/bank/gate1_report.json",
        "data/tracking/csc510/bank/approvals.json",
    ):
        if path not in evidence:
            evidence.append(path)
    v2["evidence"] = evidence
    v2["blockers"] = []
    v2["notes"] = (
        "V2 bank built 2026-12-25; Gate A round 1 owner decisions applied "
        "2026-12-26: 255 approved, 12 needs_fix exported; owner accepted joint "
        "attribution on CSC510-2014-JUN-Q2 (now approved) and approved the "
        "notes fallback for grammars/automata and Hoare-triple correctness "
        "(no additional notes available). 8 owner HTML recreations saved and "
        "rendered; 4 spurious TERBUKA watermark figures deleted. Current bank: "
        f"{counts['approved']} approved, {counts['needs_fix']} needs_fix, "
        f"{counts['rejected']} rejected, 0 extracted; {counts['assets']} "
        f"active assets ({apply_counts.get('assets_approved', 0)} approved, "
        f"{apply_counts.get('assets_pending', 0)} pending round 2), "
        f"{counts['rejected_assets']} rejected assets. Gate A round 2 owner "
        "review pending.")
    state["bank"] = {
        "questions": counts["questions"],
        "approved": counts["approved"],
        "needs_fix": counts["needs_fix"],
        "rejected": counts["rejected"],
        "assets": counts["assets"],
        "duplicate_clusters": counts["duplicate_clusters"],
    }
    state["unsure"] = [
        {"stage": item.get("stage", "V2_bank"), "question_ids":
         item.get("question_ids"), "item": item.get("item"),
         "blocking": bool(item.get("blocking"))}
        for item in unsure
    ]
    for item in state["unsure"]:
        if item.get("question_ids") is None:
            item.pop("question_ids", None)
    state["notes_fallback"] = owner.get("notes_fallback") or {}
    state["owner_resolutions"] = []
    joint = owner.get("joint_attribution_acceptance") or {}
    if joint:
        state["owner_resolutions"].append({
            "recorded_on": owner.get("recorded_on", _today()),
            "question_id": joint.get("question_id"),
            "decision": joint.get("decision"),
            "detail": joint.get("detail"),
        })
    if (owner.get("notes_fallback") or {}).get("approved"):
        state["owner_resolutions"].append({
            "recorded_on": owner.get("recorded_on", _today()),
            "decision": "approve notes fallback",
            "detail": (owner.get("notes_fallback") or {}).get("rule"),
        })
    state["stop_reason"] = (
        "Gate A round 2 owner review pending: "
        f"{counts['needs_fix']} needs_fix questions remain.")
    state["gates"].setdefault("A", {})["status"] = "pending"
    state["gates"]["A"]["by"] = ""
    state["gates"]["A"]["on"] = ""
    save_json(LIFECYCLE, state)


def apply_round2(decisions_path: Path, round_number: int = 2) -> dict:
    source_path = Path(decisions_path)
    payload = load_json(source_path, {})
    if str(payload.get("subject")) != SUBJECT:
        raise SystemExit("review decisions are not for CSC510")
    decisions = payload.get("questions") or {}
    store = BankStore(BANK)
    questions = {str(row["id"]): row for row in store.questions()}
    assets = {str(row["id"]): row for row in store.assets()}
    open_questions = sorted(qid for qid, question in questions.items()
                            if question.get("status") != "approved")
    if set(decisions) != set(open_questions):
        raise SystemExit(
            f"round {round_number} must decide exactly the questions not yet "
            f"approved: expected {open_questions}, got {sorted(decisions)}")
    REVIEW.mkdir(parents=True, exist_ok=True)
    decision_copy = REVIEW / f"review_decisions_round{round_number}.json"
    if source_path.resolve() != decision_copy.resolve():
        shutil.copyfile(source_path, decision_copy)
    current_index = REVIEW / "index.html"
    if current_index.is_file():
        shutil.copyfile(current_index, REVIEW / f"round{round_number}.html")
    owner = load_json(OWNER_DECISIONS_SRC, {})
    applied = []
    counts = {
        "decisions": len(decisions),
        "owner_approved": 0,
        "owner_needs_fix": 0,
        "owner_rejected": 0,
        "asset_recreation_approved": 0,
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
        if verdict == "approved":
            counts["owner_approved"] += 1
        elif verdict == "needs_fix":
            counts["owner_needs_fix"] += 1
        else:
            counts["owner_rejected"] += 1
        if question.get("fix_note"):
            question["round1_fix_note"] = question.pop("fix_note")
        question["review_verdict_exported_round2"] = verdict
        question["review_verdict"] = verdict
        question["review_round"] = round_number
        question["reviewed_on"] = _today()
        decision_assets = decision.get("assets") or {}
        for aid in list(question.get("assets") or []):
            asset = assets.get(aid)
            if asset is None:
                continue
            asset = dict(asset)
            asset["reviewed_on"] = _today()
            if verdict == "approved":
                if (asset.get("selected_treatment") == "html_recreation"
                        and asset.get("owner_recreation_file")):
                    path = Path(str(asset.get("path") or ""))
                    if not path.is_file():
                        path = OWNER_DIR / asset["owner_recreation_file"]
                    if path.is_file():
                        asset["path"] = str(path)
                        asset["sha256"] = _sha256_file(path)
                    asset["dpi"] = 200
                    asset["treatment"] = "html_recreation"
                    asset["selected_treatment"] = "html_recreation"
                    asset["verdict"] = "approved"
                    asset["review_note_text"] = (
                        "Owner approved the rendered recreation in round "
                        f"{round_number}.")
                    counts["asset_recreation_approved"] += 1
                else:
                    asset["verdict"] = "approved"
                    existing = str(asset.get("review_note_text") or "")
                    if asset.get("selected_treatment") == "native_table":
                        asset["review_note_text"] = (
                            existing or "Owner approved native table.")
                    else:
                        asset["review_note_text"] = (
                            f"{existing} Owner approved in round "
                            f"{round_number}.").strip()
                save_json(store.asset_path(aid), asset)
                assets[aid] = asset
            elif verdict == "needs_fix":
                if asset.get("selected_treatment") == "html_recreation":
                    asset["verdict"] = "pending"
                else:
                    asset["verdict"] = "pending"
                save_json(store.asset_path(aid), asset)
                assets[aid] = asset
            else:
                asset["verdict"] = "rejected"
                save_json(store.asset_path(aid), asset)
                assets[aid] = asset
        if verdict == "approved":
            question["status"] = "approved"
            question["parse_notes"] = []
            question["marks_complete"] = True
            question["review_note_text"] = plain_q or (
                f"Owner approved in round {round_number}.")
            question["review_notes"] = question["review_note_text"]
        elif verdict == "rejected":
            question["status"] = "rejected"
        else:
            question["status"] = "needs_fix"
            fix_note = plain_q or (
                f"Owner kept needs_fix in round {round_number}.")
            question["fix_note"] = fix_note
            question["parse_notes"] = [fix_note]
            question["review_note_text"] = fix_note
            question["review_notes"] = fix_note
        save_json(store.question_path(qid), question)
        questions[qid] = question
        applied.append({
            "question_id": qid,
            "review_verdict": verdict,
            "status": question["status"],
            "note": question.get("fix_note") or question.get(
                "review_note_text") or "",
        })

    final_questions = list(store.questions())
    final_assets = list(store.assets())
    duplicate_clusters = [row for row in cluster_duplicates(final_questions)
                          if row["count"] > 1]
    duplicate_lookup = duplicate_map(final_questions)
    asset_map = {str(row["id"]): row for row in final_assets}
    for question in final_questions:
        question["duplicate_cluster"] = duplicate_lookup.get(
            question["id"], question["id"])
        linked = [asset_map[aid] for aid in question.get("assets") or []
                  if aid in asset_map
                  and asset_map[aid].get("verdict") != "rejected"]
        question["quality_score"] = quality_score(question, {
            row["id"]: row for row in linked})
        question["quality_band"] = quality_band(question["quality_score"])
        question["content_hash"] = question_content_hash(question)
        save_json(store.question_path(question["id"]), question)
    near_pairs = near_duplicate_pairs(final_questions)
    save_json(BANK / "duplicates.json", {
        "exact": duplicate_clusters, "near": near_pairs})
    statuses = {
        "approved": sum(1 for q in final_questions
                        if q["status"] == "approved"),
        "needs_fix": sum(1 for q in final_questions
                         if q["status"] == "needs_fix"),
        "rejected": sum(1 for q in final_questions
                        if q["status"] == "rejected"),
        "extracted": sum(1 for q in final_questions
                         if q["status"] == "extracted"),
    }
    active_assets = [row for row in final_assets
                     if row.get("verdict") != "rejected"]
    rejected_assets = [row for row in final_assets
                       if row.get("verdict") == "rejected"]
    gate_approved = all(q.get("status") == "approved"
                        for q in final_questions)
    if gate_approved:
        unsure = [{
            "stage": "V2_bank",
            "item": (
                "No official CSC510 marking scheme was supplied; answers "
                "must remain model_unofficial or solver_verified and "
                "notes-grounded under the approved fallback for uncovered "
                "topics."),
            "blocking": False,
            "opened": _today(),
        }]
    else:
        remaining = sorted(q["id"] for q in final_questions
                           if q["status"] == "needs_fix")
        unsure = [
            {
                "stage": "V2_bank",
                "question_ids": remaining,
                "item": (
                    f"Gate A round {round_number + 1} owner review pending: "
                    f"{len(remaining)} needs_fix question(s) remain."),
                "blocking": True,
                "opened": _today(),
            },
            {
                "stage": "V2_bank",
                "item": (
                    "No official CSC510 marking scheme was supplied; answers "
                    "must remain model_unofficial or solver_verified and "
                    "notes-grounded."),
                "blocking": False,
                "opened": _today(),
            },
        ]
    save_json(BANK / "unsure.json", {
        "subject": SUBJECT, "generated_on": _now(), "items": unsure})

    previous_index = load_json(BANK / "index.json", {})
    previous_report = load_json(BANK / "gate1_report.json", {})
    previous_by_paper = {
        str(row.get("paper")): dict(row)
        for row in previous_index.get("papers") or []
        if isinstance(row, dict)
    }
    by_paper: dict[str, list[dict]] = {}
    for question in final_questions:
        by_paper.setdefault(question["source_paper"], []).append(question)
    paper_rows = []
    for paper in sorted(previous_by_paper or by_paper):
        base = previous_by_paper.get(paper, {"paper": paper})
        items = by_paper.get(paper, [])
        row = dict(base)
        row.update({
            "paper": paper,
            "questions": len(items),
            "marks": _num(sum(float(q.get("marks") or 0) for q in items)),
            "needs_fix": sum(1 for q in items
                             if q.get("status") == "needs_fix"),
            "approved": sum(1 for q in items
                            if q.get("status") == "approved"),
        })
        row.pop("marks_total_mismatch", None)
        if abs(float(row["marks"]) - 100.0) > 1e-9:
            row["marks_total_mismatch"] = True
        paper_rows.append(row)
    topics: dict[str, int] = {}
    for question in final_questions:
        for topic in question.get("topic_tags") or ["general"]:
            topics[topic] = topics.get(topic, 0) + 1
    previous_counts = previous_index.get("counts") or {}
    index_counts = dict(previous_counts)
    index_counts.update({
        "papers": len(paper_rows),
        "papers_expected": int(previous_counts.get("papers_expected",
                                                   len(paper_rows))),
        "papers_missing": int(previous_counts.get("papers_missing", 0)),
        "papers_incomplete": sum(1 for row in paper_rows
                                 if row.get("marks_total_mismatch")),
        "questions": len(final_questions),
        "objective_questions": sum(1 for q in final_questions
                                   if q.get("part") == "A"),
        "structured_questions": sum(1 for q in final_questions
                                    if q.get("part") != "A"),
        "approved": statuses["approved"],
        "needs_fix": statuses["needs_fix"],
        "rejected": statuses["rejected"],
        "extracted": statuses["extracted"],
        "assets": len(active_assets),
        "rejected_assets": len(rejected_assets),
        "references": sum(len(q.get("refs") or [])
                          for q in final_questions),
        "unresolved_references": 0,
        "duplicate_clusters": len(duplicate_clusters),
        "near_duplicate_pairs": len(near_pairs),
        "unsure": len(unsure),
        "marks_total": _num(sum(float(q.get("marks") or 0)
                                for q in final_questions)),
    })
    index = {
        "schema_version": previous_index.get("schema_version", 2),
        "subject": SUBJECT,
        "generated_on": _now(),
        "model": previous_index.get("model", "vlm"),
        "counts": index_counts,
        "topics": dict(sorted(topics.items())),
        "notes": previous_index.get("notes") or {},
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
        } for q in final_questions],
    }
    save_json(BANK / "index.json", index)
    _write_marks_csv(final_questions, REVIEW / "marks.csv")
    _write_paper_index(final_questions, REVIEW / "index_by_paper.html")

    all_sheet = build_review_sheet(
        store, REVIEW, subject=SUBJECT,
        title="CSC510 question bank (full)", filename="all.html")
    if gate_approved:
        final_sheet = build_review_sheet(
            store, REVIEW, subject=SUBJECT,
            title="CSC510 question bank — Gate A approved",
            filename="index.html", export_name="review_decisions_final.json")
    else:
        final_sheet = build_review_sheet(
            store, REVIEW, subject=SUBJECT,
            title=f"CSC510 question bank — round {round_number + 1} "
                  "(needs fix only)",
            only_status={"needs_fix"}, filename="index.html",
            export_name=f"review_decisions_round{round_number + 1}.json")

    joint = owner.get("joint_attribution_acceptance") or {}
    fallback = owner.get("notes_fallback") or {}
    owner_resolutions = []
    if joint:
        owner_resolutions.append(
            f"`{joint.get('question_id')}`: owner decision — "
            f"{joint.get('decision')} ({joint.get('detail')}).")
    if fallback.get("approved"):
        owner_resolutions.append(
            "Lecture notes coverage gap fallback approved by owner on "
            f"{fallback.get('approved_on')}: {fallback.get('rule')}")
    approval_note = (
        "Gate A approved by owner on 2026-12-26 after round 2 review: "
        f"{counts['owner_approved']}/{counts['decisions']} remaining "
        "questions approved; all 267 questions approved; 12 active assets "
        "approved (8 rendered recreations + 4 native table/original crops)."
        if gate_approved else
        "Round 2 review left open needs_fix questions.")
    gate_report = dict(previous_report)
    gate_report.update({
        "schema_version": 2,
        "subject": SUBJECT,
        "generated_on": _now(),
        "gate": "A",
        "status": "approved" if gate_approved else "pending",
        "review_round": round_number,
        "next_review_round": None if gate_approved else round_number + 1,
        "counts": index_counts,
        "topics": index["topics"],
        "notes": index["notes"],
        "notes_chunks": int((index["notes"] or {}).get("chunk_count") or 0),
        "audit": previous_report.get("audit") or {},
        "papers": paper_rows,
        "missing_papers": [],
        "needs_fix": [{
            "id": q["id"], "source_paper": q["source_paper"],
            "question_no": q["question_no"], "marks": q["marks"],
            "reasons": q.get("parse_notes") or [],
        } for q in final_questions if q["status"] == "needs_fix"],
        "unsure": [
            {"stage": item["stage"], "item": item["item"],
             "blocking": bool(item.get("blocking"))}
            for item in unsure
        ],
        "owner_resolutions": owner_resolutions,
        "notes_fallback": fallback,
        "review_sheet": str(final_sheet),
        "all_review_sheet": str(all_sheet),
        "marks_csv": str(REVIEW / "marks.csv"),
        "questions_dir": str(store.questions_dir),
        "assets_dir": str(store.assets_dir),
        "decisions_file": (
            "data/tracking/csc510/bank/review/review_decisions_round2.json"
            if round_number >= 2 else
            "data/tracking/csc510/bank/review/review_decisions.json"),
        "apply_report": (
            "data/tracking/csc510/bank/review/review_apply_report_round2.md"
            if round_number >= 2 else
            "data/tracking/csc510/bank/review/review_apply_report.md"),
        "owner_recreations_dir": str(OWNER_DIR),
        "owner_approval": {
            "required": True,
            "approved": bool(gate_approved),
            "by": "owner" if gate_approved else "",
            "on": "2026-12-26" if gate_approved else "",
            "note": approval_note,
        },
    })
    save_json(BANK / "gate1_report.json", gate_report)
    (BANK / "gate1_report.md").write_text(_gate_report_md(gate_report),
                                          encoding="utf-8")
    _write_v2_report(index, gate_report, owner)
    approvals = {
        "subject": SUBJECT,
        "gate_a": {
            "status": "approved" if gate_approved else "pending",
            "by": "owner" if gate_approved else "",
            "on": "2026-12-26" if gate_approved else "",
            "evidence": [
                "data/tracking/csc510/bank/review/review_decisions.json",
                "data/tracking/csc510/bank/review/owner_decisions_round1.json",
                "data/tracking/csc510/bank/review/review_apply_report.md",
                "data/tracking/csc510/bank/review/ROUND2.md",
                "data/tracking/csc510/bank/review/review_decisions_round2.json",
                "data/tracking/csc510/bank/review/review_apply_report_round2.json",
                "data/tracking/csc510/bank/review/review_apply_report_round2.md",
                "data/tracking/csc510/bank/review/round2.html",
                "data/tracking/csc510/bank/review/index.html",
                "data/tracking/csc510/bank/review/all.html",
                "data/tracking/csc510/bank/review/owner_recreations/",
                "data/tracking/csc510/bank/gate1_report.md",
                "data/tracking/csc510/bank/gate1_report.json",
            ],
            "note": approval_note,
        },
        "review_round": round_number,
        "by_qid": {q["id"]: q["status"] for q in final_questions},
        "owner_resolutions": owner_resolutions,
        "notes_fallback": fallback,
    }
    save_json(BANK / "approvals.json", approvals)

    report_path = REVIEW / f"review_apply_report_round{round_number}.json"
    report_md_path = REVIEW / f"review_apply_report_round{round_number}.md"
    apply_counts = {
        **counts,
        "bank_approved": statuses["approved"],
        "bank_needs_fix": statuses["needs_fix"],
        "bank_rejected": statuses["rejected"],
        "bank_extracted": statuses["extracted"],
        "assets_approved": sum(1 for a in active_assets
                               if a.get("verdict") == "approved"),
        "assets_pending": sum(1 for a in active_assets
                              if a.get("verdict") == "pending"),
    }
    round_report = {
        "schema_version": 1,
        "subject": SUBJECT,
        "applied_on": _now(),
        "round": round_number,
        "decisions_exported_on": payload.get("exported_on", ""),
        "decisions_file": "data/tracking/csc510/bank/review/"
                          f"review_decisions_round{round_number}.json",
        "counts": apply_counts,
        "questions": applied,
        "gate_a": "approved" if gate_approved else "pending",
        "owner_approval": gate_report["owner_approval"],
    }
    save_json(report_path, round_report)
    md_lines = [
        f"# CSC510 round {round_number} review — applied",
        "",
        f"Applied: {round_report['applied_on']}",
        f"Decisions exported: {round_report['decisions_exported_on']}",
        f"Decisions: `{round_report['decisions_file']}`",
        "",
        f"- Decisions: {counts['decisions']} total — "
        f"{counts['owner_approved']} approved, "
        f"{counts['owner_needs_fix']} needs_fix, "
        f"{counts['owner_rejected']} rejected.",
        f"- Approved rendered recreations: "
        f"{counts['asset_recreation_approved']}.",
        f"- Bank after round {round_number}: **{statuses['approved']} approved, "
        f"{statuses['needs_fix']} needs_fix, {statuses['rejected']} rejected, "
        f"{statuses['extracted']} extracted**.",
        f"- Assets: {len(active_assets)} active "
        f"({apply_counts['assets_approved']} approved, "
        f"{apply_counts['assets_pending']} pending); "
        f"{len(rejected_assets)} rejected.",
        f"- Gate A: **{'approved by owner on 2026-12-26' if gate_approved else 'pending'}**.",
        "",
    ]
    report_md_path.write_text("\n".join(md_lines), encoding="utf-8")

    _update_lifecycle_round2(owner, index_counts, unsure, gate_approved,
                             approval_note)
    return {
        "counts": apply_counts,
        "gate_a": "approved" if gate_approved else "pending",
        "owner_approval": gate_report["owner_approval"],
        "review_sheet": str(final_sheet),
        "all_review_sheet": str(all_sheet),
        "round2_snapshot": str(REVIEW / f"round{round_number}.html"),
        "apply_report": str(report_path),
    }


def _update_lifecycle_round2(owner: dict, counts: dict, unsure: list[dict],
                             gate_approved: bool, approval_note: str) -> None:
    state = load_json(LIFECYCLE, {})
    if not state:
        return
    state["updated"] = _now()
    v2 = state.setdefault("stages", {}).setdefault("V2_bank", {})
    evidence = list(v2.get("evidence") or [])
    for path in (
        "data/tracking/csc510/bank/review/review_decisions_round2.json",
        "data/tracking/csc510/bank/review/review_apply_report_round2.json",
        "data/tracking/csc510/bank/review/review_apply_report_round2.md",
        "data/tracking/csc510/bank/review/round2.html",
        "data/tracking/csc510/bank/review/index.html",
        "data/tracking/csc510/bank/review/all.html",
        "data/tracking/csc510/bank/review/index_by_paper.html",
        "data/tracking/csc510/bank/review/marks.csv",
        "data/tracking/csc510/bank/review/owner_recreations/",
        "src/subjects/csc510/review_apply.py",
        "data/tracking/csc510/bank/gate1_report.md",
        "data/tracking/csc510/bank/gate1_report.json",
        "data/tracking/csc510/bank/approvals.json",
    ):
        if path not in evidence:
            evidence.append(path)
    v2["evidence"] = evidence
    v2["blockers"] = []
    v2["status"] = "done" if gate_approved else "in_progress"
    v2["notes"] = (
        "V2 bank built 2026-12-25 from 21 MinerU V1 dossiers: 267 questions "
        "(120 PART A objective + 147 structured), 2100 marks (100 per paper), "
        "12 active assets, 4 rejected watermark assets, 0 exact duplicate "
        "clusters, 20 near-duplicate pairs. Gate A round 1 applied "
        "2026-12-26 (255 approved, 12 needs_fix; owner accepted joint "
        "attribution on CSC510-2014-JUN-Q2 and approved the notes fallback). "
        "Gate A round 2 applied 2026-12-26: 11/11 remaining questions "
        "approved; all 267/267 questions approved; 12/12 active assets "
        "approved (8 rendered recreations + 4 native table/original crops); "
        "Gate A approved by owner on 2026-12-26.")
    existing_resolutions = list(state.get("owner_resolutions") or [])
    if not existing_resolutions:
        joint = owner.get("joint_attribution_acceptance") or {}
        fallback = owner.get("notes_fallback") or {}
        if joint:
            existing_resolutions.append({
                "recorded_on": owner.get("recorded_on", _today()),
                "question_id": joint.get("question_id"),
                "decision": joint.get("decision"),
                "detail": joint.get("detail"),
            })
        if fallback.get("approved"):
            existing_resolutions.append({
                "recorded_on": owner.get("recorded_on", _today()),
                "decision": "approve notes fallback",
                "detail": fallback.get("rule"),
            })
    state["owner_resolutions"] = existing_resolutions
    state["notes_fallback"] = owner.get("notes_fallback") or {}
    state["bank"] = {
        "questions": counts["questions"],
        "approved": counts["approved"],
        "needs_fix": counts["needs_fix"],
        "rejected": counts["rejected"],
        "assets": counts["assets"],
        "duplicate_clusters": counts["duplicate_clusters"],
    }
    clean_unsure = []
    for item in unsure:
        entry = {"stage": item.get("stage", "V2_bank"),
                 "item": item.get("item"),
                 "blocking": bool(item.get("blocking"))}
        if item.get("question_ids"):
            entry["question_ids"] = item["question_ids"]
        clean_unsure.append(entry)
    state["unsure"] = clean_unsure
    gate_evidence = [
        "data/tracking/csc510/bank/review/review_decisions.json",
        "data/tracking/csc510/bank/review/owner_decisions_round1.json",
        "data/tracking/csc510/bank/review/review_apply_report.json",
        "data/tracking/csc510/bank/review/review_apply_report.md",
        "data/tracking/csc510/bank/review/ROUND2.md",
        "data/tracking/csc510/bank/review/review_decisions_round2.json",
        "data/tracking/csc510/bank/review/review_apply_report_round2.json",
        "data/tracking/csc510/bank/review/review_apply_report_round2.md",
        "data/tracking/csc510/bank/review/round2.html",
        "data/tracking/csc510/bank/review/index.html",
        "data/tracking/csc510/bank/review/all.html",
        "data/tracking/csc510/bank/review/owner_recreations/",
        "src/subjects/csc510/mark_audit.json",
        "src/subjects/csc510/owner_decisions.json",
        "data/tracking/csc510/bank/gate1_report.md",
        "data/tracking/csc510/bank/gate1_report.json",
        "data/tracking/csc510/bank/approvals.json",
    ]
    state["gates"]["A"] = {
        "status": "approved" if gate_approved else "pending",
        "by": "owner" if gate_approved else "",
        "on": "2026-12-26" if gate_approved else "",
        "evidence": gate_evidence,
        "note": approval_note,
    }
    state["stop_reason"] = (
        "Gate A approved; V3 format next." if gate_approved else
        f"Gate A round 2 review pending: {counts['needs_fix']} needs_fix "
        "questions remain.")
    save_json(LIFECYCLE, state)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--decisions", required=True)
    parser.add_argument("--round2", action="store_true")
    parser.add_argument("--no-render", action="store_true")
    args = parser.parse_args()
    if args.round2:
        result = apply_round2(Path(args.decisions), round_number=2)
        print(json.dumps({
            "counts": result["counts"],
            "gate_a": result["gate_a"],
            "owner_approval": result["owner_approval"],
            "review_sheet": result["review_sheet"],
            "all_review_sheet": result["all_review_sheet"],
            "round2_snapshot": result["round2_snapshot"],
            "apply_report": result["apply_report"],
        }, indent=2))
        return 0
    result = apply_decisions(Path(args.decisions), render=not args.no_render)
    print(json.dumps({
        "counts": result["counts"],
        "gate_a": result["gate_a"],
        "review_sheet": result["bank"]["review_sheet"],
        "all_review_sheet": result["bank"]["all_review_sheet"],
        "needs_fix": result["bank"]["needs_fix"],
        "approved": result["bank"]["approved"],
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
