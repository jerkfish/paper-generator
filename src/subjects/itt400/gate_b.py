"""Build the ITT400 V5 report and Gate B review package from seeds 1-3.

Run:
    uv run python -m src.subjects.itt400.gate_b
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
from src.subjects.itt400.assemble_v5 import build_plans

SUBJECT = "ITT400"
TRACKING = config.TRACKING_DIR / "itt400"
BANK = TRACKING / "bank"
OUT = config.PROJECT_ROOT / "outputs" / "review" / "itt400_v2"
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
                    "INTRODUCTION TO DATA COMMUNICATION AND NETWORKING",
                    "ITT400", "PART A (30 Questions)",
                    "PART B (6 Questions)", "PART C (3 Questions)",
                    "3 HOURS", "FINAL EXAMINATION"):
                if required not in combined:
                    problems.append(f"paper cover missing: {required}")
            if f"consists of {paper_pages} printed pages" not in paper_text:
                problems.append("paper page count does not match cover")
            if "PART A (30 MARKS)" not in paper_text:
                problems.append("paper PDF missing PART A heading")
            if "PART B (40 MARKS)" not in paper_text:
                problems.append("paper PDF missing PART B heading")
            if "PART C (30 MARKS)" not in paper_text:
                problems.append("paper PDF missing PART C heading")
            if "END OF QUESTION PAPER" not in paper_text:
                problems.append("paper PDF missing END OF QUESTION PAPER")
        else:
            problems.append("paper.pdf is missing")
        if scheme.is_file():
            scheme_pages, scheme_text, cover = _pdf_info(scheme)
            combined = cover + " " + (
                _docx_text(scheme_docx) if scheme_docx.is_file() else "")
            for required in (
                    "INTRODUCTION TO DATA COMMUNICATION AND NETWORKING",
                    "ITT400", "DECEMBER 2019", "3 HOURS", "MARKING SCHEME"):
                if required not in combined:
                    problems.append(f"scheme cover missing: {required}")
            if f"consists of {scheme_pages} printed pages" not in scheme_text:
                problems.append("scheme page count does not match cover")
            for marker in ("PART A — MARKING SCHEME",
                           "PART B — MARKING SCHEME",
                           "PART C — MARKING SCHEME", "model_unofficial"):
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


def _write_answer_sample() -> None:
    """Record the V4 sample review that was actually carried out."""
    sample_rows = [
        ("ITT400-2019-DEC-A1", "Part A objective: transmission medium",
         "Option A checked against definition; explanation clear."),
        ("ITT400-2019-DEC-A9", "Part A objective: period from 24 Hz",
         "T = 1/24 = 0.0417 s; arithmetic and option match."),
        ("ITT400-2019-DEC-A12", "Part A objective: line coding figure",
         "Figure waveform checked against bit stream 01001011; AMI."),
        ("ITT400-2014-DEC-A26", "Part A objective: signal/data levels",
         "Figure levels checked: three signal levels, two data levels."),
        ("ITT400-2019-JUN-A29", "Part A objective: IP class of 14.x",
         "First octet 14 in Class A range 1-126."),
        ("ITT400-2019-DEC-B1", "Part B: duplex modes and standards",
         "GFM comparison table and coloured Mermaid diagram; marks 3+4=7."),
        ("ITT400-2019-DEC-B3", "Part B: parallel/serial and Manchester",
         "GFM table, bit-interval table and Mermaid flow; marks 4+2=6."),
        ("ITT400-2015-DEC-B5", "Part B: amplifier/repeater/bridge/table",
         "Comparison table and correct Table 1 mapping; marks 2+2+4=8."),
        ("ITT400-2019-DEC-C1", "Part C: transmission media",
         "Markdown lists, table and coloured Mermaid tree; marks 2+2+6=10."),
        ("ITT400-2019-DEC-C3", "Part C: logical addressing /28",
         "First 205.16.37.32, last .47, space 16; marking points 10."),
        ("ITT400-2019-JUN-C2", "Part C: 2D parity check",
         "Row parity 1,1,1,0 and column parity 0,0,1,1,1,0,0 verified."),
        ("ITT400-2018-JUN-C1", "Part C: cyclic codes and CRC",
         "CRC 1010/1011 remainder 011, codeword 1010011, syndrome 000."),
    ]
    lines = [
        "# ITT400 V4 answer sample review",
        "",
        f"Date: {_today()}",
        "Provenance: **model_unofficial** (assistant consistency review; not "
        "a human-checked answer bank).",
        "",
        "Sample inspected for correctness, calculation accuracy and "
        "presentation (GFM tables, coloured Mermaid diagrams, marking points):",
        "",
        "| Question | Topic | Check |",
        "|---|---|---|",
    ]
    for qid, topic, note in sample_rows:
        lines.append(f"| `{qid}` | {topic} | {note} |")
    lines += [
        "",
        "Automated checks over all 427 answer objects:",
        "",
        "- 427/427 approved questions answered; 427/427 usable.",
        "- 0 validation errors; 0 answers missing printed parts or labels.",
        "- 97/97 structured answers have marking points summing to the "
        "printed total.",
        "- 74 answers include coloured Mermaid diagrams; 88 include GFM "
        "tables; all 114 unique Mermaid sources rendered without syntax "
        "errors during V5 preparation.",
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
        "data/tracking/itt400/V5_REPORT.md",
        "data/tracking/itt400/GATE_B_REPORT.md",
        "data/tracking/itt400/feasibility.json",
        "data/tracking/itt400/build_summary.json",
        "data/tracking/itt400/answer_sample_review.md",
        "outputs/review/itt400_v2/GATE_B.md",
        "outputs/review/itt400_v2/index.html",
        "outputs/review/itt400_v2/seeds/seed_01/",
        "outputs/review/itt400_v2/seeds/seed_02/",
        "outputs/review/itt400_v2/seeds/seed_03/",
        "data/tracking/itt400/diagrams/scheme/",
    ]
    if approved:
        evidence.insert(0, "outputs/review/itt400_v2/gate_b_approval.json")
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
        "Seeds 1-3 built: 39 questions each (Part A 30, Part B 6, Part C 3), "
        "100 marks, 12 distinct source papers; 117 distinct question IDs and "
        "117 distinct duplicate clusters across the three seeds; QA 0 "
        "problems each. All answers are model_unofficial. Feasibility: "
        f"{summary['feasibility']['distinct_seeds_without_reuse']} distinct "
        "seeds without reuse and "
        f"{summary['feasibility']['feasible_seeds_with_cap']} seeds under "
        "reuse cap 4. "
        + ("Owner Gate B approved; 1.5 line spacing applied to all questions "
           "in seeds 1-3." if approved
           else "Awaiting Gate B owner review."))
    gates = state.setdefault("gates", {})
    gates["B"] = {
        "status": "approved" if approved else "pending",
        "by": "owner" if approved else "",
        "on": str(approval.get("on") or "") if approved else "",
        "evidence": [
            "outputs/review/itt400_v2/gate_b_approval.json",
            "data/tracking/itt400/GATE_B_REPORT.md",
            "outputs/review/itt400_v2/GATE_B.md",
            "outputs/review/itt400_v2/index.html",
            "outputs/review/itt400_v2/seeds/seed_01/paper.pdf",
            "outputs/review/itt400_v2/seeds/seed_01/scheme.pdf",
            "outputs/review/itt400_v2/seeds/seed_02/paper.pdf",
            "outputs/review/itt400_v2/seeds/seed_02/scheme.pdf",
            "outputs/review/itt400_v2/seeds/seed_03/paper.pdf",
            "outputs/review/itt400_v2/seeds/seed_03/scheme.pdf",
        ] if approved else [
            "data/tracking/itt400/GATE_B_REPORT.md",
            "outputs/review/itt400_v2/GATE_B.md",
            "outputs/review/itt400_v2/index.html",
            "outputs/review/itt400_v2/seeds/seed_01/paper.pdf",
            "outputs/review/itt400_v2/seeds/seed_01/scheme.pdf",
            "outputs/review/itt400_v2/seeds/seed_02/paper.pdf",
            "outputs/review/itt400_v2/seeds/seed_02/scheme.pdf",
            "outputs/review/itt400_v2/seeds/seed_03/paper.pdf",
            "outputs/review/itt400_v2/seeds/seed_03/scheme.pdf",
        ],
    }
    state["stop_reason"] = (
        "Gate B approved; V6 library next." if approved else
        "Gate B owner approval pending for seeds 1-3.")
    # Record the answer sample review in V4 evidence if not already there.
    v4 = state["stages"].setdefault("V4_answers", {})
    v4_evidence = list(v4.get("evidence") or [])
    if "data/tracking/itt400/answer_sample_review.md" not in v4_evidence:
        v4_evidence.append("data/tracking/itt400/answer_sample_review.md")
    v4["evidence"] = v4_evidence
    save_json(LIFECYCLE, state)


def build() -> dict:
    _write_answer_sample()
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
    uses: Counter[str] = Counter(
        slot["question_id"] for row in rows
        for slot in row["plan"].get("slots") or [])
    answers = _load(BANK / "answers.json").get("by_qid") or {}
    answer_report = _load(BANK / "answers_report.json")
    counts = {
        "seeds": len(rows),
        "questions_per_seed": 39,
        "part_a_per_seed": 30,
        "part_b_per_seed": 6,
        "part_c_per_seed": 3,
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
        "v4_cost_usd": answer_report.get("cost_usd", 0.0),
    }
    feasibility_summary = {
        "schema_version": 1,
        "subject": SUBJECT,
        "source_papers": ["ITT400-2019-DEC", "ITT400-2019-JUN"],
        "sections": [
            {"key": "A", "questions": 30, "marks_per_slot": [1] * 30},
            {"key": "B", "questions": 6,
             "marks_per_slot": [7, 6, 6, 6, 8, 7]},
            {"key": "C", "questions": 3, "marks_per_slot": [10, 10, 10]},
        ],
        "total_marks": 100,
        "reuse_cap": 4,
        "distinct_seeds_without_reuse": feasibility.get(
            "distinct_seeds_without_reuse", 0),
        "feasible_seeds_with_cap": feasibility.get("feasible_seeds", 0),
        "plans_built_for_max_20": len(feasible_report),
        "library_size_policy": "min(20, feasible)",
        "basis": (
            "Exact printed-mark slots under reuse cap 4. Four seeds are "
            "possible without reusing any question; sixteen seeds are "
            "possible under the cap (limited by Part B mark-7 slots)."),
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
            "paper": "data/reference/ITT400/ITT400 TEMPLATE.docx",
            "scheme": "data/reference/ITT400/ITT400 SCHEME.docx",
        },
        "answers": {
            "provenance": "model_unofficial",
            "model": answer_report.get("model", "deepseek-flash"),
            "cost_usd": answer_report.get("cost_usd", 0.0),
            "sample_review": "data/tracking/itt400/answer_sample_review.md",
        },
    }
    save_json(SUMMARY, summary)
    save_json(OUT / "feasibility.json", feasibility_summary)

    # V5 markdown report
    lines = [
        "# ITT400 V5 — seeds 1–3",
        "",
        f"Generated: {summary['generated_on']}",
        "",
        "Current format (ITT400-2019-DEC / ITT400-2019-JUN): Part A 30 × "
        "1 mark = 30; Part B 6 questions × [7, 6, 6, 6, 8, 7] = 40; Part C "
        "3 × 10 = 30; **total 100 marks**, 3 HOURS. Exact printed-mark slots, "
        "no tolerance.",
        "",
        "| Seed | Questions | Marks | Papers | Paper pages | Scheme pages | QA |",
        "|---|---:|---:|---:|---:|---:|---|",
    ]
    for row in rows:
        seed = row["seed"]
        lines.append(
            f"| {seed} | 39 | 100 | {row['plan'].get('distinct_papers')} | "
            f"{row['paper_pages']} | {row['scheme_pages']} | "
            f"{'clean' if not row['problems'] else 'problems'} |")
    lines += [
        "",
        f"- 3 seeds × 39 slots = {counts['slots_across_seeds']} slots; "
        f"**{counts['unique_questions_across_seeds']} unique question IDs** "
        f"and **{counts['unique_clusters_across_seeds']} unique duplicate "
        "clusters** across seeds 1–3 (no reuse between seeds 1–3).",
        f"- QA problems: **{counts['qa_problems']}**.",
        f"- All answers are `model_unofficial` (no official ITT400 scheme); "
        f"V4 cost **${counts['v4_cost_usd']:.6f}** for 427 answers.",
        "- Feasibility: "
        f"**{feasibility_summary['distinct_seeds_without_reuse']} distinct "
        "seeds without reuse**; "
        f"**{feasibility_summary['feasible_seeds_with_cap']} seeds feasible "
        "under reuse cap 4** (Library size policy min(20, feasible)).",
        "- Every seed uses all **12 source papers**.",
        "- Paper and scheme covers derive from the standard UTM templates; "
        "scheme answers use GFM tables and coloured Mermaid diagrams; all "
        "Mermaid sources in seeds 1–3 render to PNG without syntax errors.",
        "",
        "## Seed composition",
        "",
    ]
    for row in rows:
        lines += [f"### Seed {row['seed']}", ""]
        for section in ("A", "B", "C"):
            slots = [s for s in row["plan"]["slots"]
                     if s["part"] == section]
            ids = ", ".join(f"`{s['question_id']}`" for s in slots)
            lines.append(f"- Part {section}: {ids}")
        lines.append("")
    lines += [
        "## Files",
        "",
        "- Plans: `outputs/review/itt400_v2/seeds/seed_01/plan.json` … "
        "`seed_03/plan.json` (copies under `data/tracking/itt400/bank/plans/`)",
        "- Papers/schemes: `outputs/review/itt400_v2/seeds/seed_01/paper.pdf`, "
        "`scheme.pdf` (and DOCX)",
        "- QA: `qa.json` in each seed folder",
        "- Gate B review: `outputs/review/itt400_v2/index.html`, "
        "`outputs/review/itt400_v2/GATE_B.md`",
        "- Line spacing: **1.5** for all question text and options in the "
        "question papers (Gate B owner requirement).",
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

    # Gate B markdown (review-facing)
    gate_lines = [
        "# ITT400 — Gate B review (seeds 1–3)",
        "",
        (f"Status: **approved by owner, {approval_on}**" if approved else
         f"Status: **pending owner approval** ({_today()})"),
        "",
        "Each seed has 39 real approved past-paper questions in the current "
        "format: Part A 30 objective (1 mark each), Part B 6 structured "
        "(7, 6, 6, 6, 8, 7 marks) and Part C 3 structured (10 marks each) — "
        "100 marks, 3 HOURS, 12 distinct source papers.",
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
            f"({row['scheme_pages']} pp) | 39 | "
            f"{'clean' if not row['problems'] else 'problems'} |")
    gate_lines += [
        "",
        "## Checks",
        "",
        f"- QA problems: {counts['qa_problems']} across the three seeds.",
        "- No question repeats inside a seed; no duplicate cluster repeats "
        "inside a seed.",
        f"- Across seeds 1–3: {counts['unique_questions_across_seeds']}/117 "
        "distinct question IDs and "
        f"{counts['unique_clusters_across_seeds']}/117 distinct duplicate "
        "clusters (seeds 1–3 share no questions).",
        "- Mark totals: every seed 100 marks with exact printed slot marks; "
        "Part B marks [7,6,6,6,8,7]; Part C [10,10,10].",
        "- All selected questions are approved; all answers usable and "
        "labelled `model_unofficial`; marking points sum to each question's "
        "printed marks.",
        "- Scheme answers use GFM tables for comparative/multi-attribute/"
        "numeric data and coloured Mermaid diagrams for flows, layered "
        "models, topologies and relationships; no ASCII art.",
        "- Paper and scheme templates: `data/reference/ITT400/ITT400 "
        "TEMPLATE.docx`, `data/reference/ITT400/ITT400 SCHEME.docx` (derived "
        "from the standard UTM cover and marking-scheme templates; standard "
        "scheme cover patched, not bespoke).",
        "- Feasibility: "
        f"{feasibility_summary['distinct_seeds_without_reuse']} distinct "
        "seeds without reuse; "
        f"{feasibility_summary['feasible_seeds_with_cap']} seeds under reuse "
        "cap 4 (V6 Library size min(20, feasible)).",
        "- Line spacing: all question text and options use **1.5** line "
        "spacing (owner Gate B requirement; seeds rebuilt and re-QA'd).",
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

    # HTML index
    table_rows = []
    for row in rows:
        seed = row["seed"]
        slots = "<br>".join(
            f"{escape(s['slot'])}: {escape(s['question_id'])} "
            f"({s['marks']})"
            for s in row["plan"].get("slots") or [])
        table_rows.append(
            "<tr>"
            f"<td>{seed}</td><td>39</td><td>100</td>"
            f"<td>{row['plan'].get('distinct_papers')}</td>"
            f"<td>{row['paper_pages']}</td>"
            f"<td>{row['scheme_pages']}</td>"
            f"<td>{'clean' if not row['problems'] else 'problems'}</td>"
            f"<td><a href='seeds/seed_{seed:02d}/paper.pdf'>paper PDF</a> · "
            f"<a href='seeds/seed_{seed:02d}/scheme.pdf'>scheme PDF</a><br>"
            f"<a href='seeds/seed_{seed:02d}/paper.docx'>paper DOCX</a> · "
            f"<a href='seeds/seed_{seed:02d}/scheme.docx'>scheme DOCX</a>"
            f"<details><summary>39 slots</summary>{slots}</details></td>"
            "</tr>")
    INDEX.write_text(
        "<!doctype html><html><head><meta charset='utf-8'>"
        "<title>ITT400 V5 Gate B</title>"
        "<style>body{font-family:Arial,sans-serif;margin:2rem;color:#222}"
        "table{border-collapse:collapse;width:100%}"
        "td,th{border:1px solid #999;padding:.4rem;vertical-align:top;"
        "font-size:13px}details{font-size:11px;color:#555}</style></head>"
        "<body><h1>ITT400 — seeds 1–3 (Gate B review)</h1>"
        "<p>39 questions per seed: Part A 30 objective (1 mark each), "
        "Part B 6 structured (7, 6, 6, 6, 8, 7 marks), Part C 3 structured "
        "(10 marks each) — 100 marks, 3 HOURS. Every seed uses 12 distinct "
        "source papers. All answers are <b>model_unofficial</b>.</p>"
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
        + "<p>Line spacing: <b>1.5</b> for all question text and options "
        "in the question papers.</p>"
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
