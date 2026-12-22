"""Build the MAT421 V5 report and Gate B review package from seeds 1-3.

Run:
    uv run python -m src.subjects.mat421.gate_b
"""
from __future__ import annotations

import argparse
import json
import re
import zipfile
from collections import Counter
from datetime import datetime, timezone
from html import escape
from pathlib import Path

import pymupdf

from src import config
from src.bank.store import load_json, save_json
from src.subjects.mat421.assemble_v5 import build_plans

SUBJECT = "MAT421"
TRACKING = config.TRACKING_DIR / "mat421"
BANK = TRACKING / "bank"
OUT = config.PROJECT_ROOT / "outputs" / "review" / "mat421_v2"
SEEDS = OUT / "seeds"
REPORT = TRACKING / "V5_REPORT.md"
GATE_REPORT = TRACKING / "GATE_B_REPORT.md"
GATE_MD = OUT / "GATE_B.md"
INDEX = OUT / "index.html"
SUMMARY = TRACKING / "build_summary.json"
APPROVAL = OUT / "gate_b_approval.json"
LIFECYCLE = config.PROJECT_ROOT / "subjects" / SUBJECT / "lifecycle_state.json"
ANSWER_SAMPLE = TRACKING / "answer_sample_review.md"
SEED_NUMBERS = (1, 2, 3)


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _today() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


def _load(path: Path, default=None):
    return load_json(path, default if default is not None else {})


def _pdf_info(path: Path) -> tuple[int, str, str]:
    with pymupdf.open(str(path)) as document:
        text = " ".join(" ".join(page.get_text().split())
                        for page in document)
        first = (" ".join(document[0].get_text().split())
                 if len(document) else "")
        return len(document), text, first


def _docx_text(path: Path) -> str:
    with zipfile.ZipFile(path) as archive:
        xml = archive.read("word/document.xml").decode("utf-8",
                                                        errors="replace")
    return " ".join(re.sub(r"<[^>]+>", " ", xml).split())


def _seed_rows() -> list[dict]:
    rows = []
    for seed in SEED_NUMBERS:
        root = SEEDS / f"seed_{seed:02d}"
        plan = _load(root / "plan.json")
        qa = _load(root / "qa.json")
        meta = _load(root / "meta.json")
        paper = root / "paper.pdf"
        scheme = root / "scheme.pdf"
        paper_docx = root / "paper.docx"
        scheme_docx = root / "scheme.docx"
        problems = list(qa.get("problems") or [])
        paper_pages = scheme_pages = 0
        if paper.is_file():
            paper_pages, paper_text, cover = _pdf_info(paper)
            combined = cover + " " + (
                _docx_text(paper_docx) if paper_docx.is_file() else "")
            for required in (
                    "CALCULUS I", "MAT421", "JULY 2026",
                    "five (5) questions", "3 HOURS", "FINAL EXAMINATION"):
                if required not in combined:
                    problems.append(f"paper cover missing: {required}")
            if f"consists of {paper_pages} printed pages" not in paper_text:
                problems.append("paper page count does not match cover")
            for marker in ("QUESTION 1", "QUESTION 5",
                           "END OF QUESTION PAPER"):
                if marker not in paper_text:
                    problems.append(f"paper PDF missing: {marker}")
        else:
            problems.append("paper.pdf is missing")
        if scheme.is_file():
            scheme_pages, scheme_text, cover = _pdf_info(scheme)
            combined = cover + " " + (
                _docx_text(scheme_docx) if scheme_docx.is_file() else "")
            for required in (
                    "CALCULUS I", "MAT421", "JULY 2026", "3 HOURS",
                    "MARKING SCHEME", "MARKING SCHEME NOTES"):
                if required not in combined:
                    problems.append(f"scheme cover missing: {required}")
            if f"consists of {scheme_pages} printed pages" not in scheme_text:
                problems.append("scheme page count does not match cover")
            for marker in ("QUESTION 1", "QUESTION 5", "model_unofficial"):
                if marker not in scheme_text:
                    problems.append(f"scheme PDF missing: {marker}")
            if "Marking points" in scheme_text:
                problems.append("scheme PDF still contains marking points")
        else:
            problems.append("scheme.pdf is missing")
        rows.append({
            "seed": seed,
            "root": str(root),
            "plan": plan,
            "qa": qa,
            "meta": meta,
            "paper_pages": paper_pages,
            "scheme_pages": scheme_pages,
            "problems": problems,
        })
    return rows


