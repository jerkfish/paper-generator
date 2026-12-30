"""Apply MAT423 Gate A bank review decisions.

The owner exports ``review_decisions.json`` from the Gate A review sheet.
This module validates the export against the bank, records each verdict on
the question records, updates counts/reports/approvals and, when every
question is approved, records Gate A approval in the lifecycle state.

Run:
    uv run python -m src.subjects.mat423.review_apply \\
        --decisions "C:/path/to/review_decisions.json"
"""
from __future__ import annotations

import argparse
import csv
import json
import shutil
from datetime import date, datetime, timezone
from pathlib import Path

from src import config
from src.bank.review import build_review_sheet
from src.bank.store import BankStore, load_json, save_json
from src.subjects.lifecycle import save_state

SUBJECT = "MAT423"
TRACKING = config.TRACKING_DIR / "mat423"
BANK = TRACKING / "bank"
REVIEW = BANK / "review"
DECISIONS = REVIEW / "review_decisions.json"
APPLY_REPORT = REVIEW / "review_apply_report.json"
APPLY_REPORT_MD = REVIEW / "review_apply_report.md"
LIFECYCLE = config.PROJECT_ROOT / "subjects" / SUBJECT / "lifecycle_state.json"
VALID_VERDICTS = ("approved", "needs_fix", "rejected")


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _today() -> str:
    return date.today().isoformat()


def _write_marks_csv(questions: list[dict], path: Path) -> None:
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


