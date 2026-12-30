"""MAT423 Linear Algebra I: v3 onboarding through V5 and Gate B pending."""
from __future__ import annotations

import json
from pathlib import Path

import pymupdf

from src.bank.schema import validate_question
from src.subjects.mat423.answers import _math_notation_errors
from src.subjects.registry import get_subject

ROOT = Path(__file__).resolve().parents[1]
TRACKING = ROOT / "data" / "tracking" / "mat423"
BANK = TRACKING / "bank"
REVIEW = BANK / "review"


def _load(path: Path) -> dict | list:
    return json.loads(path.read_text(encoding="utf-8"))


def test_mat423_contract_and_pre_v0_v0_evidence():
    subject = get_subject("MAT423")
    assert subject.title == "Linear Algebra I"
    assert subject.subject_type == "D"
    assert subject.status == "coming_soon"
    assert subject.strategy == "recycle"
    assert subject.course_codes == ("CS230",)
    assert subject.permissions["papers"]["allowed"] is True
    assert subject.permissions["papers"]["confirmed_by"] == "owner"
    assert subject.permissions["papers"]["confirmed_on"] == "2026-12-30"
    assert subject.permissions["scheme"]["allowed"] is False
    assert subject.permissions["slides"]["allowed"] is False
    assert subject.permissions["cloud_processing"]["allowed"] is True
    assert subject.permissions["publication"]["allowed"] is False
    assert subject.answers["sources"] == ["model_unofficial", "solver_verified"]
    assert subject.answers["answer_style"] == "math_notation_only"
    assert subject.answers["detail_level"] == "maximal"

    state = _load(ROOT / "subjects" / "MAT423" / "lifecycle_state.json")
    assert state["schema_version"] == 3
    assert state["playbook_version"] == "3.0"
    assert state["stages"]["pre_v0"]["status"] == "done"
    assert state["stages"]["V0_intake"]["status"] == "done"
    assert state["stages"]["V1_extract"]["status"] == "done"
    assert state["stages"]["V2_bank"]["status"] == "done"
    assert state["stages"]["V3_format"]["status"] == "done"
    assert state["stages"]["V4_answers"]["status"] == "done"
    assert state["stages"]["V5_seeds_1_3"]["status"] == "in_progress"
    for stage in ("V6_library", "V7_publish", "V8_close_out"):
        assert state["stages"][stage]["status"] == "pending"
    assert state["gates"]["A"]["status"] == "approved"
    assert state["gates"]["A"]["by"] == "owner"
    assert state["gates"]["A"]["on"] == "2026-12-30"
    assert state["gates"]["B"]["status"] == "pending"
    assert state["gates"]["C"]["status"] == "pending"
    assert state["lifecycle_status"] == "in_progress"
    assert state["stop_reason"] == "Gate B owner approval pending for seeds 1-3."
    assert state["stages"]["V4_answers"]["llm_cost_usd"] == 0.882127
    assert state["llm_cost"]["by_stage"]["V4_answers"] == 0.882127
    assert state["llm_cost"]["by_stage"]["V5_seeds_1_3"] == 0.0
    assert state["llm_cost"]["total_usd"] == 0.882127
    assert state["stages"]["V5_seeds_1_3"]["human_approval"] == {
        "required": True,
        "approved": False,
        "by": "",
        "on": "",
        "note": "",
    }
    assert state["stages"]["V5_seeds_1_3"]["blockers"] == [
        "Gate B owner approval pending for seeds 1-3."]
    assert state["answers"]["model_unofficial"] == 247
    assert state["bank"] == {
        "questions": 247,
        "approved": 247,
        "needs_fix": 0,
        "rejected": 0,
        "extracted": 0,
        "assets": 0,
        "duplicate_clusters": 0,
        "marks_total": 3300,
        "unresolved_references": 0,
    }
    for stage in ("pre_v0", "V0_intake", "V1_extract", "V2_bank",
                  "V3_format", "V4_answers", "V5_seeds_1_3"):
        for evidence in state["stages"][stage]["evidence"]:
            assert (ROOT / evidence).exists(), evidence

    summary = _load(TRACKING / "pre_v0_summary.json")
    assert summary["records_found"] == 35
    assert summary["unique_pdfs"] == 33
    assert summary["duplicate_records"] == 2
    assert summary["failures"] == 0
    assert summary["pages_total"] == 184
    assert len(list((ROOT / "data" / "papers" / "MAT423").glob("*.pdf"))) == 33
    assert (ROOT / "docs" / "archive" / "mat423_v1" / "subject_v1.json").is_file()
    assert (ROOT / "docs" / "archive" / "mat423_v1" / "lifecycle_state_v1.json").is_file()