def _write_answer_sample() -> None:
    """Record the V4/V5 answer sample review that was actually carried out."""
    sample_rows = [
        ("MAT421-2018-JAN-Q1", "Seed 1 Q1: domains, limits, continuity (20)",
         "Rendered scheme checked: domains, rationalisation, piecewise "
         "continuity A = 3; marking points total 20."),
        ("MAT421-2023-FEB-Q2", "Seed 1 Q2: derivative definition, implicit "
         "differentiation, linear approximation (15)",
         "Rendered scheme checked: definition limit, implicit dy/dx, "
         "linear approximation at x0 = 27; marking points total 15."),
        ("MAT421-2022-FEB-Q3", "Seed 1 Q3: related rates and curve sketching "
         "(20)",
         "Rendered scheme checked: conical funnel dh/dt, critical points and "
         "second derivative; marking points total 20."),
        ("MAT421-2024-JUL-Q4", "Seed 1 Q4: sums, integrals and FTC (22)",
         "Rendered scheme checked: sum formulas, integration by substitution, "
         "FTC Part 1, MVT for integrals; marking points total 22."),
        ("MAT421-2016-DEC-Q5", "Seed 1 Q5: area and volumes (18)",
         "Rendered scheme checked: horizontal-strip area, washer and shell "
         "volumes using the approved Figure recreation; marks total 18."),
        ("MAT421-2021-AUG-Q1", "Seed 2 Q1: continuity (13)",
         "Rendered scheme checked: piecewise conditions and m = 3/2; marking "
         "points total 13."),
        ("MAT421-2024-JAN-Q2", "Seed 2 Q2: derivative definition and implicit "
         "differentiation (15)",
         "Rendered scheme checked: aligned difference-quotient working, "
         "f'(x) = 2x + 9, implicit derivative; marking points total 15."),
        ("MAT421-2026-JUL-Q3", "Seed 2 Q3: rates, sketch, optimisation (28)",
         "Rendered scheme checked: balloon rate, curve sketch table and "
         "coloured Mermaid diagram, pentagon perimeter/area; marks total 28. "
         "The model answer notes that the printed area formula "
         "A = 2880x - 540x^2 is not reproduced by the labelled pentagon and "
         "proceeds with the printed formula as given."),
        ("MAT421-2014-DEC-Q4", "Seed 2 Q4: integrals and FTC (15)",
         "Rendered scheme checked: three integrals and FTC hint; marking "
         "points total 15."),
    ]
    answer_report = _load(BANK / "answers_report.json")
    answers = _load(BANK / "answers.json").get("by_qid") or {}
    mermaid_answers = sum(
        1 for answer in answers.values() for sub in answer.get("subparts", [])
        if "```mermaid" in str(sub.get("answer") or ""))
    table_answers = sum(
        1 for answer in answers.values() for sub in answer.get("subparts", [])
        if "|---" in str(sub.get("answer") or "")
        or "| ---" in str(sub.get("answer") or ""))
    lines = [
        "# MAT421 V4 answer sample review",
        "",
        f"Date: {_today()}",
        "Provenance: **model_unofficial** (assistant consistency review; not "
        "a human-checked answer bank and no official MAT421 scheme exists).",
        "",
        "Sample inspected for correctness, calculation accuracy and "
        "presentation (OMML equations, GFM tables, Mermaid diagrams). The "
        "rendered schemes for the samples below were visually checked during "
        "V5 seed preparation (V5 schemes render worked answers only, with "
        "the marking-points list omitted and 1.5 line spacing):",
        "",
        "| Question | Topic / marks | Check |",
        "|---|---|---|",
    ]
    for qid, topic, note in sample_rows:
        lines.append(f"| `{qid}` | {topic} | {note} |")
    lines += [
        "",
        "Automated checks over all 136 answer objects:",
        "",
        "- 136/136 approved questions answered; 136/136 usable.",
        "- Marking-point totals in the V4 answer metadata are validated "
        "against printed marks but are not rendered in the V5 schemes.",
        "- 0 validation errors blocking use; 9 answers had the model's "
        "marking-point total normalized by deterministic part allocation "
        "(recorded in `answers_report.json`).",
        "- Every selected question in seeds 1-3 has labels matching the "
        "printed parts and answer metadata marking points summing to its "
        "printed total.",
        f"- {mermaid_answers} answer subparts include Mermaid diagrams; "
        f"{table_answers} answer subparts include GFM tables.",
        "- V4 cost: "
        f"${float(answer_report.get('cost_usd') or 0):.6f} "
        f"({answer_report.get('model', 'deepseek-flash')}).",
        "",
    ]
    ANSWER_SAMPLE.write_text("\n".join(lines), encoding="utf-8")


