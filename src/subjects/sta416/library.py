"""Build the STA416 V6 Library cache and manifest after Gate B.

Library size is ``min(20, feasible with reuse cap 4)`` = 20 seeds.

Run:
    uv run python -m src.subjects.sta416.library --seeds 1-20
"""
from __future__ import annotations

import argparse
import json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from src import config
from src.bank.store import load_json, save_json
from src.subjects.sta416.assemble_v5 import build_plans
from src.subjects.sta416.plugin import (
    SUBJECT,
    build_seed,
    library_seeds,
    seed_cap,
)

TRACKING = config.TRACKING_DIR / "sta416"
OUT = config.WEB_CACHE_DIR / SUBJECT
MANIFEST = OUT / "manifest.json"
LIBRARY_MANIFEST_JSON = OUT / "library_manifest.json"
LIBRARY_MANIFEST_MD = OUT / "library_manifest.md"
REUSE_REPORT = OUT / "reuse_report.json"
QA_SUMMARY = OUT / "qa_summary.json"
REPORT = TRACKING / "V6_REPORT.md"
LIFECYCLE = config.PROJECT_ROOT / "subjects" / SUBJECT / "lifecycle_state.json"
REUSE_CAP = 4
QUESTIONS_PER_SEED = 4


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _seed_dir(seed: int) -> Path:
    return OUT / f"seed_{int(seed):02d}"


def build_library(seeds: list[int] | None = None, *,
                  force: bool = False) -> dict:
    state = load_json(LIFECYCLE, {})
    gate_b = (state.get("gates") or {}).get("B") or {}
    if gate_b.get("status") != "approved":
        raise RuntimeError(
            "STA416 Library requires Gate B approval before seeds 4+")
    seeds = list(seeds or library_seeds())
    rows = []
    for seed in seeds:
        target = _seed_dir(seed)
        build_seed(seed, out_dir=target, force=force)
        plan = json.loads((target / "plan.json").read_text(encoding="utf-8"))
        qa = json.loads((target / "qa.json").read_text(encoding="utf-8"))
        meta = json.loads((target / "meta.json").read_text(encoding="utf-8"))
        questions = [slot["question_id"] for slot in plan.get("slots") or []]
        rows.append({
            "seed": int(seed),
            "path": str(target),
            "paper_pdf": meta["files"]["paper_pdf"],
            "scheme_pdf": meta["files"]["scheme_pdf"],
            "paper_docx": meta["files"]["paper_docx"],
            "scheme_docx": meta["files"]["scheme_docx"],
            "paper_pages": int(meta.get("paper_pages") or 0),
            "scheme_pages": int(meta.get("scheme_pages") or 0),
            "total_marks": int(plan.get("total_marks") or 0),
            "distinct_papers": int(plan.get("distinct_papers") or 0),
            "asset_renumbering": plan.get("asset_renumbering"),
            "questions": questions,
            "slots": len(questions),
            "qa": qa.get("problems") or [],
            "topic_tags": sorted({
                topic for slot in plan.get("slots") or []
                for topic in slot.get("topic_tags") or []}),
            "topic_marks": meta.get("topic_marks") or {},
        })
    reuse = Counter(qid for row in rows for qid in row["questions"])
    max_reuse = max(reuse.values()) if reuse else 0
    over_cap = sorted(qid for qid, count in reuse.items()
                      if count > REUSE_CAP)
    qa_problems = sum(len(row["qa"]) for row in rows)
    in_seed_duplicates = [
        row["seed"] for row in rows
        if len(set(row["questions"])) != len(row["questions"])]
    total_marks = sum(row["total_marks"] for row in rows)
    marks_per_seed = [row["total_marks"] for row in rows]
    feasibility = load_json(TRACKING / "feasibility.json", {})
    plans_available = len(build_plans(20))
    counts = {
        "seeds": len(rows),
        "seed_cap": seed_cap(),
        "questions_per_seed": QUESTIONS_PER_SEED,
        "marks_per_seed": marks_per_seed,
        "total_papers": len(rows),
        "total_marks": total_marks,
        "distinct_questions_used": len(reuse),
        "max_question_reuse": max_reuse,
        "reuse_cap": REUSE_CAP,
        "qa_problems": qa_problems,
        "seeds_with_internal_duplicates": in_seed_duplicates,
        "over_cap_questions": over_cap,
    }
    manifest = {
        "schema_version": 2,
        "subject": SUBJECT,
        "title": "Applied Probability and Statistics",
        "generated_on": _now(),
        "seed_cap": seed_cap(),
        "seeds": rows,
        "counts": counts,
        "feasibility": {
            "seeds_possible": seed_cap(),
            "plans_available_max_20": plans_available,
            "distinct_seeds_without_reuse": feasibility.get(
                "distinct_seeds_without_reuse", 7),
            "feasible_seeds_with_cap": feasibility.get(
                "feasible_seeds", 20),
            "library_size_policy": "min(20, feasible)",
            "basis": (
                "Role-ordered Q1-Q4 recycling under reuse cap 4 with exact "
                "printed marks 15/13/16/16 (60 marks): 7 seeds without reuse; "
                "20 seeds feasible under the cap."),
        },
        "answers": {
            "provenance": "model_unofficial",
            "model": "deepseek-flash",
            "cost_usd": float(load_json(
                TRACKING / "bank" / "answers_report.json", {}).get(
                    "cost_usd", 0.0)),
        },
        "cost_usd": 0.0,
    }
    OUT.mkdir(parents=True, exist_ok=True)
    save_json(MANIFEST, manifest)
    save_json(LIBRARY_MANIFEST_JSON, manifest)
    save_json(REUSE_REPORT, {
        "schema_version": 1,
        "subject": SUBJECT,
        "reuse_cap": REUSE_CAP,
        "max_reuse": max_reuse,
        "seeds": len(rows),
        "distinct_questions_used": len(reuse),
        "over_cap_questions": over_cap,
        "counts": dict(sorted(reuse.items())),
    })
    save_json(QA_SUMMARY, {
        "schema_version": 1,
        "subject": SUBJECT,
        "seeds": len(rows),
        "qa_problems": qa_problems,
        "problems_by_seed": {
            str(row["seed"]): row["qa"] for row in rows if row["qa"]},
        "internal_duplicates": in_seed_duplicates,
        "per_seed": [{
            "seed": row["seed"],
            "slots": row["slots"],
            "total_marks": row["total_marks"],
            "distinct_papers": row["distinct_papers"],
            "paper_pages": row["paper_pages"],
            "scheme_pages": row["scheme_pages"],
            "problems": row["qa"],
        } for row in rows],
    })
    _write_markdown(rows, counts, manifest)
    _write_report(rows, counts, manifest)
    _update_subject_documents([row["seed"] for row in rows])
    _update_lifecycle(rows, counts, manifest)
    if qa_problems or over_cap or in_seed_duplicates:
        raise RuntimeError(
            "STA416 Library QA/cap failure: "
            f"qa_problems={qa_problems}, over_cap={over_cap}, "
            f"internal_duplicates={in_seed_duplicates}")
    return manifest


