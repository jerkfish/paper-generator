"""MAT421 V3-V5 contract, seed and Gate B guards."""
from __future__ import annotations

import json
from pathlib import Path

from src.subjects.lifecycle import load_state

ROOT = Path(__file__).resolve().parents[1]
BANK = ROOT / "data" / "tracking" / "mat421" / "bank"


def test_mat421_v3_format_and_v4_answers():
    state = load_state(ROOT, "MAT421")
    assert state["stages"]["V3_format"]["status"] == "done"
    assert state["stages"]["V4_answers"]["status"] == "done"
    assert state["llm_cost"]["by_stage"]["V3_format"] == 0.0
    assert abs(state["llm_cost"]["by_stage"]["V4_answers"] - 0.422211) < 1e-9
    assert abs(state["llm_cost"]["total_usd"] - 0.422211) < 1e-9
    tracking = ROOT / "data" / "tracking" / "mat421"
    profile = json.loads(
        (tracking / "format_profile.json").read_text(encoding="utf-8"))
    assert profile["schema_version"] == 3
    assert profile["sections"][0]["questions"] == 5
    assert profile["total_marks"] is None
    assert profile["sections"][0]["marks_selection"] == "ignored"
    assert profile["role_order"] == ["Q1", "Q2", "Q3", "Q4", "Q5"]
    assert profile["marks_policy"]["selection"] == "ignored"
    assert "not a 100 marks" in profile["marks_policy"]["basis"]
    check = json.loads(
        (tracking / "template_check.json").read_text(encoding="utf-8"))
    assert check["problems"] == []
    assert (ROOT / "data" / "reference" / "MAT421" /
            "MAT421 TEMPLATE.docx").is_file()
    assert (ROOT / "data" / "reference" / "MAT421" /
            "MAT421 SCHEME.docx").is_file()
    feasibility = json.loads(
        (tracking / "feasibility.json").read_text(encoding="utf-8"))
    assert feasibility["distinct_seeds_without_reuse"] == 17
    assert feasibility["feasible_seeds"] == 20
    assert feasibility["current_format_questions"] == 89
    report = json.loads(
        (BANK / "answers_report.json").read_text(encoding="utf-8"))
    assert report["answered"] == 136
    assert report["usable"] == 136
    assert report["provenance"]["model_unofficial"] == 136
    assert abs(report["cost_usd"] - 0.422211) < 1e-9
    answers = json.loads(
        (BANK / "answers.json").read_text(encoding="utf-8"))["by_qid"]
    assert len(answers) == 136
    assert all(row.get("usable") for row in answers.values())
    assert all(row.get("provenance") == "model_unofficial"
               for row in answers.values())
    assert len(list((tracking / "answers" / "raw").glob("*.json"))) == 136
    assert (tracking / "answers" / "cost_ledger.json").is_file()
    assert (tracking / "V4_REPORT.md").is_file()
    assert (tracking / "answer_sample_review.md").is_file()