def test_mat423_v1_mineru_extraction_complete():
    status = _load(TRACKING / "extraction_status.json")
    assert status["summary"]["papers_total"] == 33
    assert status["summary"]["done"] == 33
    assert status["summary"]["failed"] == 0
    assert status["summary"]["cost_usd"] == 0.0
    assert len(status["papers"]) == 33
    for entry in status["papers"].values():
        assert entry["status"] == "done"
        cache = Path(entry["cache_dir"])
        assert (cache / "review" / "normalized.json").is_file()
        assert (cache / "review" / "EXTRACTION_REPORT.md").is_file()
    provenance = _load(TRACKING / "parser_provenance.json")
    assert len(provenance) == 33
    assert all(row["parser"] == "mineru" for row in provenance)


def test_mat423_v2_bank_gate_a_approved():
    index = _load(BANK / "index.json")
    counts = index["counts"]
    assert counts["papers"] == 33
    assert counts["papers_missing"] == 0
    assert counts["papers_incomplete"] == 0
    assert counts["questions"] == 247
    assert counts["extracted"] == 0
    assert counts["needs_fix"] == 0
    assert counts["approved"] == 247
    assert counts["rejected"] == 0
    assert counts["marks_total"] == 3300
    assert counts["assets"] == 0
    assert counts["fallback_assets"] == 0
    assert counts["references"] == 0
    assert counts["unresolved_references"] == 0
    assert counts["duplicate_clusters"] == 0
    assert counts["near_duplicate_pairs"] == 121
    assert all(row["marks"] == 100 for row in index["papers"])
    for row in index["papers"]:
        year = int(row["paper"].split("-")[1])
        expected = 13 if year <= 2007 else (7 if year <= 2019 else 5)
        assert row["questions"] == expected, row["paper"]
        if year <= 2007:
            assert row["part_a_questions"] == 8
            assert row["part_b_questions"] == 5
    assert sum(row["questions"] for row in index["papers"]) == 247

    questions = list((BANK / "questions").glob("*.json"))
    assets = list((BANK / "assets").glob("*.json"))
    assert len(questions) == 247
    assert len(assets) == 0
    for path in questions:
        question = _load(path)
        assert validate_question(question, require_hash=True) == [], path.name
        assert question["status"] == "approved", path.name
        for part in question["parts"]:
            assert part["marks"] >= 0
            if part.get("subparts"):
                assert len([s["label"] for s in part["subparts"]]) == len(
                    {s["label"] for s in part["subparts"]}), path.name

    report = _load(BANK / "gate1_report.json")
    assert report["gate"] == "A"
    assert report["status"] == "approved"
    assert report["needs_fix"] == []
    assert report["owner_approval"]["required"] is True
    assert report["owner_approval"]["approved"] is True
    assert report["owner_approval"]["by"] == "owner"
    assert report["owner_approval"]["on"] == "2026-12-30"
    approvals = _load(BANK / "approvals.json")
    assert approvals["gate_a"]["status"] == "approved"
    assert approvals["gate_a"]["by"] == "owner"
    assert approvals["gate_a"]["on"] == "2026-12-30"
    assert approvals["by_qid"] == {}
    assert (REVIEW / "all.html").is_file()
    assert (REVIEW / "review_decisions.json").is_file()
    assert (REVIEW / "review_apply_report.json").is_file()
    assert (REVIEW / "review_apply_report.md").is_file()
    assert (REVIEW / "index.html").is_file()
    assert (REVIEW / "index_by_paper.html").is_file()
    assert (REVIEW / "marks.csv").is_file()
    assert (REVIEW / "index.html").read_text(encoding="utf-8").count(
        'class="question"') == 247

    unsure = _load(BANK / "unsure.json")
    assert len(unsure["items"]) == 12
    assert not [item for item in unsure["items"] if item.get("blocking")]
    assert any("No official MAT423 answer scheme" in item["item"]
               for item in unsure["items"] if not item.get("blocking"))