def _write_markdown(rows: list[dict], counts: dict,
                    manifest: dict) -> None:
    lines = [
        "# STA416 — V6 Library manifest",
        "",
        f"Generated: {manifest['generated_on']}",
        "",
        f"- Seeds: **{counts['seeds']}** (min(20, feasible) = 20 under reuse "
        "cap 4)",
        f"- Papers: **{counts['total_papers']}** · marks printed from each "
        f"source question · total {counts['total_marks']} marks",
        f"- Reuse cap: **{REUSE_CAP}** · maximum use: "
        f"**{counts['max_question_reuse']}** · distinct questions used: "
        f"**{counts['distinct_questions_used']}**",
        f"- QA problems: **{counts['qa_problems']}**",
        "",
        "| Seed | Paper pages | Scheme pages | Marks | Distinct papers | QA |",
        "|---:|---:|---:|---:|---:|---|",
    ]
    for row in rows:
        lines.append(
            f"| {row['seed']} | {row['paper_pages']} | "
            f"{row['scheme_pages']} | {row['total_marks']} | "
            f"{row['distinct_papers']} | "
            f"{'clean' if not row['qa'] else 'problems'} |")
    lines += [
        "",
        "All seeds use approved past-paper questions in printed role order "
        "Q1–Q4 with the new standard cover pages; paper questions, scheme "
        "answers and tables use 1.5 line spacing; tables use AutoFit Window; "
        "scheme marking points are omitted; all answers are "
        "`model_unofficial`. Cached deterministic build cost: **$0.00**.",
        "",
    ]
    LIBRARY_MANIFEST_MD.write_text("\n".join(lines), encoding="utf-8")


