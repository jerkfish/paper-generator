"""CSC583 Artificial Intelligence Algorithms: v3 onboarding through V2/Gate A."""
from __future__ import annotations

import json
from pathlib import Path

from src.bank.schema import validate_asset, validate_question
from src.subjects.registry import get_subject

ROOT = Path(__file__).resolve().parents[1]
TRACKING = ROOT / "data" / "tracking" / "csc583"
BANK = TRACKING / "bank"
REVIEW = BANK / "review"


def _load(path: Path) -> dict | list:
    return json.loads(path.read_text(encoding="utf-8"))


def test_csc583_contract_and_pre_v0_v0_evidence():
    subject = get_subject("CSC583")
    assert subject.title == "Artificial Intelligence Algorithms"
    assert subject.subject_type == "D"
    assert subject.status == "available"
    assert subject.strategy == "recycle"
    assert subject.course_codes == ("CS230",)
    assert subject.permissions["papers"]["allowed"] is True
    assert subject.permissions["scheme"]["allowed"] is False
    assert subject.permissions["slides"]["allowed"] is False
    assert subject.permissions["cloud_processing"]["allowed"] is True
    assert subject.permissions["publication"]["allowed"] is True
    assert subject.permissions["publication"]["confirmed_by"] == "owner"
    assert subject.permissions["publication"]["confirmed_on"] == "2026-12-30"

    state = _load(ROOT / "subjects" / "CSC583" / "lifecycle_state.json")
    assert state["schema_version"] == 3
    assert state["playbook_version"] == "3.0"
    assert state["stages"]["pre_v0"]["status"] == "done"
    assert state["stages"]["V0_intake"]["status"] == "done"
    assert state["stages"]["V1_extract"]["status"] == "done"
    assert state["stages"]["V2_bank"]["status"] == "done"
    assert state["stages"]["V3_format"]["status"] == "done"
    assert state["stages"]["V4_answers"]["status"] == "done"
    assert state["stages"]["V5_seeds_1_3"]["status"] == "done"
    assert state["stages"]["V6_library"]["status"] == "done"
    assert state["stages"]["V7_publish"]["status"] == "done"
    assert state["stages"]["V8_close_out"]["status"] == "done"
    assert state["gates"]["A"]["status"] == "approved"
    assert state["gates"]["A"]["by"] == "owner"
    assert state["gates"]["A"]["on"] == "2026-12-29"
    assert state["gates"]["B"]["status"] == "approved"
    assert state["gates"]["B"]["by"] == "owner"
    assert state["gates"]["B"]["on"] == "2026-12-29"
    assert state["gates"]["C"]["status"] == "approved"
    assert state["gates"]["C"]["by"] == "owner"
    assert state["gates"]["C"]["on"] == "2026-12-30"
    assert state["lifecycle_status"] == "complete"
    assert state["stop_reason"] == (
        "Complete: published library-only under Gate C; V8 close-out done.")
    assert state["bank"]["questions"] == 174
    assert state["bank"]["approved"] == 174
    assert state["bank"]["needs_fix"] == 0
    assert state["bank"]["rejected"] == 0
    assert state["bank"]["extracted"] == 0
    assert state["bank"]["assets"] == 51
    assert state["bank"]["duplicate_clusters"] == 0
    assert state["bank"]["marks_total"] == 1200
    assert state["bank"]["unresolved_references"] == 0
    for stage in ("pre_v0", "V0_intake", "V1_extract", "V2_bank",
                  "V3_format", "V4_answers", "V5_seeds_1_3",
                  "V6_library", "V7_publish", "V8_close_out"):
        for evidence in state["stages"][stage]["evidence"]:
            assert (ROOT / evidence).exists(), evidence

    summary = _load(TRACKING / "pre_v0_summary.json")
    assert summary["records_found"] == 14
    assert summary["unique_pdfs"] == 12
    assert summary["duplicate_records"] == 2
    assert summary["failures"] == 0
    assert summary["pages_total"] == 90
    assert len(list((ROOT / "data" / "papers" / "CSC583").glob("*.pdf"))) == 12
    assert (ROOT / "docs" / "archive" / "csc583_v1" / "subject_v1.json").is_file()


def test_csc583_v1_mineru_extraction_complete():
    status = _load(TRACKING / "extraction_status.json")
    assert status["summary"]["papers_total"] == 12
    assert status["summary"]["done"] == 12
    assert status["summary"]["failed"] == 0
    assert status["summary"]["cost_usd"] == 0.0
    assert len(status["papers"]) == 12
    for entry in status["papers"].values():
        assert entry["status"] == "done"
        cache = Path(entry["cache_dir"])
        assert (cache / "review" / "normalized.json").is_file()
        assert (cache / "review" / "EXTRACTION_REPORT.md").is_file()
    provenance = _load(TRACKING / "parser_provenance.json")
    assert len(provenance) == 12
    assert all(row["parser"] == "mineru" for row in provenance)


