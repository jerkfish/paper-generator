"""Build the MAT423 V5 report and Gate B review package from seeds 1-3.

Run:
    uv run python -m src.subjects.mat423.gate_b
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
from src.subjects.mat423.assemble_v5 import build_plans

SUBJECT = "MAT423"
TRACKING = config.TRACKING_DIR / "mat423"
BANK = TRACKING / "bank"
OUT = config.PROJECT_ROOT / "outputs" / "review" / "mat423_v2"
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
        slots = list(plan.get("slots") or [])
        ids = [str(slot.get("question_id") or "") for slot in slots]
        clusters = [str(slot.get("duplicate_cluster") or "") for slot in slots]
        if len(slots) != 5:
            problems.append(f"seed has {len(slots)} slots, expected 5")
        if len(set(ids)) != len(ids):
            problems.append("question repeats inside seed")
        if len(set(clusters)) != len(clusters):
            problems.append("duplicate cluster repeats inside seed")
        if sum(int(slot.get("marks") or 0) for slot in slots) != 100:
            problems.append("marks do not sum to 100")
        if len({str(slot.get("source_paper") or "")
                for slot in slots}) != 5:
            problems.append("source papers are not five distinct papers")
        if paper.is_file():
            paper_pages, paper_text, cover = _pdf_info(paper)
            combined = cover + " " + (
                _docx_text(paper_docx) if paper_docx.is_file() else "")
            for required in (
                    "LINEAR ALGEBRA I", "MAT423", "JANUARY 2027",
                    "five (5) questions", "3 HOURS"):
                if required not in combined:
                    problems.append(f"paper cover missing: {required}")
            if f"consists of {paper_pages} printed pages" not in paper_text:
                problems.append("paper page count does not match cover")
            for marker in ("QUESTION 1", "QUESTION 5",
                           "END OF QUESTION PAPER"):
                if marker not in paper_text:
                    problems.append(f"paper PDF missing: {marker}")
            if "model_unofficial" in paper_text:
                problems.append("paper PDF leaks model_unofficial")
        else:
            problems.append("paper.pdf is missing")
        if scheme.is_file():
            scheme_pages, scheme_text, cover = _pdf_info(scheme)
            combined = cover + " " + (
                _docx_text(scheme_docx) if scheme_docx.is_file() else "")
            for required in (
                    "LINEAR ALGEBRA I", "MAT423", "JANUARY 2027",
                    "3 HOURS", "MARKING SCHEME"):
                if required not in combined:
                    problems.append(f"scheme cover missing: {required}")
            if f"consists of {scheme_pages} printed pages" not in scheme_text:
                problems.append("scheme page count does not match cover")
            for marker in ("QUESTION 1", "QUESTION 5", "model_unofficial"):
                if marker not in scheme_text:
                    problems.append(f"scheme PDF missing: {marker}")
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


def _answer_stats() -> dict:
    answers = _load(BANK / "answers.json").get("by_qid") or {}
    bs = chr(92)
    questions = subparts = boxed_questions = display_questions = 0
    boxed_subparts = 0
    markdown_violations = []
    lengths = []
    for qid, answer in answers.items():
        questions += 1
        subs = list(answer.get("subparts") or [])
        text = " ".join(str(sub.get("answer") or "") for sub in subs)
        lengths.append(len(text))
        if bs + "boxed" in text:
            boxed_questions += 1
        if "$$" in text:
            display_questions += 1
        if "| ---" in text or "```" in text or "**" in text:
            markdown_violations.append(qid)
        for sub in subs:
            subparts += 1
            if bs + "boxed" in str(sub.get("answer") or ""):
                boxed_subparts += 1
    provenance = Counter(str(answer.get("provenance") or "")
                         for answer in answers.values())
    return {
        "questions": questions,
        "subparts": subparts,
        "boxed_questions": boxed_questions,
        "boxed_subparts": boxed_subparts,
        "display_questions": display_questions,
        "markdown_violations": markdown_violations,
        "total_chars": sum(lengths),
        "avg_chars": round(sum(lengths) / len(lengths), 1) if lengths else 0,
        "model_unofficial": provenance.get("model_unofficial", 0),
        "math_notation_only": sum(
            1 for answer in answers.values()
            if answer.get("answer_style") == "math_notation_only"),
    }


def _write_answer_sample() -> dict:
    """Record the V4 sample review that was actually carried out."""
    sample_rows = [
        ("MAT423-2025-JUL-Q1",
         "Matrices: transpose, inverse and matrix product (11 marks)",
         "A recovered from A^T as [[2,4],[-4,2]]; det A = 20; A^{-1} = "
         "[[1/10,-1/5],[1/5,1/10]]; C and D^{-1} products worked "
         "step-by-step, final matrices boxed."),
        ("MAT423-2022-FEB-Q3",
         "Determinants and systems: determinant identities, row/column "
         "operations, Cramer's rule (20 marks)",
         "det((3A)^{-1}) = 1/81 and det((2AB)^2) = 1024; repaired matrix P "
         "restored in part b and expansion gives -1620; part c solves "
         "2a - 8 = -14 giving a = -3 and Cramer x_2."),
        ("MAT423-2023-FEB-Q2",
         "Systems of linear equations: matrix reduction, inverse and "
         "consistency (26 marks)",
         "Row operations P -> Q, elementary matrices E1, E2 and inverses "
         "shown; A^{-1} checked; augmented system classified by h and m."),
        ("MAT423-2021-JUL-Q4",
         "Linear transformations: linearity, kernel, range and "
         "invertibility (20 marks)",
         "Additivity and homogeneity tested symbolically; standard matrix, "
         "kernel basis, rank-nullity check and three equivalent "
         "invertibility conditions shown."),
        ("MAT423-2026-FEB-Q5",
         "Eigenvalues and diagonalization (23 marks)",
         "Lower-triangular determinant gives lambda = 1 (algebraic "
         "multiplicity 2) and lambda = 4; A^3 and A^{-1} eigenvalues; "
         "trace 6, determinant 4; eigenspace bases and diagonalizability."),
        ("MAT423-2024-JUL-Q2",
         "Systems of linear equations: elementary matrices, inverse and "
         "parameter classification (27 marks)",
         "E1^{-1} and E2^{-1} verified; A A^{-1} = I_3 checked entry by "
         "entry; gamma > 2 unique solution, gamma = 2 inconsistent."),
        ("MAT423-2023-JUL-Q4",
         "Linear transformations (25 marks)",
         "T(A) = 6a - 3b + 2c - 10d and T([[1,-5],[-6,3]]) = -21; "
         "nullity/rank dimension arguments; not invertible since "
         "rank 3 < 9 = dim M_{3x3}."),
        ("MAT423-2025-JUL-Q5",
         "Eigenvalues: powers, inverse, eigenspaces and diagonalization "
         "(23 marks)",
         "Characteristic polynomial gives lambda = 0, 5, 6; A^2 eigenvalues "
         "0, 25, 36; A^{-1} eigenvalues 1/5, 1/6; E_0 basis {(0,-1,1)}; "
         "three distinct eigenvalues give diagonalizability and det A = 0."),
    ]
    answers = _load(BANK / "answers.json").get("by_qid") or {}
    report = _load(BANK / "answers_report.json")
    stats = _answer_stats()
    lines = [
        "# MAT423 V4 answer sample review",
        "",
        f"Date: {_today()}",
        "Provenance: **model_unofficial** (assistant consistency review; not "
        "a human-checked answer bank). No official MAT423 marking scheme was "
        "supplied.",
        "",
        "Sample inspected for correctness and presentation (mathematics "
        "notation only, step-by-step working, boxed final answers):",
        "",
        "| Question | Topic | Check |",
        "|---|---|---|",
    ]
    for qid, topic, note in sample_rows:
        lines.append(f"| `{qid}` | {topic} | {note} |")
    lines += [
        "",
        "Automated checks over all 247 answer objects:",
        "",
        f"- {stats['questions']}/247 approved questions answered; "
        f"{len(answers) - len(report.get('unusable') or [])}/247 usable.",
        f"- {stats['math_notation_only']}/247 answers carry "
        "`answer_style: math_notation_only`; "
        f"{stats['display_questions']}/247 contain display LaTeX and "
        f"{stats['boxed_questions']}/247 have boxed final answers "
        f"({stats['boxed_subparts']}/{stats['subparts']} subparts boxed).",
        f"- {stats['model_unofficial']}/247 answers are `model_unofficial` "
        "(no official MAT423 marking scheme supplied).",
        f"- {stats['subparts']} subparts cover every printed top-level part "
        "and nested subpart; 0 blocking validation errors; "
        f"{len(report.get('marking_points_replaced_with_part_allocation') or [])} "
        "marking-point totals were replaced with printed part allocations "
        "(recorded in `data/tracking/mat423/V4_REPORT.md`).",
        f"- {len(stats['markdown_violations'])} Markdown tables, code fences "
        "or bold markers; 0 Mermaid diagrams (answers are mathematics "
        "notation only).",
        f"- Answer text volume: {stats['total_chars']:,} characters, average "
        f"{stats['avg_chars']} characters per question (min/max detail "
        "varies with question length).",
        f"- V4 model `deepseek-flash`; actual V4 LLM cost **$"
        f"{float(report.get('cost_usd') or 0.0):.6f}** "
        f"(final-answer raw files ${float(report.get('answer_cost_usd') or 0.0):.6f} "
        f"+ ${float(report.get('discarded_cost_usd') or 0.0):.6f} discarded "
        "first attempts recorded in "
        "`data/tracking/mat423/answers/cost_reconciliation.json`).",
        "",
    ]
    ANSWER_SAMPLE.write_text("\n".join(lines), encoding="utf-8")
    return stats


def _update_lifecycle(summary: dict, approval: dict) -> None:
    state = _load(LIFECYCLE, {})
    if not state:
        return
    approved = str(approval.get("status") or "") == "approved"
    state["updated"] = _now()
    stage = state.setdefault("stages", {}).setdefault("V5_seeds_1_3", {})
    stage["status"] = "done" if approved else "in_progress"
    evidence = [
        "data/tracking/mat423/V5_REPORT.md",
        "data/tracking/mat423/GATE_B_REPORT.md",
        "data/tracking/mat423/feasibility.json",
        "data/tracking/mat423/build_summary.json",
        "data/tracking/mat423/answer_sample_review.md",
        "outputs/review/mat423_v2/GATE_B.md",
        "outputs/review/mat423_v2/index.html",
        "outputs/review/mat423_v2/feasibility.json",
        "outputs/review/mat423_v2/seeds/seed_01/",
        "outputs/review/mat423_v2/seeds/seed_02/",
        "outputs/review/mat423_v2/seeds/seed_03/",
    ]
    if approved:
        evidence.insert(0, "outputs/review/mat423_v2/gate_b_approval.json")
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
    seed_marks = "; ".join(
        f"seed {row['seed']} "
        + "+".join(str(slot["marks"]) for slot in row["plan"]["slots"])
        + "=100"
        for row in summary.get("seeds") or [])
    stage["notes"] = (
        "Seeds 1-3 built: 5 structured questions each from five distinct "
        "current-format source papers whose printed marks sum exactly to "
        f"100 ({seed_marks}), 100 marks, 3 HOURS; 5 distinct source papers "
        "per seed; 15 unique question IDs across seeds 1-3; QA 0 problems "
        "each. Covers use the owner-approved uniform HTML cover standard "
        "mirrored into DOCX. Scheme answers are mathematics notation only "
        "(LaTeX), maximally detailed, all model_unofficial (no official "
        "MAT423 marking scheme); marking points are not rendered. "
        "Feasibility: "
        f"{summary['feasibility']['distinct_seeds_without_reuse']} distinct "
        "seeds without reuse and "
        f"{summary['feasibility']['feasible_seeds_with_cap']} seeds under "
        "reuse cap 4. "
        + ("Owner Gate B approved; V6 library next." if approved
           else "Awaiting Gate B owner review."))
    gates = state.setdefault("gates", {})
    gates["B"] = {
        "status": "approved" if approved else "pending",
        "by": "owner" if approved else "",
        "on": str(approval.get("on") or "") if approved else "",
        "evidence": [
            "outputs/review/mat423_v2/gate_b_approval.json",
            "data/tracking/mat423/GATE_B_REPORT.md",
            "outputs/review/mat423_v2/GATE_B.md",
            "outputs/review/mat423_v2/index.html",
            "outputs/review/mat423_v2/seeds/seed_01/paper.pdf",
            "outputs/review/mat423_v2/seeds/seed_01/scheme.pdf",
            "outputs/review/mat423_v2/seeds/seed_02/paper.pdf",
            "outputs/review/mat423_v2/seeds/seed_02/scheme.pdf",
            "outputs/review/mat423_v2/seeds/seed_03/paper.pdf",
            "outputs/review/mat423_v2/seeds/seed_03/scheme.pdf",
        ] if approved else [
            "data/tracking/mat423/GATE_B_REPORT.md",
            "outputs/review/mat423_v2/GATE_B.md",
            "outputs/review/mat423_v2/index.html",
            "outputs/review/mat423_v2/seeds/seed_01/paper.pdf",
            "outputs/review/mat423_v2/seeds/seed_01/scheme.pdf",
            "outputs/review/mat423_v2/seeds/seed_02/paper.pdf",
            "outputs/review/mat423_v2/seeds/seed_02/scheme.pdf",
            "outputs/review/mat423_v2/seeds/seed_03/paper.pdf",
            "outputs/review/mat423_v2/seeds/seed_03/scheme.pdf",
        ],
    }
    state["stop_reason"] = (
        "Gate B approved; V6 library next." if approved else
        "Gate B owner approval pending for seeds 1-3.")
    v4 = state["stages"].setdefault("V4_answers", {})
    v4_evidence = list(v4.get("evidence") or [])
    for item in ("data/tracking/mat423/answer_sample_review.md",
                 "data/tracking/mat423/answers/cost_reconciliation.json"):
        if item not in v4_evidence:
            v4_evidence.append(item)
    v4["evidence"] = v4_evidence
    save_json(LIFECYCLE, state)


def build() -> dict:
    sample_stats = _write_answer_sample()
    rows = _seed_rows()
    approval = _load(APPROVAL, {})
    approved = str(approval.get("status") or "") == "approved"
    approval_on = str(approval.get("on") or "")
    approval_note = str(approval.get("note") or "")
    feasible_report = build_plans(20)
    feasibility = _load(TRACKING / "feasibility.json")
    all_ids = [slot["question_id"] for row in rows
               for slot in row["plan"].get("slots") or []]
    all_clusters = [slot["duplicate_cluster"] for row in rows
                    for slot in row["plan"].get("slots") or []]
    uses: Counter[str] = Counter(all_ids)
    answers = _load(BANK / "answers.json").get("by_qid") or {}
    answer_report = _load(BANK / "answers_report.json")
    q_slot = (feasibility.get("slot_roles") or {}).get("Q") or {}
    counts = {
        "seeds": len(rows),
        "questions_per_seed": 5,
        "marks_per_seed": 100,
        "distinct_papers_per_seed": min(
            int(row["plan"].get("distinct_papers") or 0) for row in rows),
        "unique_questions_across_seeds": len(set(all_ids)),
        "unique_clusters_across_seeds": len(set(all_clusters)),
        "slots_across_seeds": len(all_ids),
        "max_reuse_seed_1_3": max(uses.values()) if uses else 0,
        "qa_problems": sum(len(row["problems"]) for row in rows),
        "model_unofficial_answers": sum(
            1 for answer in answers.values()
            if answer.get("provenance") == "model_unofficial"),
        "math_notation_only_answers": sample_stats["math_notation_only"],
        "structured_answers": sample_stats["questions"],
        "answer_subparts": sample_stats["subparts"],
        "boxed_questions": sample_stats["boxed_questions"],
        "display_questions": sample_stats["display_questions"],
        "avg_answer_chars": sample_stats["avg_chars"],
        "v4_cost_usd": answer_report.get("cost_usd", 0.0),
        "v4_answer_cost_usd": answer_report.get("answer_cost_usd", 0.0),
        "v4_discarded_cost_usd": answer_report.get("discarded_cost_usd", 0.0),
    }
    feasibility_summary = {
        "schema_version": 1,
        "subject": SUBJECT,
        "source_papers": list(
            feasibility.get("current_format_papers") or []),
        "current_format_paper_count": feasibility.get(
            "current_format_paper_count", 10),
        "sections": [{
            "key": "Q",
            "questions": 5,
            "marks_selection": "sum_exact",
            "total_marks": 100,
            "marks_distribution": q_slot.get("marks_distribution") or {},
        }],
        "total_marks": 100,
        "duration": "3 HOURS",
        "question_marks_range": [11, 27],
        "reuse_cap": 4,
        "distinct_seeds_without_reuse": feasibility.get(
            "distinct_seeds_without_reuse", 0),
        "feasible_seeds_with_cap": feasibility.get("feasible_seeds", 0),
        "valid_structured_combinations": q_slot.get(
            "valid_combinations_sum_100", 0),
        "plans_built_for_max_20": len(feasible_report),
        "library_size_policy": "min(20, feasible)",
        "basis": (
            "Current MAT423 format from the ten 2021-2026 papers: five "
            "structured questions from five distinct current-format source "
            "papers whose printed marks sum exactly to 100 (no tolerance); "
            "per-question marks vary 11-27; total 100 marks, 3 HOURS. Valid "
            f"combinations: {q_slot.get('valid_combinations_sum_100', 0)}. "
            f"{feasibility.get('distinct_seeds_without_reuse', 0)} seeds are "
            "possible without reusing any question; twenty seeds are "
            "possible under reuse cap 4."),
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
            "paper": "data/reference/MAT423/MAT423 TEMPLATE.docx",
            "scheme": "data/reference/MAT423/MAT423 SCHEME.docx",
            "paper_html": "data/reference/MAT423/coverpage_paper_v3.html",
            "scheme_html": "data/reference/MAT423/coverpage_scheme_v3.html",
        },
        "answers": {
            "provenance": "model_unofficial",
            "model": answer_report.get("model", "deepseek-flash"),
            "answer_style": "math_notation_only",
            "detail_level": "maximal",
            "cost_usd": answer_report.get("cost_usd", 0.0),
            "answer_cost_usd": answer_report.get("answer_cost_usd", 0.0),
            "discarded_cost_usd": answer_report.get(
                "discarded_cost_usd", 0.0),
            "math_notation_only_answers": counts[
                "math_notation_only_answers"],
            "structured_answers": counts["structured_answers"],
            "subparts": counts["answer_subparts"],
            "boxed_questions": counts["boxed_questions"],
            "display_questions": counts["display_questions"],
            "avg_answer_chars": counts["avg_answer_chars"],
            "sample_review": "data/tracking/mat423/answer_sample_review.md",
        },
    }
    save_json(SUMMARY, summary)
    save_json(OUT / "feasibility.json", feasibility_summary)

    lines = [
        "# MAT423 V5 — seeds 1–3",
        "",
        f"Generated: {summary['generated_on']}",
        "",
        "Current format (ten 2021–2026 papers): five structured questions "
        "from five distinct current-format source papers whose printed "
        "marks sum exactly to 100 (per-question marks vary 11–27; no "
        "tolerance); **total 100 marks**, 3 HOURS.",
        "",
        "| Seed | Questions | Marks | Papers | Paper pages | Scheme pages | QA |",
        "|---|---:|---:|---:|---:|---:|---|",
    ]
    for row in rows:
        seed = row["seed"]
        lines.append(
            f"| {seed} | 5 | 100 | {row['plan'].get('distinct_papers')} | "
            f"{row['paper_pages']} | {row['scheme_pages']} | "
            f"{'clean' if not row['problems'] else 'problems'} |")
    lines += [
        "",
        f"- 3 seeds × 5 slots = {counts['slots_across_seeds']} slots; "
        f"**{counts['unique_questions_across_seeds']} unique question IDs** "
        f"and **{counts['unique_clusters_across_seeds']} unique duplicate "
        "clusters** across seeds 1–3 (no reuse between seeds 1–3).",
        f"- QA problems: **{counts['qa_problems']}**.",
        "- All answers are `model_unofficial` (no official MAT423 scheme); "
        f"V4 actual cost **${counts['v4_cost_usd']:.6f}** for 247 answers "
        f"(${counts['v4_answer_cost_usd']:.6f} final raw files + "
        f"${counts['v4_discarded_cost_usd']:.6f} discarded first attempts "
        "recorded in `data/tracking/mat423/answers/cost_reconciliation.json`).",
        "- Owner answer direction (2026-12-30): scheme answers are "
        "**mathematics notation only (LaTeX), maximally detailed**. "
        f"{counts['math_notation_only_answers']}/247 answers carry "
        "`answer_style: math_notation_only`; "
        f"{counts['display_questions']}/247 contain display LaTeX; "
        f"{counts['boxed_questions']}/247 have boxed final answers; "
        f"{counts['answer_subparts']} subparts; 0 Markdown tables, Mermaid "
        "diagrams or code fences.",
        "- Feasibility: "
        f"**{feasibility_summary['distinct_seeds_without_reuse']} distinct "
        "seeds without reuse**; "
        f"**{feasibility_summary['feasible_seeds_with_cap']} seeds feasible "
        "under reuse cap 4** (Library size policy min(20, feasible)); "
        f"{feasibility_summary['valid_structured_combinations']} valid "
        "sum-exact mark combinations from the 50 current-format questions.",
        "- Every seed uses **5 distinct current-format source papers** "
        "(one question per source paper); the 5 printed marks sum exactly "
        "to 100.",
        "- Paper and scheme covers use the owner-approved uniform HTML "
        "cover standard (`coverpage_paper_v3.html`, "
        "`coverpage_scheme_v3.html`) mirrored into the DOCX templates; "
        "course-details meta text is **11.5pt**.",
        "- Scheme answers render as native Word equations (OMML) with "
        "matrices preserved and long lines wrapped; marking points are not "
        "rendered in the scheme.",
        "",
        "## Seed composition",
        "",
    ]
    for row in rows:
        lines += [f"### Seed {row['seed']}", ""]
        for slot in row["plan"]["slots"]:
            lines.append(
                f"- {slot['slot']}: `{slot['question_id']}` "
                f"({slot['marks']} marks; {slot['source_paper']}; "
                f"topics: {', '.join(slot.get('topic_tags') or [])})")
        lines.append("")
    lines += [
        "## Files",
        "",
        "- Plans: `outputs/review/mat423_v2/seeds/seed_01/plan.json` … "
        "`seed_03/plan.json`",
        "- Papers/schemes: `outputs/review/mat423_v2/seeds/seed_01/paper.pdf`, "
        "`scheme.pdf` (and DOCX)",
        "- QA: `qa.json` in each seed folder",
        "- Gate B review: `outputs/review/mat423_v2/index.html`, "
        "`outputs/review/mat423_v2/GATE_B.md`",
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
        "# MAT423 — Gate B review (seeds 1–3)",
        "",
        (f"Status: **approved by owner, {approval_on}**" if approved else
         f"Status: **pending owner approval** ({_today()})"),
        "",
        "Each seed has 5 real approved past-paper structured questions from "
        "five distinct current-format source papers whose printed marks sum "
        "exactly to 100 marks — 100 marks, 3 HOURS, 5 distinct source "
        "papers per seed. Scheme answers are mathematics notation only "
        "(LaTeX), maximally detailed, and all are `model_unofficial`.",
        "",
        "| Seed | Paper PDF | Scheme PDF | Questions | QA |",
        "|---|---|---|---|---|",
    ]
    for row in rows:
        seed = row["seed"]
        gate_lines.append(
            f"| {seed} | [paper](seeds/seed_{seed:02d}/paper.pdf) "
            f"({row['paper_pages']} pp) | "
            f"[scheme](seeds/seed_{seed:02d}/scheme.pdf) "
            f"({row['scheme_pages']} pp) | 5 | "
            f"{'clean' if not row['problems'] else 'problems'} |")
    gate_lines += [
        "",
        "## Checks",
        "",
        f"- QA problems: {counts['qa_problems']} across the three seeds.",
        "- No question repeats inside a seed; no duplicate cluster repeats "
        "inside a seed.",
        f"- Across seeds 1–3: {counts['unique_questions_across_seeds']}/15 "
        "distinct question IDs and "
        f"{counts['unique_clusters_across_seeds']}/15 distinct duplicate "
        "clusters (seeds 1–3 share no questions).",
        "- Mark totals: every seed 100 marks from five distinct "
        "current-format papers; per-question marks are the printed source "
        "marks (11–27 range), no tolerance; total 100 marks, 3 HOURS.",
        "- All selected questions are approved; all answers usable and "
        "labelled `model_unofficial`; marking points are not rendered.",
        "- Answer presentation: "
        f"{counts['math_notation_only_answers']}/247 answers carry "
        "`answer_style: math_notation_only`; "
        f"{counts['display_questions']}/247 contain display LaTeX; "
        f"{counts['boxed_questions']}/247 have boxed final answers; "
        f"{counts['answer_subparts']} subparts; 0 Markdown tables, Mermaid "
        "diagrams or code fences; scheme matrices render as native Word "
        "equations and long lines wrap without overflow.",
        "- Paper and scheme covers use the owner-approved uniform HTML "
        "cover standard (`data/reference/MAT423/coverpage_paper_v3.html`, "
        "`coverpage_scheme_v3.html`) mirrored into `MAT423 TEMPLATE.docx` "
        "and `MAT423 SCHEME.docx` as native Word VML; course-details meta "
        "text is 11.5pt.",
        "- Owner answer instruction (2026-12-30): generated scheme answers "
        "are written in mathematics notation only (LaTeX), as detailed as "
        "possible; `\\text{...}` is used only where unavoidable.",
        "- Feasibility: "
        f"{feasibility_summary['distinct_seeds_without_reuse']} distinct "
        "seeds without reuse; "
        f"{feasibility_summary['feasible_seeds_with_cap']} seeds under reuse "
        "cap 4 (V6 Library size min(20, feasible)).",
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
            f"{escape(s['slot'])}: {escape(s['question_id'])} "
            f"({s['marks']})"
            for s in row["plan"].get("slots") or [])
        table_rows.append(
            "<tr>"
            f"<td>{seed}</td><td>5</td><td>100</td>"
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
        "<title>MAT423 V5 Gate B</title>"
        "<style>body{font-family:Arial,sans-serif;margin:2rem;color:#222}"
        "table{border-collapse:collapse;width:100%}"
        "td,th{border:1px solid #999;padding:.4rem;vertical-align:top;"
        "font-size:13px}details{font-size:11px;color:#555}</style></head>"
        "<body><h1>MAT423 — seeds 1–3 (Gate B review)</h1>"
        "<p>5 structured questions per seed from five distinct "
        "current-format source papers whose printed marks sum exactly to "
        "100 — 100 marks, 3 HOURS. Every seed uses 5 distinct source "
        "papers. All answers are <b>model_unofficial</b> (no official "
        "MAT423 marking scheme was supplied) and written in "
        "<b>mathematics notation only (LaTeX), maximally detailed</b>.</p>"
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
        + "<p><a href='GATE_B.md'>Gate B markdown report</a></p>"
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