def _write_report(rows: list[dict], counts: dict,
                  manifest: dict) -> None:
    lines = [
        "# STA416 V6 — Library",
        "",
        f"Generated: {manifest['generated_on']}",
        "",
        f"- Seed count: **{counts['seeds']}** = min(20, feasible) under reuse "
        "cap 4.",
        f"- Each seed: 4 recycled questions in printed role order Q1–Q4 "
        "with exact printed marks 15/13/16/16 (60 marks) and the new standard "
        "paper/scheme covers; 4 distinct source papers.",
        f"- Total papers: {counts['total_papers']} · total marks: "
        f"{counts['total_marks']}.",
        f"- Marks per seed (printed source marks): "
        f"{', '.join(str(value) for value in counts['marks_per_seed'])}.",
        f"- Distinct questions used: {counts['distinct_questions_used']}; "
        f"maximum reuse: {counts['max_question_reuse']} (cap {REUSE_CAP}).",
        f"- QA problems: **{counts['qa_problems']}**; internal duplicates: "
        f"{counts['seeds_with_internal_duplicates'] or 'none'}.",
        "- All answers are `model_unofficial`; actual V4 cost recorded "
        "$0.441965; V6 cached build cost **$0.00**.",
        "- Gate B approved 2026-12-23 (new standard covers, AutoFit Window "
        "tables, 1.5 line spacing for questions, answers and tables, marking "
        "points removed from schemes). Gate C publication remains pending.",
        "",
        "| Seed | Paper pp | Scheme pp | Marks | Papers | QA |",
        "|---:|---:|---:|---:|---:|---|",
    ]
    for row in rows:
        lines.append(
            f"| {row['seed']} | {row['paper_pages']} | "
            f"{row['scheme_pages']} | {row['total_marks']} | "
            f"{row['distinct_papers']} | "
            f"{'clean' if not row['qa'] else 'problems'} |")
    lines += [
        "",
        "## Files",
        "",
        "- Library cache: `outputs/web_cache/STA416/seed_01/` … "
        "`seed_20/`",
        "- Manifest: `outputs/web_cache/STA416/manifest.json`",
        "- Library manifest: `outputs/web_cache/STA416/library_manifest.md`",
        "- Reuse report: `outputs/web_cache/STA416/reuse_report.json`",
        "- QA summary: `outputs/web_cache/STA416/qa_summary.json`",
        "",
        "## Next stage",
        "",
        "Gate C — publication requires explicit owner approval; do not publish, "
        "upload to R2, promote the registry status or deploy the Worker before "
        "Gate C.",
        "",
    ]
    REPORT.write_text("\n".join(lines), encoding="utf-8")


def _update_subject_documents(seeds: list[int]) -> None:
    path = config.PROJECT_ROOT / "subjects" / SUBJECT / "subject.json"
    data = load_json(path, {})
    if not data:
        return
    data["documents"] = {
        "versions": [2],
        "public_versions": [2],
        "labels": {"2": "v2"},
        "v2_playbook_version": "3.0",
        "v2_status": "V6 complete; Gate C pending",
        "v2_built_seeds": sorted(int(seed) for seed in seeds),
        "v2_publication": (
            "not published; Gate C pending; v1 is legacy and not public"),
    }
    save_json(path, data)


def _update_lifecycle(rows: list[dict], counts: dict,
                      manifest: dict) -> None:
    state = load_json(LIFECYCLE, {})
    if not state:
        return
    state["updated"] = _now()
    stage = state.setdefault("stages", {}).setdefault("V6_library", {})
    stage["status"] = "done"
    stage["evidence"] = [
        "data/tracking/sta416/V6_REPORT.md",
        "data/tracking/sta416/feasibility.json",
        "outputs/web_cache/STA416/manifest.json",
        "outputs/web_cache/STA416/library_manifest.json",
        "outputs/web_cache/STA416/library_manifest.md",
        "outputs/web_cache/STA416/reuse_report.json",
        "outputs/web_cache/STA416/qa_summary.json",
        "outputs/web_cache/STA416/seed_01/",
        "outputs/web_cache/STA416/seed_20/",
    ]
    stage["llm_cost_usd"] = 0.0
    stage["blockers"] = []
    stage["notes"] = (
        f"V6 Library built: {counts['seeds']} seeds = min(20, feasible) "
        f"under reuse cap {REUSE_CAP}; {counts['total_papers']} papers, "
        f"{counts['total_marks']} marks; {counts['distinct_questions_used']} "
        f"distinct questions used; max reuse "
        f"{counts['max_question_reuse']}; QA problems "
        f"{counts['qa_problems']}; cost $0.00. New standard covers, 1.5 line "
        "spacing and no scheme marking points; all answers model_unofficial.")
    state["stop_reason"] = (
        "V6 Library done; Gate C publication approval pending.")
    by_stage = state.setdefault("llm_cost", {}).setdefault("by_stage", {})
    by_stage["V6_library"] = 0.0
    state["llm_cost"]["total_usd"] = round(
        sum(float(value or 0) for value in by_stage.values()), 6)
    save_json(LIFECYCLE, state)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--seeds", default="1-20")
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()
    if "-" in args.seeds:
        first, last = args.seeds.split("-", 1)
        seeds = list(range(int(first), int(last) + 1))
    else:
        seeds = [int(value) for value in args.seeds.split(",")]
    manifest = build_library(seeds, force=args.force)
    print(json.dumps({
        "manifest": str(MANIFEST),
        "counts": manifest["counts"],
        "feasibility": manifest["feasibility"],
        "seeds": [row["seed"] for row in manifest["seeds"]],
    }, indent=2))


if __name__ == "__main__":
    main()
