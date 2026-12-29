"""Build the CSC583 V6 Library cache and manifest after Gate B.

Library size is ``min(20, feasible with reuse cap 4)`` = 20 seeds.  Each seed
carries 15 PART A objective questions x 2 marks (30) and four PART B
structured questions from four distinct current-format source papers whose
printed marks sum exactly to 70 marks (70), total 100 marks, 3 HOURS, across
8 distinct source papers.

Run:
    uv run python -m src.subjects.csc583.library --seeds 1-20 --force
"""
from __future__ import annotations

import argparse
import json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from src import config
from src.bank.store import load_json, save_json
from src.subjects.csc583.assemble_v5 import build_plans
from src.subjects.csc583.plugin import (
    SUBJECT,
    build_seed,
    library_seeds,
    seed_cap,
)

TRACKING = config.TRACKING_DIR / "csc583"
OUT = config.WEB_CACHE_DIR / SUBJECT
MANIFEST = OUT / "manifest.json"
LIBRARY_MANIFEST_JSON = OUT / "library_manifest.json"
LIBRARY_MANIFEST_MD = OUT / "library_manifest.md"
REUSE_REPORT = OUT / "reuse_report.json"
QA_SUMMARY = OUT / "qa_summary.json"
REPORT = TRACKING / "V6_REPORT.md"
LIFECYCLE = config.PROJECT_ROOT / "subjects" / SUBJECT / "lifecycle_state.json"
REUSE_CAP = 4
QUESTIONS_PER_SEED = 19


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
            "CSC583 Library requires Gate B approval before seeds 4+")
    seeds = list(seeds or library_seeds())
    rows = []
    for seed in seeds:
        target = _seed_dir(seed)
        build_seed(seed, out_dir=target, force=force)
        plan = json.loads((target / "plan.json").read_text(encoding="utf-8"))
        qa = json.loads((target / "qa.json").read_text(encoding="utf-8"))
        meta = json.loads((target / "meta.json").read_text(encoding="utf-8"))
        questions = [slot["question_id"] for slot in plan.get("slots") or []]
        clusters = [slot.get("duplicate_cluster") or question_id
                    for slot, question_id in zip(
                        plan.get("slots") or [], questions)]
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
            "asset_renumbering": "sequential",
            "questions": questions,
            "clusters": clusters,
            "slots": len(questions),
            "part_a_slots": sum(
                1 for slot in plan.get("slots") or []
                if slot.get("part") == "A"),
            "part_b_slots": sum(
                1 for slot in plan.get("slots") or []
                if slot.get("part") == "B"),
            "qa": qa.get("problems") or [],
            "code_blocks": qa.get("code_blocks", 0),
            "code_block_lines": qa.get("code_block_lines", 0),
            "code_syntax_runs": qa.get("code_syntax_runs", 0),
            "formatting": meta.get("formatting") or {},
            "topic_tags": sorted({
                topic for slot in plan.get("slots") or []
                for topic in slot.get("topic_tags") or []}),
            "topic_marks": meta.get("topic_marks") or {},
        })
    reuse = Counter(qid for row in rows for qid in row["questions"])
    cluster_reuse = Counter(
        cluster for row in rows for cluster in row["clusters"])
    max_reuse = max(reuse.values()) if reuse else 0
    max_cluster_reuse = max(cluster_reuse.values()) if cluster_reuse else 0
    over_cap = sorted(qid for qid, count in reuse.items()
                      if count > REUSE_CAP)
    over_cap_clusters = sorted(cluster for cluster, count in cluster_reuse.items()
                               if count > REUSE_CAP)
    qa_problems = sum(len(row["qa"]) for row in rows)
    in_seed_duplicates = [
        row["seed"] for row in rows
        if len(set(row["questions"])) != len(row["questions"])
        or len(set(row["clusters"])) != len(row["clusters"])]
    total_marks = sum(row["total_marks"] for row in rows)
    marks_per_seed = [row["total_marks"] for row in rows]
    feasibility = load_json(TRACKING / "feasibility.json", {})
    plans_available = len(build_plans(20))
    counts = {
        "seeds": len(rows),
        "seed_cap": seed_cap(),
        "questions_per_seed": QUESTIONS_PER_SEED,
        "part_a_per_seed": 15,
        "part_b_per_seed": 4,
        "marks_per_seed": marks_per_seed,
        "total_papers": len(rows),
        "total_marks": total_marks,
        "distinct_questions_used": len(reuse),
        "distinct_clusters_used": len(cluster_reuse),
        "max_question_reuse": max_reuse,
        "max_cluster_reuse": max_cluster_reuse,
        "reuse_cap": REUSE_CAP,
        "qa_problems": qa_problems,
        "seeds_with_internal_duplicates": in_seed_duplicates,
        "over_cap_questions": over_cap,
        "over_cap_clusters": over_cap_clusters,
        "code_blocks": sum(row["code_blocks"] for row in rows),
        "code_block_lines": sum(row["code_block_lines"] for row in rows),
        "code_syntax_runs": sum(row["code_syntax_runs"] for row in rows),
    }
    manifest = {
        "schema_version": 2,
        "subject": SUBJECT,
        "title": "Artificial Intelligence Algorithms",
        "generated_on": _now(),
        "seed_cap": seed_cap(),
        "seeds": rows,
        "counts": counts,
        "feasibility": {
            "seeds_possible": seed_cap(),
            "plans_available_max_20": plans_available,
            "distinct_seeds_without_reuse": feasibility.get(
                "distinct_seeds_without_reuse", 6),
            "feasible_seeds_with_cap": feasibility.get(
                "feasible_seeds", 20),
            "library_size_policy": "min(20, feasible)",
            "basis": (
                "Current 2023-2026 format: PART A 15 objective questions x 2 "
                "marks (30) and PART B 4 structured questions from four "
                "distinct current-format papers whose printed marks sum "
                "exactly to 70 (70); total 100 marks, 3 HOURS, 8 distinct "
                "source papers per seed. Six seeds possible without reuse; "
                "20 seeds feasible under reuse cap 4."),
        },
        "answers": {
            "provenance": "model_unofficial",
            "model": "deepseek-flash",
            "cost_usd": float(load_json(
                TRACKING / "bank" / "answers_report.json", {}).get(
                    "cost_usd", 0.0)),
            "notes_grounding_mode_counts": {
                "notes": 193,
                "notes_fallback": 74,
            },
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
        "max_cluster_reuse": max_cluster_reuse,
        "seeds": len(rows),
        "distinct_questions_used": len(reuse),
        "distinct_clusters_used": len(cluster_reuse),
        "over_cap_questions": over_cap,
        "over_cap_clusters": over_cap_clusters,
        "counts": dict(sorted(reuse.items())),
        "cluster_counts": dict(sorted(cluster_reuse.items())),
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
            "part_a_slots": row["part_a_slots"],
            "part_b_slots": row["part_b_slots"],
            "total_marks": row["total_marks"],
            "distinct_papers": row["distinct_papers"],
            "paper_pages": row["paper_pages"],
            "scheme_pages": row["scheme_pages"],
            "code_blocks": row["code_blocks"],
            "code_block_lines": row["code_block_lines"],
            "code_syntax_runs": row["code_syntax_runs"],
            "problems": row["qa"],
        } for row in rows],
    })
    _write_markdown(rows, counts, manifest)
    _write_report(rows, counts, manifest)
    _update_subject_documents([row["seed"] for row in rows])
    _update_lifecycle(rows, counts, manifest)
    if qa_problems or over_cap or over_cap_clusters or in_seed_duplicates:
        raise RuntimeError(
            "CSC583 Library QA/cap failure: "
            f"qa_problems={qa_problems}, over_cap={over_cap}, "
            f"over_cap_clusters={over_cap_clusters}, "
            f"internal_duplicates={in_seed_duplicates}")
    return manifest


