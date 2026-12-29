"""CSC583 Artificial Intelligence Algorithms: v3 V3-V5 through Gate B."""
from __future__ import annotations

import json
from pathlib import Path

import docx
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn

from src.subjects.registry import get_subject

ROOT = Path(__file__).resolve().parents[1]
TRACKING = ROOT / "data" / "tracking" / "csc583"
BANK = TRACKING / "bank"
REVIEW = BANK / "review"
OUT = ROOT / "outputs" / "review" / "csc583_v2"


def _load(path: Path) -> dict | list:
    return json.loads(path.read_text(encoding="utf-8"))


def test_csc583_v3_format_and_templates():
    profile = _load(TRACKING / "format_profile.json")
    assert profile["subject"] == "CSC583"
    assert profile["era"] == "current"
    assert profile["total_marks"] == 100
    assert profile["duration"] == "3 HOURS"
    sections = {row["key"]: row for row in profile["sections"]}
    assert sections["A"]["questions"] == 15
    assert sections["A"]["marks_per_slot"] == [2] * 15
    assert sections["A"]["total_marks"] == 30
    assert sections["B"]["questions"] == 4
    assert sections["B"]["marks_selection"] == "sum_exact"
    assert sections["B"]["total_marks"] == 70
    assert (sum(sections["A"]["marks_per_slot"])
            + sections["B"]["total_marks"] == 100)
    assert len(profile["source_marks_by_paper"]) == 8
    assert all(marks == [20, 20, 20, 10]
               for marks in profile["source_marks_by_paper"].values())
    assert profile["marks_policy"]["tolerance"] is None
    assert "2023-2026" in profile["marks_policy"]["basis"]

    check = _load(TRACKING / "template_check.json")
    assert check["problems"] == []
    assert check["paper"]["xml_valid"] is True
    assert check["scheme"]["xml_valid"] is True
    assert check["paper"]["cover_text"]
    assert check["scheme"]["cover_text"]
    assert check["paper"]["images"] >= 1
    assert check["scheme"]["images"] >= 1
    for png in ("paper_template_page_1.png", "scheme_template_page_1.png"):
        assert (TRACKING / "templates_preview" / png).is_file()
    subject_data = _load(ROOT / "subjects" / "CSC583" / "subject.json")
    subject = get_subject("CSC583")
    assert subject.template_path == "data/reference/CSC583/CSC583 TEMPLATE.docx"
    assert subject_data["scheme_template_path"] == (
        "data/reference/CSC583/CSC583 SCHEME.docx")
    for rel in (subject.template_path, subject_data["scheme_template_path"],
                "data/reference/CSC583/coverpage_paper_v3.html",
                "data/reference/CSC583/coverpage_scheme_v3.html"):
        assert (ROOT / rel).is_file(), rel

    feasibility = _load(TRACKING / "feasibility.json")
    assert feasibility["distinct_seeds_without_reuse"] == 8
    assert feasibility["feasible_seeds"] == 20
    assert feasibility["slot_roles"]["B"]["valid_combinations_sum_70"] == 1680
    assert feasibility["total_approved_questions"] == 174
    state = _load(ROOT / "subjects" / "CSC583" / "lifecycle_state.json")
    assert state["stages"]["V3_format"]["status"] == "done"
    assert state["stages"]["V3_format"]["blockers"] == []
    assert state["stages"]["V3_format"]["llm_cost_usd"] == 0.0


def test_csc583_v4_answers():
    report = _load(BANK / "answers_report.json")
    assert report["subject"] == "CSC583"
    assert report["questions"] == 174
    assert report["answered"] == 174
    assert report["usable"] == 174
    assert report["missing"] == []
    assert report["unusable"] == []
    assert report["validation_errors"] == []
    assert report["provenance"] == {
        "official": 0, "solver_verified": 0,
        "model_unofficial": 174, "human_checked": 0}
    assert report["cost_usd"] == 0.190924
    assert report["model"] == "deepseek-flash"
    assert report["marking_points_replaced_with_part_allocation"] == []
    assert sum((report["answer_form_counts"] or {}).values()) == 174
    assert len(report["diagram_questions"]) == 31

    answers = _load(BANK / "answers.json")["by_qid"]
    assert len(answers) == 174
    objective = structured = 0
    for qid, answer in answers.items():
        if answer["question_type"] == "objective":
            objective += 1
            assert answer["answer_letter"] in {"A", "B", "C", "D"}
        else:
            structured += 1
        assert answer["provenance"] == "model_unofficial"
        assert answer["source"].startswith("model: deepseek-flash;")
        assert answer["confidence"] in {"high", "medium", "low"}
        assert answer["usable"] is True
        assert answer["marking_points_balanced"] is True
        assert answer["subparts"]
    assert objective == 120
    assert structured == 54
    assert len(list((TRACKING / "answers" / "raw").glob("*.json"))) == 174
    ledger = _load(TRACKING / "answers" / "cost_ledger.json")
    assert ledger["subject"] == "CSC583"
    assert ledger["cost_usd"] == report["cost_usd"]
    assert ledger["calls"] == 174
    assert (TRACKING / "answer_sample_review.md").is_file()
    assert len(list((TRACKING / "diagrams" / "all_check").glob("*.png"))) >= 46
    state = _load(ROOT / "subjects" / "CSC583" / "lifecycle_state.json")
    assert state["stages"]["V4_answers"]["status"] == "done"
    assert state["stages"]["V4_answers"]["llm_cost_usd"] == 0.190924
    assert state["answers"] == report["provenance"]