def test_mat423_v2_source_verified_corrections():
    audit = _load(ROOT / "src" / "subjects" / "mat423" / "mark_audit.json")
    assert len(audit["corrections"]) == 6
    assert len(audit["question_totals"]) == 2
    assert len(audit["add_subparts"]) == 1
    assert len(audit["add_parts"]) == 3
    assert len(audit["part_rewrites"]) == 30

    by_id = {path.stem: _load(path)
             for path in (BANK / "questions").glob("*.json")}

    # Early two-part structured papers (PART A 8 + PART B 5).
    assert [q["id"] for q in [by_id[f"MAT423-2004-MAR-A{n}"]
                              for n in range(1, 9)]
            if q["part"] == "A" and q["slot_hint"].startswith("A")]
    assert by_id["MAT423-2004-MAR-B3"]["marks"] == 14
    assert [(p["label"], p["marks"]) for p in
            by_id["MAT423-2004-MAR-B3"]["parts"]] == [
        ("a", 8), ("b", 2), ("c", 4)]
    assert by_id["MAT423-2004-MAR-B4"]["marks"] == 17
    assert [(s["label"], s["marks"]) for s in
            by_id["MAT423-2004-MAR-B4"]["parts"][1]["subparts"]] == [
        ("i", 1), ("ii", 5), ("iii", 1), ("iv", 2)]
    assert by_id["MAT423-2006-APR-B3"]["marks"] == 15
    assert by_id["MAT423-2006-APR-B3"]["parts"][-1]["label"] == "f"
    assert by_id["MAT423-2006-APR-B3"]["parts"][-1]["marks"] == 2
    assert by_id["MAT423-2007-APR-B3"]["marks"] == 16
    assert [(p["label"], p["marks"]) for p in
            by_id["MAT423-2007-APR-B3"]["parts"]] == [
        ("a", 2), ("b", 2), ("c", 7), ("d", 2), ("e", 1), ("f", 2)]
    assert by_id["MAT423-2007-OCT-A1"]["marks"] == 5
    assert by_id["MAT423-2007-OCT-A7"]["marks"] == 4
    assert [(p["label"], p["marks"]) for p in
            by_id["MAT423-2007-OCT-A3"]["parts"]] == [("a", 4), ("b", 3)]
    assert by_id["MAT423-2007-OCT-A5"]["marks"] == 5

    # Restored part/subpart structures and marks.
    assert by_id["MAT423-2015-JUN-Q1"]["marks"] == 10
    assert [(s["label"], s["marks"]) for s in
            by_id["MAT423-2015-JUN-Q1"]["parts"][0]["subparts"]] == [
        ("i", 2), ("ii", 2)]
    assert by_id["MAT423-2017-JUL-Q2"]["marks"] == 15
    assert [(s["label"], s["marks"]) for s in
            by_id["MAT423-2017-JUL-Q2"]["parts"][0]["subparts"]] == [
        ("i", 7), ("ii", 4)]
    assert by_id["MAT423-2017-JUL-Q5"]["marks"] == 13
    assert [(p["label"], p["marks"]) for p in
            by_id["MAT423-2017-JUL-Q5"]["parts"]] == [("a", 7), ("b", 6)]
    assert by_id["MAT423-2018-JAN-Q3"]["marks"] == 14
    assert [(s["label"], s["marks"]) for s in
            by_id["MAT423-2018-JAN-Q3"]["parts"][0]["subparts"]] == [
        ("i", 5), ("ii", 3)]
    assert by_id["MAT423-2018-JAN-Q3"]["parts"][1]["marks"] == 6
    assert by_id["MAT423-2018-JAN-Q6"]["marks"] == 16
    assert by_id["MAT423-2018-JAN-Q6"]["parts"][0]["marks"] == 5
    assert by_id["MAT423-2018-JAN-Q6"]["parts"][1]["marks"] == 11
    assert by_id["MAT423-2018-DEC-Q1"]["marks"] == 14
    assert [(p["label"], p["marks"]) for p in
            by_id["MAT423-2018-DEC-Q1"]["parts"]] == [("a", 6), ("b", 8)]
    assert [(s["label"], s["marks"]) for s in
            by_id["MAT423-2018-JUN-Q6"]["parts"][1]["subparts"]] == [
        ("i", 7), ("ii", 2), ("iii", 2), ("iv", 2)]
    assert by_id["MAT423-2019-JUN-Q3"]["marks"] == 13
    assert [(s["label"], s["marks"]) for s in
            by_id["MAT423-2019-JUN-Q3"]["parts"][0]["subparts"]] == [
        ("i", 3), ("ii", 5)]
    assert by_id["MAT423-2019-JUN-Q7"]["marks"] == 12
    assert [p["marks"] for p in by_id["MAT423-2019-JUN-Q7"]["parts"]] == [
        5, 5, 2]
    assert by_id["MAT423-2023-JUL-Q4"]["marks"] == 25
    assert [(s["label"], s["marks"]) for s in
            by_id["MAT423-2023-JUL-Q4"]["parts"][1]["subparts"]] == [
        ("i", 2), ("ii", 5), ("iii", 4)]
    assert [(s["label"], s["marks"]) for s in
            by_id["MAT423-2023-JUL-Q4"]["parts"][2]["subparts"]] == [
        ("i", 2), ("ii", 2), ("iii", 2)]
    assert by_id["MAT423-2024-JAN-Q2"]["marks"] == 27
    assert [(s["label"], s["marks"]) for s in
            by_id["MAT423-2024-JAN-Q2"]["parts"][2]["subparts"]] == [
        ("i", 4), ("ii", 2), ("iii", 2), ("iv", 4)]
    assert by_id["MAT423-2024-JAN-Q4"]["marks"] == 22
    assert [(s["label"], s["marks"]) for s in
            by_id["MAT423-2024-JAN-Q4"]["parts"][1]["subparts"]] == [
        ("i", 2), ("ii", 5), ("iii", 4)]
    assert by_id["MAT423-2025-FEB-Q5"]["marks"] == 23
    assert [p["marks"] for p in by_id["MAT423-2025-FEB-Q5"]["parts"][:3]] == [
        4, 2, 2]
    assert by_id["MAT423-2026-FEB-Q5"]["marks"] == 23
    assert [p["marks"] for p in by_id["MAT423-2026-FEB-Q5"]["parts"][:3]] == [
        4, 2, 2]
    assert "PROPERTIES OF THE" not in by_id["MAT423-2024-JUL-Q5"]["native_text"]
    assert "END OF QUESTIONS" not in by_id["MAT423-2021-JUL-Q5"]["native_text"]
    assert "TERBUKA" not in by_id["MAT423-2026-FEB-Q5"]["native_text"]
    assert "END OF QUESTION PAPER" not in by_id["MAT423-2026-FEB-Q5"]["native_text"]
    q3_b = by_id["MAT423-2022-FEB-Q3"]["parts"][1]["text"]
    assert (
        "P = \\begin{bmatrix} a & b & c \\\\ d & e & f \\\\ g & h & i "
        "\\end{bmatrix}" in q3_b)
    assert not list((BANK / "assets").glob("*.json"))
    state = _load(ROOT / "subjects" / "MAT423" / "lifecycle_state.json")
    assert state["gates"]["A"]["status"] == "approved"
    assert state["stages"]["V2_bank"]["status"] == "done"


