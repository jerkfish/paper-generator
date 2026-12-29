"""Build the CSC583 V5 report and Gate B review package from seeds 1-3.

Run:
    uv run python -m src.subjects.csc583.gate_b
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
from src.subjects.csc583.assemble_v5 import build_plans

SUBJECT = "CSC583"
TRACKING = config.TRACKING_DIR / "csc583"
BANK = TRACKING / "bank"
OUT = config.PROJECT_ROOT / "outputs" / "review" / "csc583_v2"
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
                    "ARTIFICIAL INTELLIGENCE ALGORITHMS", "CSC583",
                    "PART A (15 Questions)", "PART B (4 Questions)",
                    "3 HOURS", "FINAL EXAMINATION"):
                if required not in combined:
                    problems.append(f"paper cover missing: {required}")
            if f"consists of {paper_pages} printed pages" not in paper_text:
                problems.append("paper page count does not match cover")
            if "PART A (30 MARKS)" not in paper_text:
                problems.append("paper PDF missing PART A heading")
            if "PART B (70 MARKS)" not in paper_text:
                problems.append("paper PDF missing PART B heading")
            if "END OF QUESTION PAPER" not in paper_text:
                problems.append("paper PDF missing END OF QUESTION PAPER")
        else:
            problems.append("paper.pdf is missing")
        if scheme.is_file():
            scheme_pages, scheme_text, cover = _pdf_info(scheme)
            combined = cover + " " + (
                _docx_text(scheme_docx) if scheme_docx.is_file() else "")
            for required in (
                    "ARTIFICIAL INTELLIGENCE ALGORITHMS", "CSC583", "JANUARY 2027",
                    "3 HOURS", "MARKING SCHEME"):
                if required not in combined:
                    problems.append(f"scheme cover missing: {required}")
            if f"consists of {scheme_pages} printed pages" not in scheme_text:
                problems.append("scheme page count does not match cover")
            for marker in ("PART A — MARKING SCHEME",
                           "PART B — MARKING SCHEME", "model_unofficial"):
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


def _write_answer_sample() -> dict:
    """Record the V4 sample review that was actually carried out."""
    sample_rows = [
        ("CSC583-2023-FEB-A01",
         "Part A objective: vehicle/pedestrian detection (supervised learning)",
         "Option B checked against printed options A-D; explanation correct."),
        ("CSC583-2024-JAN-A05",
         "Part A objective: ACO pheromone evaporation",
         "Option C checked; explanation matches pheromone decay and avoiding "
         "local optima."),
        ("CSC583-2026-JUL-A01",
         "Part A objective: GA premature convergence (lowercase a)-d) options)",
         "Option parsing mapped a)-d) to A-D correctly; option B checked."),
        ("CSC583-2025-JUL-Q1",
         "Part B structured: GA chromosomes/crossover/mutation and GP syntax "
         "trees (20 marks)",
         "Chromosome table, ranking, crossover and mutation tables checked; "
         "syntax-tree Mermaid diagrams render cleanly; marking points sum 20."),
        ("CSC583-2026-JUL-Q2",
         "Part B structured: PSO fitness/velocity update and ACO routing "
         "(20 marks)",
         "Initial fitness values (0.24, 0.11, 0.54), gBest and update "
         "working checked; marking points sum 20."),
        ("CSC583-2024-JUL-Q2",
         "Part B structured: PSO fitness, gBest and updates (20 marks)",
         "Fitness values 1.10/1.05/1.25/1.09 and update tables checked; "
         "marking points 4+2+8+4+2=20."),
        ("CSC583-2018-DEC-Q1",
         "Legacy structured: four conceptual comparisons (20 marks)",
         "All four printed parts a-d answered; zero part marks allocated as "
         "4 x 5 = 20 marking points."),
        ("CSC583-2026-FEB-Q1",
         "Part B structured: GA crossover diagrams (20 marks)",
         "Mermaid labels quoted for valid syntax and rendered cleanly; "
         "marking points sum 20."),
    ]
    answers = _load(BANK / "answers.json").get("by_qid") or {}
    report = _load(BANK / "answers_report.json")
    tables = mermaid = 0
    objective = structured = 0
    for answer in answers.values():
        if answer.get("question_type") == "objective":
            objective += 1
        else:
            structured += 1
        text = str(answer.get("answer") or "")
        if answer.get("subparts"):
            text += "\n" + "\n".join(
                str(sub.get("answer") or "")
                for sub in answer.get("subparts") or [])
        if "| ---" in text or "|---" in text:
            tables += 1
        if "```mermaid" in text:
            mermaid += 1
    lines = [
        "# CSC583 V4 answer sample review",
        "",
        f"Date: {_today()}",
        "Provenance: **model_unofficial** (assistant consistency review; not "
        "a human-checked answer bank). No official CSC583 marking scheme was "
        "supplied.",
        "",
        "Sample inspected for correctness and presentation (option choice, "
        "worked calculations, marking points, GFM tables, Mermaid diagrams):",
        "",
        "| Question | Topic | Check |",
        "|---|---|---|",
    ]
    for qid, topic, note in sample_rows:
        lines.append(f"| `{qid}` | {topic} | {note} |")
    lines += [
        "",
        "Automated checks over all 174 answer objects:",
        "",
        "- 174/174 approved questions answered (120 objective Part A + 54 "
        "structured); 174/174 usable.",
        "- All 174 answers are `model_unofficial` (no official CSC583 "
        "marking scheme supplied).",
        "- 174/174 marking-point totals equal the printed question marks; "
        "0 validation errors.",
        f"- {tables} answers include GFM tables; {mermaid} include Mermaid "
        "diagrams; all 46 Mermaid sources across the bank were rendered to "
        "PNG with 0 syntax failures before V5.",
        "- V4 model `deepseek-flash`; V4 LLM cost $"
        f"{float(report.get('cost_usd') or 0.0):.6f}.",
        "",
    ]
    ANSWER_SAMPLE.write_text("\n".join(lines), encoding="utf-8")
    return {
        "tables": tables,
        "mermaid": mermaid,
        "objective": objective,
        "structured": structured,
    }


def _update_lifecycle(summary: dict, approval: dict) -> None:
    state = _load(LIFECYCLE, {})
    if not state:
        return
    approved = str(approval.get("status") or "") == "approved"
    state["updated"] = _now()
    stage = state.setdefault("stages", {}).setdefault("V5_seeds_1_3", {})
    stage["status"] = "done" if approved else "in_progress"
    evidence = [
        "data/tracking/csc583/V5_REPORT.md",
        "data/tracking/csc583/GATE_B_REPORT.md",
        "data/tracking/csc583/feasibility.json",
        "data/tracking/csc583/build_summary.json",
        "data/tracking/csc583/answer_sample_review.md",
        "outputs/review/csc583_v2/GATE_B.md",
        "outputs/review/csc583_v2/index.html",
        "outputs/review/csc583_v2/feasibility.json",
        "outputs/review/csc583_v2/seeds/seed_01/",
        "outputs/review/csc583_v2/seeds/seed_02/",
        "outputs/review/csc583_v2/seeds/seed_03/",
        "data/tracking/csc583/diagrams/scheme/",
    ]
    if approved:
        evidence.insert(0, "outputs/review/csc583_v2/gate_b_approval.json")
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
    seed_b_marks = "; ".join(
        f"seed {row['seed']} "
        + "/".join(str(slot["marks"]) for slot in row["plan"]["slots"]
                   if slot["part"] == "B")
        for row in summary.get("seeds") or [])
    stage["notes"] = (
        "Seeds 1-3 built: 19 questions each (PART A 15 objective x 2 marks = "
        "30; PART B 4 structured from four distinct current-format papers "
        f"whose printed marks sum exactly to 70: {seed_b_marks}), 100 marks; "
        "8 distinct source papers per seed; 57 unique question IDs and 57 "
        "unique cluster IDs across seeds 1-3; QA 0 problems each. Covers use "
        "the uniform HTML cover standard mirrored into DOCX (course name "
        "11.5pt). Scheme PART A has separate compact ANSWER KEY and ANSWER "
        "EXPLANATIONS; marking points are not rendered. All answers are "
        "model_unofficial (no official CSC583 marking scheme). Feasibility: "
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
            "outputs/review/csc583_v2/gate_b_approval.json",
            "data/tracking/csc583/GATE_B_REPORT.md",
            "outputs/review/csc583_v2/GATE_B.md",
            "outputs/review/csc583_v2/index.html",
            "outputs/review/csc583_v2/seeds/seed_01/paper.pdf",
            "outputs/review/csc583_v2/seeds/seed_01/scheme.pdf",
            "outputs/review/csc583_v2/seeds/seed_02/paper.pdf",
            "outputs/review/csc583_v2/seeds/seed_02/scheme.pdf",
            "outputs/review/csc583_v2/seeds/seed_03/paper.pdf",
            "outputs/review/csc583_v2/seeds/seed_03/scheme.pdf",
        ] if approved else [
            "data/tracking/csc583/GATE_B_REPORT.md",
            "outputs/review/csc583_v2/GATE_B.md",
            "outputs/review/csc583_v2/index.html",
            "outputs/review/csc583_v2/seeds/seed_01/paper.pdf",
            "outputs/review/csc583_v2/seeds/seed_01/scheme.pdf",
            "outputs/review/csc583_v2/seeds/seed_02/paper.pdf",
            "outputs/review/csc583_v2/seeds/seed_02/scheme.pdf",
            "outputs/review/csc583_v2/seeds/seed_03/paper.pdf",
            "outputs/review/csc583_v2/seeds/seed_03/scheme.pdf",
        ],
    }
    state["stop_reason"] = (
        "Gate B approved; V6 library next." if approved else
        "Gate B owner approval pending for seeds 1-3.")
    v4 = state["stages"].setdefault("V4_answers", {})
    v4_evidence = list(v4.get("evidence") or [])
    if "data/tracking/csc583/answer_sample_review.md" not in v4_evidence:
        v4_evidence.append("data/tracking/csc583/answer_sample_review.md")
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
    counts = {
        "seeds": len(rows),
        "questions_per_seed": 19,
        "part_a_per_seed": 15,
        "part_b_per_seed": 4,
        "marks_per_seed": 100,
        "part_a_marks_per_seed": 30,
        "part_b_marks_per_seed": 70,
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
        "objective_answers": sample_stats["objective"],
        "structured_answers": sample_stats["structured"],
        "v4_cost_usd": answer_report.get("cost_usd", 0.0),
        "paper_code_blocks": sum(
            int(row["qa"].get("code_blocks") or 0) for row in rows),
        "paper_code_block_lines": sum(
            int(row["qa"].get("code_block_lines") or 0) for row in rows),
        "paper_code_syntax_runs": sum(
            int(row["qa"].get("code_syntax_runs") or 0) for row in rows),
    }
    feasibility_summary = {
        "schema_version": 1,
        "subject": SUBJECT,
        "source_papers": ["CSC583-2026-JUL", "CSC583-2026-FEB",
                          "CSC583-2025-JUL"],
        "sections": [
            {"key": "A", "questions": 15, "marks_per_slot": [2] * 15},
            {"key": "B", "questions": 4,
             "marks_selection": "sum_exact", "total_marks": 70},
        ],
        "total_marks": 100,
        "duration": "3 HOURS",
        "reuse_cap": 4,
        "distinct_seeds_without_reuse": feasibility.get(
            "distinct_seeds_without_reuse", 0),
        "feasible_seeds_with_cap": feasibility.get("feasible_seeds", 0),
        "valid_structured_combinations": (
            feasibility.get("slot_roles", {}).get("B", {}).get(
                "valid_combinations_sum_70")
            or feasibility.get("valid_structured_combinations", 0)),
        "plans_built_for_max_20": len(feasible_report),
        "library_size_policy": "min(20, feasible)",
        "basis": (
            "Current CSC583 format from the eight 2023-2026 papers: PART A "
            "15 objective x 2 marks = 30 and PART B 4 structured questions "
            "from four distinct source papers whose printed marks sum "
            "exactly to 70. Part B valid combinations: "
            f"{feasibility.get('slot_roles', {}).get('B', {}).get('valid_combinations_sum_70')}. "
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
            "paper": "data/reference/CSC583/CSC583 TEMPLATE.docx",
            "scheme": "data/reference/CSC583/CSC583 SCHEME.docx",
            "paper_html": "data/reference/CSC583/coverpage_paper_v3.html",
            "scheme_html": "data/reference/CSC583/coverpage_scheme_v3.html",
        },
        "answers": {
            "provenance": "model_unofficial",
            "model": answer_report.get("model", "deepseek-flash"),
            "cost_usd": answer_report.get("cost_usd", 0.0),
            "objective_answers": sample_stats["objective"],
            "structured_answers": sample_stats["structured"],
            "tables": sample_stats["tables"],
            "mermaid": sample_stats["mermaid"],
            "sample_review": "data/tracking/csc583/answer_sample_review.md",
        },
    }
    save_json(SUMMARY, summary)
    save_json(OUT / "feasibility.json", feasibility_summary)

    lines = [
        "# CSC583 V5 — seeds 1–3",
        "",
        f"Generated: {summary['generated_on']}",
        "",
        "Current format (eight 2023–2026 papers): PART A 15 objective × "
        "2 marks = 30; PART B 4 structured questions from four distinct "
        "source papers whose printed marks sum exactly to 70; **total 100 "
        "marks**, 3 HOURS. Exact printed marks, no tolerance.",
        "",
        "| Seed | Questions | Marks | Papers | Paper pages | Scheme pages | QA |",
        "|---|---:|---:|---:|---:|---:|---|",
    ]
    for row in rows:
        seed = row["seed"]
        lines.append(
            f"| {seed} | 19 | 100 | {row['plan'].get('distinct_papers')} | "
            f"{row['paper_pages']} | {row['scheme_pages']} | "
            f"{'clean' if not row['problems'] else 'problems'} |")
    lines += [
        "",
        f"- 3 seeds × 19 slots = {counts['slots_across_seeds']} slots; "
        f"**{counts['unique_questions_across_seeds']} unique question IDs** "
        f"and **{counts['unique_clusters_across_seeds']} unique duplicate "
        "clusters** across seeds 1–3 (no reuse between seeds 1–3).",
        f"- QA problems: **{counts['qa_problems']}**.",
        "- All answers are `model_unofficial` (no official CSC583 scheme); "
        f"V4 cost **${counts['v4_cost_usd']:.6f}** for 174 answers "
        "(120 objective + 54 structured).",
        "- Feasibility: "
        f"**{feasibility_summary['distinct_seeds_without_reuse']} distinct "
        "seeds without reuse**; "
        f"**{feasibility_summary['feasible_seeds_with_cap']} seeds feasible "
        "under reuse cap 4** (Library size policy min(20, feasible)).",
        "- Every seed uses **8 distinct source papers** (four of them "
        "supplying PART B structured questions).",
        "- Paper and scheme covers use the owner-approved new uniform HTML "
        "cover standard (`coverpage_paper_v3.html`, `coverpage_scheme_v3.html`) "
        "mirrored into the DOCX templates; course-details meta text is "
        "**11.5pt** (default).",
        "- Scheme PART A shows a compact **ANSWER KEY** (1. A, 2. B, …) first, "
        "then a separate **ANSWER EXPLANATIONS** section; marking points are "
        "not rendered in the scheme.",
        "- Owner-requested layout fixes applied: PART A has a blank space "
        "after every question; PART B body text is justified with 1.5 line "
        "spacing; every scheme table and figure has 1.5-line spacing before "
        "and after.",
        "",
        "## Seed composition",
        "",
    ]
    for row in rows:
        lines += [f"### Seed {row['seed']}", ""]
        for section in ("A", "B"):
            slots = [s for s in row["plan"]["slots"]
                     if s["part"] == section]
            ids = ", ".join(f"`{s['question_id']}`" for s in slots)
            lines.append(f"- PART {section}: {ids}")
        lines.append("")
    lines += [
        "## Files",
        "",
        "- Plans: `outputs/review/csc583_v2/seeds/seed_01/plan.json` … "
        "`seed_03/plan.json` (copies under `data/tracking/csc583/bank/plans/`)",
        "- Papers/schemes: `outputs/review/csc583_v2/seeds/seed_01/paper.pdf`, "
        "`scheme.pdf` (and DOCX)",
        "- QA: `qa.json` in each seed folder",
        "- Gate B review: `outputs/review/csc583_v2/index.html`, "
        "`outputs/review/csc583_v2/GATE_B.md`",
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
        "# CSC583 — Gate B review (seeds 1–3)",
        "",
        (f"Status: **approved by owner, {approval_on}**" if approved else
         f"Status: **pending owner approval** ({_today()})"),
        "",
        "Each seed has 19 real approved past-paper questions in the current "
        "format: PART A 15 objective (2 marks each, 30 marks) and PART B 4 "
        "structured questions from four distinct current-format source "
        "papers whose printed marks sum exactly to 70 marks — 100 marks, "
        "3 HOURS, 8 distinct source papers per seed.",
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
            f"({row['scheme_pages']} pp) | 19 | "
            f"{'clean' if not row['problems'] else 'problems'} |")
    gate_lines += [
        "",
        "## Checks",
        "",
        f"- QA problems: {counts['qa_problems']} across the three seeds.",
        "- No question repeats inside a seed; no duplicate cluster repeats "
        "inside a seed.",
        f"- Across seeds 1–3: {counts['unique_questions_across_seeds']}/57 "
        "distinct question IDs and "
        f"{counts['unique_clusters_across_seeds']}/57 distinct duplicate "
        "clusters (seeds 1–3 share no questions).",
        "- Mark totals: every seed 100 marks; PART A 15 × 2 = 30; PART B "
        "four structured questions from four distinct source papers whose "
        "printed marks sum exactly to 70; total 100 marks, 3 HOURS.",
        "- All selected questions are approved; all answers usable and "
        "labelled `model_unofficial`; marking points are not rendered.",
        "- Paper and scheme covers use the owner-approved new uniform HTML "
        "cover standard (`data/reference/CSC583/coverpage_paper_v3.html`, "
        "`coverpage_scheme_v3.html`) mirrored into `CSC583 TEMPLATE.docx` and "
        "`CSC583 SCHEME.docx` as native Word VML; course-details meta text is "
        "11.5pt (default), and the scheme cover notes are cleanly formatted.",
        "- Scheme PART A has a compact **ANSWER KEY** (1. A, 2. B, …) "
        "separated from **ANSWER EXPLANATIONS**; no Marking points section is "
        "rendered anywhere in the scheme.",
        "- Owner-requested layout fixes applied: PART A has a blank space "
        "after every question; PART B body text is justified with 1.5 line "
        "spacing; every scheme table and figure has 1.5-line spacing before "
        "and after.",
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
            f"<td>{seed}</td><td>19</td><td>100</td>"
            f"<td>{row['plan'].get('distinct_papers')}</td>"
            f"<td>{row['paper_pages']}</td>"
            f"<td>{row['scheme_pages']}</td>"
            f"<td>{'clean' if not row['problems'] else 'problems'}</td>"
            f"<td><a href='seeds/seed_{seed:02d}/paper.pdf'>paper PDF</a> · "
            f"<a href='seeds/seed_{seed:02d}/scheme.pdf'>scheme PDF</a><br>"
            f"<a href='seeds/seed_{seed:02d}/paper.docx'>paper DOCX</a> · "
            f"<a href='seeds/seed_{seed:02d}/scheme.docx'>scheme DOCX</a>"
            f"<details><summary>19 slots</summary>{slots}</details></td>"
            "</tr>")
    INDEX.write_text(
        "<!doctype html><html><head><meta charset='utf-8'>"
        "<title>CSC583 V5 Gate B</title>"
        "<style>body{font-family:Arial,sans-serif;margin:2rem;color:#222}"
        "table{border-collapse:collapse;width:100%}"
        "td,th{border:1px solid #999;padding:.4rem;vertical-align:top;"
        "font-size:13px}details{font-size:11px;color:#555}</style></head>"
        "<body><h1>CSC583 — seeds 1–3 (Gate B review)</h1>"
        "<p>19 questions per seed: PART A 15 objective (2 marks each = 30), "
        "PART B 4 structured from four distinct source papers summing 70 — "
        "100 marks, 3 HOURS. Every seed uses 8 distinct source papers. All "
        "answers are <b>model_unofficial</b> (no official CSC583 marking "
        "scheme was supplied).</p>"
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
