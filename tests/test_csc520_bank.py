"""CSC520 Principles of Operating Systems: v3 onboarding through V8."""
from __future__ import annotations

import json
from pathlib import Path

from src.bank.schema import validate_asset, validate_question
from src.subjects.registry import get_subject

ROOT = Path(__file__).resolve().parents[1]
TRACKING = ROOT / "data" / "tracking" / "csc520"
BANK = TRACKING / "bank"
REVIEW = BANK / "review"


def _load(path: Path) -> dict | list:
    return json.loads(path.read_text(encoding="utf-8"))


def test_csc520_contract_and_pre_v0_v0_evidence():
    subject = get_subject("CSC520")
    assert subject.title == "Principles of Operating Systems"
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
    assert subject.permissions["publication"]["confirmed_on"] == "2026-12-29"

    state = _load(ROOT / "subjects" / "CSC520" / "lifecycle_state.json")
    assert state["schema_version"] == 3
    assert state["playbook_version"] == "3.0"
    assert state["stages"]["pre_v0"]["status"] == "done"
    assert state["stages"]["V0_intake"]["status"] == "done"
    assert state["stages"]["V1_extract"]["status"] == "done"
    assert state["stages"]["V2_bank"]["status"] == "done"
    assert state["gates"]["A"]["status"] == "approved"
    assert state["gates"]["A"]["by"] == "owner"
    assert any("diagrams" in str(item.get("instruction", ""))
               for item in state.get("owner_instructions") or [])
    assert state["gates"]["B"]["status"] == "approved"
    assert state["gates"]["B"]["by"] == "owner"
    assert state["gates"]["C"]["status"] == "approved"
    assert state["gates"]["C"]["by"] == "owner"
    assert state["gates"]["C"]["on"] == "2026-12-29"
    assert state["lifecycle_status"] == "complete"
    assert state["stop_reason"] == (
        "Complete: published library-only under Gate C; V8 close-out done.")
    assert state["bank"]["questions"] == 200
    assert state["bank"]["approved"] == 200
    assert state["bank"]["needs_fix"] == 0
    assert state["bank"]["rejected"] == 0
    assert state["bank"]["extracted"] == 0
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


def test_csc520_v2_bank_gate_a_approved():
    index = _load(BANK / "index.json")
    counts = index["counts"]
    assert counts["papers"] == 19
    assert counts["papers_missing"] == 0
    assert counts["questions"] == 200
    assert counts["approved"] == 200
    assert counts["needs_fix"] == 0
    assert counts["rejected"] == 0
    assert counts["extracted"] == 0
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
        assert question["status"] == "approved"
        assert question.get("review_round") in {1, 2}
    recreation_dir = REVIEW / "owner_recreations"
    for path in assets:
        asset = _load(path)
        assert validate_asset(asset) == [], path.name
        assert asset["review_choice"] == "use_recreation"
        assert asset["selected_treatment"] == "html_recreation"
        assert asset["verdict"] == "approved"
        html_file = recreation_dir / f"{asset['id']}.html"
        png_file = recreation_dir / f"{asset['id']}.png"
        assert html_file.is_file(), html_file
        assert png_file.is_file(), png_file
        assert Path(asset["path"]) == png_file
        assert asset["owner_recreation_file"] == png_file.name

    report = _load(BANK / "gate1_report.json")
    assert report["status"] == "approved"
    assert report["review_round"] == 2
    assert report["needs_fix"] == []
    assert report["owner_approval"]["required"] is True
    assert report["owner_approval"]["approved"] is True
    approvals = _load(BANK / "approvals.json")
    assert approvals["gate_a"]["status"] == "approved"
    assert approvals["gate_a"]["by"] == "owner"
    assert approvals["by_qid"] == {}
    for path in (
        REVIEW / "index.html",
        REVIEW / "all.html",
        REVIEW / "index_by_paper.html",
        REVIEW / "marks.csv",
        REVIEW / "review_decisions.json",
        REVIEW / "review_decisions_round2.json",
        REVIEW / "review_apply_report.json",
        REVIEW / "review_apply_report.md",
        REVIEW / "review_apply_report_round2.json",
        REVIEW / "review_apply_report_round2.md",
        REVIEW / "ROUND2.md",
        REVIEW / "ROUND3.md",
        REVIEW / "round2.html",
        BANK / "gate1_report.md",
        TRACKING / "V2_REPORT.md",
        ROOT / "src" / "subjects" / "csc520" / "mark_audit.json",
    ):
        assert path.is_file(), path