def test_mat423_v3_format_and_templates():
    profile = _load(TRACKING / "format_profile.json")
    assert profile["total_marks"] == 100
    assert profile["duration"] == "3 HOURS"
    assert len(profile["current_format_papers"]) == 10
    assert profile["sections"][0]["questions"] == 5
    policy = profile["marks_policy"]
    assert policy["selection"] == "sum_exact_structured"
    assert policy["question_count"] == 5
    assert policy["tolerance"] is None
    assert policy["per_question_marks_range"] == [11, 27]
    assert "mathematics notation only" in (
        profile["formatting_rules"]["answer_style"])
    check = _load(TRACKING / "template_check.json")
    assert check["problems"] == []
    assert check["paper"]["problems"] == []
    assert check["scheme"]["problems"] == []
    assert "LINEAR ALGEBRA I" in check["paper"]["cover_text"]
    assert "five (5) questions" in check["paper"]["cover_text"]
    assert "3 HOURS" in check["paper"]["cover_text"]
    feasibility = _load(TRACKING / "feasibility.json")
    assert feasibility["distinct_seeds_without_reuse"] == 9
    assert feasibility["feasible_seeds"] == 20
    assert feasibility["question_slots"] == 5
    q_slot = feasibility["slot_roles"]["Q"]
    assert q_slot["valid_combinations_sum_100"] == 25190
    assert q_slot["marks_total_per_seed"] == 100
    for path in (
        ROOT / "data/reference/MAT423/MAT423 TEMPLATE.docx",
        ROOT / "data/reference/MAT423/MAT423 SCHEME.docx",
        ROOT / "data/reference/MAT423/coverpage_paper_v3.html",
        ROOT / "data/reference/MAT423/coverpage_scheme_v3.html",
        TRACKING / "templates_preview/paper_template_page_1.png",
        TRACKING / "templates_preview/scheme_template_page_1.png",
    ):
        assert path.is_file(), path