def _write_markdown(rows: list[dict], counts: dict,
                    manifest: dict) -> None:
    lines = [
        "# CSC583 — V6 Library manifest",
        "",
        f"Generated: {manifest['generated_on']}",
        "",
        "- Seeds: **20** (min(20, feasible) = 20 under reuse cap 4)",
        "- Each seed: **PART A** 15 objective questions × 2 marks (30) + "
        "**PART B** 4 structured questions from four distinct current-format "
        "papers whose printed marks sum exactly to 70 (70) = **100 marks**, "
        "**3 HOURS**, 8 distinct source papers",
        f"- Papers: **{counts['total_papers']}** · total marks: "
        f"**{counts['total_marks']}**",
        f"- Reuse cap: **{REUSE_CAP}** · maximum use: "
        f"**{counts['max_question_reuse']}** · distinct questions used: "
        f"**{counts['distinct_questions_used']}** · distinct clusters used: "
        f"**{counts['distinct_clusters_used']}**",
        f"- QA problems: **{counts['qa_problems']}**",
        f"- Formatted code blocks: **{counts['code_blocks']}** "
        f"({counts['code_block_lines']} lines, "
        f"{counts['code_syntax_runs']} syntax runs)",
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
        "All seeds use approved past-paper questions in the current 2023–2026 "
        "format with the new uniform HTML frontpage covers mirrored into DOCX "
        "(course meta 11.5pt, clean scheme notes). Paper code snippets are "
        "formatted in shaded syntax-coloured code blocks; scheme PART A shows "
        "a compact ANSWER KEY separated from ANSWER EXPLANATIONS; marking "
        "points are not rendered; every scheme item carries notes grounding "
        "citations or the owner-approved notes-fallback disclosure. All "
        "answers are `model_unofficial`. Cached deterministic build cost: "
        "**$0.00**.",
        "",
    ]
    LIBRARY_MANIFEST_MD.write_text("\n".join(lines), encoding="utf-8")


