"""STA416 V6 Library guards."""
from __future__ import annotations

import json
from pathlib import Path

from src.subjects.lifecycle import load_state

ROOT = Path(__file__).resolve().parents[1]
TRACKING = ROOT / "data" / "tracking" / "sta416"
WEB = ROOT / "outputs" / "web_cache" / "STA416"


def test_sta416_v6_library():
    manifest_path = WEB / "manifest.json"
    assert manifest_path.is_file()
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    counts = manifest["counts"]
    assert manifest["subject"] == "STA416"
    assert manifest["title"] == "Applied Probability and Statistics"
    assert counts["seeds"] == 20
    assert counts["seed_cap"] == 20
    assert counts["questions_per_seed"] == 4
    assert counts["total_papers"] == 20
    assert counts["total_marks"] == 1200
    assert counts["marks_per_seed"] == [60] * 20
    assert counts["distinct_questions_used"] == 28
    assert counts["max_question_reuse"] == 3
    assert counts["reuse_cap"] == 4
    assert counts["qa_problems"] == 0
    assert counts["seeds_with_internal_duplicates"] == []
    assert counts["over_cap_questions"] == []
    assert len(manifest["seeds"]) == 20
    assert [row["seed"] for row in manifest["seeds"]] == list(range(1, 21))
    for row in manifest["seeds"]:
        seed = int(row["seed"])
        root = WEB / f"seed_{seed:02d}"
        for name in ("paper.docx", "paper.pdf", "scheme.docx", "scheme.pdf",
                     "plan.json", "qa.json", "meta.json", "evidence.json"):
            assert (root / name).is_file(), (seed, name)
        qa = json.loads((root / "qa.json").read_text(encoding="utf-8"))
        assert qa["problems"] == [], (seed, qa["problems"])
        plan = json.loads((root / "plan.json").read_text(encoding="utf-8"))
        slots = plan["slots"]
        assert len(slots) == 4
        assert [slot["slot"] for slot in slots] == ["Q1", "Q2", "Q3", "Q4"]
        assert [slot["marks"] for slot in slots] == [15, 13, 16, 16]
        assert sum(slot["marks"] for slot in slots) == 60
        assert plan["total_marks"] == 60
        assert len({slot["question_id"] for slot in slots}) == 4
        assert row["total_marks"] == 60
        meta = json.loads((root / "meta.json").read_text(encoding="utf-8"))
        assert meta["subject"] == "STA416"
        assert meta["mode"] == "recycle"
        assert meta["cost_usd"] == 0.0
        assert "2" in meta["document_versions"]
    for name in ("library_manifest.json", "library_manifest.md",
                 "reuse_report.json", "qa_summary.json"):
        assert (WEB / name).is_file(), name
    report = (TRACKING / "V6_REPORT.md").read_text(encoding="utf-8")
    assert "20" in report
    assert "Gate C" in report
    subject = json.loads(
        (ROOT / "subjects" / "STA416" / "subject.json").read_text(
            encoding="utf-8"))
    assert subject["status"] == "available"
    assert subject["permissions"]["publication"]["allowed"] is True
    assert subject["permissions"]["publication"]["confirmed_by"] == "owner"
    assert subject["permissions"]["publication"]["confirmed_on"] == "2026-12-23"
    assert subject["documents"]["versions"] == [2]
    assert subject["documents"]["v2_built_seeds"] == list(range(1, 21))
    assert "V8 complete" in subject["documents"]["v2_status"]
    assert "published library-only" in subject["documents"]["v2_status"]
    assert "published library-only" in subject["documents"]["v2_publication"]
    state = load_state(ROOT, "STA416")
    assert state["lifecycle_status"] == "complete"
    assert state["stages"]["V6_library"]["status"] == "done"
    assert state["stages"]["V6_library"]["llm_cost_usd"] == 0.0
    assert state["stages"]["V7_publish"]["status"] == "done"
    assert state["stages"]["V8_close_out"]["status"] == "done"
    assert state["gates"]["B"]["status"] == "approved"
    assert state["gates"]["C"]["status"] == "approved"
    assert state["gates"]["C"]["by"] == "owner"
    assert "complete" in state["stop_reason"].lower() or "published" in state["stop_reason"].lower()
    assert abs(state["llm_cost"]["total_usd"] - 0.441965) < 1e-9


def test_sta416_gate_c_publish_and_close_out():
    review = ROOT / "outputs" / "review" / "sta416_v2"
    approval = json.loads((review / "gate_c_approval.json").read_text(
        encoding="utf-8"))
    assert approval["status"] == "approved"
    assert approval["by"] == "owner"
    assert approval["on"] == "2026-12-23"
    assert (review / "GATE_C_REVIEW.md").is_file()
    assert (review / "GATE_C_REPORT.md").is_file()
    assert (review / "gate_c" / "index.html").is_file()
    assert (TRACKING / "GATE_C_REPORT.md").is_file()
    bundle = ROOT / "outputs" / "public_bundle"
    manifest = json.loads(
        (bundle / "library" / "STA416" / "manifest.json").read_text(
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
    subject_public = json.loads(
        (bundle / "subjects" / "STA416" / "subject.json").read_text(
            encoding="utf-8"))
    assert subject_public["status"] == "available"
    assert subject_public["paper_count"] == 20
    assert subject_public["title"] == "Applied Probability and Statistics"
    subject = json.loads(
        (ROOT / "subjects" / "STA416" / "subject.json").read_text(
            encoding="utf-8"))
    for key in ("prebuild", "seed_cap", "library_seeds", "library_metadata"):
        assert key in subject["plugins"]
    state = load_state(ROOT, "STA416")
    assert state["lifecycle_status"] == "complete"
    assert state["gates"]["A"]["status"] == "approved"
    assert state["gates"]["B"]["status"] == "approved"
    assert state["gates"]["C"]["status"] == "approved"
    assert state["stages"]["V7_publish"]["status"] == "done"
    assert state["stages"]["V8_close_out"]["status"] == "done"
    assert abs(state["llm_cost"]["total_usd"] - 0.441965) < 1e-9
    docs = (ROOT / "docs" / "STA416.md").read_text(encoding="utf-8")
    assert "published library-only 2026-12-23 under Gate C" in docs
    assert "V8 close-out" in docs
    ledger = json.loads(
        (ROOT / "outputs" / "r2_quota_ledger.json").read_text(
            encoding="utf-8"))
    assert ledger["objects"] == 1183
    assert ledger["bytes"] == 352356049
