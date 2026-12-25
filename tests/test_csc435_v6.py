"""CSC435 V6 Library guards."""
from __future__ import annotations

import json
from pathlib import Path

from src.subjects.lifecycle import load_state

ROOT = Path(__file__).resolve().parents[1]
TRACKING = ROOT / "data" / "tracking" / "csc435"
WEB = ROOT / "outputs" / "web_cache" / "CSC435"


def test_csc435_v6_library():
    manifest_path = WEB / "manifest.json"
    assert manifest_path.is_file()
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    counts = manifest["counts"]
    assert manifest["subject"] == "CSC435"
    assert manifest["title"] == "Object-Oriented Programming"
    assert counts["seeds"] == 20
    assert counts["seed_cap"] == 20
    assert counts["questions_per_seed"] == 23
    assert counts["part_a_per_seed"] == 20
    assert counts["part_b_per_seed"] == 3
    assert counts["total_papers"] == 20
    assert counts["total_marks"] == 2000
    assert counts["marks_per_seed"] == [100] * 20
    assert counts["distinct_questions_used"] == 397
    assert counts["distinct_clusters_used"] == 396
    assert counts["max_question_reuse"] == 3
    assert counts["reuse_cap"] == 4
    assert counts["qa_problems"] == 0
    assert counts["seeds_with_internal_duplicates"] == []
    assert counts["over_cap_questions"] == []
    assert manifest["feasibility"]["distinct_seeds_without_reuse"] == 9
    assert manifest["feasibility"]["feasible_seeds_with_cap"] == 20
    assert manifest["answers"]["provenance"] == "model_unofficial"
    assert abs(manifest["answers"]["cost_usd"] - 0.420612) < 1e-9
    assert manifest["cost_usd"] == 0.0
    assert len(manifest["seeds"]) == 20
    assert [row["seed"] for row in manifest["seeds"]] == list(range(1, 21))
    total_tables = total_notepad_paper = total_notepad_scheme = 0
    total_plain_scheme = total_code_blocks = 0
    for row in manifest["seeds"]:
        seed = int(row["seed"])
        root = WEB / f"seed_{seed:02d}"
        for name in ("paper.docx", "paper.pdf", "scheme.docx", "scheme.pdf",
                     "plan.json", "qa.json", "meta.json", "evidence.json"):
            assert (root / name).is_file(), (seed, name)
        qa = json.loads((root / "qa.json").read_text(encoding="utf-8"))
        assert qa["problems"] == [], (seed, qa["problems"])
        assert qa["slots"] == 23
        assert qa["part_a_slots"] == 20 and qa["part_b_slots"] == 3
        assert qa["total_marks"] == 100
        assert qa["distinct_papers"] == 23
        assert qa["formatting"]["paper"]["code_paragraphs"] > 0
        assert qa["formatting"]["paper"]["syntax_colored_runs"] > 0
        assert qa["formatting"]["scheme"]["code_paragraphs"] == 0
        assert qa["formatting"]["scheme"]["plain_monospace_paragraphs"] > 0
        rs = qa.get("render_stats") or {}
        total_tables += int(rs.get("paper", {}).get("tables_recreated", 0))
        total_notepad_paper += int(
            rs.get("paper", {}).get("text_assets_notepad", 0)) + int(
            rs.get("paper", {}).get("inline_notepad_blocks", 0))
        total_notepad_scheme += int(
            rs.get("scheme", {}).get("notepad_blocks", 0))
        total_plain_scheme += int(
            rs.get("scheme", {}).get("plain_code_blocks", 0))
        total_code_blocks += int(rs.get("paper", {}).get("code_blocks", 0))
        plan = json.loads((root / "plan.json").read_text(encoding="utf-8"))
        slots = plan["slots"]
        assert len(slots) == 23
        assert sum(slot["marks"] for slot in slots) == 100
        assert plan["total_marks"] == 100
        assert len({slot["question_id"] for slot in slots}) == 23
        assert len({slot["duplicate_cluster"] for slot in slots}) == 23
        assert len({slot["source_paper"] for slot in slots}) == 23
        part_a = [slot for slot in slots if slot["part"] == "A"]
        part_b = [slot for slot in slots if slot["part"] == "B"]
        assert len(part_a) == 20
        assert all(slot["marks"] == 2 for slot in part_a)
        assert [slot["role"] for slot in part_b] == ["Q1", "Q2", "Q3"]
        assert [slot["marks"] for slot in part_b] == [15, 30, 15]
        assert row["total_marks"] == 100
        assert row["distinct_papers"] == 23
        assert row["slots"] == 23
        meta = json.loads((root / "meta.json").read_text(encoding="utf-8"))
        assert meta["subject"] == "CSC435"
        assert meta["mode"] == "recycle"
        assert meta["cost_usd"] == 0.0
        assert "2" in meta["document_versions"]
        assert meta["formatting"]["line_spacing"] == 1.5
        assert meta["formatting"]["syntax_colored_runs"]["scheme"] == 0
        assert meta["formatting"]["plain_code_blocks"]["scheme"] > 0
    assert total_tables > 0
    assert total_notepad_paper > 0 and total_notepad_scheme > 0
    assert total_plain_scheme > 0 and total_code_blocks > 0
    for name in ("library_manifest.json", "library_manifest.md",
                 "reuse_report.json", "qa_summary.json"):
        assert (WEB / name).is_file(), name
    reuse = json.loads((WEB / "reuse_report.json").read_text(encoding="utf-8"))
    assert reuse["reuse_cap"] == 4
    assert reuse["max_reuse"] == 3
    assert reuse["distinct_questions_used"] == 397
    assert reuse["distinct_clusters_used"] == 396
    assert reuse["over_cap_questions"] == []
    qa_summary = json.loads(
        (WEB / "qa_summary.json").read_text(encoding="utf-8"))
    assert qa_summary["seeds"] == 20
    assert qa_summary["qa_problems"] == 0
    assert qa_summary["problems_by_seed"] == {}
    report = (TRACKING / "V6_REPORT.md").read_text(encoding="utf-8")
    assert "20" in report
    assert "Gate C" in report
    assert "397" in report
    subject = json.loads(
        (ROOT / "subjects" / "CSC435" / "subject.json").read_text(
            encoding="utf-8"))
    assert subject["status"] == "available"
    assert subject["permissions"]["publication"]["allowed"] is True
    assert subject["permissions"]["publication"]["confirmed_by"] == "owner"
    assert subject["permissions"]["publication"]["confirmed_on"] == "2026-12-25"
    assert subject["documents"]["versions"] == [2]
    assert subject["documents"]["v2_built_seeds"] == list(range(1, 21))
    assert subject["documents"]["v2_status"] == (
        "V8 complete; published library-only under Gate C")
    assert "published library-only on 2026-12-25 under Gate C" in (
        subject["documents"]["v2_publication"])
    state = load_state(ROOT, "CSC435")
    assert state["lifecycle_status"] == "complete"
    assert state["stages"]["V6_library"]["status"] == "done"
    assert state["stages"]["V6_library"]["llm_cost_usd"] == 0.0
    assert state["stages"]["V7_publish"]["status"] == "done"
    assert state["stages"]["V8_close_out"]["status"] == "done"
    assert state["gates"]["B"]["status"] == "approved"
    assert state["gates"]["C"]["status"] == "approved"
    assert state["gates"]["C"]["by"] == "owner"
    assert state["gates"]["C"]["on"] == "2026-12-25"
    assert "Complete" in state["stop_reason"]
    assert abs(state["llm_cost"]["total_usd"] - 0.420612) < 1e-9