def _write_report(rows: list[dict], counts: dict,
                  manifest: dict) -> None:
    lines = [
        "# CSC583 V6 — Library",
        "",
        f"Generated: {manifest['generated_on']}",
        "",
        f"- Seed count: **{counts['seeds']}** = min(20, feasible) under reuse "
        "cap 4.",
        "- Each seed: **PART A** 15 objective questions × 2 marks (30) + "
        "**PART B** 4 structured questions from four distinct current-format "
        "papers whose printed marks sum exactly to 70 (70) = **100 marks**, "
        "**3 HOURS**, 8 distinct source papers.",
        f"- Total papers: {counts['total_papers']} · total marks: "
        f"{counts['total_marks']}.",
        f"- Marks per seed: "
        f"{', '.join(str(value) for value in counts['marks_per_seed'])}.",
        f"- Distinct questions used: {counts['distinct_questions_used']} "
        f"(clusters: {counts['distinct_clusters_used']}); maximum question "
        f"reuse: {counts['max_question_reuse']} (cap {REUSE_CAP}); maximum "
        f"cluster reuse: {counts['max_cluster_reuse']}.",
        f"- QA problems: **{counts['qa_problems']}**; internal duplicates: "
        f"{counts['seeds_with_internal_duplicates'] or 'none'}; over-cap "
        f"questions: {counts['over_cap_questions'] or 'none'}; over-cap "
        f"clusters: {counts['over_cap_clusters'] or 'none'}.",
        f"- Formatted paper code blocks across the Library: "
        f"{counts['code_blocks']} blocks / {counts['code_block_lines']} lines "
        f"/ {counts['code_syntax_runs']} syntax runs.",
        "- All answers are `model_unofficial`; actual V4 cost recorded "
        "$0.618938 (notes citations for 193 answers, owner-approved notes "
        "fallback for 74); V6 cached build cost **$0.00**.",
        "- Gate B approved 2026-12-26 after the owner review rework: new "
        "uniform HTML paper/scheme covers mirrored into DOCX (11.5pt course "
        "meta, clean scheme cover notes), formatted syntax-coloured paper code "
        "blocks, scheme PART A compact ANSWER KEY separated from ANSWER "
        "EXPLANATIONS, and marking points removed from schemes. Gate C "
        "publication remains pending.",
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
        "- Library cache: `outputs/web_cache/CSC583/seed_01/` … `seed_20/`",
        "- Manifest: `outputs/web_cache/CSC583/manifest.json`",
        "- Library manifest: `outputs/web_cache/CSC583/library_manifest.md`",
        "- Reuse report: `outputs/web_cache/CSC583/reuse_report.json`",
        "- QA summary: `outputs/web_cache/CSC583/qa_summary.json`",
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
        "data/tracking/csc583/V6_REPORT.md",
        "data/tracking/csc583/feasibility.json",
        "outputs/web_cache/CSC583/manifest.json",
        "outputs/web_cache/CSC583/library_manifest.json",
        "outputs/web_cache/CSC583/library_manifest.md",
        "outputs/web_cache/CSC583/reuse_report.json",
        "outputs/web_cache/CSC583/qa_summary.json",
        "outputs/web_cache/CSC583/seed_01/",
        "outputs/web_cache/CSC583/seed_20/",
    ]
    stage["llm_cost_usd"] = 0.0
    stage["blockers"] = []
    stage["notes"] = (
        f"V6 Library built: {counts['seeds']} seeds = min(20, feasible) "
        f"under reuse cap {REUSE_CAP}; {counts['total_papers']} papers, "
        f"{counts['total_marks']} marks; {counts['distinct_questions_used']} "
        f"distinct questions used; max reuse "
        f"{counts['max_question_reuse']}; QA problems "
        f"{counts['qa_problems']}; cost $0.00. Current 2023-2026 CSC583 "
        "format (PART A 15 x 2 marks; PART B 4 structured questions from four "
        "distinct papers summing exactly to 70); new uniform HTML covers, "
        "formatted code blocks, separate Part A ANSWER KEY / ANSWER "
        "EXPLANATIONS, no marking points, notes-grounded answers; all answers "
        "model_unofficial.")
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