def test_csc583_v2_bank_pending_gate_a():
    index = _load(BANK / "index.json")
    counts = index["counts"]
    assert counts["papers"] == 12
    assert counts["papers_missing"] == 0
    assert counts["questions"] == 174
    assert counts["extracted"] == 0
    assert counts["needs_fix"] == 0
    assert counts["approved"] == 174
    assert counts["rejected"] == 0
    assert counts["marks_total"] == 1200
    assert counts["assets"] == 51
    assert counts["rejected_assets"] == 3
    assert counts["fallback_assets"] == 0
    assert counts["references"] == 31
    assert counts["unresolved_references"] == 0
    assert counts["duplicate_clusters"] == 0
    assert all(row["marks"] == 100 for row in index["papers"])

    questions = list((BANK / "questions").glob("*.json"))
    assets = list((BANK / "assets").glob("*.json"))
    assert len(questions) == 174
    assert len(assets) == 54
    statuses = {"approved": 0, "needs_fix": 0}
    for path in questions:
        question = _load(path)
        assert validate_question(question, require_hash=True) == [], path.name
        assert question["status"] in statuses, path.name
        statuses[question["status"]] += 1
    assert statuses == {"approved": 174, "needs_fix": 0}
    verdicts = {"approved": 0, "pending": 0, "rejected": 0}
    for path in assets:
        asset = _load(path)
        assert validate_asset(asset) == [], path.name
        assert asset["verdict"] in verdicts, path.name
        verdicts[asset["verdict"]] += 1
    assert verdicts == {"approved": 51, "pending": 0, "rejected": 3}

    report = _load(BANK / "gate1_report.json")
    assert report["gate"] == "A"
    assert report["status"] == "approved"
    assert report["needs_fix"] == []
    assert report["owner_approval"]["required"] is True
    assert report["owner_approval"]["approved"] is True
    approvals = _load(BANK / "approvals.json")
    assert approvals["gate_a"]["status"] == "approved"
    assert approvals["by_qid"] == {}
    assert (REVIEW / "index.html").is_file()
    assert (REVIEW / "index_by_paper.html").is_file()
    assert (REVIEW / "marks.csv").is_file()
    assert (REVIEW / "all.html").is_file()
    assert (REVIEW / "ROUND2.md").is_file()
    assert (REVIEW / "ROUND3.md").is_file()
    assert (REVIEW / "ROUND4.md").is_file()
    assert (REVIEW / "review_decisions.json").is_file()
    assert (REVIEW / "review_decisions_round2.json").is_file()
    assert (REVIEW / "review_decisions_round3.json").is_file()
    assert (REVIEW / "review_apply_report.md").is_file()
    assert (REVIEW / "review_apply_report_round2.md").is_file()
    assert (REVIEW / "review_apply_report_round3.md").is_file()
    assert (REVIEW / "round2.html").is_file()
    assert (REVIEW / "round3.html").is_file()
    owner_dir = REVIEW / "owner_recreations"
    assert len(list(owner_dir.glob("*.html"))) == 51
    assert len(list(owner_dir.glob("*.png"))) == 51
    by_exact_id = {path.stem: _load(path) for path in assets}
    for aid in ("A-CSC583-2025-JUL-A15-F1", "A-CSC583-2025-JUL-Q4-F1",
                "A-CSC583-2026-FEB-Q1-F1"):
        assert by_exact_id[aid]["verdict"] == "rejected"
        assert by_exact_id[aid]["selected_treatment"] == "deleted"
    for aid, asset in by_exact_id.items():
        if aid not in ("A-CSC583-2025-JUL-A15-F1", "A-CSC583-2025-JUL-Q4-F1",
                       "A-CSC583-2026-FEB-Q1-F1"):
            assert asset["verdict"] == "approved", aid

    audit = _load(ROOT / "src" / "subjects" / "csc583" / "mark_audit.json")
    assert len(audit["corrections"]) == 3
    assert len(audit["part_a_repairs"]) == 12
    by_id = {path.stem: _load(path) for path in questions}
    assert by_id["CSC583-2024-JAN-A15"]["marks"] == 2
    assert by_id["CSC583-2025-FEB-A10"]["marks"] == 2
    assert by_id["CSC583-2026-FEB-A01"]["marks"] == 2
    assert by_id["CSC583-2025-JUL-Q1"]["marks"] == 20
    assert by_id["CSC583-2026-JUL-Q3"]["marks"] == 20