def apply_decisions(decisions_path: Path) -> dict:
    payload = load_json(decisions_path, {})
    if payload.get("schema") != "bank.review-decisions.v1":
        raise SystemExit("unexpected review decisions schema")
    if str(payload.get("subject") or "").upper() != SUBJECT:
        raise SystemExit("review decisions subject is not MAT423")
    decided = payload.get("questions") or {}
    store = BankStore(BANK).ensure()
    questions = sorted(store.questions(), key=lambda q: q["id"])
    bank_ids = {q["id"] for q in questions}
    if set(decided) != bank_ids:
        missing = sorted(bank_ids - set(decided))
        extra = sorted(set(decided) - bank_ids)
        raise SystemExit(
            f"review decisions do not match bank: missing={missing[:5]} "
            f"extra={extra[:5]}")
    verdicts = {"approved": 0, "needs_fix": 0, "rejected": 0}
    reviewed = []
    for question in questions:
        entry = decided[question["id"]] or {}
        verdict = str(entry.get("verdict") or "").strip().lower()
        if verdict not in VALID_VERDICTS:
            raise SystemExit(
                f"{question['id']}: invalid verdict {verdict!r}")
        question["status"] = verdict
        verdicts[verdict] += 1
        comment = str(entry.get("comment") or entry.get("notes") or "").strip()
        if comment:
            question["review_notes"] = comment
        store.save_question(question)
        reviewed.append(question)

    # Keep an exact copy of the owner's export for the audit trail.
    REVIEW.mkdir(parents=True, exist_ok=True)
    shutil.copy2(decisions_path, DECISIONS)

    index = load_json(BANK / "index.json", {})
    counts = index.setdefault("counts", {})
    statuses = {status: sum(1 for q in questions if q["status"] == status)
                for status in ("approved", "needs_fix", "rejected",
                               "extracted")}
    counts.update({
        "questions": len(questions),
        "approved": statuses["approved"],
        "needs_fix": statuses["needs_fix"],
        "rejected": statuses["rejected"],
        "extracted": statuses["extracted"],
        "marks_total": sum(q.get("marks") or 0 for q in questions),
    })
    index["generated_on"] = _now()
    save_json(BANK / "index.json", index)
    try:
        from src.subjects.mat423.bank_build import _write_paper_index
        _write_paper_index(index, REVIEW)
    except Exception:
        pass

    # Unsure items: Gate A pending clears once approved; non-blocking parser
    # notes and the missing-scheme note remain recorded.
    unsure_doc = load_json(BANK / "unsure.json", {})
    unsure_items = [
        item for item in unsure_doc.get("items") or []
        if not (item.get("blocking")
                and item.get("item") == "Gate A owner review pending.")
    ]
    counts["unsure"] = len(unsure_items)
    save_json(BANK / "unsure.json", {
        "subject": SUBJECT, "generated_on": _now(), "items": unsure_items})

    gate_approved = (statuses["approved"] == len(questions)
                     and statuses["needs_fix"] == 0
                     and statuses["rejected"] == 0)
    ensure_evidence = [
        "data/tracking/mat423/bank/review/review_decisions.json",
        "data/tracking/mat423/bank/review/review_apply_report.json",
        "data/tracking/mat423/bank/review/review_apply_report.md",
        "data/tracking/mat423/bank/review/all.html",
        "data/tracking/mat423/bank/review/index.html",
        "data/tracking/mat423/bank/approvals.json",
    ]
    if gate_approved:
        ensure_evidence += [
            "data/tracking/mat423/bank/gate1_report.md",
            "data/tracking/mat423/bank/gate1_report.json",
        ]
    approval_note = (
        f"Gate A approved by owner on {_today()}; "
        f"{statuses['approved']}/{len(questions)} bank questions approved, "
        f"{statuses['needs_fix']} needs_fix, {statuses['rejected']} rejected."
        if gate_approved else
        f"Gate A review applied on {_today()}: "
        f"{statuses['approved']}/{len(questions)} approved, "
        f"{statuses['needs_fix']} needs_fix, {statuses['rejected']} rejected.")
    save_json(BANK / "approvals.json", {
        "subject": SUBJECT,
        "gate_a": {
            "status": "approved" if gate_approved else "pending",
            "by": "owner" if gate_approved else "",
            "on": _today() if gate_approved else "",
            "evidence": ensure_evidence,
            "note": approval_note,
        },
        "by_qid": {},
    })

    # Full snapshot before replacing index.html with the approved sheet.
    build_review_sheet(
        store, REVIEW, subject=SUBJECT,
        title="MAT423 v2 bank — full review",
        filename="all.html", export_name="review_decisions_all.json")
    if gate_approved:
        review_sheet = build_review_sheet(
            store, REVIEW, subject=SUBJECT,
            title="MAT423 v2 bank — Gate A approved",
            filename="index.html",
            export_name="review_decisions_final.json")
    else:
        review_sheet = build_review_sheet(
            store, REVIEW, subject=SUBJECT,
            title="MAT423 v2 bank — needs fix only",
            only_status={"needs_fix"}, filename="index.html",
            export_name="review_decisions_round2.json")
    _write_marks_csv(reviewed, REVIEW / "marks.csv")

    report = load_json(BANK / "gate1_report.json", {})
    report.update({
        "generated_on": _now(),
        "status": "approved" if gate_approved else "pending",
        "counts": counts,
        "papers": index.get("papers") or report.get("papers") or [],
        "needs_fix": [
            {"id": q["id"], "source_paper": q["source_paper"],
             "part": q.get("part", ""), "marks": q["marks"],
             "reasons": q.get("parse_notes") or []}
            for q in reviewed if q["status"] == "needs_fix"
        ],
        "unsure": unsure_items,
        "review_sheet": str(review_sheet),
        "full_review_sheet": str(REVIEW / "all.html"),
        "marks_csv": str(REVIEW / "marks.csv"),
        "owner_approval": {
            "required": True,
            "approved": gate_approved,
            "by": "owner" if gate_approved else "",
            "on": _today() if gate_approved else "",
            "note": approval_note,
        },
    })
    save_json(BANK / "gate1_report.json", report)
    (BANK / "gate1_report.md").write_text(
        _gate_report_md(report), encoding="utf-8")

    apply_report = {
        "subject": SUBJECT,
        "applied_on": _now(),
        "decisions_file": str(decisions_path),
        "schema": payload.get("schema"),
        "questions": len(questions),
        "verdicts": verdicts,
        "gate_a": report["status"],
        "owner_approval": report["owner_approval"],
        "counts": counts,
        "approved_question_ids": [
            q["id"] for q in reviewed if q["status"] == "approved"],
        "needs_fix_question_ids": [
            q["id"] for q in reviewed if q["status"] == "needs_fix"],
        "rejected_question_ids": [
            q["id"] for q in reviewed if q["status"] == "rejected"],
    }
    save_json(APPLY_REPORT, apply_report)
    APPLY_REPORT_MD.write_text(
        _apply_report_md(apply_report), encoding="utf-8")

    _update_lifecycle(apply_report, gate_approved=gate_approved)
    return apply_report