def test_mat423_v4_answers_math_notation_only():
    answers = _load(BANK / "answers.json")["by_qid"]
    report = _load(BANK / "answers_report.json")
    assert report["answer_style"] == "math_notation_only"
    assert report["detail_level"] == "maximal"
    assert report["questions"] == report["answered"] == report["usable"] == 247
    assert report["missing"] == []
    assert report["unusable"] == []
    assert report["provenance"] == {
        "official": 0,
        "solver_verified": 0,
        "model_unofficial": 247,
        "human_checked": 0,
    }
    assert report["answer_form_counts"] == {"math_notation_only": 247}
    assert report["model"] == "deepseek-flash"
    assert len(answers) == 247
    for qid, answer in answers.items():
        assert answer["usable"] is True, qid
        assert answer["provenance"] == "model_unofficial", qid
        assert answer["answer_style"] == "math_notation_only", qid
        assert answer["detail_level"] == "maximal", qid
        assert answer["marking_points_balanced"] is True, qid
        assert answer["subparts"], qid
        text = " ".join(str(sub.get("answer") or "")
                        for sub in answer["subparts"])
        assert "$$" in text, qid
        assert "\\boxed" in text, qid
        assert "```" not in text and "| ---" not in text, qid
        for sub in answer["subparts"]:
            assert _math_notation_errors(
                sub.get("label") or "",
                sub.get("answer") or "") == [], (qid, sub.get("label"))


def test_mat423_v4_cost_reconciliation():
    ledger = _load(TRACKING / "answers" / "cost_ledger.json")
    report = _load(BANK / "answers_report.json")
    recon = _load(TRACKING / "answers" / "cost_reconciliation.json")
    assert recon["discarded_cost_usd"] == 0.034463
    assert recon["answer_cost_usd"] == 0.847664
    assert recon["actual_cost_usd"] == 0.882127
    assert len(recon["regenerated_question_ids"]) == 12
    assert round(recon["answer_cost_usd"] + recon["discarded_cost_usd"],
                 6) == recon["actual_cost_usd"]
    assert ledger["cost_usd"] == 0.882127
    assert ledger["answer_cost_usd"] == 0.847664
    assert ledger["discarded_cost_usd"] == 0.034463
    assert ledger["calls"] == 247
    assert round(sum(row["cost_usd"] for row in ledger["by_question"]),
                 6) == ledger["answer_cost_usd"]
    assert report["cost_usd"] == 0.882127
    assert report["answer_cost_usd"] == 0.847664
    assert report["discarded_cost_usd"] == 0.034463
    assert "Cost reconciliation" in (
        TRACKING / "V4_REPORT.md").read_text(encoding="utf-8")


