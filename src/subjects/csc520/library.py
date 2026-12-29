"""Build the CSC520 V6 Library cache and manifest after Gate B.

Library size is ``min(20, feasible with reuse cap 4)`` = 20 seeds.  Each seed
carries 10 structured questions from ten distinct current-format source papers
whose printed marks sum exactly to 100 marks; total 100 marks, 3 HOURS.

Run:
    uv run python -m src.subjects.csc520.library --seeds 1-20 --force
"""
from __future__ import annotations

import argparse
import json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from src import config
from src.bank.store import load_json, save_json
from src.subjects.csc520.assemble_v5 import build_plans
from src.subjects.csc520.plugin import (
    SUBJECT,
    build_seed,
    library_seeds,
    seed_cap,
)

TRACKING = config.TRACKING_DIR / "csc520"
OUT = config.WEB_CACHE_DIR / SUBJECT
MANIFEST = OUT / "manifest.json"
LIBRARY_MANIFEST_JSON = OUT / "library_manifest.json"
LIBRARY_MANIFEST_MD = OUT / "library_manifest.md"
REUSE_REPORT = OUT / "reuse_report.json"
QA_SUMMARY = OUT / "qa_summary.json"
REPORT = TRACKING / "V6_REPORT.md"
LIFECYCLE = config.PROJECT_ROOT / "subjects" / SUBJECT / "lifecycle_state.json"
REUSE_CAP = 4
QUESTIONS_PER_SEED = 10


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
            "CSC520 Library requires Gate B approval before seeds 4+")
    seeds = list(seeds or library_seeds())
    expected = min(20, seed_cap())
    if sorted(int(seed) for seed in seeds) != list(range(1, expected + 1)):
        raise RuntimeError(
            f"CSC520 Library requires seeds 1-{expected} "
            f"(min(20, feasible)); got {seeds}")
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
            "part_a_slots": 0,
            "part_b_slots": 0,
            "qa": qa.get("problems") or [],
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
    wrong_paper_counts = [
        row["seed"] for row in rows if row["distinct_papers"] != 10]
    wrong_marks = [
        row["seed"] for row in rows if row["total_marks"] != 100]
    total_marks = sum(row["total_marks"] for row in rows)
    marks_per_seed = [row["total_marks"] for row in rows]
    feasibility = load_json(TRACKING / "feasibility.json", {})
    plans_available = len(build_plans(20))
    answers_report = load_json(TRACKING / "bank" / "answers_report.json", {})
    counts = {
        "seeds": len(rows),
        "seed_cap": seed_cap(),
        "questions_per_seed": QUESTIONS_PER_SEED,
        "part_a_per_seed": 0,
        "part_b_per_seed": 0,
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
        "seeds_with_wrong_paper_count": wrong_paper_counts,
        "seeds_with_wrong_marks": wrong_marks,
        "over_cap_questions": over_cap,
        "over_cap_clusters": over_cap_clusters,
    }
    manifest = {
        "schema_version": 2,
        "subject": SUBJECT,
        "title": "Principles of Operating Systems",
        "generated_on": _now(),
        "seed_cap": seed_cap(),
        "seeds": rows,
        "counts": counts,
        "feasibility": {
            "seeds_possible": seed_cap(),
            "plans_available_max_20": plans_available,
            "distinct_seeds_without_reuse": feasibility.get(
                "distinct_seeds_without_reuse", 11),
            "feasible_seeds_with_cap": feasibility.get(
                "feasible_seeds", 20),
            "valid_combinations_sum_100": (
                feasibility.get("slot_roles", {}).get("Q", {}).get(
                    "valid_combinations_sum_100", 0)),
            "library_size_policy": "min(20, feasible)",
            "basis": (
                "Current 2014-2019 ten-question format: 10 structured "
                "questions from ten distinct current-format source papers "
                "whose printed marks sum exactly to 100 (7-14 per question, "
                "no tolerance); total 100 marks, 3 HOURS. Eleven seeds are "
                "possible without reuse; 20 seeds are feasible under reuse "
                "cap 4."),
        },
        "answers": {
            "provenance": "model_unofficial",
            "model": answers_report.get("model", "deepseek-flash"),
            "cost_usd": float(answers_report.get("cost_usd", 0.0)),
            "answer_form_counts": answers_report.get("answer_form_counts") or {},
            "diagram_questions": len(
                answers_report.get("diagram_questions") or []),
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
        "wrong_paper_counts": wrong_paper_counts,
        "wrong_marks": wrong_marks,
        "per_seed": [{
            "seed": row["seed"],
            "slots": row["slots"],
            "part_a_slots": row["part_a_slots"],
            "part_b_slots": row["part_b_slots"],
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
    if (qa_problems or over_cap or over_cap_clusters or in_seed_duplicates
            or wrong_paper_counts or wrong_marks):
        raise RuntimeError(
            "CSC520 Library QA/cap failure: "
            f"qa_problems={qa_problems}, over_cap={over_cap}, "
            f"over_cap_clusters={over_cap_clusters}, "
            f"internal_duplicates={in_seed_duplicates}, "
            f"wrong_paper_counts={wrong_paper_counts}, "
            f"wrong_marks={wrong_marks}")
    return manifest


def _write_markdown(rows: list[dict], counts: dict,
                    manifest: dict) -> None:
    lines = [
        "# CSC520 — V6 Library manifest",
        "",
        f"Generated: {manifest['generated_on']}",
        "",
        "- Seeds: **20** (min(20, feasible) = 20 under reuse cap 4)",
        "- Each seed: **10 structured questions** from ten distinct "
        "current-format source papers whose printed marks sum exactly to "
        "100 (7-14 per question) = **100 marks**, **3 HOURS**",
        f"- Papers: **{counts['total_papers']}** · total marks: "
        f"**{counts['total_marks']}**",
        f"- Reuse cap: **{REUSE_CAP}** · maximum use: "
        f"**{counts['max_question_reuse']}** · distinct questions used: "
        f"**{counts['distinct_questions_used']}** · distinct clusters used: "
        f"**{counts['distinct_clusters_used']}**",
        f"- QA problems: **{counts['qa_problems']}**",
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
        "All seeds use approved past-paper questions in the current "
        "2014-2019 ten-question format with the uniform HTML frontpage covers "
        "mirrored into DOCX (course meta 11.5pt), renumbered approved assets, "
        "and schemes whose answers are `model_unofficial` with LLM-chosen "
        "text, table or Mermaid diagram forms rendered to PNG. Cached "
        "deterministic build cost: **$0.00**.",
        "",
    ]
    LIBRARY_MANIFEST_MD.write_text("\n".join(lines), encoding="utf-8")


def _write_report(rows: list[dict], counts: dict,
                  manifest: dict) -> None:
    lines = [
        "# CSC520 V6 — Library",
        "",
        f"Generated: {manifest['generated_on']}",
        "",
        f"- Seed count: **{counts['seeds']}** = min(20, feasible) under reuse "
        "cap 4.",
        "- Each seed: **10 structured questions** from ten distinct "
        "current-format source papers whose printed marks sum exactly to 100 "
        "marks; **3 HOURS**.",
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
        "- All answers are `model_unofficial`; actual V4 cost recorded "
        "$0.403912; V6 cached build cost **$0.00**.",
        "- Gate B approved 2026-12-29. Gate C publication remains pending.",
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
        "- Library cache: `outputs/web_cache/CSC520/seed_01/` … `seed_20/`",
        "- Manifest: `outputs/web_cache/CSC520/manifest.json`",
        "- Library manifest: `outputs/web_cache/CSC520/library_manifest.md`",
        "- Reuse report: `outputs/web_cache/CSC520/reuse_report.json`",
        "- QA summary: `outputs/web_cache/CSC520/qa_summary.json`",
        "",
        "## Next stage",
        "",
        "Gate C — publication requires explicit owner approval; do not "
        "publish, upload to R2, promote the registry status or deploy the "
        "Worker before Gate C.",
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
        "data/tracking/csc520/V6_REPORT.md",
        "data/tracking/csc520/feasibility.json",
        "outputs/web_cache/CSC520/manifest.json",
        "outputs/web_cache/CSC520/library_manifest.json",
        "outputs/web_cache/CSC520/library_manifest.md",
        "outputs/web_cache/CSC520/reuse_report.json",
        "outputs/web_cache/CSC520/qa_summary.json",
        "outputs/web_cache/CSC520/seed_01/",
        "outputs/web_cache/CSC520/seed_20/",
    ]
    stage["llm_cost_usd"] = 0.0
    stage["blockers"] = []
    stage["notes"] = (
        f"V6 Library built: {counts['seeds']} seeds = min(20, feasible) "
        f"under reuse cap {REUSE_CAP}; {counts['total_papers']} papers, "
        f"{counts['total_marks']} marks; {counts['distinct_questions_used']} "
        f"distinct questions used; max reuse "
        f"{counts['max_question_reuse']}; QA problems "
        f"{counts['qa_problems']}; cost $0.00. Current 2014-2019 CSC520 "
        "format (10 structured questions from ten distinct papers summing "
        "exactly to 100; 3 HOURS); uniform HTML covers, renumbered approved "
        "assets, model_unofficial answers with LLM-chosen text/table/Mermaid "
        "diagram forms.")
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
