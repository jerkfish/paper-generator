"""STA416 V3-V5 contract, seed and Gate B guards."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from src.subjects.lifecycle import load_state

ROOT = Path(__file__).resolve().parents[1]
TRACKING = ROOT / "data" / "tracking" / "sta416"
BANK = TRACKING / "bank"
REVIEW = ROOT / "outputs" / "review" / "sta416_v2"


def test_sta416_v3_format_and_v4_answers():
    state = load_state(ROOT, "STA416")
    assert state["stages"]["V3_format"]["status"] == "done"
    assert state["stages"]["V4_answers"]["status"] == "done"
    assert state["llm_cost"]["by_stage"]["V3_format"] == 0.0
    assert abs(state["llm_cost"]["by_stage"]["V4_answers"] - 0.441965) < 1e-9
    assert abs(state["llm_cost"]["total_usd"] - 0.441965) < 1e-9
    profile = json.loads(
        (TRACKING / "format_profile.json").read_text(encoding="utf-8"))
    assert profile["schema_version"] == 3
    section = profile["sections"][0]
    assert section["questions"] == 4
    assert section["marks_per_slot"] == [15, 13, 16, 16]
    assert section["marks_selection"] == "exact"
    assert profile["total_marks"] == 60
    assert profile["duration"] == "2 HOURS"
    assert profile["role_order"] == ["Q1", "Q2", "Q3", "Q4"]
    assert profile["marks_policy"]["selection"] == "exact"
    check = json.loads(
        (TRACKING / "template_check.json").read_text(encoding="utf-8"))
    assert check["problems"] == []
    assert (ROOT / "data" / "reference" / "STA416" /
            "STA416 TEMPLATE.docx").is_file()
    assert (ROOT / "data" / "reference" / "STA416" /
            "STA416 SCHEME.docx").is_file()
    feasibility = json.loads(
        (TRACKING / "feasibility.json").read_text(encoding="utf-8"))
    assert feasibility["distinct_seeds_without_reuse"] == 7
    assert feasibility["feasible_seeds"] == 20
    assert feasibility["current_format_questions"] == 28
    assert feasibility["current_format_paper_count"] == 7
    report = json.loads(
        (BANK / "answers_report.json").read_text(encoding="utf-8"))
    assert report["answered"] == 90
    assert report["usable"] == 90
    assert report["provenance"]["model_unofficial"] == 90
    assert abs(report["cost_usd"] - 0.441965) < 1e-9
    answers = json.loads(
        (BANK / "answers.json").read_text(encoding="utf-8"))["by_qid"]
    assert len(answers) == 90
    assert all(row.get("usable") for row in answers.values())
    assert all(row.get("provenance") == "model_unofficial"
               for row in answers.values())
    assert len(list((TRACKING / "answers" / "raw").glob("*.json"))) == 90
    ledger = json.loads(
        (TRACKING / "answers" / "cost_ledger.json").read_text(
            encoding="utf-8"))
    assert abs(ledger["cost_usd"] - 0.441965) < 1e-9
    assert (TRACKING / "V4_REPORT.md").is_file()
    assert (TRACKING / "answer_sample_review.md").is_file()


def test_sta416_v5_seeds_and_gate_b_package():
    from src.subjects.sta416 import assemble_v5, plugin, roles
    plans = assemble_v5.build_plans(20)
    assert len(plans) == 20
    first = plans[:3]
    assert [plan["total_marks"] for plan in first] == [60, 60, 60]
    ids = []
    clusters = []
    for plan in first:
        slots = plan["slots"]
        assert [slot["slot"] for slot in slots] == list(roles.ROLE_ORDER)
        assert [slot["marks"] for slot in slots] == [15, 13, 16, 16]
        assert len({slot["question_id"] for slot in slots}) == 4
        assert len({slot["source_paper"] for slot in slots}) == 4
        assert sum(slot["marks"] for slot in slots) == 60
        ids.extend(slot["question_id"] for slot in slots)
        clusters.extend(slot["duplicate_cluster"] for slot in slots)
    assert len(set(ids)) == 12
    assert len(set(clusters)) == 12
    assert first[0]["slots"][0]["question_id"] == "STA416-2024-JAN-Q1"
    assert first[0]["slots"][1]["question_id"] == "STA416-2025-FEB-Q2"
    assert first[0]["slots"][2]["question_id"] == "STA416-2023-JUL-Q3"
    assert first[0]["slots"][3]["question_id"] == "STA416-2023-FEB-Q4"
    for seed in (1, 2, 3):
        root = REVIEW / "seeds" / f"seed_{seed:02d}"
        for name in ("paper.docx", "paper.pdf", "scheme.docx", "scheme.pdf",
                     "plan.json", "qa.json", "meta.json", "evidence.json"):
            assert (root / name).is_file(), (seed, name)
        qa = json.loads((root / "qa.json").read_text(encoding="utf-8"))
        assert qa["problems"] == []
        assert qa["slots"] == 4
        plan = json.loads((root / "plan.json").read_text(encoding="utf-8"))
        assert plan == json.loads(
            (BANK / "plans" / f"seed_{seed:02d}.json").read_text(
                encoding="utf-8"))
        assert qa["total_marks"] == plan["total_marks"] == 60
        assert qa["paper_pages"] >= 4
        assert qa["scheme_pages"] >= 7
        meta = json.loads((root / "meta.json").read_text(encoding="utf-8"))
        assert meta["subject"] == "STA416"
        assert meta["cost_usd"] == 0.0
        assert meta["mode"] == "recycle"
    for path in (REVIEW / "index.html", REVIEW / "GATE_B.md",
                 REVIEW / "feasibility.json",
                 TRACKING / "V5_REPORT.md", TRACKING / "GATE_B_REPORT.md",
                 TRACKING / "build_summary.json"):
        assert path.is_file(), path
    summary = json.loads(
        (TRACKING / "build_summary.json").read_text(encoding="utf-8"))
    counts = summary["counts"]
    assert counts["seeds"] == 3
    assert counts["questions_per_seed"] == 4
    assert counts["marks_per_seed"] == [60, 60, 60]
    assert counts["distinct_papers_per_seed"] == 4
    assert counts["unique_questions_across_seeds"] == 12
    assert counts["unique_clusters_across_seeds"] == 12
    assert counts["max_reuse_seed_1_3"] == 1
    assert counts["qa_problems"] == 0
    assert abs(counts["v4_cost_usd"] - 0.441965) < 1e-9
    assert counts["v5_cost_usd"] == 0.0
    assert summary["feasibility"]["distinct_seeds_without_reuse"] == 7
    assert summary["feasibility"]["feasible_seeds_with_cap"] == 20
    assert summary["feasibility"]["plans_built_for_max_20"] == 20
    assert summary["feasibility"]["current_format_questions"] == 28
    state = load_state(ROOT, "STA416")
    assert state["stages"]["V5_seeds_1_3"]["status"] == "done"
    assert state["stages"]["V5_seeds_1_3"]["llm_cost_usd"] == 0.0
    assert state["stages"]["V5_seeds_1_3"]["human_approval"]["required"] is True
    assert state["stages"]["V5_seeds_1_3"]["human_approval"]["approved"] is True
    assert state["stages"]["V5_seeds_1_3"]["human_approval"]["by"] == "owner"
    assert state["gates"]["B"]["status"] == "approved"
    assert state["gates"]["B"]["by"] == "owner"
    assert state["gates"]["C"]["status"] == "approved"
    assert "complete" in state["stop_reason"].lower() or "published" in state["stop_reason"].lower()
    assert abs(state["llm_cost"]["total_usd"] - 0.441965) < 1e-9
    labels = plugin.topic_labels()
    assert labels["descriptive_statistics"] == "DESC"
    assert labels["correlation_regression"] == "REG"
    assert plugin.seed_cap() == 20
    assert plugin.library_seeds() == list(range(1, 21))


def test_sta416_new_standard_covers_and_seed_format():
    import docx

    from src.subjects.sta416.assemble_v5 import _docx_text

    reference = ROOT / "data" / "reference" / "STA416"
    paper_html = reference / "coverpage_paper_v3.html"
    scheme_html = reference / "coverpage_scheme_v3.html"
    assert paper_html.is_file()
    assert scheme_html.is_file()
    paper_source = paper_html.read_text(encoding="utf-8")
    scheme_source = scheme_html.read_text(encoding="utf-8")
    for marker in ("APPLIED PROBABILITY AND STATISTICS", "STA416",
                   "FEBRUARY 2026", "2 HOURS", "four (4) questions",
                   "two-page Appendix 1", "Statistical Table"):
        assert marker in paper_source
    for marker in ("APPLIED PROBABILITY AND STATISTICS", "STA416",
                   "FEBRUARY 2026", "MARKING SCHEME"):
        assert marker in scheme_source
    assert "four questions, Q1-Q4" in scheme_source
    for seed in (1, 2, 3):
        root = REVIEW / "seeds" / f"seed_{seed:02d}"
        paper_path = root / "paper.docx"
        scheme_path = root / "scheme.docx"
        paper = docx.Document(str(paper_path))
        scheme = docx.Document(str(scheme_path))
        paper_text = "\n".join(p.text for p in paper.paragraphs)
        scheme_text = "\n".join(p.text for p in scheme.paragraphs)
        paper_xml_text = _docx_text(paper_path)
        scheme_xml_text = _docx_text(scheme_path)
        for marker in ("APPLIED PROBABILITY AND STATISTICS", "STA416",
                       "FEBRUARY 2026", "four (4) questions", "2 HOURS"):
            assert marker in paper_xml_text, (seed, marker)
        for marker in ("QUESTION 1", "QUESTION 4", "END OF QUESTION PAPER"):
            assert marker in paper_text, (seed, marker)
        for marker in ("APPLIED PROBABILITY AND STATISTICS", "STA416",
                       "FEBRUARY 2026", "MARKING SCHEME NOTES"):
            assert marker in scheme_xml_text, (seed, marker)
        for marker in ("QUESTION 1", "QUESTION 4", "model_unofficial"):
            assert marker in scheme_text, (seed, marker)
        assert "Marking points" not in scheme_text
        assert "<table" not in paper_text
        assert "&nbsp;" not in paper_text
        paragraphs = paper.paragraphs
        start = next(index for index, paragraph in enumerate(paragraphs)
                     if paragraph.text.strip() == "QUESTION 1")
        for paragraph in paragraphs[start:]:
            if paragraph.text.strip():
                assert paragraph.paragraph_format.line_spacing == 1.5, (
                    seed, paragraph.text[:60])
        paragraphs = scheme.paragraphs
        start = next(index for index, paragraph in enumerate(paragraphs)
                     if paragraph.text.strip() == "QUESTION 1")
        for paragraph in paragraphs[start:]:
            if paragraph.text.strip():
                assert paragraph.paragraph_format.line_spacing == 1.5, (
                    seed, paragraph.text[:60])
        from docx.oxml.ns import qn
        for doc_obj in (paper, scheme):
            for table in doc_obj.tables:
                tbl_pr = table._tbl.tblPr
                tbl_w = tbl_pr.find(qn("w:tblW"))
                layout = tbl_pr.find(qn("w:tblLayout"))
                assert tbl_w is not None and tbl_w.get(qn("w:type")) == "pct"
                assert tbl_w.get(qn("w:w")) == "5000"
                assert layout is not None and layout.get(qn("w:type")) == "autofit"
                for row in table.rows:
                    for cell in row.cells:
                        for paragraph in cell.paragraphs:
                            if paragraph.text.strip():
                                assert paragraph.paragraph_format.line_spacing == 1.5, (
                                    seed, paragraph.text[:60])
        # Source tables and approved recreations are rendered natively.
        if seed == 1:
            assert len(paper.inline_shapes) >= 2
            assert "Ogive for Cloud Computing Score" in paper_text
            assert "Scatter Plot between Cocoa (%) and Price (RM)" in paper_text
        if seed == 2:
            assert "stem and leaf" in paper_text.lower()
        if seed == 3:
            assert len(paper.inline_shapes) >= 1