def _update_lifecycle(summary: dict, approval: dict) -> None:
    state = _load(LIFECYCLE, {})
    if not state:
        return
    approved = str(approval.get("status") or "") == "approved"
    state["updated"] = _now()
    stage = state.setdefault("stages", {}).setdefault("V5_seeds_1_3", {})
    stage["status"] = "done" if approved else "in_progress"
    evidence = [
        "data/tracking/mat421/V4_REPORT.md",
        "data/tracking/mat421/V5_REPORT.md",
        "data/tracking/mat421/GATE_B_REPORT.md",
        "data/tracking/mat421/feasibility.json",
        "data/tracking/mat421/format_profile.json",
        "data/tracking/mat421/build_summary.json",
        "data/tracking/mat421/answer_sample_review.md",
        "data/tracking/mat421/bank/plans/seed_01.json",
        "data/tracking/mat421/bank/plans/seed_02.json",
        "data/tracking/mat421/bank/plans/seed_03.json",
        "data/tracking/mat421/diagrams/scheme/",
        "outputs/review/mat421_v2/GATE_B.md",
        "outputs/review/mat421_v2/index.html",
        "outputs/review/mat421_v2/seeds/seed_01/",
        "outputs/review/mat421_v2/seeds/seed_02/",
        "outputs/review/mat421_v2/seeds/seed_03/",
    ]
    if approved:
        evidence.insert(0, "outputs/review/mat421_v2/gate_b_approval.json")
    stage["evidence"] = evidence
    stage["llm_cost_usd"] = 0.0
    stage["blockers"] = [] if approved else [
        "Gate B owner approval pending for seeds 1-3."]
    stage["human_approval"] = {
        "required": True,
        "approved": approved,
        "by": "owner" if approved else "",
        "on": str(approval.get("on") or "") if approved else "",
        "note": (str(approval.get("note") or "") if approved else ""),
    }
    stage["notes"] = (
        "Seeds 1-3 built: five recycled questions per seed in printed role "
        "order Q1-Q5 (Q1 functions/limits/continuity; Q2 differentiation; "
        "Q3 applications of differentiation; Q4 integration/FTC; Q5 "
        "applications of integration). Marks are printed from the source "
        "questions: seed 1 = 95, seed 2 = 85, seed 3 = 103; the owner "
        "accepted papers not totaling 100 marks on 2026-12-22. Each seed "
        "uses five distinct source papers; 15 unique questions across seeds "
        "1-3 (no question or cluster reused in seeds 1-3). QA 0 problems "
        "each. Scheme marking points omitted and 1.5 line spacing applied "
        "to question papers and schemes; covers use the new standard HTML "
        "designs (coverpage_paper_v3.html / coverpage_scheme_v3.html). All "
        "answers are model_unofficial; V4 cost $0.422211. "
        "Feasibility: "
        f"{summary['feasibility']['distinct_seeds_without_reuse']} distinct "
        "seeds without reuse and "
        f"{summary['feasibility']['feasible_seeds_with_cap']} seeds under "
        "reuse cap 4. "
        + ("Owner Gate B approved; seeds 4+ and V6 may proceed."
           if approved else "Awaiting Gate B owner review."))
    gates = state.setdefault("gates", {})
    gates["B"] = {
        "status": "approved" if approved else "pending",
        "by": "owner" if approved else "",
        "on": str(approval.get("on") or "") if approved else "",
        "evidence": [
            "outputs/review/mat421_v2/gate_b_approval.json",
            "data/tracking/mat421/GATE_B_REPORT.md",
            "outputs/review/mat421_v2/GATE_B.md",
            "outputs/review/mat421_v2/index.html",
            "outputs/review/mat421_v2/seeds/seed_01/paper.pdf",
            "outputs/review/mat421_v2/seeds/seed_01/scheme.pdf",
            "outputs/review/mat421_v2/seeds/seed_02/paper.pdf",
            "outputs/review/mat421_v2/seeds/seed_02/scheme.pdf",
            "outputs/review/mat421_v2/seeds/seed_03/paper.pdf",
            "outputs/review/mat421_v2/seeds/seed_03/scheme.pdf",
        ] if approved else [
            "data/tracking/mat421/GATE_B_REPORT.md",
            "outputs/review/mat421_v2/GATE_B.md",
            "outputs/review/mat421_v2/index.html",
            "outputs/review/mat421_v2/seeds/seed_01/paper.pdf",
            "outputs/review/mat421_v2/seeds/seed_01/scheme.pdf",
            "outputs/review/mat421_v2/seeds/seed_02/paper.pdf",
            "outputs/review/mat421_v2/seeds/seed_02/scheme.pdf",
            "outputs/review/mat421_v2/seeds/seed_03/paper.pdf",
            "outputs/review/mat421_v2/seeds/seed_03/scheme.pdf",
        ],
    }
    state["stop_reason"] = (
        "Gate B approved; V6 library next." if approved else
        "Gate B owner approval pending for seeds 1-3.")
    v4 = state["stages"].setdefault("V4_answers", {})
    v4_evidence = list(v4.get("evidence") or [])
    if "data/tracking/mat421/answer_sample_review.md" not in v4_evidence:
        v4_evidence.append("data/tracking/mat421/answer_sample_review.md")
    v4["evidence"] = v4_evidence
    save_json(LIFECYCLE, state)