def test_mat421_v5_seeds_and_gate_b_package():
    from src.subjects.mat421.assemble_v5 import (
        _has_baked_label, _split_display_lines, build_plans, clean_text)
    from src.subjects.mat421 import plugin, roles
    contaminated = (
        "Find the area.\nThe Ground Truth image displays a line.\n"
        "LIST OF FORMULAE\nRULES OF DIFFERENTIATION\n1. Product rule")
    cleaned = clean_text(contaminated)
    assert "RULES OF DIFFERENTIATION" not in cleaned
    assert "Ground Truth" not in cleaned
    assert cleaned == "Find the area."
    prose = "Find the linear approximation of f(x) at x0."
    assert clean_text(prose) == prose
    hint = ("\\left[ \\operatorname{Hint}: \\frac{d}{dx} "
            "\\left[ \\int_a^{g(x)} f(t) dt \\right] = f(g(x)) g'(x) "
            "\\right]")
    assert _split_display_lines(hint) == [hint]
    long_eq = ("f'(x) = \\lim_{h\\to 0} \\frac{A}{h} = "
               "\\lim_{h\\to 0} \\frac{B}{h} = \\lim_{h\\to 0} C "
               "= \\lim_{h\\to 0} D = E = F")
    assert len(_split_display_lines(long_eq)) >= 2
    asset = json.loads(
        (BANK / "assets" / "A-MAT421-2015-JUN-Q5-F2.json").read_text(
            encoding="utf-8"))
    assert _has_baked_label(asset) is True
    asset_f1 = json.loads(
        (BANK / "assets" / "A-MAT421-2015-JUN-Q5-F1.json").read_text(
            encoding="utf-8"))
    assert _has_baked_label(asset_f1) is False
    plans = build_plans(20)
    assert len(plans) == 20
    first = plans[:3]
    assert [plan["total_marks"] for plan in first] == [95, 85, 103]
    ids = []
    clusters = []
    for plan in first:
        slots = plan["slots"]
        assert [slot["slot"] for slot in slots] == list(roles.ROLE_ORDER)
        assert len({slot["question_id"] for slot in slots}) == 5
        assert len({slot["source_paper"] for slot in slots}) == 5
        assert sum(slot["marks"] for slot in slots) == plan["total_marks"]
        ids.extend(slot["question_id"] for slot in slots)
        clusters.extend(slot["duplicate_cluster"] for slot in slots)
    assert len(set(ids)) == 15
    assert len(set(clusters)) == 15
    assert first[0]["slots"][0]["question_id"] == "MAT421-2018-JAN-Q1"
    assert first[2]["asset_renumbering"] == "preserved_baked_labels"
    review = ROOT / "outputs" / "review" / "mat421_v2"
    for seed in (1, 2, 3):
        root = review / "seeds" / f"seed_{seed:02d}"
        for name in ("paper.docx", "paper.pdf", "scheme.docx", "scheme.pdf",
                     "plan.json", "qa.json", "meta.json", "evidence.json"):
            assert (root / name).is_file(), (seed, name)
        qa = json.loads((root / "qa.json").read_text(encoding="utf-8"))
        assert qa["problems"] == []
        assert qa["slots"] == 5
        plan = json.loads((root / "plan.json").read_text(encoding="utf-8"))
        assert plan == json.loads(
            (BANK / "plans" / f"seed_{seed:02d}.json").read_text(
                encoding="utf-8"))
        assert qa["total_marks"] == plan["total_marks"]
        assert qa["paper_pages"] >= 4
        assert qa["scheme_pages"] >= 9
        meta = json.loads((root / "meta.json").read_text(encoding="utf-8"))
        assert meta["subject"] == "MAT421"
        assert meta["cost_usd"] == 0.0
        assert meta["mode"] == "recycle"
    assert len(list((ROOT / "data" / "tracking" / "mat421" /
                     "diagrams" / "scheme").glob("*.png"))) >= 1
    summary = json.loads(
        (ROOT / "data" / "tracking" / "mat421" /
         "build_summary.json").read_text(encoding="utf-8"))
    assert summary["counts"]["qa_problems"] == 0
    assert summary["counts"]["marks_per_seed"] == [95, 85, 103]
    assert summary["counts"]["unique_questions_across_seeds"] == 15
    assert summary["counts"]["unique_clusters_across_seeds"] == 15
    assert summary["counts"]["v4_cost_usd"] == 0.422211
    assert summary["counts"]["v5_cost_usd"] == 0.0
    assert summary["feasibility"]["feasible_seeds_with_cap"] == 20
    assert summary["feasibility"]["plans_built_for_max_20"] == 20
    for path in (review / "index.html", review / "GATE_B.md",
                 review / "feasibility.json",
                 ROOT / "data" / "tracking" / "mat421" / "V5_REPORT.md",
                 ROOT / "data" / "tracking" / "mat421" / "GATE_B_REPORT.md"):
        assert path.is_file(), path
    sample = (ROOT / "data" / "tracking" / "mat421" /
              "answer_sample_review.md").read_text(encoding="utf-8")
    assert "model_unofficial" in sample
    assert "not reproduced by the labelled pentagon" in sample
    approval_path = review / "gate_b_approval.json"
    if approval_path.is_file():
        assert json.loads(approval_path.read_text(
            encoding="utf-8")).get("status") == "approved"
    state = load_state(ROOT, "MAT421")
    assert state["stages"]["V5_seeds_1_3"]["status"] == "done"
    assert state["stages"]["V5_seeds_1_3"]["llm_cost_usd"] == 0.0
    assert state["stages"]["V5_seeds_1_3"]["human_approval"]["required"] is True
    assert state["stages"]["V5_seeds_1_3"]["human_approval"]["approved"] is True
    assert state["gates"]["B"]["status"] == "approved"
    assert state["gates"]["B"]["by"] == "owner"
    assert state["gates"]["C"]["status"] == "approved"
    assert state["gates"]["C"]["by"] == "owner"
    assert "V6" in state["stop_reason"] or "Gate C" in state["stop_reason"]
    assert state["llm_cost"]["total_usd"] == 0.422211
    assert plugin.topic_labels()["applied_integration"] == "APPINT"
    assert plugin.seed_cap() == 20
    assert plugin.library_seeds() == list(range(1, 21))