def _gate_report_md(report: dict) -> str:
    counts = report["counts"]
    approved = report.get("status") == "approved"
    lines = [
        "# MAT423 v2 — Gate A bank review",
        "",
        f"Generated: {report['generated_on']}",
        ("Status: **approved by owner**" if approved else
         "Status: **pending owner approval**"),
        "",
        "## Counts",
        "",
        f"- Papers processed: {counts['papers']} of {counts['papers_expected']}",
        f"- Questions: {counts['questions']}",
        f"- Status: {counts.get('approved', 0)} approved, "
        f"{counts['needs_fix']} needs_fix, {counts.get('rejected', 0)} rejected, "
        f"{counts.get('extracted', 0)} extracted",
        f"- Marks captured: {counts['marks_total']}",
        f"- Assets: {counts['assets']} ({counts['fallback_assets']} page-crop "
        "fallbacks)",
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
    lines += ["", "## Needs fix", ""]
    if not report["needs_fix"]:
        lines.append("None.")
    for row in report["needs_fix"]:
        lines.append(
            f"- `{row['id']}` ({row['source_paper']}, {row['marks']} marks): "
            + ("; ".join(row["reasons"]) or "needs_fix"))
    lines += [
        "",
        "## Review",
        "",
        f"- Current review sheet: `{report['review_sheet']}`",
        f"- Full review sheet: `{report.get('full_review_sheet', '')}`",
        f"- Marks table: `{report['marks_csv']}`",
        f"- Questions: `{report['questions_dir']}`",
        "- Owner decisions: "
        "`data/tracking/mat423/bank/review/review_decisions.json`",
        "- Apply report: "
        "`data/tracking/mat423/bank/review/review_apply_report.md`",
        "",
        ("Gate A is **approved** by the owner on "
         f"{report['owner_approval']['on']}: "
         f"{counts['approved']}/{counts['questions']} questions approved, "
         f"{counts['needs_fix']} needs_fix, {counts['rejected']} rejected. "
         "The bank is ready for V3."
         if approved else
         "Gate A is **pending** owner approval."),
        "",
    ]
    return "\n".join(lines)


def _apply_report_md(report: dict) -> str:
    counts = report["counts"]
    lines = [
        "# MAT423 Gate A review application",
        "",
        f"Applied: {report['applied_on']}",
        f"Decisions file: `{report['decisions_file']}`",
        f"Gate A status: **{report['gate_a']}**",
        "",
        "## Decisions",
        "",
        f"- Questions reviewed: {report['questions']}",
        f"- Approved: {report['verdicts']['approved']}",
        f"- Needs fix: {report['verdicts']['needs_fix']}",
        f"- Rejected: {report['verdicts']['rejected']}",
        "",
        "## Bank counts",
        "",
        f"- Questions: {counts['questions']}",
        f"- Approved: {counts['approved']}",
        f"- Needs fix: {counts['needs_fix']}",
        f"- Rejected: {counts['rejected']}",
        f"- Marks total: {counts['marks_total']}",
        f"- Unsure items: {counts['unsure']}",
        "",
    ]
    if report["needs_fix_question_ids"]:
        lines.append("Needs-fix questions: " + ", ".join(
            report["needs_fix_question_ids"]))
        lines.append("")
    if report["rejected_question_ids"]:
        lines.append("Rejected questions: " + ", ".join(
            report["rejected_question_ids"]))
        lines.append("")
    return "\n".join(lines)


def _update_lifecycle(report: dict, *, gate_approved: bool) -> None:
    state = load_json(LIFECYCLE, {})
    if not state:
        return
    stage = state.setdefault("stages", {}).setdefault("V2_bank", {})
    evidence = list(stage.get("evidence") or [])
    for path in (
        "data/tracking/mat423/bank/review/review_decisions.json",
        "data/tracking/mat423/bank/review/review_apply_report.json",
        "data/tracking/mat423/bank/review/review_apply_report.md",
        "data/tracking/mat423/bank/review/all.html",
        "data/tracking/mat423/bank/approvals.json",
        "data/tracking/mat423/bank/gate1_report.md",
        "data/tracking/mat423/bank/gate1_report.json",
    ):
        if path not in evidence:
            evidence.append(path)
    stage["evidence"] = evidence
    gate_a = state.setdefault("gates", {}).setdefault("A", {})
    gate_evidence = list(gate_a.get("evidence") or [])
    for path in (
        "data/tracking/mat423/bank/review/review_decisions.json",
        "data/tracking/mat423/bank/review/review_apply_report.md",
        "data/tracking/mat423/bank/review/review_apply_report.json",
        "data/tracking/mat423/bank/review/all.html",
        "data/tracking/mat423/bank/gate1_report.md",
    ):
        if path not in gate_evidence:
            gate_evidence.append(path)
    gate_a["evidence"] = gate_evidence
    counts = report["counts"]
    if gate_approved:
        gate_a["status"] = "approved"
        gate_a["by"] = "owner"
        gate_a["on"] = _today()
        stage["blockers"] = []
        stage["notes"] = (
            "V2 bank built 2026-12-30 from 33 MinerU dossiers: 247 questions "
            "(78 early PART A/B structured + 119 single-stream 2012-2019 + "
            "50 single-stream 2021-2026), 3300 marks (100 per paper), 0 "
            "assets, 0 exact duplicate clusters, 121 near-duplicate pairs, "
            "0 unresolved references. Owner Gate A review applied on "
            f"{_today()}: {counts['approved']}/{counts['questions']} "
            "questions approved, 0 needs_fix, 0 rejected. Gate A approved.")
        state["stop_reason"] = "Gate A approved; V3 format next."
    else:
        gate_a["status"] = "pending"
        gate_a["by"] = ""
        gate_a["on"] = ""
        stage["status"] = "in_progress"
        stage["blockers"] = [
            f"Gate A owner approval pending: {counts['needs_fix']} "
            "needs_fix question(s) remain."]
        stage["notes"] = (
            "Owner Gate A review applied on "
            f"{_today()}: {counts['approved']}/{counts['questions']} "
            f"approved, {counts['needs_fix']} needs_fix, "
            f"{counts['rejected']} rejected. Gate A approval pending.")
        state["stop_reason"] = (
            f"Gate A owner review pending: {counts['needs_fix']} "
            "needs_fix questions remain.")
    # Unsure list: keep the non-blocking notes; drop the Gate A pending item.
    state["unsure"] = [
        item for item in state.get("unsure") or []
        if not (item.get("blocking")
                and item.get("item") == "Gate A owner review pending.")
    ]
    bank = state.setdefault("bank", {})
    bank.update({
        "questions": counts["questions"],
        "approved": counts["approved"],
        "needs_fix": counts["needs_fix"],
        "rejected": counts["rejected"],
        "extracted": counts["extracted"],
        "assets": counts["assets"],
        "duplicate_clusters": counts["duplicate_clusters"],
        "marks_total": counts["marks_total"],
        "unresolved_references": counts["unresolved_references"],
    })
    save_state(config.PROJECT_ROOT, SUBJECT, state)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--decisions", required=True)
    args = parser.parse_args()
    result = apply_decisions(Path(args.decisions))
    print(json.dumps({
        "questions": result["questions"],
        "verdicts": result["verdicts"],
        "gate_a": result["gate_a"],
        "counts": result["counts"],
    }, indent=2))


if __name__ == "__main__":
    main()
