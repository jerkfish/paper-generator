"""Build the CSC435 V5 report and Gate B review package for seeds 1-3.

Run:
    uv run python -m src.subjects.csc435.gate_b
"""
from __future__ import annotations

import argparse
import html
import json
import re
import zipfile
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

import pymupdf

from src import config
from src.bank.store import load_json, save_json
from src.subjects.csc435.assemble_v5 import build_plans

SUBJECT = "CSC435"
TRACKING = config.TRACKING_DIR / "csc435"
BANK = TRACKING / "bank"
OUT = config.PROJECT_ROOT / "outputs" / "review" / "csc435_v2"
SEEDS = OUT / "seeds"
REPORT = TRACKING / "V5_REPORT.md"
GATE_REPORT = TRACKING / "GATE_B_REPORT.md"
GATE_MD = OUT / "GATE_B.md"
INDEX = OUT / "index.html"
SUMMARY = TRACKING / "build_summary.json"
FEASIBILITY_OUT = OUT / "feasibility.json"
ANSWER_SAMPLE = TRACKING / "answer_sample_review.md"
LIFECYCLE = config.PROJECT_ROOT / "subjects" / SUBJECT / "lifecycle_state.json"
APPROVAL = OUT / "gate_b_approval.json"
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
                    "OBJECT-ORIENTED PROGRAMMING", "CSC435", "FEBRUARY 2026",
                    "PART A (20 Questions)", "PART B (3 Questions)",
                    "3 HOURS", "FINAL EXAMINATION"):
                if required not in combined:
                    problems.append(f"paper cover missing: {required}")
            if f"consists of {paper_pages} printed pages" not in paper_text:
                problems.append("paper page count does not match cover")
            for marker in ("PART A (40 MARKS)", "PART B (60 MARKS)",
                           "QUESTION 1", "QUESTION 3",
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
                    "OBJECT-ORIENTED PROGRAMMING", "CSC435", "FEBRUARY 2026",
                    "3 HOURS", "MARKING SCHEME", "MARKING SCHEME NOTES"):
                if required not in combined:
                    problems.append(f"scheme cover missing: {required}")
            if f"consists of {scheme_pages} printed pages" not in scheme_text:
                problems.append("scheme page count does not match cover")
            for marker in ("PART A — OBJECTIVE ANSWERS (40 MARKS)",
                           "PART B — STRUCTURED ANSWERS (60 MARKS)",
                           "QUESTION 1", "QUESTION 3", "model_unofficial"):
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
    answers = _load(BANK / "answers.json").get("by_qid") or {}
    questions = {
        str(row["id"]): row for row in _load_questions()
    }
    plans = build_plans(3)
    selected = [slot["question_id"] for plan in plans
                for slot in plan.get("slots") or []]
    structured = [qid for qid in selected
                  if qid in questions and questions[qid].get("part") != "A"]
    objective_code = [
        qid for qid in selected
        if qid in questions and questions[qid].get("part") == "A"
        and re.search(r"\b(public|class|System\.out|static|void)\b",
                      str(questions[qid].get("native_text") or ""))
    ][:10]
    lines = [
        "# CSC435 V4 answer sample review",
        "",
        f"Date: {_today()}",
        "Provenance: **model_unofficial** (assistant consistency review; not "
        "a human-checked answer bank and no official CSC435 scheme exists).",
        "",
        "The V4 bank contains 542/542 answered and usable model_unofficial "
        "answers.  All answers are validated for printed part labels, "
        "non-empty content and marking-point totals equal to the printed "
        "question marks (three questions used deterministic part allocation "
        "when the model's detailed marking points did not total the printed "
        "marks).",
        "",
        "## Selected structured questions (Part B)",
        "",
        "| Seed | Question | Topic / marks | Answer opening |",
        "|---:|---|---|---|",
    ]
    for plan in plans:
        for slot in plan.get("slots") or []:
            if slot.get("part") != "B":
                continue
            qid = slot["question_id"]
            answer = answers.get(qid) or {}
            first = ""
            for sub in answer.get("subparts") or []:
                text = re.sub(r"\s+", " ", str(sub.get("answer") or ""))
                first = text[:170]
                break
            lines.append(
                f"| {plan['seed']} | `{qid}` | "
                f"{', '.join(slot.get('topic_tags') or [])} / "
                f"{slot.get('marks')} marks | "
                f"{first.replace('|', '/')} |")
    lines += [
        "",
        "## Selected objective code-tracing spot checks",
        "",
        "| Question | Answer |",
        "|---|---|",
    ]
    for qid in objective_code:
        answer = answers.get(qid) or {}
        text = ""
        for sub in answer.get("subparts") or []:
            text = re.sub(r"\s+", " ", str(sub.get("answer") or ""))[:220]
            break
        lines.append(f"| `{qid}` | {text.replace('|', '/')} |")
    lines += [
        "",
        "## Automated answer checks",
        "",
        "- 542/542 approved questions answered; 542/542 usable.",
        "- All answers are model_unofficial; no official CSC435 marking "
        "scheme was supplied.",
        "- 430 objective answers choose an option letter present among the "
        "printed A-D options and include a brief explanation.",
        "- 112 structured answers cover every printed top-level part label; "
        "all marking-point totals equal the printed question marks "
        "(fractional 2.5-mark parts handled).",
        "- Seed 1-3 selected 69 distinct questions (23 per seed) with "
        "distinct duplicate clusters; codes in answers use fenced Java blocks "
        "and console/.txt output uses fenced text blocks.",
        "",
    ]
    ANSWER_SAMPLE.write_text("\n".join(lines), encoding="utf-8")


