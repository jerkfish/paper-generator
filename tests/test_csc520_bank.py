"""CSC520 Principles of Operating Systems: v3 onboarding through Gate A."""
from __future__ import annotations

import json
from pathlib import Path

from src.bank.schema import validate_asset, validate_question
from src.subjects.registry import get_subject

ROOT = Path(__file__).resolve().parents[1]
TRACKING = ROOT / "data" / "tracking" / "csc520"
BANK = TRACKING / "bank"


def _load(path: Path) -> dict | list:
    return json.loads(path.read_text(encoding="utf-8"))


def test_csc520_contract_and_pre_v0_v0_evidence():
    subject = get_subject("CSC520")
    assert subject.title == "Principles of Operating Systems"
    assert subject.subject_type == "D"
    assert subject.status == "coming_soon"
    assert subject.strategy == "recycle"
    assert subject.course_codes == ("CS230",)
    assert subject.permissions["papers"]["allowed"] is True
    assert subject.permissions["scheme"]["allowed"] is False
    assert subject.permissions["slides"]["allowed"] is False
    assert subject.permissions["cloud_processing"]["allowed"] is True
    assert subject.permissions["publication"]["allowed"] is False

    state = _load(ROOT / "subjects" / "CSC520" / "lifecycle_state.json")
    assert state["schema_version"] == 3
    assert state["playbook_version"] == "3.0"
    assert state["stages"]["pre_v0"]["status"] == "done"
    assert state["stages"]["V0_intake"]["status"] == "done"
    assert state["stages"]["V1_extract"]["status"] == "done"
    assert state["stages"]["V2_bank"]["status"] == "in_progress"
    for gate in ("A", "B", "C"):
        assert state["gates"][gate]["status"] == "pending"
    for evidence in state["stages"]["pre_v0"]["evidence"]:
        assert (ROOT / evidence).exists(), evidence
    for evidence in state["stages"]["V0_intake"]["evidence"]:
        assert (ROOT / evidence).exists(), evidence
    for evidence in state["stages"]["V1_extract"]["evidence"]:
        assert (ROOT / evidence).exists(), evidence

    summary = _load(TRACKING / "pre_v0_summary.json")
    assert summary["records_found"] == 20
    assert summary["unique_pdfs"] == 19
    assert summary["duplicate_records"] == 1
    assert summary["failures"] == 0
    assert summary["pages_total"] == 106
    assert len(list((ROOT / "data" / "papers" / "CSC520").glob("*.pdf"))) == 19
    assert (ROOT / "docs" / "archive" / "csc520_v1" / "subject_v1.json").is_file()


def test_csc520_v1_mineru_extraction_complete():
    status = _load(TRACKING / "extraction_status.json")
    assert status["summary"]["papers_total"] == 19
    assert status["summary"]["done"] == 19
    assert status["summary"]["failed"] == 0
    assert status["summary"]["cost_usd"] == 0.0
    assert len(status["papers"]) == 19
    for entry in status["papers"].values():
        assert entry["status"] == "done"
        cache = Path(entry["cache_dir"])
        assert (cache / "review" / "normalized.json").is_file()
        assert (cache / "review" / "EXTRACTION_REPORT.md").is_file()
    provenance = _load(TRACKING / "parser_provenance.json")
    assert len(provenance) == 19
    assert all(row["parser"] == "mineru" for row in provenance)


def test_csc520_v2_bank_is_built_and_awaits_gate_a():
    index = _load(BANK / "index.json")
    counts = index["counts"]
    assert counts["papers"] == 19
    assert counts["papers_missing"] == 0
    assert counts["questions"] == 200
    assert counts["extracted"] == 200
    assert counts["needs_fix"] == 0
    assert counts["rejected"] == 0
    assert counts["approved"] == 0
    assert counts["marks_total"] == 1900
    assert counts["assets"] == 61
    assert counts["fallback_assets"] == 0
    assert counts["unresolved_references"] == 0
    assert counts["duplicate_clusters"] == 0
    assert all(row["marks"] == 100 for row in index["papers"])
    assert all(row["needs_fix"] == 0 for row in index["papers"])

    questions = list((BANK / "questions").glob("*.json"))
    assets = list((BANK / "assets").glob("*.json"))
    assert len(questions) == 200
    assert len(assets) == 61
    for path in questions:
        question = _load(path)
        assert validate_question(question, require_hash=True) == [], path.name
        assert question["status"] == "extracted"
    for path in assets:
        asset = _load(path)
        assert validate_asset(asset) == [], path.name
        assert asset["path"] and Path(asset["path"]).is_file(), path.name

    report = _load(BANK / "gate1_report.json")
    assert report["status"] == "pending"
    assert report["needs_fix"] == []
    assert report["owner_approval"]["required"] is True
    assert report["owner_approval"]["approved"] is False
    approvals = _load(BANK / "approvals.json")
    assert approvals["gate_a"]["status"] == "pending"
    assert approvals["by_qid"] == {}
    for path in (
        BANK / "review" / "index.html",
        BANK / "review" / "index_by_paper.html",
        BANK / "review" / "marks.csv",
        BANK / "gate1_report.md",
        TRACKING / "V2_REPORT.md",
        ROOT / "src" / "subjects" / "csc520" / "mark_audit.json",
    ):
        assert path.is_file(), path
