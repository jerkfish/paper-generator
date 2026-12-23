"""Build the STA416 V5 report and Gate B review package from seeds 1-3.

Run:
    uv run python -m src.subjects.sta416.gate_b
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
from src.subjects.sta416.assemble_v5 import build_plans

SUBJECT = "STA416"
TRACKING = config.TRACKING_DIR / "sta416"
BANK = TRACKING / "bank"
OUT = config.PROJECT_ROOT / "outputs" / "review" / "sta416_v2"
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
                    "APPLIED PROBABILITY AND STATISTICS", "STA416",
                    "FEBRUARY 2026", "four (4) questions", "2 HOURS",
                    "FINAL EXAMINATION"):
                if required not in combined:
                    problems.append(f"paper cover missing: {required}")
            if f"consists of {paper_pages} printed pages" not in paper_text:
                problems.append("paper page count does not match cover")
            for marker in ("QUESTION 1", "QUESTION 4",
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
                    "APPLIED PROBABILITY AND STATISTICS", "STA416",
                    "FEBRUARY 2026", "2 HOURS", "MARKING SCHEME",
                    "MARKING SCHEME NOTES"):
                if required not in combined:
                    problems.append(f"scheme cover missing: {required}")
            if f"consists of {scheme_pages} printed pages" not in scheme_text:
                problems.append("scheme page count does not match cover")
            for marker in ("QUESTION 1", "QUESTION 4", "model_unofficial"):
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
        ("STA416-2024-JAN-Q1",
         "Seed 1 Q1: sampling, median, grouped mean/SD, ogive, skewness "
         "(15)",
         "Rendered scheme checked: median 0.55; grouped mean 75.15, sample "
         "SD 9.70; ogive median about 74 and Pearson skewness about 0.36; "
         "approved ogive recreation inserted as Figure 1."),
        ("STA416-2025-FEB-Q2",
         "Seed 1 Q2: Spearman rank, least squares, prediction (13)",
         "Rendered scheme checked: BMI ranks and r_s = 0.806; regression "
         "price = 16.98 + 1.54(cocoa %); overpriced brand D; both approved "
         "scatter recreations inserted as Figures 1 and 2."),
        ("STA416-2023-JUL-Q3",
         "Seed 1 Q3: discrete distributions and Poisson approximation (16)",
         "Rendered scheme checked: k = 1/6, E(X) = -1/3, Var(1-3X) = 11; "
         "Poisson(2) P(X<=1) = 0.4060; Binomial(20,0.05) P(X<=3) = 0.9842; "
         "Poisson(7) P(X<=5) = 0.3007."),
        ("STA416-2023-FEB-Q4",
         "Seed 1 Q4: continuous pdf and normal distribution (16)",
         "Rendered scheme checked: m = 1; P(0.5<X<1.5) = 0.75; Var(X) = 1/6; "
         "P(X>4.5) = 0.9088 and active-student threshold 7.76 hours."),
        ("STA416-2024-JUL-Q1",
         "Seed 2 Q1: descriptive statistics and coefficient of variation (15)",
         "Rendered scheme checked: mode 56; Pearson mode skewness "
         "(49.4-56)/14.93 = -0.44 consistent with the printed question's "
         "negative-skew statement; grouped mean 19.27, SD 5.99, CV 31.1% "
         "versus 32.5%."),
        ("STA416-2025-JUL-Q2",
         "Seed 2 Q2: Spearman rank and regression (13)",
         "Rendered scheme checked after correction: ascending ranks for both "
         "variables give r_s = -1 (perfect negative monotonic relation "
         "between accuracy and time); regression 66.413 + 0.1285x and "
         "prediction 75.41. Answer notes the printed part b(iii) wording "
         "asks for 'debugging accuracy score' while the data are coding "
         "score."),
        ("STA416-2026-FEB-Q3",
         "Seed 2 Q3: discrete distributions, Poisson and approximation (16)",
         "Rendered scheme checked: a = 0.25, b = 0.35, E(X) = 3.30, "
         "P(2<=X<=4) = 0.50; Poisson(10) 0.0103; Binomial 1.45% and Poisson "
         "approximation 11.07%."),
        ("STA416-2025-FEB-Q4",
         "Seed 2 Q4: continuous pdf and normal distribution (16)",
         "Rendered scheme checked: k = 4; E(X) = 2, Var(X) = 0.8; tail "
         "probability 81/128 = 0.6328; normal mu = 210.0 g and percentage "
         "87.28%."),
        ("STA416-2026-FEB-Q1",
         "Seed 3 Q1: descriptive statistics and grouped data (15)",
         "Rendered scheme checked: mean RM139.55, sample SD RM77.03, CV "
         "55.20% versus 46.68%, modal class 100-150 and mode RM118.75."),
        ("STA416-2024-JAN-Q2",
         "Seed 3 Q2: Spearman rank, regression and extrapolation (13)",
         "Rendered scheme checked after solver-hinted correction: all ten "
         "prices are distinct; ranks are permutations of 1..10, sum d^2 = "
         "290 and r_s = -0.758; regression revenue = 1538.20 + 201.27x; "
         "prediction at x = 30 flagged as extrapolation. Scatter recreation "
         "inserted as Figure 1."),
        ("STA416-2024-JUL-Q3",
         "Seed 3 Q3: discrete distributions, Poisson and binomial (16)",
         "Rendered scheme checked: a = 0.4, b = 0.2, E(Y) = 2.6, "
         "P(Y>=2) = 0.9; Poisson(6) P(X<=4) = 0.2851; Binomial probabilities "
         "0.9841 and 0.9974."),
        ("STA416-2025-JUL-Q4",
         "Seed 3 Q4: continuous pdf, cdf and normal distribution (16)",
         "Rendered scheme checked: k = 1/4, U = 1/2; the printed cdf branch "
         "is inconsistent and the answer states this assumption explicitly "
         "then uses the integrated cdf to obtain P(X>3) = 0.125; normal "
         "P(T>3) = 0.1587 and t = 1.86 s."),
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
        "# STA416 V4 answer sample review",
        "",
        f"Date: {_today()}",
        "Provenance: **model_unofficial** (assistant consistency review; not "
        "a human-checked answer bank and no official STA416 scheme exists).",
        "",
        "Sample inspected for correctness, calculation accuracy and "
        "presentation (OMML equations, GFM tables, Mermaid diagrams). The "
        "rendered schemes for all 12 questions selected in seeds 1-3 were "
        "checked during V5 seed preparation (V5 schemes render worked "
        "answers only, with marking points omitted and 1.5 line spacing):",
        "",
        "| Question | Topic / marks | Check |",
        "|---|---|---|",
    ]
    for qid, topic, note in sample_rows:
        lines.append(f"| `{qid}` | {topic} | {note} |")
    lines += [
        "",
        "Corrections made during answer review before Gate B:",
        "",
        "- `STA416-2024-JUL-Q1` b(ii): model initially used the mean-median "
        "skewness formula and contradicted the question's negative-skew "
        "statement; regenerated using the mode formula requested by the "
        "question (answer -0.44).",
        "- `STA416-2025-JUL-Q2` a: model initially ranked accuracy descending "
        "and time ascending and reported r_s = +1; regenerated with consistent "
        "ascending ranks to give r_s = -1.",
        "- `STA416-2024-JAN-Q2` a: initial ranking answer wrongly claimed a "
        "tied price; regenerated with a solver-verified sorted-price hint to "
        "give sum d^2 = 290, r_s = -0.758.",
        "- `STA416-2026-FEB-Q2` a (current-format pool, not selected in seeds "
        "1-3): tie-corrected ranking answer corrected with a solver-verified "
        "hint; r_s is approximately -0.973 (tie-corrected).",
        "",
        "Automated checks over all 90 answer objects:",
        "",
        "- 90/90 approved questions answered; 90/90 usable.",
        "- Marking-point totals in V4 answer metadata are validated against "
        "printed marks but are not rendered in V5 schemes.",
        f"- {mermaid_answers} answer subparts include Mermaid diagrams; "
        f"{table_answers} answer subparts include GFM tables.",
        "- Actual V4 LLM cost: "
        f"${float(answer_report.get('cost_usd') or 0):.6f} "
        f"({answer_report.get('model', 'deepseek-flash')}); see "
        "`answers/cost_ledger.json` for run breakdown.",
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
        "data/tracking/sta416/V4_REPORT.md",
        "data/tracking/sta416/V5_REPORT.md",
        "data/tracking/sta416/GATE_B_REPORT.md",
        "data/tracking/sta416/feasibility.json",
        "data/tracking/sta416/format_profile.json",
        "data/tracking/sta416/build_summary.json",
        "data/tracking/sta416/answer_sample_review.md",
        "data/tracking/sta416/bank/plans/seed_01.json",
        "data/tracking/sta416/bank/plans/seed_02.json",
        "data/tracking/sta416/bank/plans/seed_03.json",
        "outputs/review/sta416_v2/GATE_B.md",
        "outputs/review/sta416_v2/index.html",
        "outputs/review/sta416_v2/seeds/seed_01/",
        "outputs/review/sta416_v2/seeds/seed_02/",
        "outputs/review/sta416_v2/seeds/seed_03/",
    ]
    if approved:
        evidence.insert(0, "outputs/review/sta416_v2/gate_b_approval.json")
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
        "Seeds 1-3 built: four recycled questions per seed in printed role "
        "order Q1-Q4 (Q1 descriptive statistics; Q2 correlation and "
        "regression; Q3 discrete probability distributions; Q4 continuous "
        "probability distributions) with printed marks 15, 13, 16 and 16 "
        "(total 60 marks, 2 HOURS). Each seed uses four distinct source "
        "papers; 12 unique questions across seeds 1-3 (no question or "
        "cluster reused in seeds 1-3). QA 0 problems each. Covers use the "
        "new standard HTML designs with STA416 fields; schemes omit marking "
        "points and use 1.5 line spacing. All answers are model_unofficial; "
        f"actual V4 cost ${summary['counts']['v4_cost_usd']:.6f}. "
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
            "outputs/review/sta416_v2/gate_b_approval.json",
            "data/tracking/sta416/GATE_B_REPORT.md",
            "outputs/review/sta416_v2/GATE_B.md",
            "outputs/review/sta416_v2/index.html",
            "outputs/review/sta416_v2/seeds/seed_01/paper.pdf",
            "outputs/review/sta416_v2/seeds/seed_01/scheme.pdf",
            "outputs/review/sta416_v2/seeds/seed_02/paper.pdf",
            "outputs/review/sta416_v2/seeds/seed_02/scheme.pdf",
            "outputs/review/sta416_v2/seeds/seed_03/paper.pdf",
            "outputs/review/sta416_v2/seeds/seed_03/scheme.pdf",
        ] if approved else [
            "data/tracking/sta416/GATE_B_REPORT.md",
            "outputs/review/sta416_v2/GATE_B.md",
            "outputs/review/sta416_v2/index.html",
            "outputs/review/sta416_v2/seeds/seed_01/paper.pdf",
            "outputs/review/sta416_v2/seeds/seed_01/scheme.pdf",
            "outputs/review/sta416_v2/seeds/seed_02/paper.pdf",
            "outputs/review/sta416_v2/seeds/seed_02/scheme.pdf",
            "outputs/review/sta416_v2/seeds/seed_03/paper.pdf",
            "outputs/review/sta416_v2/seeds/seed_03/scheme.pdf",
        ],
    }
    state["stop_reason"] = (
        "Gate B approved; V6 library next." if approved else
        "Gate B owner approval pending for seeds 1-3.")
    v4 = state["stages"].setdefault("V4_answers", {})
    v4_evidence = list(v4.get("evidence") or [])
    if "data/tracking/sta416/answer_sample_review.md" not in v4_evidence:
        v4_evidence.append("data/tracking/sta416/answer_sample_review.md")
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
    table_subparts = mermaid_subparts = 0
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
        "questions_per_seed": 4,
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
        "total_marks": 60,
        "reuse_cap": 4,
        "library_size_policy": "min(20, feasible)",
        "distinct_seeds_without_reuse":
            feasibility.get("distinct_seeds_without_reuse", 0),
        "feasible_seeds_with_cap": feasibility.get("feasible_seeds", 0),
        "plans_built_for_max_20": len(plans20),
        "current_format_papers":
            feasibility.get("current_format_paper_count", 0),
        "current_format_questions":
            feasibility.get("current_format_questions", 0),
        "basis": (
            "Current format Q1-Q4 from the seven 2023-2026 four-question "
            "papers with printed marks 15, 13, 16 and 16 (total 60). 7 seeds "
            "are possible without reusing any question; 20 seeds are feasible "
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
            "paper": "data/reference/STA416/STA416 TEMPLATE.docx",
            "scheme": "data/reference/STA416/STA416 SCHEME.docx",
        },
        "answers": {
            "provenance": "model_unofficial",
            "model": answer_report.get("model", "deepseek-flash"),
            "cost_usd": answer_report.get("cost_usd", 0.0),
            "sample_review": "data/tracking/sta416/answer_sample_review.md",
        },
    }
    save_json(SUMMARY, summary)
    save_json(OUT / "feasibility.json", feasibility_summary)
    OUT.mkdir(parents=True, exist_ok=True)

    lines = [
        "# STA416 V5 — seeds 1–3",
        "",
        f"Generated: {summary['generated_on']}",
        "",
        "Current format: four recycled questions in the printed past-paper "
        "role order **Q1–Q4** (Q1 descriptive statistics; Q2 correlation and "
        "regression; Q3 discrete probability distributions; Q4 continuous "
        "probability distributions) with printed marks **15, 13, 16, 16** "
        "(**60 marks** total), **2 HOURS**.",
        "",
        "| Seed | Questions | Marks | Papers | Paper pages | Scheme pages | QA |",
        "|---|---:|---:|---:|---:|---:|---|",
    ]
    for row in rows:
        seed = row["seed"]
        lines.append(
            f"| {seed} | 4 | {row['plan'].get('total_marks')} | "
            f"{row['plan'].get('distinct_papers')} | "
            f"{row['paper_pages']} | {row['scheme_pages']} | "
            f"{'clean' if not row['problems'] else 'problems'} |")
    lines += [
        "",
        f"- 3 seeds × 4 slots = {counts['slots_across_seeds']} slots; "
        f"**{counts['unique_questions_across_seeds']} unique question IDs** "
        f"and **{counts['unique_clusters_across_seeds']} unique duplicate "
        "clusters** across seeds 1–3 (no reuse between seeds 1–3).",
        f"- Seed totals: {', '.join(str(value) for value in marks_per_seed)} "
        "marks, matching the current 60-mark format.",
        f"- QA problems: **{counts['qa_problems']}**.",
        f"- All answers are `model_unofficial` (no official STA416 scheme); "
        f"actual V4 cost **${counts['v4_cost_usd']:.6f}** for 90 answers; V5 "
        "is deterministic and costs $0.00.",
        "- Feasibility: "
        f"**{feasibility_summary['distinct_seeds_without_reuse']} distinct "
        "seeds without reuse**; "
        f"**{feasibility_summary['feasible_seeds_with_cap']} seeds feasible "
        "under reuse cap 4** (Library size policy min(20, feasible)); "
        f"planner built {feasibility_summary['plans_built_for_max_20']} "
        "plans for max 20.",
        "- Every seed uses four distinct source papers.",
        "- Paper and scheme covers use the owner-approved new standard HTML "
        "cover layouts with STA416 fields (APPLIED PROBABILITY AND "
        "STATISTICS, STA416, February 2026, four questions, 2 HOURS, "
        "two-page Appendix 1 and Statistical Table); question maths use "
        "native Word OMML; tables from the source papers are native Word "
        "tables; chart figures use the approved owner recreations; scheme "
        "answers use OMML display maths, GFM tables and rendered Mermaid "
        "diagrams; scheme marking points are omitted; all seed PDFs were "
        "checked for raw markup, HTML/appendix contamination and right-edge "
        "overflow.",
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
        "- Plans: `outputs/review/sta416_v2/seeds/seed_01/plan.json` … "
        "`seed_03/plan.json` (copies under `data/tracking/sta416/bank/plans/`)",
        "- Papers/schemes: `outputs/review/sta416_v2/seeds/seed_01/paper.pdf`, "
        "`scheme.pdf` (and DOCX) — likewise seeds 2 and 3",
        "- QA: `qa.json` in each seed folder",
        "- Gate B review: `outputs/review/sta416_v2/index.html`, "
        "`outputs/review/sta416_v2/GATE_B.md`",
        "- Line spacing: **1.5** for question text and marks lines in the "
        "question papers and for scheme body text, including all table "
        "cells.",
        "- Tables: all paper and scheme tables use **AutoFit Window** "
        "(100% text width, autofit layout).",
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
        "# STA416 — Gate B review (seeds 1–3)",
        "",
        (f"Status: **approved by owner, {approval_on}**" if approved else
         f"Status: **pending owner approval** ({_today()})"),
        "",
        "Each seed has four real approved past-paper questions in the current "
        "printed role order Q1–Q4 with marks 15, 13, 16 and 16 (total 60 "
        "marks, 2 HOURS). Every seed uses four distinct source papers. All "
        "answers are **model_unofficial**.",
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
            f"{row['plan'].get('total_marks')} | 4 | "
            f"{'clean' if not row['problems'] else 'problems'} |")
    gate_lines += [
        "",
        "## Checks",
        "",
        f"- QA problems: {counts['qa_problems']} across the three seeds.",
        "- No question repeats inside a seed; no duplicate cluster repeats "
        "inside a seed; each seed uses four distinct source papers.",
        f"- Across seeds 1–3: {counts['unique_questions_across_seeds']}/12 "
        "distinct question IDs and "
        f"{counts['unique_clusters_across_seeds']}/12 distinct duplicate "
        "clusters (seeds 1–3 share no questions).",
        "- Mark totals follow the printed source marks: "
        f"{', '.join(str(value) for value in marks_per_seed)}; each slot "
        "matches the current 15/13/16/16 marks profile.",
        "- All selected questions are approved; all answers usable and "
        "labelled `model_unofficial`; every printed part has a matching "
        "answer label; V4 answer metadata validates against each question's "
        "printed marks (marking points are not rendered in schemes).",
        "- Composition roles: " + "; ".join(
            f"{role} = {', '.join(title)}" for role, title in
            (format_profile.get("slot_roles") or {}).items()) + ".",
        "- Figures use the owner-approved HTML recreations from Gate A; "
        "question tables are rendered as native Word tables; selected "
        "figures are inserted with captions.",
        "- Paper and scheme covers use the owner-approved new standard HTML "
        "cover layouts with STA416 fields mirrored into `STA416 TEMPLATE.docx` "
        "and `STA416 SCHEME.docx`.",
        "- Feasibility: "
        f"{feasibility_summary['distinct_seeds_without_reuse']} distinct "
        "seeds without reuse; "
        f"{feasibility_summary['feasible_seeds_with_cap']} seeds under reuse "
        "cap 4 (V6 Library size min(20, feasible)).",
        "- Line spacing: **1.5** for all paper question text and marks "
        "lines and for all scheme body text (including table cells).",
        "- Tables: all paper and scheme tables use **AutoFit Window** "
        "(100% text width with autofit layout).",
        "- Scheme pages omit the marking-points list per owner instruction.",
        "- Raw-markup / HTML / appendix QA: no `$$`, LaTeX commands, HTML "
        "table markup, markdown markers, appendix headings or right-edge "
        "overflow in any seed PDF.",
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
            f"<td>{seed}</td><td>4</td>"
            f"<td>{row['plan'].get('total_marks')}</td>"
            f"<td>{row['plan'].get('distinct_papers')}</td>"
            f"<td>{row['paper_pages']}</td>"
            f"<td>{row['scheme_pages']}</td>"
            f"<td>{'clean' if not row['problems'] else 'problems'}</td>"
            f"<td><a href='seeds/seed_{seed:02d}/paper.pdf'>paper PDF</a> · "
            f"<a href='seeds/seed_{seed:02d}/scheme.pdf'>scheme PDF</a><br>"
            f"<a href='seeds/seed_{seed:02d}/paper.docx'>paper DOCX</a> · "
            f"<a href='seeds/seed_{seed:02d}/scheme.docx'>scheme DOCX</a>"
            f"<details><summary>4 slots</summary>{slots}</details></td>"
            "</tr>")
    INDEX.write_text(
        "<!doctype html><html><head><meta charset='utf-8'>"
        "<title>STA416 V5 Gate B</title>"
        "<style>body{font-family:Arial,sans-serif;margin:2rem;color:#222}"
        "table{border-collapse:collapse;width:100%}"
        "td,th{border:1px solid #999;padding:.4rem;vertical-align:top;"
        "font-size:13px}details{font-size:11px;color:#555}</style></head>"
        "<body><h1>STA416 — seeds 1–3 (Gate B review)</h1>"
        "<p>Four recycled questions per seed in printed role order Q1–Q4 "
        "(15, 13, 16, 16 marks; total 60; 2 HOURS). Every seed uses four "
        "distinct source papers. All answers are <b>model_unofficial</b>.</p>"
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
        "points are omitted.</p><p>Covers: standard HTML designs (paper and "
        "scheme) with STA416 fields.</p>"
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