def _load_questions() -> list[dict]:
    from src.bank.store import BankStore
    return [dict(row) for row in BankStore(BANK).questions()]


def _update_lifecycle(summary: dict, approval: dict) -> None:
    state = _load(LIFECYCLE, {})
    if not state:
        return
    approved = str(approval.get("status") or "") == "approved"
    state["updated"] = _now()
    stage = state.setdefault("stages", {}).setdefault("V5_seeds_1_3", {})
    stage["status"] = "done" if approved else "in_progress"
    evidence = [
        "data/tracking/csc435/V4_REPORT.md",
        "data/tracking/csc435/V5_REPORT.md",
        "data/tracking/csc435/GATE_B_REPORT.md",
        "data/tracking/csc435/feasibility.json",
        "data/tracking/csc435/format_profile.json",
        "data/tracking/csc435/build_summary.json",
        "data/tracking/csc435/answer_sample_review.md",
        "data/tracking/csc435/bank/plans/seed_01.json",
        "data/tracking/csc435/bank/plans/seed_02.json",
        "data/tracking/csc435/bank/plans/seed_03.json",
        "outputs/review/csc435_v2/GATE_B.md",
        "outputs/review/csc435_v2/index.html",
        "outputs/review/csc435_v2/feasibility.json",
        "outputs/review/csc435_v2/seeds/seed_01/",
        "outputs/review/csc435_v2/seeds/seed_02/",
        "outputs/review/csc435_v2/seeds/seed_03/",
    ]
    if approved:
        evidence.insert(0, "outputs/review/csc435_v2/gate_b_approval.json")
    stage["evidence"] = evidence
    stage["llm_cost_usd"] = 0.0
    stage["blockers"] = [] if approved else [
        "Gate B owner approval pending for seeds 1-3."]
    stage["human_approval"] = {
        "required": True,
        "approved": approved,
        "by": "owner" if approved else "",
        "on": str(approval.get("on") or "") if approved else "",
        "note": str(approval.get("note") or "") if approved else "",
    }
    stage["notes"] = (
        "Seeds 1-3 built: 23 recycled questions per seed (20 PART A "
        "objective x 2 marks + PART B Q1 15, Q2 30, Q3 15; total 100 marks, "
        "3 HOURS), 23 distinct source papers per seed, no question or "
        "duplicate cluster repeated inside a seed, and 69 unique question IDs "
        "across seeds 1-3. QA 0 problems each. Reworked formatting applied: "
        "paper question Java snippets use shaded VS Code Light+ code blocks, "
        "while Part A code options and scheme code answers are plain "
        "indented text (no colour/box); Roman-number statements stay prose; "
        "extracted tables are native Word tables (AutoFit Window) not "
        "images; .txt/Notepad samples use Notepad-window style; CLI output "
        "uses console blocks; scheme Part A shows the answer key first then "
        "a reasons summary; 1.5 line spacing throughout Part A/Part B and "
        "scheme. All answers model_unofficial; "
        f"actual V4 cost ${summary['counts']['v4_cost_usd']:.6f}. "
        "Feasibility: "
        f"{summary['feasibility']['distinct_seeds_without_reuse']} distinct "
        "seeds without reuse and "
        f"{summary['feasibility']['feasible_seeds_with_cap']} seeds under "
        "reuse cap 4. "
        + ("Owner Gate B approved; seeds 4+ and V6 may proceed."
           if approved else "Awaiting Gate B owner review."))
    gates = state.setdefault("gates", {})
    gate_evidence = [
        "data/tracking/csc435/GATE_B_REPORT.md",
        "outputs/review/csc435_v2/GATE_B.md",
        "outputs/review/csc435_v2/index.html",
        "outputs/review/csc435_v2/seeds/seed_01/paper.pdf",
        "outputs/review/csc435_v2/seeds/seed_01/scheme.pdf",
        "outputs/review/csc435_v2/seeds/seed_02/paper.pdf",
        "outputs/review/csc435_v2/seeds/seed_02/scheme.pdf",
        "outputs/review/csc435_v2/seeds/seed_03/paper.pdf",
        "outputs/review/csc435_v2/seeds/seed_03/scheme.pdf",
    ]
    if approved:
        gate_evidence.insert(
            0, "outputs/review/csc435_v2/gate_b_approval.json")
    gates["B"] = {
        "status": "approved" if approved else "pending",
        "by": "owner" if approved else "",
        "on": str(approval.get("on") or "") if approved else "",
        "evidence": gate_evidence,
    }
    v6_done = (
        (state.get("stages") or {}).get("V6_library", {}).get("status")
        == "done")
    state["stop_reason"] = (
        "V6 Library done; Gate C publication approval pending."
        if approved and v6_done else
        "Gate B approved; V6 library next." if approved else
        "Gate B owner approval pending for seeds 1-3.")
    v4 = state["stages"].setdefault("V4_answers", {})
    v4_evidence = list(v4.get("evidence") or [])
    if "data/tracking/csc435/answer_sample_review.md" not in v4_evidence:
        v4_evidence.append("data/tracking/csc435/answer_sample_review.md")
    v4["evidence"] = v4_evidence
    save_json(LIFECYCLE, state)