def test_csc520_v3_format_profile_and_templates():
    profile = _load(TRACKING / "format_profile.json")
    assert profile["subject"] == "CSC520"
    assert profile["total_marks"] == 100
    assert profile["duration"] == "3 HOURS"
    assert profile["sections"][0]["key"] == "Q"
    assert profile["sections"][0]["questions"] == 10
    assert profile["sections"][0]["marks_selection"] == "sum_exact"
    assert len(profile["current_format_papers"]) == 11
    assert len(profile["source_marks_by_paper"]) == 11
    assert all(sum(marks) == 100 for marks in
               profile["source_marks_by_paper"].values())
    check = _load(TRACKING / "template_check.json")
    assert check["problems"] == []
    assert check["paper"]["xml_valid"] is True
    assert check["scheme"]["xml_valid"] is True
    assert check["paper"]["images"] >= 1
    assert check["scheme"]["images"] >= 1
    subject = _load(ROOT / "subjects" / "CSC520" / "subject.json")
    assert subject["template_path"] == (
        "data/reference/CSC520/CSC520 TEMPLATE.docx")
    assert subject["scheme_template_path"] == (
        "data/reference/CSC520/CSC520 SCHEME.docx")
    for rel in (
        "data/reference/CSC520/CSC520 TEMPLATE.docx",
        "data/reference/CSC520/CSC520 SCHEME.docx",
        "data/reference/CSC520/coverpage_paper_v3.html",
        "data/reference/CSC520/coverpage_scheme_v3.html",
        "data/tracking/csc520/format_profile.json",
        "data/tracking/csc520/template_check.json",
        "data/tracking/csc520/feasibility.json",
        "data/tracking/csc520/templates_preview/paper_template_page_1.png",
        "data/tracking/csc520/templates_preview/scheme_template_page_1.png",
    ):
        assert (ROOT / rel).is_file(), rel
    feasible = _load(TRACKING / "feasibility.json")
    assert feasible["current_format_paper_count"] == 11
    assert feasible["distinct_seeds_without_reuse"] == 11
    assert feasible["feasible_seeds"] == 20
    assert feasible["slot_roles"]["Q"]["valid_combinations_sum_100"] > 0
    state = _load(ROOT / "subjects" / "CSC520" / "lifecycle_state.json")
    assert state["stages"]["V3_format"]["status"] == "done"
    assert state["stages"]["V3_format"]["llm_cost_usd"] == 0.0


def test_csc520_v4_answers_complete_and_diagrams_supported():
    report = _load(BANK / "answers_report.json")
    assert report["questions"] == 200
    assert report["answered"] == 200
    assert report["usable"] == 200
    assert report["missing"] == []
    assert report["unusable"] == []
    assert report["provenance"]["model_unofficial"] == 200
    assert report["provenance"]["official"] == 0
    assert report["cost_usd"] == 0.403912
    assert sum((report.get("answer_form_counts") or {}).values()) == 200
    assert len(report.get("diagram_questions") or []) >= 1
    answers = _load(BANK / "answers.json")["by_qid"]
    assert len(answers) == 200
    for qid, answer in answers.items():
        question = _load(BANK / "questions" / f"{qid}.json")
        assert answer["question_type"] == "structured", qid
        assert answer["provenance"] == "model_unofficial", qid
        assert answer["usable"] is True, qid
        labels = [str(part.get("label") or "").lower()
                  for part in question.get("parts") or []]
        got = [str(sub.get("label") or "").lower()
               for sub in answer.get("subparts") or []]
        assert got == labels, qid
        total = sum(float(point.split()[0])
                    for point in answer.get("marking_points") or [])
        assert abs(total - float(question["marks"])) < 1e-6, qid
    ledger = _load(TRACKING / "answers" / "cost_ledger.json")
    assert ledger["cost_usd"] == 0.403912
    state = _load(ROOT / "subjects" / "CSC520" / "lifecycle_state.json")
    assert state["stages"]["V4_answers"]["status"] == "done"
    assert state["stages"]["V4_answers"]["llm_cost_usd"] == 0.403912
    assert state["answers"]["model_unofficial"] == 200
    for rel in (
        "data/tracking/csc520/bank/answers.json",
        "data/tracking/csc520/bank/answers_report.json",
        "data/tracking/csc520/V4_REPORT.md",
        "data/tracking/csc520/answers/cost_ledger.json",
        "data/tracking/csc520/answer_sample_review.md",
    ):
        assert (ROOT / rel).is_file(), rel