def test_mat421_new_standard_covers_and_scheme_format():
    import docx
    from src.subjects.mat421.assemble_v5 import _docx_text

    reference = ROOT / "data" / "reference" / "MAT421"
    paper_html = reference / "coverpage_paper_v3.html"
    scheme_html = reference / "coverpage_scheme_v3.html"
    assert paper_html.is_file()
    assert scheme_html.is_file()
    assert "FINAL EXAMINATION" in paper_html.read_text(encoding="utf-8")
    assert "MARKING SCHEME" in scheme_html.read_text(encoding="utf-8")
    for name in ("MAT421 TEMPLATE.docx", "MAT421 SCHEME.docx"):
        assert (reference / name).is_file()
    template_check = json.loads(
        (ROOT / "data" / "tracking" / "mat421" /
         "template_check.json").read_text(encoding="utf-8"))
    assert template_check["problems"] == []
    review = ROOT / "outputs" / "review" / "mat421_v2"
    for seed in (1, 2, 3):
        root = review / "seeds" / f"seed_{seed:02d}"
        paper_path = root / "paper.docx"
        scheme_path = root / "scheme.docx"
        paper_text = _docx_text(paper_path)
        scheme_text = _docx_text(scheme_path)
        for marker in ("INSTRUCTIONS TO CANDIDATES", "DO NOT TURN THIS PAGE",
                       "This examination paper consists of",
                       "consists of", "printed pages"):
            assert marker in paper_text, (seed, marker)
        for marker in ("MARKING SCHEME NOTES", "FOR MARKERS' USE ONLY",
                       "This marking scheme consists of"):
            assert marker in scheme_text, (seed, marker)
        assert "Marking points" not in scheme_text
        paper = docx.Document(str(paper_path))
        paragraphs = paper.paragraphs
        start = next(index for index, paragraph in enumerate(paragraphs)
                     if paragraph.text.strip() == "QUESTION 1")
        for paragraph in paragraphs[start:]:
            if paragraph.text.strip():
                assert paragraph.paragraph_format.line_spacing == 1.5, (
                    seed, paragraph.text[:60])
        scheme = docx.Document(str(scheme_path))
        paragraphs = scheme.paragraphs
        start = next(index for index, paragraph in enumerate(paragraphs)
                     if paragraph.text.strip() == "QUESTION 1")
        for paragraph in paragraphs[start:]:
            if paragraph.text.strip():
                assert paragraph.paragraph_format.line_spacing == 1.5, (
                    seed, paragraph.text[:60])
        for table in scheme.tables:
            for row in table.rows:
                for cell in row.cells:
                    for paragraph in cell.paragraphs:
                        if paragraph.text.strip():
                            assert paragraph.paragraph_format.line_spacing == 1.5, (
                                seed, paragraph.text[:60])