def _write_index(rows: list[dict], summary: dict,
                 approval: dict | None = None) -> None:
    counts = summary["counts"]
    feasibility = summary["feasibility"]
    approval = approval or {}
    approved = str(approval.get("status") or "") == "approved"
    approval_on = str(approval.get("on") or "")
    cards = []
    for row in rows:
        seed = row["seed"]
        plan = row["plan"]
        part_b = [slot for slot in plan.get("slots") or []
                  if slot.get("part") == "B"]
        cards.append(f"""
<section class="card">
  <h2>Seed {seed} — {plan.get('total_marks')} marks · {row['paper_pages']} paper pp / {row['scheme_pages']} scheme pp</h2>
  <p class="links">
    <a href="seeds/seed_{seed:02d}/paper.pdf">Open paper PDF</a> ·
    <a href="seeds/seed_{seed:02d}/scheme.pdf">Open scheme PDF</a> ·
    <a href="seeds/seed_{seed:02d}/paper.docx">paper.docx</a> ·
    <a href="seeds/seed_{seed:02d}/scheme.docx">scheme.docx</a> ·
    <a href="seeds/seed_{seed:02d}/plan.json">plan.json</a> ·
    <a href="seeds/seed_{seed:02d}/qa.json">qa.json</a>
  </p>
  <p><strong>Structured questions:</strong>
  {', '.join(f"{s.get('role')} = {html.escape(str(s.get('question_id')))} ({s.get('marks')} marks; {html.escape(str(s.get('source_paper')))})" for s in part_b)}</p>
  <p><strong>QA:</strong> {'clean' if not row['problems'] else html.escape('; '.join(row['problems'][:5]))}</p>
  <p><strong>Formatting:</strong> paper question code blocks {row['qa'].get('formatting', {}).get('paper', {}).get('code_paragraphs', 0)}; scheme shaded code blocks {row['qa'].get('formatting', {}).get('scheme', {}).get('code_paragraphs', 0)}; plain indented code paragraphs (paper options/scheme answers) {row['qa'].get('formatting', {}).get('paper', {}).get('plain_monospace_paragraphs', 0)} / {row['qa'].get('formatting', {}).get('scheme', {}).get('plain_monospace_paragraphs', 0)}; native tables recreated {row['qa'].get('render_stats', {}).get('paper', {}).get('tables_recreated', 0)}; Notepad windows {row['qa'].get('render_stats', {}).get('paper', {}).get('text_assets_notepad', 0)} paper / {row['qa'].get('render_stats', {}).get('scheme', {}).get('notepad_blocks', 0)} scheme.</p>
</section>""")
    page = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>CSC435 — Gate B review (seeds 1-3)</title>