def test_csc520_v5_seeds_1_3_ready_for_gate_b():
    state = _load(ROOT / "subjects" / "CSC520" / "lifecycle_state.json")
    assert state["stages"]["V5_seeds_1_3"]["status"] == "done"
    assert state["gates"]["B"]["status"] == "approved"
    base = ROOT / "outputs" / "review" / "csc520_v2" / "seeds"
    all_ids = []
    for seed in (1, 2, 3):
        root = base / f"seed_{seed:02d}"
        plan = _load(root / "plan.json")
        qa = _load(root / "qa.json")
        meta = _load(root / "meta.json")
        assert qa["problems"] == [], seed
        assert plan["total_marks"] == 100
        assert len(plan["slots"]) == 10
        assert plan["distinct_papers"] == 10
        assert len({slot["source_paper"] for slot in plan["slots"]}) == 10
        assert sum(slot["marks"] for slot in plan["slots"]) == 100
        assert meta["total_marks"] == 100
        assert meta["accepted"] == 10
        assert meta["placeholders"] == 0
        for name in ("paper.docx", "paper.pdf", "scheme.docx", "scheme.pdf",
                     "plan.json", "qa.json", "meta.json", "evidence.json"):
            assert (root / name).is_file(), (seed, name)
        all_ids += [slot["question_id"] for slot in plan["slots"]]
        for slot in plan["slots"]:
            question = _load(BANK / "questions" / f"{slot['question_id']}.json")
            assert question["status"] == "approved"
            answer = _load(BANK / "answers.json")["by_qid"][slot["question_id"]]
            assert answer["usable"] is True
            assert question["marks"] == slot["marks"]
    assert len(all_ids) == 30
    assert len(set(all_ids)) == 30
    summary = _load(TRACKING / "build_summary.json")
    assert summary["counts"]["qa_problems"] == 0
    assert summary["counts"]["unique_questions_across_seeds"] == 30
    assert summary["counts"]["distinct_papers_per_seed"] == 10
    assert summary["counts"]["model_unofficial_answers"] == 200
    assert summary["counts"]["v4_cost_usd"] == 0.403912
    assert summary["feasibility"]["feasible_seeds_with_cap"] == 20
    for rel in (
        "data/tracking/csc520/V5_REPORT.md",
        "data/tracking/csc520/GATE_B_REPORT.md",
        "data/tracking/csc520/build_summary.json",
        "outputs/review/csc520_v2/GATE_B.md",
        "outputs/review/csc520_v2/index.html",
        "outputs/review/csc520_v2/feasibility.json",
        "outputs/review/csc520_v2/gate_b_approval.json",
    ):
        assert (ROOT / rel).is_file(), rel