def test_csc583_v5_seeds_and_gate_b_pending():
    state = _load(ROOT / "subjects" / "CSC583" / "lifecycle_state.json")
    assert state["stages"]["V5_seeds_1_3"]["status"] == "in_progress"
    assert state["gates"]["B"]["status"] == "pending"
    assert "Gate B" in state["stop_reason"]
    summary = _load(TRACKING / "build_summary.json")
    assert summary["subject"] == "CSC583"
    counts = summary["counts"]
    assert counts["seeds"] == 3
    assert counts["questions_per_seed"] == 19
    assert counts["part_a_per_seed"] == 15
    assert counts["part_b_per_seed"] == 4
    assert counts["marks_per_seed"] == 100
    assert counts["part_a_marks_per_seed"] == 30
    assert counts["part_b_marks_per_seed"] == 70
    assert counts["distinct_papers_per_seed"] == 8
    assert counts["unique_questions_across_seeds"] == 57
    assert counts["unique_clusters_across_seeds"] == 57
    assert counts["qa_problems"] == 0
    assert counts["model_unofficial_answers"] == 174
    assert counts["v4_cost_usd"] == 0.190924
    assert summary["feasibility"]["distinct_seeds_without_reuse"] == 8
    assert summary["feasibility"]["feasible_seeds_with_cap"] == 20
    assert summary["feasibility"]["valid_structured_combinations"] == 1680

    assert (OUT / "index.html").is_file()
    assert (OUT / "GATE_B.md").is_file()
    assert (TRACKING / "V5_REPORT.md").is_file()
    assert (TRACKING / "GATE_B_REPORT.md").is_file()
    all_ids = []
    answers = _load(BANK / "answers.json")["by_qid"]
    for seed in (1, 2, 3):
        root = OUT / "seeds" / f"seed_{seed:02d}"
        plan = _load(root / "plan.json")
        qa = _load(root / "qa.json")
        meta = _load(root / "meta.json")
        assert qa["problems"] == []
        assert len(plan["slots"]) == 19
        parts = {part: [s for s in plan["slots"] if s["part"] == part]
                 for part in ("A", "B")}
        assert len(parts["A"]) == 15
        assert len(parts["B"]) == 4
        assert sum(s["marks"] for s in parts["A"]) == 30
        assert sum(s["marks"] for s in parts["B"]) == 70
        assert all(s["marks"] == 2 for s in parts["A"])
        assert all(s["marks"] in {10, 20} for s in parts["B"])
        assert len({s["source_paper"] for s in parts["B"]}) == 4
        assert len({s["source_paper"] for s in plan["slots"]}) == 8
        ids = [s["question_id"] for s in plan["slots"]]
        assert len(set(ids)) == 19
        clusters = [s["duplicate_cluster"] for s in plan["slots"]]
        assert len(set(clusters)) == 19
        for s in plan["slots"]:
            qid = s["question_id"]
            question = _load(BANK / "questions" / f"{qid}.json")
            assert question["status"] == "approved"
            answer = answers[qid]
            assert answer["usable"] is True
            assert answer["provenance"] == "model_unofficial"
            for aid in question.get("assets") or []:
                asset = _load(BANK / "assets" / f"{aid}.json")
                assert asset["verdict"] == "approved"
                assert Path(asset["path"]).is_file()
        assert (root / "paper.pdf").is_file()
        assert (root / "scheme.pdf").is_file()
        assert (root / "paper.docx").is_file()
        assert (root / "scheme.docx").is_file()
        assert meta["subject"] == "CSC583"
        assert meta["total_marks"] == 100
        assert meta["files"]["paper_pdf"].endswith("paper.pdf")
        all_ids.extend(ids)
    assert len(set(all_ids)) == 57


def test_csc583_v5_owner_layout_fixes():
    paper = docx.Document(str(OUT / "seeds" / "seed_01" / "paper.docx"))
    part = ""
    d_options = 0
    part_b_body = 0
    for paragraph in paper.paragraphs:
        text = paragraph.text.strip()
        if text.startswith("PART A"):
            part = "A"
            continue
        if text.startswith("PART B"):
            part = "B"
            continue
        if text == "END OF QUESTION PAPER":
            part = "end"
            continue
        if part == "A" and text.startswith("D."):
            assert paragraph.paragraph_format.space_after.pt == 12.0
            d_options += 1
        if part == "B":
            is_part = text.startswith(("a)", "b)", "c)", "d)", "e)"))
            is_stem = "Genetic algorithms (GA) have been applied" in text
            if is_part or is_stem:
                assert paragraph.alignment == WD_ALIGN_PARAGRAPH.JUSTIFY
                assert paragraph.paragraph_format.line_spacing == 1.5
                part_b_body += 1
    assert d_options == 15
    assert part_b_body >= 2

    scheme = docx.Document(str(OUT / "seeds" / "seed_01" / "scheme.docx"))
    children = list(scheme.element.body.iterchildren())

    def assert_spacing_15(element):
        assert element.tag == qn("w:p")
        spacing = element.find(".//" + qn("w:spacing"))
        assert spacing is not None
        assert spacing.get(qn("w:line")) == "360"
        assert spacing.get(qn("w:lineRule")) == "auto"

    table_indexes = [index for index, element in enumerate(children)
                     if element.tag == qn("w:tbl")]
    assert len(table_indexes) >= 1
    for index in table_indexes:
        assert_spacing_15(children[index - 1])
        assert_spacing_15(children[index + 1])

    drawing_indexes = [index for index, element in enumerate(children)
                       if list(element.iter(qn("w:drawing")))]
    assert len(drawing_indexes) >= 1
    for index in drawing_indexes:
        assert_spacing_15(children[index - 1])
        assert children[index + 1].tag == qn("w:p")
        assert_spacing_15(children[index + 2])