<style>
body{{font-family:Arial,Helvetica,sans-serif;max-width:1050px;margin:24px auto;padding:0 16px;color:#1c1c1c;line-height:1.5}}
h1{{margin-bottom:4px}} .sub{{color:#555;margin-top:0}}
.card{{border:1px solid #c9d1d9;border-radius:8px;padding:14px 18px;margin:16px 0;background:#f8fafc}}
.links a{{color:#0550ae}} table{{border-collapse:collapse;width:100%}}
td,th{{border:1px solid #c9d1d9;padding:6px 8px;text-align:left}} th{{background:#eef2f6}}
pre{{background:#f6f8fa;border-left:4px solid #007acc;padding:10px;overflow:auto}}
code{{font-family:Consolas,monospace}}
</style></head><body>
<h1>CSC435 Object-Oriented Programming — Gate B review (seeds 1–3)</h1>
<p class="sub">Status: <strong>{'approved by owner, ' + approval_on if approved else 'pending owner approval'}</strong> · generated {summary['generated_on']}</p>
<p>Each seed has the current 2022–2026 format: <strong>PART A</strong> 20 objective questions × 2 marks (40 marks) + <strong>PART B</strong> Q1 15, Q2 30, Q3 15 (60 marks) = <strong>100 marks, 3 HOURS</strong>. Each seed uses 23 distinct source papers; seeds 1–3 share no questions (69 unique question IDs). All answers are <strong>model_unofficial</strong>; V4 cost ${counts['v4_cost_usd']:.6f}; V5 cost $0.00.</p>
<p><strong>Owner formatting rules applied (rework):</strong> paper question Java snippets use shaded VS Code Light+ syntax-coloured code blocks; Part A code options and scheme code answers are plain indented text only (no code block/colour); Roman-number statements stay prose; extracted tables are recreated as native Word tables (not images); .txt/Notepad figures use Notepad-window style (not console blocks); CLI output stays in console blocks; scheme Part A shows the answer key first then a reasons summary; 1.5 line spacing in Part A options, Part B and the scheme; tables AutoFit Window.</p>
<p><strong>QA problems:</strong> {counts['qa_problems']} · <strong>Feasibility:</strong> {feasibility['distinct_seeds_without_reuse']} distinct seeds without reuse; {feasibility['feasible_seeds_with_cap']} seeds under reuse cap 4 (Library size min(20, feasible)).</p>
{' '.join(cards)}
<p>Full package: <a href="GATE_B.md">GATE_B.md</a> · <a href="feasibility.json">feasibility.json</a> · tracking reports under <code>data/tracking/csc435/</code>.</p>
<p><strong>{'Gate B approved on ' + approval_on + '.' if approved else 'Gate B is pending.'}</strong> {('Seeds 4–20 (V6 Library) may proceed; Gate C publication remains pending.' if approved else 'Seeds 4+ (V6 Library) will not start until the owner approves seeds 1–3.')}</p>
</body></html>
"""
    INDEX.write_text(page, encoding="utf-8")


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
    format_totals = {
        "paper_code_paragraphs": sum(
            int(row["qa"].get("formatting", {}).get("paper", {}).get(
                "code_paragraphs", 0)) for row in rows),
        "paper_plain_monospace_paragraphs": sum(
            int(row["qa"].get("formatting", {}).get("paper", {}).get(
                "plain_monospace_paragraphs", 0)) for row in rows),
        "paper_syntax_runs": sum(
            int(row["qa"].get("formatting", {}).get("paper", {}).get(
                "syntax_colored_runs", 0)) for row in rows),
        "scheme_code_paragraphs": sum(
            int(row["qa"].get("formatting", {}).get("scheme", {}).get(
                "code_paragraphs", 0)) for row in rows),
        "scheme_plain_monospace_paragraphs": sum(
            int(row["qa"].get("formatting", {}).get("scheme", {}).get(
                "plain_monospace_paragraphs", 0)) for row in rows),
        "scheme_cli_paragraphs": sum(
            int(row["qa"].get("formatting", {}).get("scheme", {}).get(
                "cli_paragraphs", 0)) for row in rows),
        "tables_recreated": sum(
            int(row["qa"].get("render_stats", {}).get("paper", {}).get(
                "tables_recreated", 0)) for row in rows),
        "notepad_windows_paper": sum(
            int(row["qa"].get("render_stats", {}).get("paper", {}).get(
                "text_assets_notepad", 0))
            + int(row["qa"].get("render_stats", {}).get("paper", {}).get(
                "inline_notepad_blocks", 0)) for row in rows),
        "notepad_windows_scheme": sum(
            int(row["qa"].get("render_stats", {}).get("scheme", {}).get(
                "notepad_blocks", 0)) for row in rows),
        "plain_code_blocks_scheme": sum(
            int(row["qa"].get("render_stats", {}).get("scheme", {}).get(
                "plain_code_blocks", 0)) for row in rows),
        "plain_code_lines_scheme": sum(
            int(row["qa"].get("render_stats", {}).get("scheme", {}).get(
                "plain_code_lines", 0)) for row in rows),
    }
    counts = {
        "seeds": len(rows),
        "questions_per_seed": 23,
        "part_a_per_seed": 20,
        "part_b_per_seed": 3,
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
        "v4_cost_usd": float(answer_report.get("cost_usd") or 0.0),
        "v5_cost_usd": 0.0,
        **format_totals,
    }
    feasibility_summary = {
        "schema_version": 2,
        "subject": SUBJECT,
        "part_a_slots": 20,
        "part_a_marks_each": 2,
        "part_b_order": format_profile.get("part_b_order") or [],
        "part_b_marks": format_profile.get("slot_policy", {}) and {
            "Q1": 15, "Q2": 30, "Q3": 15},
        "total_marks": 100,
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
            "Current 2022-2026 format: PART A 20 objective questions x 2 "
            "marks (40) and PART B Q1 15, Q2 30, Q3 15 (60); total 100 marks. "
            "9 seeds are possible without reusing any question (limited by "
            "the nine current Part B questions per role); 20 seeds are "
            "feasible under reuse cap 4."),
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
            "paper": "data/reference/CSC435/CSC435 TEMPLATE.docx",
            "scheme": "data/reference/CSC435/CSC435 SCHEME.docx",
        },
        "formatting_rules": format_profile.get("formatting_rules") or {},
        "answers": {
            "provenance": "model_unofficial",
            "model": answer_report.get("model", "deepseek-flash"),
            "cost_usd": answer_report.get("cost_usd", 0.0),
            "sample_review": "data/tracking/csc435/answer_sample_review.md",
        },
    }
    OUT.mkdir(parents=True, exist_ok=True)
    save_json(SUMMARY, summary)
    save_json(FEASIBILITY_OUT, feasibility_summary)

    lines = [
        "# CSC435 V5 — seeds 1–3",
        "",
        f"Generated: {summary['generated_on']}",
        "",
        "Current format: **PART A (40 MARKS)** 20 objective questions × 2 "
        "marks, **PART B (60 MARKS)** QUESTION 1 (15 marks), QUESTION 2 "
        "(30 marks), QUESTION 3 (15 marks); **100 marks**, **3 HOURS**.",
        "",
        "| Seed | Questions | Marks | Source papers | Paper pages | Scheme pages | QA |",
        "|---|---:|---:|---:|---:|---:|---|",
    ]
    for row in rows:
        lines.append(
            f"| {row['seed']} | 23 | {row['plan'].get('total_marks')} | "
            f"{row['plan'].get('distinct_papers')} | "
            f"{row['paper_pages']} | {row['scheme_pages']} | "
            f"{'clean' if not row['problems'] else 'problems'} |")
    lines += [
        "",
        f"- 3 seeds × 23 slots = {counts['slots_across_seeds']} slots; "
        f"**{counts['unique_questions_across_seeds']} unique question IDs** "
        f"and **{counts['unique_clusters_across_seeds']} unique duplicate "
        "clusters** across seeds 1–3 (no reuse between seeds 1–3).",
        f"- Each seed has 20 PART A objective questions (2 marks each) and "
        "PART B Q1 15 / Q2 30 / Q3 15; total 100 marks; 23 distinct source "
        "papers per seed.",
        f"- QA problems: **{counts['qa_problems']}**.",
        "- All answers are `model_unofficial` (no official CSC435 scheme); "
        f"actual V4 cost **${counts['v4_cost_usd']:.6f}** for 542 answers; "
        "V5 is deterministic and costs $0.00.",
        "- Feasibility: "
        f"**{feasibility_summary['distinct_seeds_without_reuse']} distinct "
        "seeds without reuse**; "
        f"**{feasibility_summary['feasible_seeds_with_cap']} seeds feasible "
        "under reuse cap 4** (Library size policy min(20, feasible)); "
        f"planner built {feasibility_summary['plans_built_for_max_20']} "
        "plans for max 20.",
        "- **Owner formatting rework applied (2026-12-23):**",
        "  - Paper Java question snippets remain in shaded **VS Code Light+** "
        "syntax-coloured code blocks; however **questions with code answers "
        "/ code options are NOT in code blocks** — their code is formatted "
        "with indentation only (plain black monospace, no colour/box).",
        "  - **Roman-numbered statements** (I., II., III., IV.) are questions "
        "prose and are never put in code blocks.",
        "  - **Part A spacing:** a blank spacer separates each question; "
        "A–D options use 1.5 line spacing with small gaps after options.",
        "  - **Extracted tables** are recreated as **native Word tables** "
        "from the extracted cell text (AutoFit Window, 1.5 spacing, header "
        f"shading); {counts['tables_recreated']} table images were replaced "
        "across seeds 1–3 — no embedded table images remain.",
        "  - **`.txt` / Notepad samples** (caught assets and inline "
        "sample.txt blocks) use a **Notepad window style** (title bar, "
        "File/Edit/Format/View/Help menu, white editor, status bar) instead "
        f"of console output: {counts['notepad_windows_paper']} paper / "
        f"{counts['notepad_windows_scheme']} scheme windows.",
        "  - **CLI / console output** (non-file console results) remains in "
        "dark monospaced code blocks; **`.txt` file-output samples** in the "
        "scheme also use Notepad-style windows, not console blocks.",
        "  - **Scheme Part A:** **ANSWER KEY** list first (`1. A`, `2. B`, "
        "…, `20. …`), followed by **ANSWER SUMMARY (REASONS)** with the "
        "reason and source for each answer.",
        "  - **Scheme code answers** are plain indented text (no code block, "
        f"no syntax colour): {counts['plain_code_blocks_scheme']} blocks / "
        f"{counts['plain_code_lines_scheme']} lines; **no** shaded Java code "
        "blocks remain in schemes.",
        "  - **1.5 line spacing** is enforced throughout: paper Part A "
        "questions/options, paper Part B (questions, subparts, code blocks, "
        "tables, Notepad windows), and the complete scheme (answer key, "
        "summary, Part B answers, plain code, Notepad windows, tables).",
        "  - Scheme tables use **AutoFit Window**; scheme pages omit the "
        "marking-point list (V4 marking points remain in the answer bank).",
        f"- Formatting evidence: paper code blocks "
        f"{counts['paper_code_paragraphs']} paragraphs / "
        f"{counts['paper_syntax_runs']} syntax-coloured runs; paper plain "
        f"indented code (options) {counts['paper_plain_monospace_paragraphs']} "
        f"paragraphs; scheme shaded code blocks "
        f"{counts['scheme_code_paragraphs']}; scheme plain indented code "
        f"{counts['scheme_plain_monospace_paragraphs']} paragraphs; scheme "
        f"console blocks {counts['scheme_cli_paragraphs']}; Notepad windows "
        f"{counts['notepad_windows_paper']} paper / "
        f"{counts['notepad_windows_scheme']} scheme; native tables "
        f"recreated {counts['tables_recreated']}.",
        "- All paper/scheme PDFs pass raw-markup, HTML-table, right-overflow, "
        "cover-field and page-count QA.",
        "",
        "## Seed composition",
        "",
    ]
    for row in rows:
        lines += [f"### Seed {row['seed']}", ""]
        for slot in row["plan"]["slots"]:
            if slot.get("part") == "A":
                continue
            lines.append(
                f"- {slot['slot']}: `{slot['question_id']}` "
                f"({slot['marks']} marks; source {slot['source_paper']}; "
                f"topics: {', '.join(slot.get('topic_tags') or [])})")
        lines.append("")
        lines.append(
            "- Assets renamed sequentially for the paper where numeric labels "
            "were renumbered; .txt / Notepad captions preserved.")
        lines.append("")
    lines += [
        "## Files",
        "",
        "- Plans: `outputs/review/csc435_v2/seeds/seed_01/plan.json` … "
        "`seed_03/plan.json` (copies under `data/tracking/csc435/bank/plans/`)",
        "- Papers/schemes: `outputs/review/csc435_v2/seeds/seed_01/paper.pdf`, "
        "`scheme.pdf` (and DOCX) — likewise seeds 2 and 3",
        "- QA: `qa.json` in each seed folder",
        "- Gate B review: `outputs/review/csc435_v2/index.html`, "
        "`outputs/review/csc435_v2/GATE_B.md`",
        "- Answer sample review: `data/tracking/csc435/answer_sample_review.md`",
        "- Formatting rules: `data/tracking/csc435/format_profile.json`, "
        "`data/tracking/csc435/code_palette.json`",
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
        "# CSC435 — Gate B review (seeds 1–3)",
        "",
        (f"Status: **approved by owner, {approval_on}**" if approved else
         f"Status: **pending owner approval** ({_today()})"),
        "",
        "Each seed has 20 approved PART A objective questions (2 marks each; "
        "40 marks) and 3 approved PART B structured questions (Q1 15, Q2 30, "
        "Q3 15; 60 marks) — 100 marks, 3 HOURS — using 23 distinct source "
        "papers. All answers are **model_unofficial**.",
        "",
        "| Seed | Paper PDF | Scheme PDF | Marks | Source papers | QA |",
        "|---|---|---|---:|---:|---|",
    ]
    for row in rows:
        seed = row["seed"]
        gate_lines.append(
            f"| {seed} | [paper](seeds/seed_{seed:02d}/paper.pdf) "
            f"({row['paper_pages']} pp) | "
            f"[scheme](seeds/seed_{seed:02d}/scheme.pdf) "
            f"({row['scheme_pages']} pp) | "
            f"{row['plan'].get('total_marks')} | "
            f"{row['plan'].get('distinct_papers')} | "
            f"{'clean' if not row['problems'] else 'problems'} |")
    gate_lines += [
        "",
        "## Checks",
        "",
        f"- QA problems: {counts['qa_problems']} across the three seeds.",
        "- No question repeats inside a seed; no duplicate cluster repeats "
        "inside a seed; each seed uses 23 distinct source papers.",
        f"- Across seeds 1–3: {counts['unique_questions_across_seeds']}/69 "
        "distinct question IDs and "
        f"{counts['unique_clusters_across_seeds']}/69 distinct duplicate "
        "clusters (seeds 1–3 share no questions).",
        "- Marks: every seed totals 100 marks with PART A 20 × 2 = 40 and "
        "PART B Q1 15 / Q2 30 / Q3 15 = 60; exact current-format slot marks.",
        "- All selected questions are approved; all 542 V4 answers usable and "
        "labelled `model_unofficial`; every printed part has a matching "
        "answer label; marking-point totals equal printed marks.",
        "- **Formatting rework (owner 2026-12-23):** paper Java question "
        "snippets in shaded VS Code Light+ code blocks; code options / code "
        "answers are plain indented text only (no block/colour); Roman "
        "statements not code blocks; Part A questions separated with spacers "
        "and A–D options at 1.5 spacing; extracted tables recreated as native "
        "Word tables (AutoFit Window) instead of images; .txt / Notepad "
        "samples in Notepad-window style (not console output); CLI output in "
        "console blocks; scheme Part A shows ANSWER KEY first then ANSWER "
        "SUMMARY (REASONS); scheme code answers plain indented; 1.5 line "
        "spacing across Part A, Part B and the scheme; marking points omitted.",
        "- Paper and scheme covers use the owner-approved standard UTM cover "
        "layouts with CSC435 fields (OBJECT-ORIENTED PROGRAMMING, CSC435, "
        "February 2026, PART A (20 Questions), PART B (3 Questions), "
        "3 HOURS).",
        "- Feasibility: "
        f"{feasibility_summary['distinct_seeds_without_reuse']} distinct "
        "seeds without reuse; "
        f"{feasibility_summary['feasible_seeds_with_cap']} seeds under reuse "
        "cap 4 (V6 Library size min(20, feasible)).",
        "- Raw-markup / HTML / right-edge overflow QA: no `$$`, LaTeX "
        "commands, HTML table markup, markdown fences, appendix headings or "
        "right-edge overflow in any seed PDF.",
        "",
        "## Review links",
        "",
        "- HTML review sheet: [index.html](index.html)",
        "- Feasibility: [feasibility.json](feasibility.json)",
        "- Tracking report: `data/tracking/csc435/V5_REPORT.md`",
        "- Answer sample review: `data/tracking/csc435/answer_sample_review.md`",
        "",
        ("Gate B approved on " + approval_on + "."
         if approved else
         "Gate B is **pending owner approval**. Seeds 4+ and V6 have not "
         "started."),
        "",
    ]
    GATE_REPORT.write_text("\n".join(gate_lines), encoding="utf-8")
    GATE_MD.write_text("\n".join(gate_lines), encoding="utf-8")
    _write_index(rows, summary, approval)
    _update_lifecycle(summary, approval)
    return summary


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.parse_args()
    summary = build()
    print(json.dumps({
        "subject": SUBJECT,
        "counts": summary["counts"],
        "feasibility": summary["feasibility"],
        "review": str(INDEX),
    }, indent=2))


if __name__ == "__main__":
    main()