def test_csc520_gate_b_approved_and_v6_library():
    state = _load(ROOT / "subjects" / "CSC520" / "lifecycle_state.json")
    assert state["gates"]["B"]["status"] == "approved"
    assert state["gates"]["B"]["by"] == "owner"
    assert state["gates"]["B"]["on"] == "2026-12-29"
    assert state["stages"]["V5_seeds_1_3"]["status"] == "done"
    assert state["stages"]["V6_library"]["status"] == "done"
    assert state["stages"]["V7_publish"]["status"] == "done"
    assert state["stages"]["V8_close_out"]["status"] == "done"
    assert state["gates"]["C"]["status"] == "approved"
    assert state["lifecycle_status"] == "complete"
    assert state["stop_reason"] == (
        "Complete: published library-only under Gate C; V8 close-out done.")
    approval = _load(ROOT / "outputs" / "review" / "csc520_v2" /
                     "gate_b_approval.json")
    assert approval["status"] == "approved"
    assert approval["by"] == "owner"

    cache = ROOT / "outputs" / "web_cache" / "CSC520"
    manifest = _load(cache / "manifest.json")
    assert manifest["subject"] == "CSC520"
    assert manifest["seed_cap"] == 20
    assert len(manifest["seeds"]) == 20
    assert manifest["counts"]["seeds"] == 20
    assert manifest["counts"]["questions_per_seed"] == 10
    assert manifest["counts"]["total_papers"] == 20
    assert manifest["counts"]["total_marks"] == 2000
    assert manifest["counts"]["qa_problems"] == 0
    assert manifest["counts"]["max_question_reuse"] <= 4
    assert manifest["counts"]["max_cluster_reuse"] <= 4
    assert manifest["counts"]["over_cap_questions"] == []
    assert manifest["counts"]["over_cap_clusters"] == []
    assert manifest["counts"]["seeds_with_internal_duplicates"] == []
    assert manifest["counts"]["seeds_with_wrong_paper_count"] == []
    assert manifest["counts"]["seeds_with_wrong_marks"] == []
    assert manifest["counts"]["distinct_questions_used"] >= 100
    assert manifest["feasibility"]["seeds_possible"] == 20
    assert manifest["feasibility"]["feasible_seeds_with_cap"] == 20
    assert manifest["answers"]["cost_usd"] == 0.403912
    assert manifest["cost_usd"] == 0.0
    for row in manifest["seeds"]:
        assert row["slots"] == 10
        assert row["total_marks"] == 100
        assert row["distinct_papers"] == 10
        assert row["qa"] == []
        for key in ("paper_pdf", "scheme_pdf", "paper_docx", "scheme_docx"):
            assert Path(row[key]).is_file(), (row["seed"], key)
        for name in ("plan.json", "qa.json", "meta.json", "evidence.json"):
            assert (Path(row["path"]) / name).is_file()
    reuse = _load(cache / "reuse_report.json")
    assert reuse["seeds"] == 20
    assert reuse["max_reuse"] <= 4
    assert reuse["over_cap_questions"] == []
    qa_summary = _load(cache / "qa_summary.json")
    assert qa_summary["seeds"] == 20
    assert qa_summary["qa_problems"] == 0
    assert qa_summary["internal_duplicates"] == []
    assert (cache / "library_manifest.json").is_file()
    assert (cache / "library_manifest.md").is_file()
    assert (ROOT / "data" / "tracking" / "csc520" / "V6_REPORT.md").is_file()
    subject = _load(ROOT / "subjects" / "CSC520" / "subject.json")
    assert subject["documents"]["versions"] == [2]
    assert subject["documents"]["v2_built_seeds"] == list(range(1, 21))
    assert subject["documents"]["v2_status"] == (
        "V8 complete; published library-only under Gate C")
    assert subject["documents"]["v2_publication"] == (
        "published library-only on 2026-12-29 under Gate C; v1 is legacy "
        "and not public")
    assert subject["status"] == "available"