def test_mat421_v6_library():
    from src.subjects.mat421.assemble_v5 import _docx_text

    web = ROOT / "outputs" / "web_cache" / "MAT421"
    manifest_path = web / "manifest.json"
    assert manifest_path.is_file()
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    counts = manifest["counts"]
    assert manifest["subject"] == "MAT421"
    assert manifest["title"] == "Calculus I"
    assert counts["seeds"] == 20
    assert counts["seed_cap"] == 20
    assert counts["questions_per_seed"] == 5
    assert counts["total_papers"] == 20
    assert counts["qa_problems"] == 0
    assert counts["seeds_with_internal_duplicates"] == []
    assert counts["over_cap_questions"] == []
    assert counts["max_question_reuse"] <= counts["reuse_cap"] == 4
    assert len(manifest["seeds"]) == 20
    assert [row["seed"] for row in manifest["seeds"]] == list(range(1, 21))
    for row in manifest["seeds"]:
        seed = row["seed"]
        root = web / f"seed_{seed:02d}"
        for name in ("paper.docx", "paper.pdf", "scheme.docx", "scheme.pdf",
                     "plan.json", "qa.json", "meta.json", "evidence.json"):
            assert (root / name).is_file(), (seed, name)
        qa = json.loads((root / "qa.json").read_text(encoding="utf-8"))
        assert qa["problems"] == [], (seed, qa["problems"])
        plan = json.loads((root / "plan.json").read_text(encoding="utf-8"))
        assert len(plan["slots"]) == 5
        assert [slot["slot"] for slot in plan["slots"]] == [
            "Q1", "Q2", "Q3", "Q4", "Q5"]
        assert row["total_marks"] == plan["total_marks"]
        assert row["distinct_papers"] == 5
        paper_text = _docx_text(root / "paper.docx")
        scheme_text = _docx_text(root / "scheme.docx")
        assert "This examination paper consists of" in paper_text
        assert "Marking points" not in scheme_text
        meta = json.loads((root / "meta.json").read_text(encoding="utf-8"))
        assert meta["subject"] == "MAT421"
        assert meta["mode"] == "recycle"
        assert meta["cost_usd"] == 0.0
        assert "2" in meta["document_versions"]
    for name in ("library_manifest.json", "library_manifest.md",
                 "reuse_report.json", "qa_summary.json"):
        assert (web / name).is_file(), name
    report = ROOT / "data" / "tracking" / "mat421" / "V6_REPORT.md"
    assert report.is_file()
    report_text = report.read_text(encoding="utf-8")
    assert "20" in report_text
    assert "Gate C" in report_text
    subject = json.loads(
        (ROOT / "subjects" / "MAT421" / "subject.json").read_text(
            encoding="utf-8"))
    assert subject["documents"]["versions"] == [2]
    assert subject["documents"]["v2_built_seeds"] == list(range(1, 21))
    assert "published library-only" in subject["documents"]["v2_publication"]
    assert "V8 complete" in subject["documents"]["v2_status"]
    state = load_state(ROOT, "MAT421")
    assert state["stages"]["V6_library"]["status"] == "done"
    assert state["stages"]["V6_library"]["llm_cost_usd"] == 0.0
    assert state["stages"]["V7_publish"]["status"] == "done"
    assert state["stages"]["V8_close_out"]["status"] == "done"
    assert state["lifecycle_status"] == "complete"
    assert state["gates"]["B"]["status"] == "approved"
    assert state["gates"]["C"]["status"] == "approved"
    assert state["gates"]["C"]["by"] == "owner"
    assert "complete" in state["stop_reason"].lower() or "published" in state["stop_reason"].lower()
    assert state["llm_cost"]["by_stage"]["V6_library"] == 0.0
    assert state["llm_cost"]["total_usd"] == 0.422211


def test_mat421_gate_c_publish_and_close_out():
    review = ROOT / "outputs" / "review" / "mat421_v2"
    approval = json.loads((review / "gate_c_approval.json").read_text(
        encoding="utf-8"))
    assert approval["status"] == "approved"
    assert approval["by"] == "owner"
    assert approval["on"] == "2026-12-22"
    assert (review / "GATE_C_REVIEW.md").is_file()
    assert (review / "GATE_C_REPORT.md").is_file()
    assert (review / "gate_c" / "index.html").is_file()
    assert (ROOT / "data" / "tracking" / "mat421" /
            "GATE_C_REPORT.md").is_file()
    bundle = ROOT / "outputs" / "public_bundle"
    manifest = json.loads(
        (bundle / "library" / "MAT421" / "manifest.json").read_text(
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
        (bundle / "subjects" / "MAT421" / "subject.json").read_text(
            encoding="utf-8"))
    assert subject_public["status"] == "available"
    assert subject_public["paper_count"] == 20
    assert subject_public["title"] == "Calculus I"
    subject = json.loads(
        (ROOT / "subjects" / "MAT421" / "subject.json").read_text(
            encoding="utf-8"))
    assert subject["status"] == "available"
    assert subject["permissions"]["publication"]["allowed"] is True
    assert subject["permissions"]["publication"]["confirmed_by"] == "owner"
    assert subject["permissions"]["publication"]["confirmed_on"] == "2026-12-22"
    for key in ("prebuild", "seed_cap", "library_seeds", "library_metadata"):
        assert key in subject["plugins"]
    state = load_state(ROOT, "MAT421")
    assert state["lifecycle_status"] == "complete"
    assert state["gates"]["A"]["status"] == "approved"
    assert state["gates"]["B"]["status"] == "approved"
    assert state["gates"]["C"]["status"] == "approved"
    assert state["stages"]["V7_publish"]["status"] == "done"
    assert state["stages"]["V8_close_out"]["status"] == "done"
    assert state["llm_cost"]["total_usd"] == 0.422211
    docs = (ROOT / "docs" / "MAT421.md").read_text(encoding="utf-8")
    assert "published library-only 2026-12-22 under Gate C" in docs
    assert "V8 close-out" in docs
    ledger = json.loads(
        (ROOT / "outputs" / "r2_quota_ledger.json").read_text(
            encoding="utf-8"))
    assert ledger["objects"] == 1183
    assert ledger["bytes"] == 352356049