def test_mat423_v5_seeds_and_gate_b_package_pending():
    summary = _load(TRACKING / "build_summary.json")
    counts = summary["counts"]
    assert counts["seeds"] == 3
    assert counts["questions_per_seed"] == 5
    assert counts["marks_per_seed"] == 100
    assert counts["distinct_papers_per_seed"] == 5
    assert counts["slots_across_seeds"] == 15
    assert counts["unique_questions_across_seeds"] == 15
    assert counts["unique_clusters_across_seeds"] == 15
    assert counts["max_reuse_seed_1_3"] == 1
    assert counts["qa_problems"] == 0
    assert counts["model_unofficial_answers"] == 247
    assert counts["math_notation_only_answers"] == 247
    assert counts["boxed_questions"] == 247
    assert counts["display_questions"] == 247
    assert counts["v4_cost_usd"] == 0.882127
    feasibility = summary["feasibility"]
    assert feasibility["distinct_seeds_without_reuse"] == 9
    assert feasibility["feasible_seeds_with_cap"] == 20
    assert feasibility["valid_structured_combinations"] == 25190
    assert feasibility["plans_built_for_max_20"] == 20
    assert feasibility["library_size_policy"] == "min(20, feasible)"
    seen_ids = []
    for row in summary["seeds"]:
        seed = row["seed"]
        root = (ROOT / "outputs" / "review" / "mat423_v2" / "seeds"
                / f"seed_{seed:02d}")
        plan = _load(root / "plan.json")
        qa = _load(root / "qa.json")
        meta = _load(root / "meta.json")
        assert qa["problems"] == []
        assert plan["total_marks"] == 100
        assert plan["question_count"] == 5
        assert plan["distinct_papers"] == 5
        slots = plan["slots"]
        assert len(slots) == 5
        assert sum(slot["marks"] for slot in slots) == 100
        assert len({slot["question_id"] for slot in slots}) == 5
        assert len({slot["duplicate_cluster"] for slot in slots}) == 5
        assert len({slot["source_paper"] for slot in slots}) == 5
        seen_ids.extend(slot["question_id"] for slot in slots)
        assert meta["subject"] == "MAT423"
        assert meta["mode"] == "recycle"
        assert meta["document_version"] == 2
        assert meta["cost_usd"] == 0.0
        assert meta["total_marks"] == 100
        for name in ("paper.pdf", "scheme.pdf", "paper.docx", "scheme.docx"):
            assert (root / name).is_file(), (seed, name)
        with pymupdf.open(str(root / "paper.pdf")) as document:
            paper_text = " ".join(" ".join(page.get_text().split())
                                  for page in document)
            assert row["paper_pages"] == len(document)
        with pymupdf.open(str(root / "scheme.pdf")) as document:
            scheme_text = " ".join(" ".join(page.get_text().split())
                                   for page in document)
            assert row["scheme_pages"] == len(document)
        for marker in ("LINEAR ALGEBRA I", "MAT423", "QUESTION 1",
                       "QUESTION 5", "END OF QUESTION PAPER"):
            assert marker in paper_text, (seed, marker)
        for marker in ("LINEAR ALGEBRA I", "MAT423", "MARKING SCHEME",
                       "QUESTION 1", "QUESTION 5", "model_unofficial"):
            assert marker in scheme_text, (seed, marker)
        assert "$$" not in paper_text and "$$" not in scheme_text
        assert chr(92) not in paper_text, seed
        assert chr(92) not in scheme_text, seed
    assert len(seen_ids) == len(set(seen_ids)) == 15

    for path in (
        TRACKING / "V5_REPORT.md",
        TRACKING / "GATE_B_REPORT.md",
        TRACKING / "answer_sample_review.md",
        ROOT / "outputs" / "review" / "mat423_v2" / "GATE_B.md",
        ROOT / "outputs" / "review" / "mat423_v2" / "index.html",
        ROOT / "outputs" / "review" / "mat423_v2" / "feasibility.json",
    ):
        assert path.is_file(), path
    gate = (ROOT / "outputs" / "review" / "mat423_v2" / "GATE_B.md").read_text(
        encoding="utf-8")
    assert "pending owner approval" in gate
    assert "Gate B is **pending**" in gate
    assert "mathematics notation only" in gate
    index = (ROOT / "outputs" / "review" / "mat423_v2" / "index.html").read_text(
        encoding="utf-8")
    for seed in (1, 2, 3):
        assert f"seeds/seed_{seed:02d}/paper.pdf" in index
        assert f"seeds/seed_{seed:02d}/scheme.pdf" in index
    assert "pending owner approval" in index

    state = _load(ROOT / "subjects" / "MAT423" / "lifecycle_state.json")
    assert state["gates"]["B"]["status"] == "pending"
    assert state["gates"]["C"]["status"] == "pending"
    assert state["stages"]["V5_seeds_1_3"]["status"] == "in_progress"
    assert state["stages"]["V6_library"]["status"] == "pending"
    assert not (ROOT / "outputs" / "review" / "mat423_v2"
                / "gate_b_approval.json").exists()


def test_mat423_v5_rendering_helpers():
    from src.subjects.mat423 import assemble_v5 as assembler

    bs = chr(92)
    double = bs * 2
    raw = "a" + bs + " "
    normalised = assembler._normalise_math_spacing(raw)
    assert bs + " " not in normalised
    lines = assembler._split_display_lines(normalised)
    assert all(not line.rstrip().endswith(bs) for line in lines)

    set_builder = (
        bs + "left" + bs + "{" + bs + "left[" + bs + "begin{array}{l}"
        + "{0}" + double + "{1}" + bs + "end{array}" + bs + "right]"
        + bs + "right" + bs + "}")
    assert assembler._split_cases(set_builder) is None
    piecewise = (
        bs + "left" + bs + "{" + bs + "begin{array}{ll}"
        + "x & x>0" + double + "-x & x<0" + bs + "end{array}"
        + bs + "right.")
    parsed = assembler._split_cases(piecewise)
    assert parsed is not None
    assert len(parsed[1]) == 2