def test_csc520_gate_c_publish_and_close_out():
    review = ROOT / "outputs" / "review" / "csc520_v2"
    approval = _load(review / "gate_c_approval.json")
    assert approval["subject"] == "CSC520"
    assert approval["gate"] == "C"
    assert approval["status"] == "approved"
    assert approval["by"] == "owner"
    assert approval["on"] == "2026-12-29"
    assert "publish" in approval["note"].lower()
    assert "v2" in approval["scope"]
    assert (review / "GATE_C_REVIEW.md").is_file()
    assert (review / "GATE_C_REPORT.md").is_file()
    assert (review / "gate_c" / "index.html").is_file()
    assert (review / "gate_c" / "live_checks.json").is_file()
    assert (TRACKING / "GATE_C_REPORT.md").is_file()
    assert (TRACKING / "live_checks.json").is_file()
    live = _load(review / "gate_c" / "live_checks.json")
    assert live["all_ok"] is True
    assert len(live["checks"]) == 14
    assert all(row["ok"] for row in live["checks"])

    bundle = ROOT / "outputs" / "public_bundle"
    manifest = _load(bundle / "library" / "CSC520" / "manifest.json")
    assert manifest["subject"] == "CSC520"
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
    assert len(list((bundle / "library" / "CSC520" / "papers").iterdir())) == 40
    assert len(list((bundle / "library" / "CSC520" / "schemes").iterdir())) == 40
    subject_public = _load(bundle / "subjects" / "CSC520" / "subject.json")
    assert subject_public["status"] == "available"
    assert subject_public["paper_count"] == 20
    assert subject_public["title"] == "Principles of Operating Systems"
    assert subject_public["documents"]["versions"] == [2]
    public_index = _load(bundle / "library" / "manifest.json")
    row = next(x for x in public_index["subjects"] if x["code"] == "CSC520")
    assert row["status"] == "available" and row["papers"] == 20
    subjects_index = _load(bundle / "subjects.json")
    row = next(x for x in subjects_index["subjects"] if x["code"] == "CSC520")
    assert row["available"] is True and row["papers"] == 20
    assert row["route"] == "csc520"
    for rel in ("csc520/index.html", "csc520/library/index.html",
                "csc520/generate/index.html"):
        assert (bundle / rel).is_file(), rel
    assert "CSC520" in (bundle / "index.html").read_text(encoding="utf-8")
    assert "CSC520" in (bundle / "subjects.json").read_text(encoding="utf-8")

    subject = _load(ROOT / "subjects" / "CSC520" / "subject.json")
    assert subject["status"] == "available"
    assert subject["permissions"]["publication"]["allowed"] is True
    assert subject["permissions"]["publication"]["confirmed_by"] == "owner"
    assert subject["permissions"]["publication"]["confirmed_on"] == "2026-12-29"
    for key in ("prebuild", "seed_cap", "library_seeds", "library_metadata"):
        assert key in subject["plugins"]
    assert subject["documents"]["v2_status"] == (
        "V8 complete; published library-only under Gate C")
    assert subject["documents"]["v2_built_seeds"] == list(range(1, 21))
    assert subject["documents"]["v2_publication"] == (
        "published library-only on 2026-12-29 under Gate C; v1 is legacy "
        "and not public")
    state = _load(ROOT / "subjects" / "CSC520" / "lifecycle_state.json")
    assert state["lifecycle_status"] == "complete"
    for gate in ("A", "B", "C"):
        assert state["gates"][gate]["status"] == "approved"
    assert state["gates"]["C"]["by"] == "owner"
    assert state["gates"]["C"]["on"] == "2026-12-29"
    assert state["stages"]["V7_publish"]["status"] == "done"
    assert state["stages"]["V8_close_out"]["status"] == "done"
    assert state["stop_reason"] == (
        "Complete: published library-only under Gate C; V8 close-out done.")
    assert state["llm_cost"]["total_usd"] == 0.403912
    assert state["llm_cost"]["by_stage"]["V7_publish"] == 0.0
    assert state["llm_cost"]["by_stage"]["V8_close_out"] == 0.0
    for stage in ("V7_publish", "V8_close_out"):
        for evidence in state["stages"][stage]["evidence"]:
            if evidence.startswith(("http://", "https://")):
                continue
            assert (ROOT / evidence).exists(), evidence
    for evidence in state["gates"]["C"]["evidence"]:
        assert (ROOT / evidence).exists(), evidence
    assert "outputs/public_bundle_backups/20261229T034420Z/" in (
        state["stages"]["V7_publish"]["evidence"])
    docs = (ROOT / "docs" / "CSC520.md").read_text(encoding="utf-8")
    assert "published library-only under Gate C (2026-12-29)" in docs
    assert "V8 close-out" in docs
    assert "None — CSC520 is complete" in docs
    assert "https://uitmpapergen.download/csc520/" in docs
    ledger = _load(ROOT / "outputs" / "r2_quota_ledger.json")
    assert ledger["objects"] == 1489
    assert ledger["bytes"] == 431224791
    assert ledger["month"] == "2026-12"
    assert ledger["class_a"] == 1105
    sync_state = _load(ROOT / "outputs" / "r2_sync_state.json")
    assert "library/CSC520/manifest.json" in sync_state["objects"]
    assert "subjects/CSC520/subject.json" in sync_state["objects"]
    assert "csc520/local" not in sync_state["objects"]