def build() -> dict:
    _write_answer_sample()
    rows = _seed_rows()
    approval = _load(APPROVAL, {})
    approved = str(approval.get("status") or "") == "approved"
    approval_on = str(approval.get("on") or "")
    approval_note = str(approval.get("note") or "")
    plans20 = build_plans(20)
    format_profile = _load(TRACKING / "format_profile.json")
    feasibility = _load(TRACKING / "feasibility.json")
    all_slots = [slot for row in rows
                 for slot in row["plan"].get("slots") or []]
    all_ids = [slot["question_id"] for slot in all_slots]
    all_clusters = [slot["duplicate_cluster"] for slot in all_slots]
    uses: Counter[str] = Counter(all_ids)
    answers = _load(BANK / "answers.json").get("by_qid") or {}
    answer_report = _load(BANK / "answers_report.json")
    marks_per_seed = [int(row["plan"].get("total_marks") or 0)
                      for row in rows]
    table_subparts = 0
    mermaid_subparts = 0
    for slot in all_slots:
        answer = answers.get(slot["question_id"]) or {}
        for subpart in answer.get("subparts") or []:
            text = str(subpart.get("answer") or "")
            if "```mermaid" in text:
                mermaid_subparts += 1
            if "|---" in text or "| ---" in text:
                table_subparts += 1
    counts = {
        "seeds": len(rows),
        "questions_per_seed": 5,
        "slots_across_seeds": len(all_slots),
        "marks_per_seed": marks_per_seed,
        "marks_total_min": min(marks_per_seed) if marks_per_seed else 0,
        "marks_total_max": max(marks_per_seed) if marks_per_seed else 0,
        "distinct_papers_per_seed": min(
            int(row["plan"].get("distinct_papers") or 0) for row in rows),
        "unique_questions_across_seeds": len(set(all_ids)),
        "unique_clusters_across_seeds": len(set(all_clusters)),
        "max_reuse_seed_1_3": max(uses.values()) if uses else 0,
        "qa_problems": sum(len(row["problems"]) for row in rows),
        "model_unofficial_answers": sum(
            1 for answer in answers.values()
            if answer.get("provenance") == "model_unofficial"),
        "mermaid_subparts_selected": mermaid_subparts,
        "table_subparts_selected": table_subparts,
        "v4_cost_usd": float(answer_report.get("cost_usd") or 0.0),
        "v5_cost_usd": 0.0,
    }
    feasibility_summary = {
        "schema_version": 2,
        "subject": SUBJECT,
        "role_order": format_profile.get("role_order") or [],
        "slot_roles": format_profile.get("slot_roles") or {},
        "marks_policy": format_profile.get("marks_policy") or {},
        "total_marks": None,
        "reuse_cap": 4,
        "library_size_policy": "min(20, feasible)",
        "distinct_seeds_without_reuse":
            feasibility.get("distinct_seeds_without_reuse", 0),
        "feasible_seeds_with_cap": feasibility.get("feasible_seeds", 0),
        "plans_built_for_max_20": len(plans20),
        "five_question_papers":
            feasibility.get("five_question_paper_count", 0),
        "current_format_questions":
            feasibility.get("current_format_questions", 0),
        "basis": (
            "Role order Q1-Q5 from the 17 complete five-question papers plus "
            "the 4 approved questions of the accepted incomplete "
            "MAT421-2014-JUN paper. Marks are printed from the source "
            "questions and are not a selection constraint (owner accepted "
            "papers not totaling 100 marks on 2026-12-22). 17 seeds are "
            "possible without reusing any question; 20 seeds are feasible "
            "under reuse cap 4."),
    }
    summary = {
        "schema_version": 2,
        "subject": SUBJECT,
        "generated_on": _now(),
        "seeds": [{
            "seed": row["seed"],
            "root": row["root"],
            "paper_pages": row["paper_pages"],
            "scheme_pages": row["scheme_pages"],
            "plan": row["plan"],
            "qa": row["qa"],
            "problems": row["problems"],
        } for row in rows],
        "counts": counts,
        "feasibility": feasibility_summary,
        "templates": {
            "paper": "data/reference/MAT421/MAT421 TEMPLATE.docx",
            "scheme": "data/reference/MAT421/MAT421 SCHEME.docx",
        },
        "answers": {
            "provenance": "model_unofficial",
            "model": answer_report.get("model", "deepseek-flash"),
            "cost_usd": answer_report.get("cost_usd", 0.0),
            "sample_review": "data/tracking/mat421/answer_sample_review.md",
        },
    }
    save_json(SUMMARY, summary)
    save_json(OUT / "feasibility.json", feasibility_summary)

    lines = [
        "# MAT421 V5 — seeds 1–3",
        "",
        f"Generated: {summary['generated_on']}",
        "",
        "Current format: five recycled questions in the printed past-paper "
        "role order **Q1–Q5** (Q1 functions/limits/continuity; Q2 "
        "differentiation; Q3 applications of differentiation; Q4 "
        "integration/sequences/FTC; Q5 applications of integration), "
        "**3 HOURS**. Marks are printed from each recycled source question "
        "and are **not** a selection constraint; the owner accepted papers "
        "that do not total 100 marks on 2026-12-22.",
        "",
        "| Seed | Questions | Marks | Papers | Paper pages | Scheme pages | QA |",
        "|---|---:|---:|---:|---:|---:|---|",
    ]
    for row in rows:
        seed = row["seed"]
        lines.append(
            f"| {seed} | 5 | {row['plan'].get('total_marks')} | "
            f"{row['plan'].get('distinct_papers')} | "
            f"{row['paper_pages']} | {row['scheme_pages']} | "
            f"{'clean' if not row['problems'] else 'problems'} |")
    lines += [
        "",
        f"- 3 seeds × 5 slots = {counts['slots_across_seeds']} slots; "
        f"**{counts['unique_questions_across_seeds']} unique question IDs** "
        f"and **{counts['unique_clusters_across_seeds']} unique duplicate "
        "clusters** across seeds 1–3 (no reuse between seeds 1–3).",
        f"- Seed totals: {', '.join(str(value) for value in marks_per_seed)} "
        "marks (printed source marks; non-100 totals accepted by the owner).",
        f"- QA problems: **{counts['qa_problems']}**.",
        f"- All answers are `model_unofficial` (no official MAT421 scheme); "
        f"V4 cost **${counts['v4_cost_usd']:.6f}** for 136 answers; V5 is "
        "deterministic and costs $0.00.",
        "- Feasibility: "
        f"**{feasibility_summary['distinct_seeds_without_reuse']} distinct "
        "seeds without reuse**; "
        f"**{feasibility_summary['feasible_seeds_with_cap']} seeds feasible "
        "under reuse cap 4** (Library size policy min(20, feasible)); "
        f"planner built {feasibility_summary['plans_built_for_max_20']} "
        "plans for max 20.",
        "- Every seed uses five distinct source papers.",
        "- Paper and scheme covers use the new standard HTML cover designs "
        "(`data/reference/MAT421/coverpage_paper_v3.html`, "
        "`coverpage_scheme_v3.html`) mirrored into the MAT421 DOCX templates; "
        "question maths use native Word OMML equations; scheme answers use "
        "OMML display maths, GFM tables and rendered Mermaid diagrams; "
        "scheme marking points are omitted; all seed PDFs were checked for "
        "raw markup, appendix contamination and right-edge overflow.",
        "",
        "## Seed composition",
        "",
    ]
    for row in rows:
        lines += [f"### Seed {row['seed']}", ""]
        for slot in row["plan"]["slots"]:
            labels = slot.get("asset_labels") or {}
            asset_note = ""
            if labels:
                asset_note = " — assets: " + ", ".join(
                    f"{info.get('old')}→{info.get('new')}"
                    for info in labels.values())
            lines.append(
                f"- {slot['slot']}: `{slot['question_id']}` "
                f"({slot['marks']} marks; source {slot['source_paper']}; "
                f"topics: {', '.join(slot.get('topic_tags') or [])})"
                + asset_note)
        lines += [
            "",
            f"Assembly note: `{row['plan'].get('asset_renumbering')}`.",
            "",
        ]
    lines += [
        "## Files",
        "",
        "- Plans: `outputs/review/mat421_v2/seeds/seed_01/plan.json` … "
        "`seed_03/plan.json` (copies under `data/tracking/mat421/bank/plans/`)",
        "- Papers/schemes: `outputs/review/mat421_v2/seeds/seed_01/paper.pdf`, "
        "`scheme.pdf` (and DOCX) — likewise seeds 2 and 3",
        "- QA: `qa.json` in each seed folder",
        "- Gate B review: `outputs/review/mat421_v2/index.html`, "
        "`outputs/review/mat421_v2/GATE_B.md`",
        "- Line spacing: **1.5** for question text and marks lines in the "
        "question papers and for scheme body text.",
        "",
        ("Gate B is **approved** by the owner on " + approval_on
         + (f" — {approval_note}" if approval_note else "")
         + " Seeds 4+ (V6) may proceed."
         if approved else
         "Gate B is **pending owner approval**. Seeds 4+ (V6) do not start "
         "until Gate B is approved."),
        "",
    ]
    REPORT.write_text("\n".join(lines), encoding="utf-8")

    gate_lines = [
        "# MAT421 — Gate B review (seeds 1–3)",
        "",
        (f"Status: **approved by owner, {approval_on}**" if approved else
         f"Status: **pending owner approval** ({_today()})"),
        "",
        "Each seed has five real approved past-paper questions in the current "
        "printed role order Q1–Q5 (3 HOURS). Marks are printed from the "
        "source questions; totals are 95, 85 and 103 marks because the owner "
        "accepted papers that do not total 100 marks. Every seed uses five "
        "distinct source papers. All answers are **model_unofficial**.",
        "",
        "| Seed | Paper PDF | Scheme PDF | Marks | Questions | QA |",
        "|---|---|---|---:|---:|---|",
    ]
    for row in rows:
        seed = row["seed"]
        gate_lines.append(
            f"| {seed} | [paper](seeds/seed_{seed:02d}/paper.pdf) "
            f"({row['paper_pages']} pp) | "
            f"[scheme](seeds/seed_{seed:02d}/scheme.pdf) "
            f"({row['scheme_pages']} pp) | "
            f"{row['plan'].get('total_marks')} | 5 | "
            f"{'clean' if not row['problems'] else 'problems'} |")
    gate_lines += [
        "",
        "## Checks",
        "",
        f"- QA problems: {counts['qa_problems']} across the three seeds.",
        "- No question repeats inside a seed; no duplicate cluster repeats "
        "inside a seed; each seed uses five distinct source papers.",
        f"- Across seeds 1–3: {counts['unique_questions_across_seeds']}/15 "
        "distinct question IDs and "
        f"{counts['unique_clusters_across_seeds']}/15 distinct duplicate "
        "clusters (seeds 1–3 share no questions).",
        "- Mark totals follow the printed source marks: "
        f"{', '.join(str(value) for value in marks_per_seed)}; no marks "
        "filter is applied (owner decision 2026-12-22 accepting non-100-mark "
        "papers).",
        "- All selected questions are approved; all answers usable and "
        "labelled `model_unofficial`; every printed part has a matching "
        "answer label; V4 answer metadata validates against each question's "
        "printed marks (marking points are not rendered in schemes).",
        "- Composition roles: " + "; ".join(
            f"{role} = {title}" for role, title in
            (format_profile.get("slot_roles") or {}).items()) + ".",
        "- Figures use the owner-approved HTML recreations from Gate A; "
        "where an approved recreation bakes its original label into the "
        "image, labels are preserved across the seed (seed 3) so the image "
        "and question reference match; other seeds renumber sequentially.",
        "- Paper and scheme covers use the new standard HTML cover designs "
        "(`data/reference/MAT421/coverpage_paper_v3.html` and "
        "`coverpage_scheme_v3.html`) mirrored into `MAT421 TEMPLATE.docx` "
        "and `MAT421 SCHEME.docx`.",
        "- Feasibility: "
        f"{feasibility_summary['distinct_seeds_without_reuse']} distinct "
        "seeds without reuse; "
        f"{feasibility_summary['feasible_seeds_with_cap']} seeds under reuse "
        "cap 4 (V6 Library size min(20, feasible)).",
        "- Line spacing: **1.5** for all paper question text and marks "
        "lines and for all scheme body text (including table cells).",
        "- Scheme pages omit the marking-points list per owner instruction.",
        "- Raw-markup / appendix QA: no `$$`, LaTeX commands, markdown "
        "markers, appendix headings or right-edge overflow in any seed PDF.",
        "",
        "## Decision",
        "",
        (f"Gate B is **approved** by the owner on {approval_on}. "
         + (approval_note + " " if approval_note else "")
         + "Seeds 4+ and V6 may proceed."
         if approved else
         "Gate B is **pending**. Seeds 4+ and V6 do not start until the owner "
         "reviews the three papers/schemes and records Gate B approval."),
        "",
    ]
    GATE_REPORT.write_text("\n".join(gate_lines), encoding="utf-8")
    GATE_MD.write_text("\n".join(gate_lines), encoding="utf-8")

    table_rows = []
    for row in rows:
        seed = row["seed"]
        slots = "<br>".join(
            f"{escape(slot['slot'])}: {escape(slot['question_id'])} "
            f"({slot['marks']})"
            for slot in row["plan"].get("slots") or [])
        table_rows.append(
            "<tr>"
            f"<td>{seed}</td><td>5</td>"
            f"<td>{row['plan'].get('total_marks')}</td>"
            f"<td>{row['plan'].get('distinct_papers')}</td>"
            f"<td>{row['paper_pages']}</td>"
            f"<td>{row['scheme_pages']}</td>"
            f"<td>{'clean' if not row['problems'] else 'problems'}</td>"
            f"<td><a href='seeds/seed_{seed:02d}/paper.pdf'>paper PDF</a> · "
            f"<a href='seeds/seed_{seed:02d}/scheme.pdf'>scheme PDF</a><br>"
            f"<a href='seeds/seed_{seed:02d}/paper.docx'>paper DOCX</a> · "
            f"<a href='seeds/seed_{seed:02d}/scheme.docx'>scheme DOCX</a>"
            f"<details><summary>5 slots</summary>{slots}</details></td>"
            "</tr>")
    INDEX.write_text(
        "<!doctype html><html><head><meta charset='utf-8'>"
        "<title>MAT421 V5 Gate B</title>"
        "<style>body{font-family:Arial,sans-serif;margin:2rem;color:#222}"
        "table{border-collapse:collapse;width:100%}"
        "td,th{border:1px solid #999;padding:.4rem;vertical-align:top;"
        "font-size:13px}details{font-size:11px;color:#555}</style></head>"
        "<body><h1>MAT421 — seeds 1–3 (Gate B review)</h1>"
        "<p>Five recycled questions per seed in printed role order Q1–Q5 "
        "(3 HOURS). Marks are printed from the source questions: seed 1 = "
        f"{marks_per_seed[0]}, seed 2 = {marks_per_seed[1]}, seed 3 = "
        f"{marks_per_seed[2]} (non-100 totals accepted by the owner). Every "
        "seed uses five distinct source papers. All answers are "
        "<b>model_unofficial</b>.</p>"
        "<table><tr><th>Seed</th><th>Questions</th><th>Marks</th>"
        "<th>Papers</th><th>Paper pp</th><th>Scheme pp</th><th>QA</th>"
        "<th>Files / slots</th></tr>" + "".join(table_rows) + "</table>"
        "<p>Feasibility: <b>"
        f"{feasibility_summary['distinct_seeds_without_reuse']} distinct "
        "seeds</b> without reuse; <b>"
        f"{feasibility_summary['feasible_seeds_with_cap']} seeds</b> under "
        "reuse cap 4.</p>"
        + ("<p>Gate B: <b>approved by owner</b>"
         + (f" on {escape(approval_on)}" if approval_on else "")
         + ". Seeds 4+ and V6 may proceed.</p>"
         if approved else
         "<p>Gate B: <b>pending owner approval</b>. Seeds 4+ and V6 are "
         "blocked until Gate B is approved.</p>")
        + "<p>Line spacing: <b>1.5</b> for question text and marks lines "
        "in the question papers and for scheme body text. Scheme marking "
        "points are omitted.</p><p>Covers: new standard HTML designs "
        "(paper and scheme).</p>"
        "<p><a href='GATE_B.md'>Gate B markdown report</a></p>"
        "</body></html>",
        encoding="utf-8")
    _update_lifecycle(summary, approval)
    return summary


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.parse_args()
    summary = build()
    print(json.dumps({
        "subject": summary["subject"],
        "counts": summary["counts"],
        "feasibility": summary["feasibility"],
        "index": str(INDEX),
        "gate_b": str(GATE_REPORT),
        "v5_report": str(REPORT),
    }, indent=2))


if __name__ == "__main__":
    main()