def test_csc435_gate_c_publish_and_close_out():
    review = ROOT / "outputs" / "review" / "csc435_v2"
    approval = json.loads(
        (review / "gate_c_approval.json").read_text(encoding="utf-8"))
    assert approval["status"] == "approved"
    assert approval["gate"] == "C"
    assert approval["by"] == "owner"
    assert approval["on"] == "2026-12-25"
    assert "approved continue" in approval["note"].lower()
    assert (review / "GATE_C_REVIEW.md").is_file()
    assert (review / "GATE_C_REPORT.md").is_file()
    assert (review / "gate_c" / "index.html").is_file()
    assert (review / "gate_c" / "live_checks.json").is_file()
    assert (TRACKING / "GATE_C_REPORT.md").is_file()
    live = json.loads(
        (review / "gate_c" / "live_checks.json").read_text(encoding="utf-8"))
    assert live["all_ok"] is True
    assert len(live["checks"]) == 14
    bundle = ROOT / "outputs" / "public_bundle"
    manifest = json.loads(
        (bundle / "library" / "CSC435" / "manifest.json").read_text(
            encoding="utf-8"))
    assert manifest["count"] == 20
    assert len(manifest["papers"]) == 20
    for paper in manifest["papers"]:
        assert [doc["version"] for doc in paper["documents"]] == [2]
        for version in paper["documents"]:
            assert set(version["files"]) == {
                "paper_v2_docx", "paper_v2_pdf",
                "scheme_v2_docx", "scheme_v2_pdf"}
            for rel in version["files"].values():
                assert (bundle / rel).is_file(), rel
    assert len(list((bundle / "library" / "CSC435" / "papers").iterdir())) == 40
    assert len(list((bundle / "library" / "CSC435" / "schemes").iterdir())) == 40
    subject_public = json.loads(
        (bundle / "subjects" / "CSC435" / "subject.json").read_text(
            encoding="utf-8"))
    assert subject_public["status"] == "available"
    assert subject_public["paper_count"] == 20
    assert subject_public["title"] == "Object-Oriented Programming"
    public_index = json.loads(
        (bundle / "library" / "manifest.json").read_text(encoding="utf-8"))
    row = next(x for x in public_index["subjects"] if x["code"] == "CSC435")
    assert row["status"] == "available" and row["papers"] == 20
    subjects_index = json.loads(
        (bundle / "subjects.json").read_text(encoding="utf-8"))
    row = next(x for x in subjects_index["subjects"] if x["code"] == "CSC435")
    assert row["available"] is True and row["papers"] == 20
    subject = json.loads(
        (ROOT / "subjects" / "CSC435" / "subject.json").read_text(
            encoding="utf-8"))
    assert subject["status"] == "available"
    assert subject["permissions"]["publication"]["allowed"] is True
    for key in ("prebuild", "seed_cap", "library_seeds", "library_metadata"):
        assert key in subject["plugins"]
    state = load_state(ROOT, "CSC435")
    assert state["lifecycle_status"] == "complete"
    for gate in ("A", "B", "C"):
        assert state["gates"][gate]["status"] == "approved"
    assert state["stages"]["V7_publish"]["status"] == "done"
    assert state["stages"]["V8_close_out"]["status"] == "done"
    assert abs(state["llm_cost"]["total_usd"] - 0.420612) < 1e-9
    docs = (ROOT / "docs" / "CSC435.md").read_text(encoding="utf-8")
    assert "published library-only 2026-12-25 under Gate C" in docs
    assert "V8 close-out" in docs
    assert "Next stage\n\nNone — CSC435 is complete" in docs
    ledger = json.loads(
        (ROOT / "outputs" / "r2_quota_ledger.json").read_text(
            encoding="utf-8"))
    assert ledger["objects"] == 1183
    assert ledger["bytes"] == 352356049
    assert ledger["month"] == "2026-12"
    assert "outputs/public_bundle_backups/20261224T162414Z/" in (
        state["stages"]["V7_publish"]["evidence"])
