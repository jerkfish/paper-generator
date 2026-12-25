"""CSC435 Pre-V0–V5 contract, formatting, bank and seed guards."""
from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from src.subjects.lifecycle import load_state
from src.subjects.registry import get_subject

ROOT = Path(__file__).resolve().parents[1]
TRACKING = ROOT / "data" / "tracking" / "csc435"
BANK = TRACKING / "bank"
AUDIT = ROOT / "src" / "subjects" / "csc435" / "mark_audit.json"
REVIEW_OUT = ROOT / "outputs" / "review" / "csc435_v2"


def test_csc435_contract_and_lifecycle():
    subject = get_subject("CSC435")
    assert subject.title == "Object-Oriented Programming"
    assert subject.subject_type == "D"
    assert subject.strategy == "recycle"
    assert subject.status == "available"
    assert subject.variants["enabled"] is False
    perms = subject.permissions
    assert perms["papers"]["allowed"] is True
    assert perms["cloud_processing"]["allowed"] is True
    assert perms["scheme"]["allowed"] is False
    assert perms["slides"]["allowed"] is False
    assert perms["publication"]["allowed"] is True
    assert perms["publication"]["confirmed_by"] == "owner"
    assert perms["publication"]["confirmed_on"] == "2026-12-25"
    assert subject.template_path == (
        "data/reference/CSC435/CSC435 TEMPLATE.docx")
    raw_subject = json.loads((ROOT / "subjects" / "CSC435" / "subject.json")
                             .read_text(encoding="utf-8"))
    assert raw_subject["scheme_template_path"] == (
        "data/reference/CSC435/CSC435 SCHEME.docx")
    state = load_state(ROOT, "CSC435")
    assert state["schema_version"] == 3
    assert state["lifecycle_status"] == "complete"
    for stage in ("pre_v0", "V0_intake", "V1_extract", "V2_bank",
                  "V3_format", "V4_answers", "V5_seeds_1_3",
                  "V6_library", "V7_publish", "V8_close_out"):
        assert state["stages"][stage]["status"] == "done"
    assert state["gates"]["A"]["status"] == "approved"
    assert state["gates"]["A"]["by"] == "owner"
    assert state["gates"]["B"]["status"] == "approved"
    assert state["gates"]["B"]["by"] == "owner"
    assert state["gates"]["C"]["status"] == "approved"
    assert state["gates"]["C"]["by"] == "owner"
    assert state["gates"]["C"]["on"] == "2026-12-25"
    assert state["bank"]["questions"] == 542
    assert state["bank"]["approved"] == 542
    assert state["bank"]["needs_fix"] == 0
    assert state["bank"]["rejected"] == 0
    assert state["bank"]["assets"] == 145
    assert state["bank"]["duplicate_clusters"] == 1
    assert state["answers"]["model_unofficial"] == 542
    assert state["answers"]["official"] == 0
    assert state["llm_cost"]["by_stage"]["V4_answers"] > 0
    assert state["llm_cost"]["total_usd"] == pytest.approx(
        state["llm_cost"]["by_stage"]["V4_answers"], abs=1e-9)
    assert state["llm_cost"]["by_stage"]["V3_format"] == 0.0
    assert state["llm_cost"]["by_stage"]["V5_seeds_1_3"] == 0.0
    assert state["llm_cost"]["by_stage"]["V6_library"] == 0.0
    assert state["llm_cost"]["by_stage"]["V7_publish"] == 0.0
    assert state["llm_cost"]["by_stage"]["V8_close_out"] == 0.0
    assert len(state["parser_provenance"]) == 26
    assert "Complete" in state["stop_reason"]
    assert not any(item.get("blocking") for item in state["unsure"])
    assert raw_subject["status"] == "available"
    assert raw_subject["documents"]["versions"] == [2]
    assert raw_subject["documents"]["v2_built_seeds"] == list(range(1, 21))
    assert raw_subject["documents"]["v2_status"] == (
        "V8 complete; published library-only under Gate C")
    assert "published library-only on 2026-12-25 under Gate C" in (
        raw_subject["documents"]["v2_publication"])
    for plugin in ("prebuild", "seed_cap", "library_seeds",
                   "library_metadata"):
        assert plugin in raw_subject["plugins"]


def test_csc435_parser_helpers_and_audit_config():
    from src.subjects.csc435.bank_build import (
        _extract_marks, _image_label, _is_watermark_image,
        _mcq_option_letters, _strip_code_fence)

    text = "int value[] = {4,6,7,8}; (2 marks)"
    cleaned, marks = _extract_marks(text)
    assert marks == [2] and "marks" not in cleaned
    assert _extract_marks("(2 ½ marks)") == ("", [2.5])
    assert _extract_marks("(2 $\\frac{1}{2}$ marks)") == ("", [2.5])
    assert _strip_code_fence("```java\nint x = 1;\n```") == "int x = 1;"
    assert _strip_code_fence("<div>a<br/>b</div>") == "a\nb"
    assert _image_label("Figure 2.0: output") == "Figure 2.0"
    assert _image_label("Table 1: charges") == "Table 1"
    assert _mcq_option_letters("A.Object codes B. x C. y D. z") == {
        "A", "B", "C", "D"}
    watermark = (ROOT / "data" / "tracking" / "csc435" / "mineru" /
                 "CSC435-2026-FEB" / "vlm_c51270358e" / "images" /
                 "2ef1b6b6d8524c5148b2e95554d8cf6d344114bf1d2c3961a5dc1d378684af5e.jpg")
    if watermark.is_file():
        assert _is_watermark_image(watermark) is True
    audit = json.loads(AUDIT.read_text(encoding="utf-8"))
    assert audit["subject"] == "CSC435"
    assert len(audit["corrections"]) == 6
    assert len(audit["part_a_repairs"]) == 16
    assert len(audit["block_repairs"]) == 3
    assert len(audit["block_moves"]) == 2
    assert len(audit["add_parts"]) == 1
    assert len(audit["question_totals"]) == 1
    for group in ("corrections", "part_a_repairs", "block_repairs",
                  "block_moves", "add_parts", "question_totals",
                  "section_meta"):
        for entry in audit.get(group) or []:
            evidence = entry.get("evidence")
            assert evidence, (group, entry)
            assert (ROOT / evidence).is_file(), (group, evidence)


def test_csc435_bank_is_complete_and_clean():
    index_path = BANK / "index.json"
    if not index_path.is_file():
        pytest.skip("private CSC435 V2 bank is not present")
    index = json.loads(index_path.read_text(encoding="utf-8"))
    counts = index["counts"]
    assert counts["papers"] == 26
    assert counts["papers_missing"] == 0
    assert counts["papers_incomplete"] == 0
    assert counts["questions"] == 542
    assert counts["extracted"] == 0
    assert counts["approved"] == 542
    assert counts["needs_fix"] == 0
    assert counts["rejected"] == 0
    assert counts["marks_total"] == 2600
    assert counts["assets"] == 145
    assert counts["rejected_assets"] == 1
    assert counts["references"] == 42
    assert counts["unresolved_references"] == 0
    assert counts["duplicate_clusters"] == 1
    assert counts["near_duplicate_pairs"] == 25
    assert counts["unsure"] == 1
    assert len(index["papers"]) == 26
    assert all(row["marks"] == 100 for row in index["papers"])
    assert sum(row["part_a_questions"] for row in index["papers"]) == 430
    assert sum(row["part_b_questions"] for row in index["papers"]) == 112
    assert all(row["part_a_questions"] == row["part_a"]["expected_count"]
               for row in index["papers"])
    assert all(row["part_b_questions"] == row["part_b_expected"]
               for row in index["papers"])
    paper_2024 = next(row for row in index["papers"]
                      if row["paper"] == "CSC435-2024-JAN")
    assert paper_2024["part_b_expected"] == 3
    assert paper_2024["part_b_found"] == 3

    from src.bank.schema import validate_asset, validate_question
    question_files = sorted((BANK / "questions").glob("*.json"))
    assert len(question_files) == 542
    statuses = {"approved": 0, "needs_fix": 0, "rejected": 0, "extracted": 0}
    for path in question_files:
        question = json.loads(path.read_text(encoding="utf-8"))
        assert validate_question(question, require_hash=True) == []
        assert question["status"] in statuses
        statuses[question["status"]] += 1
    assert statuses == {
        "approved": 542, "needs_fix": 0, "rejected": 0, "extracted": 0}
    asset_files = sorted((BANK / "assets").glob("*.json"))
    assert len(asset_files) == 146
    verdicts = {"pending": 0, "approved": 0, "rejected": 0}
    for path in asset_files:
        asset = json.loads(path.read_text(encoding="utf-8"))
        assert validate_asset(asset) == []
        assert asset["path"] and Path(asset["path"]).is_file()
        assert asset["verdict"] in verdicts
        verdicts[asset["verdict"]] += 1
    assert verdicts == {"pending": 0, "approved": 145, "rejected": 1}
    review = (BANK / "review" / "index.html").read_text(encoding="utf-8")
    assert review.count('class="question"') == 542
    assert review.count('class="asset"') == 145
    all_review = (BANK / "review" / "all.html").read_text(encoding="utf-8")
    assert all_review.count('class="question"') == 542
    assert all_review.count('class="asset"') == 145
    assert len(list((BANK / "review" / "owner_recreations").glob("*.html"))) == 78
    assert len(list((BANK / "review" / "owner_recreations").glob("*.png"))) == 78
    assert (BANK / "review" / "index_by_paper.html").is_file()
    assert (BANK / "review" / "marks.csv").is_file()
    for name in ("ROUND2.md", "ROUND3.md", "round2.html", "round3.html",
                 "review_decisions.json", "review_decisions_round2.json",
                 "review_decisions_round3.json", "review_apply_report.json",
                 "review_apply_report_round2.json",
                 "review_apply_report_round3.json"):
        assert (BANK / "review" / name).is_file(), name
    approvals = json.loads((BANK / "approvals.json").read_text(encoding="utf-8"))
    assert approvals["gate_a"]["status"] == "approved"
    assert approvals["gate_a"]["by"] == "owner"
    report = json.loads((BANK / "gate1_report.json").read_text(
        encoding="utf-8"))
    assert report["status"] == "approved"
    assert report["review_round"] == 3
    assert report["needs_fix"] == []
    assert report["owner_approval"]["required"] is True
    assert report["owner_approval"]["approved"] is True
    assert (BANK / "gate1_report.md").is_file()
    duplicates = json.loads((BANK / "duplicates.json").read_text(
        encoding="utf-8"))
    assert len(duplicates["exact"]) == 1
    assert set(duplicates["exact"][0]["ids"]) == {
        "CSC435-2025-FEB-A06", "CSC435-2025-JUL-A06"}
    unsure = json.loads((BANK / "unsure.json").read_text(encoding="utf-8"))
    assert len(unsure["items"]) == 1
    assert unsure["items"][0]["blocking"] is False


def test_csc435_source_corrections_and_assets():
    if not (BANK / "questions" / "CSC435-2013-DEC-A09.json").is_file():
        pytest.skip("private CSC435 V2 bank is not present")

    def load(qid: str) -> dict:
        return json.loads(
            (BANK / "questions" / f"{qid}.json").read_text(encoding="utf-8"))

    q = load("CSC435-2013-DEC-A09")
    assert q["marks"] == 2 and q["status"] == "approved"
    assert "advantages of Polymorphism" in q["native_text"]
    q = load("CSC435-2025-JUL-A16")
    assert "try blocks" in q["native_text"] and q["marks"] == 2
    q = load("CSC435-2026-JUL-A06")
    assert q["status"] == "approved"
    assert "a) A1" in q["native_text"] and "d) D4" in q["native_text"]
    q = load("CSC435-2026-JUL-A05")
    assert "a) A1" not in q["native_text"]
    q = load("CSC435-2026-JUL-A16")
    assert "Device[] device = new Device[4];" in q["native_text"]
    assert "a) II only." in q["native_text"]
    q = load("CSC435-2026-JUL-Q3")
    assert "3Amirul Courier Services" in q["native_text"]
    assert q["marks"] == 15 and q["status"] == "approved"

    q = load("CSC435-2013-JUN-Q3")
    assert q["marks"] == 17
    assert [(p["label"], p["marks"]) for p in q["parts"][:3]] == [
        ("a", 3), ("b", 2.5), ("c", 2.5)]
    q = load("CSC435-2008-APR-Q6")
    assert q["marks"] == 12 and q["status"] == "approved"
    q = load("CSC435-2014-DEC-Q3")
    assert q["marks"] == 15
    assert q["parts"][0]["subparts"][1]["marks"] == 11
    q = load("CSC435-2014-DEC-Q5")
    assert q["marks"] == 15
    assert [(p["label"], p["marks"]) for p in q["parts"]] == [
        ("a", 4), ("b", 4), ("c", 4), ("d", 3)]
    q = load("CSC435-2016-DEC-Q3")
    assert q["marks"] == 15
    assert q["parts"][0]["subparts"][1]["marks"] == 4
    q = load("CSC435-2016-DEC-Q4")
    assert q["marks"] == 15
    assert q["parts"][1]["subparts"][2]["marks"] == 4
    q = load("CSC435-2016-JUN-Q5")
    assert q["marks"] == 15
    assert [(p["label"], p["marks"]) for p in q["parts"]] == [
        ("a", 1), ("b", 3), ("c", 11)]
    q = load("CSC435-2019-JUN-Q5")
    assert q["marks"] == 15
    assert [p["label"] for p in q["parts"]] == ["a", "b", "c"]
    assert "exception handling" in q["parts"][2]["text"].lower()
    q = load("CSC435-2022-FEB-Q2")
    assert q["marks"] == 30
    assert q["parts"][1]["subparts"][2]["marks"] == 6
    q = load("CSC435-2022-FEB-Q3")
    assert q["marks"] == 15 and q["unresolved_refs"] == []
    assert "Figure 3" in [a["label"] for a in
                          (json.loads((BANK / "assets" / f"{aid}.json")
                                      .read_text(encoding="utf-8"))
                           for aid in q["assets"])]
    q = load("CSC435-2025-JUL-Q1")
    assert q["marks"] == 15
    assert [(s["label"], s["marks"])
            for s in q["parts"][0]["subparts"]] == [
        ("i", 2), ("ii", 2), ("iii", 3)]
    assert [(s["label"], s["marks"])
            for s in q["parts"][1]["subparts"]] == [
        ("i", 1), ("ii", 3), ("iii", 4)]
    q = load("CSC435-2025-JUL-Q3")
    assert q["marks"] == 15 and q["unresolved_refs"] == []
    assert len(q["assets"]) == 3
    q = load("CSC435-2023-FEB-A01")
    assert q["status"] == "approved" and q["marks"] == 2
    assert q["marks_basis"]["section_total_source"] == "inferred_standard"
    assert q["marks_complete"] is False
    assert "inferred 2-mark" in q["review_note_text"]
    assert load("CSC435-2023-FEB-A04")["status"] == "approved"

    # Gate A rounds 1-3 owner review application
    q = load("CSC435-2012-JUN-Q2")
    assert q["status"] == "approved"
    f1 = json.loads((BANK / "assets" / "A-CSC435-2012-JUN-Q2-F1.json")
                    .read_text(encoding="utf-8"))
    assert f1["verdict"] == "approved" and "retained" in f1["review_note_text"]
    q = load("CSC435-2014-DEC-Q4")
    assert q["assets"] == [
        "A-CSC435-2014-DEC-Q4-T1", "A-CSC435-2014-DEC-Q4-T2"]
    t3 = json.loads((BANK / "assets" / "A-CSC435-2014-DEC-Q4-T3.json")
                    .read_text(encoding="utf-8"))
    assert t3["verdict"] == "rejected"
    assert t3["merged_into"] == "A-CSC435-2014-DEC-Q4-T2"
    q = load("CSC435-2023-FEB-Q3")
    assert q["status"] == "approved"
    assets = {aid: json.loads((BANK / "assets" / f"{aid}.json")
                              .read_text(encoding="utf-8"))
              for aid in q["assets"]}
    assert assets["A-CSC435-2023-FEB-Q3-F1"]["verdict"] == "approved"
    assert assets["A-CSC435-2023-FEB-Q3-F1"]["selected_treatment"] == (
        "original_crop_fallback")
    assert assets["A-CSC435-2023-FEB-Q3-C1"]["selected_treatment"] == (
        "html_recreation")
    assert assets["A-CSC435-2023-FEB-Q3-C1"]["verdict"] == "approved"
    for qid, aid in (
            ("CSC435-2014-DEC-Q2", "A-CSC435-2014-DEC-Q2-T2"),
            ("CSC435-2015-JUN-Q2", "A-CSC435-2015-JUN-Q2-T1")):
        assert load(qid)["status"] == "approved"
        asset = json.loads((BANK / "assets" / f"{aid}.json")
                           .read_text(encoding="utf-8"))
        assert asset["selected_treatment"] == "original_crop_fallback"
        assert asset["verdict"] == "approved"
        assert "original crop retained" in asset["review_note_text"]
    for qid, aid in (
            ("CSC435-2018-DEC-Q4", "A-CSC435-2018-DEC-Q4-F1"),
            ("CSC435-2019-JUN-A12", "A-CSC435-2019-JUN-A12-F1")):
        assert load(qid)["status"] == "approved"
        asset = json.loads((BANK / "assets" / f"{aid}.json")
                           .read_text(encoding="utf-8"))
        assert asset["review_choice"] == "use_recreation"
        assert asset["selected_treatment"] == "html_recreation"
        assert asset["verdict"] == "approved"
    q = load("CSC435-2013-JUN-Q6")
    assert q["status"] == "approved"
    asset = json.loads((BANK / "assets" / "A-CSC435-2013-JUN-Q6-T1.json")
                       .read_text(encoding="utf-8"))
    assert asset["selected_treatment"] == "html_recreation"
    assert asset["verdict"] == "approved"
    assert Path(asset["path"]).is_file()


def test_csc435_v3_format_and_templates():
    if not (TRACKING / "format_profile.json").is_file():
        pytest.skip("CSC435 V3 profile is not present")
    profile = json.loads((TRACKING / "format_profile.json").read_text(
        encoding="utf-8"))
    assert profile["era"] == "current"
    assert profile["total_marks"] == 100
    assert profile["duration"] == "3 HOURS"
    sections = {section["key"]: section for section in profile["sections"]}
    assert sections["A"]["questions"] == 20
    assert sections["A"]["marks_per_slot"] == [2] * 20
    assert sections["B"]["questions"] == 3
    assert sections["B"]["marks_per_slot"] == [15, 30, 15]
    rules = profile["formatting_rules"]
    assert rules["line_spacing"] == 1.5
    assert "VS Code Light+" in rules["code_blocks"]["treatment"]
    assert "plain black indented text" in rules["code_blocks"]["treatment"]
    assert rules["code_blocks"]["font"] == "Consolas"
    assert "CLI" in rules["cli_output"]["treatment"]
    assert "Notepad window style" in rules["notepad_txt_figures"]["treatment"]
    assert "native Word tables" in rules["tables"]["treatment"]
    assert "Roman-numbered" in rules["roman_statements"]
    assert "ANSWER KEY" in rules["scheme_part_a"]
    palette = json.loads((TRACKING / "code_palette.json").read_text(
        encoding="utf-8"))
    assert palette["code"]["theme"] == "VS Code Light+"
    check = json.loads((TRACKING / "template_check.json").read_text(
        encoding="utf-8"))
    assert check["problems"] == []
    assert check["paper"]["xml_valid"] is True
    assert check["scheme"]["xml_valid"] is True
    for name in ("CSC435 TEMPLATE.docx", "CSC435 SCHEME.docx"):
        assert (ROOT / "data" / "reference" / "CSC435" / name).is_file()
    feasibility = json.loads((TRACKING / "feasibility.json").read_text(
        encoding="utf-8"))
    assert feasibility["distinct_seeds_without_reuse"] == 9
    assert feasibility["feasible_seeds"] == 20
    assert feasibility["slot_roles"]["A"]["questions"] == 430
    assert {role: feasibility["slot_roles"][role]["questions"]
            for role in ("Q1", "Q2", "Q3")} == {
        "Q1": 9, "Q2": 9, "Q3": 9}


def test_csc435_v4_answers_complete():
    if not (BANK / "answers_report.json").is_file():
        pytest.skip("CSC435 V4 answers are not present")
    report = json.loads((BANK / "answers_report.json").read_text(
        encoding="utf-8"))
    assert report["questions"] == 542
    assert report["answered"] == 542
    assert report["usable"] == 542
    assert report["missing"] == []
    assert report["unusable"] == []
    assert report["provenance"] == {
        "official": 0, "solver_verified": 0, "model_unofficial": 542,
        "human_checked": 0}
    assert report["cost_usd"] > 0
    ledger = json.loads((TRACKING / "answers" / "cost_ledger.json")
                        .read_text(encoding="utf-8"))
    assert ledger["calls"] == 542
    assert ledger["cost_usd"] == pytest.approx(report["cost_usd"], abs=1e-6)
    answers = json.loads((BANK / "answers.json").read_text(
        encoding="utf-8"))["by_qid"]
    assert len(answers) == 542
    assert all(answer["usable"] for answer in answers.values())
    assert all(answer["provenance"] == "model_unofficial"
               for answer in answers.values())
    assert any("```java" in str(sub.get("answer") or "")
               for aid, answer in answers.items()
               if not aid.endswith(tuple(f"-A{i:02d}" for i in range(1, 21)))
               for sub in answer.get("subparts") or [])
    assert any("```text" in str(sub.get("answer") or "")
               for answer in answers.values()
               for sub in answer.get("subparts") or [])
    assert (TRACKING / "V4_REPORT.md").is_file()
    assert (TRACKING / "answer_sample_review.md").is_file()


def test_csc435_v5_formatting_rules_and_special_cases():
    from src.subjects.csc435 import assemble_v5 as a
    from src.subjects.csc435 import text_assets

    # .txt / Notepad assets are rendered in Notepad-window style, not
    # console code blocks; extracted tables have native cell rows.
    assets = {
        path.stem: json.loads(path.read_text(encoding="utf-8"))
        for path in (BANK / "assets").glob("*.json")
    }
    for aid in ("A-CSC435-2026-FEB-Q3-F1", "A-CSC435-2012-JUN-Q5-F1",
                "A-CSC435-2013-DEC-Q5-T1", "A-CSC435-2023-FEB-Q3-F1"):
        if aid in assets:
            assert text_assets.is_text_block_asset(assets[aid]) is True
            assert text_assets.extract_text_lines(assets[aid])
    if "A-CSC435-2023-FEB-Q3-F1" in assets:
        lines = text_assets.extract_text_lines(
            assets["A-CSC435-2023-FEB-Q3-F1"])
        assert lines[0] == "Profit earned for each delivery"
        assert any("RM4.94" in line for line in lines)
    assert a.format_java_code(["public class A {", "int x;", "}"]) == [
        "public class A {", "    int x;", "}"]

    questions = a._questions()
    if not questions:
        pytest.skip("private CSC435 bank is not present")
    stem, options = a._find_options(
        questions["CSC435-2009-APR-A09"]["native_text"])
    assert options["D"] == "III, IV"
    assert "Questions number" not in options["D"]
    stem, options = a._find_options(
        questions["CSC435-2015-DEC-A09"]["native_text"])
    segments = a._segments_for_text(a.clean_text(stem))
    assert any(kind == "code" and "Graduate g = new Student();" in payload
               for kind, payload in segments)
    assert options == {
        "A": "II only", "B": "I, III and IV.",
        "C": "I, II and III.", "D": "None"}
    stripped = a._strip_inline_samples(
        questions["CSC435-2025-FEB-Q3"]["parts"][0]["text"],
        questions["CSC435-2025-FEB-Q3"])
    assert "Expenses - Notepad" not in stripped
    assert "Uni IT Sdn Bhd;CR124" not in stripped
    # Duplicate Table 1 labels in 2019-JUN-Q4 are resolved in order.
    q = questions["CSC435-2019-JUN-Q4"]
    slot = {"question_id": q["id"], "asset_labels": {}, "slot": "Q1"}
    a._compute_asset_labels([slot], questions)
    new_labels = [info["new"] for info in slot["asset_labels"].values()]
    assert new_labels == ["Table 1", "Table 2", "Table 3"]
    # False-positive braces in LaTeX bullets are not code.
    segments = a._segments_for_text(
        "- The delivery zone is determined by the $4^{th}$ and $5^{th}$ "
        "character of the tracking ID.")
    assert all(kind != "code" for kind, _payload in segments)
    # Roman-numbered statements stay prose, never a code block.
    roman = "I. Employee(String, int, int, float);\nII. Employee();\n" \
            "III. Employee(int, char, double);\nIV. Employ(double, double);"
    segments = a._segments_for_text(roman)
    assert all(kind != "code" for kind, _payload in segments)
    assert not a._is_code_line("I. Employee(String, int, int, float);")
    # Option prose mentioning "class"/"String" is not code; code options are
    # plain indentation-only text (not rendered as code blocks).
    assert a._option_looks_code(
        "The first statement in class of DoSomething.") is False
    assert a._option_looks_code("A class can be assumed as a template.") is False
    assert a._option_looks_code("float 1price = 10.99;") is True
    assert a._option_looks_code("for (int i=0;i<100;i++) { x++; }") is True
    # Inline Notepad samples are extracted as Notepad segments, not prose.
    inline_q = questions.get("CSC435-2009-APR-Q4")
    if inline_q:
        inline_text = inline_q.get("stem") or ""
        if not inline_text:
            inline_text = "\n".join(
                str(part.get("text") or "")
                for part in inline_q.get("parts") or [])
        inline_segments = a._segments_for_text(a.clean_text(inline_text))
        assert any(kind == "notepad" and "salary - Notepad" in payload
                   for kind, payload in inline_segments)
    # Extracted tables have cell text for native recreation.
    for aid in ("A-CSC435-2025-JUL-Q1-T1", "A-CSC435-2025-FEB-Q3-T1"):
        if aid in assets:
            rows = a._table_rows_from_asset(assets[aid])
            assert len(rows) >= 2 and all(rows)
    # Planner feasibility.
    plans = a.build_plans(20)
    assert len(plans) == 20
    for plan in plans[:3]:
        slots = plan["slots"]
        assert len(slots) == 23
        assert sum(1 for slot in slots if slot["part"] == "A") == 20
        assert [(slot["role"], slot["marks"])
                for slot in slots if slot["part"] == "B"] == [
            ("Q1", 15), ("Q2", 30), ("Q3", 15)]
        assert plan["total_marks"] == 100
        assert plan["distinct_papers"] == 23
    ids = [slot["question_id"] for plan in plans[:3]
           for slot in plan["slots"]]
    assert len(ids) == len(set(ids)) == 69


def test_csc435_v5_seeds_and_gate_b_package():
    if not (REVIEW_OUT / "seeds" / "seed_01" / "qa.json").is_file():
        pytest.skip("CSC435 V5 seed outputs are not present")
    all_ids = []
    for seed in (1, 2, 3):
        root = REVIEW_OUT / "seeds" / f"seed_{seed:02d}"
        plan = json.loads((root / "plan.json").read_text(encoding="utf-8"))
        qa = json.loads((root / "qa.json").read_text(encoding="utf-8"))
        meta = json.loads((root / "meta.json").read_text(encoding="utf-8"))
        assert qa["problems"] == []
        assert qa["slots"] == 23
        assert qa["part_a_slots"] == 20 and qa["part_b_slots"] == 3
        assert qa["total_marks"] == 100
        assert qa["distinct_papers"] == 23
        assert qa["paper_pages"] >= 2 and qa["scheme_pages"] >= 2
        assert qa["formatting"]["paper"]["code_paragraphs"] > 0
        assert qa["formatting"]["paper"]["syntax_colored_runs"] > 0
        assert qa["formatting"]["paper"]["plain_monospace_paragraphs"] > 0
        assert qa["formatting"]["scheme"]["code_paragraphs"] == 0
        assert qa["formatting"]["scheme"]["plain_monospace_paragraphs"] > 0
        assert qa["formatting"]["scheme"]["cli_paragraphs"] > 0
        assert qa["render_stats"]["paper"]["text_assets_notepad"] >= 1
        assert qa["render_stats"]["paper"]["tables_recreated"] >= 1
        assert qa["render_stats"]["paper"]["images"] == 0
        assert qa["render_stats"]["scheme"]["plain_code_blocks"] >= 1
        assert qa["render_stats"]["scheme"]["notepad_blocks"] >= 1
        assert qa["render_stats"]["scheme"]["cli_blocks"] >= 1
        assert meta["formatting"]["tables_recreated"] >= 1
        assert meta["formatting"]["notepad_windows"]["paper"] >= 1
        assert meta["formatting"]["plain_code_blocks"]["scheme"] >= 1
        assert meta["formatting"]["syntax_colored_runs"]["scheme"] == 0
        assert meta["total_marks"] == 100
        assert meta["total_slots"] == 23
        all_ids.extend(slot["question_id"] for slot in plan["slots"])
        for name in ("paper.docx", "paper.pdf", "scheme.docx",
                     "scheme.pdf", "evidence.json"):
            assert (root / name).is_file(), (seed, name)
        with __import__("zipfile").ZipFile(root / "paper.docx") as archive:
            xml = archive.read("word/document.xml").decode("utf-8")
        assert "F6F8FA" in xml and "007ACC" in xml and "Consolas" in xml
        assert "Notepad" in xml
        with __import__("zipfile").ZipFile(root / "scheme.docx") as archive:
            scheme_xml = archive.read("word/document.xml").decode("utf-8")
        assert "1E1E1E" in scheme_xml
        assert "F6F8FA" not in scheme_xml
        assert "ANSWER KEY" in scheme_xml
        assert "ANSWER SUMMARY (REASONS)" in scheme_xml
    assert len(all_ids) == len(set(all_ids)) == 69
    assert (TRACKING / "V5_REPORT.md").is_file()
    assert (TRACKING / "GATE_B_REPORT.md").is_file()
    assert (TRACKING / "build_summary.json").is_file()
    assert (REVIEW_OUT / "index.html").is_file()
    assert (REVIEW_OUT / "GATE_B.md").is_file()
    assert (REVIEW_OUT / "feasibility.json").is_file()
    summary = json.loads((TRACKING / "build_summary.json").read_text(
        encoding="utf-8"))
    assert summary["counts"]["qa_problems"] == 0
    assert summary["counts"]["marks_per_seed"] == [100, 100, 100]
    assert summary["counts"]["unique_questions_across_seeds"] == 69
    state = load_state(ROOT, "CSC435")
    approval = json.loads(
        (REVIEW_OUT / "gate_b_approval.json").read_text(encoding="utf-8"))
    assert approval["status"] == "approved"
    assert approval["by"] == "owner"
    assert approval["on"] == "2026-12-24"
    assert state["gates"]["B"]["status"] == "approved"
    assert state["gates"]["B"]["by"] == "owner"
    assert state["stages"]["V5_seeds_1_3"]["status"] == "done"
    assert state["gates"]["C"]["status"] == "approved"
    assert "Complete" in state["stop_reason"]
    report = (TRACKING / "GATE_B_REPORT.md").read_text(encoding="utf-8")
    assert "approved by owner, 2026-12-24" in report
    index = (REVIEW_OUT / "index.html").read_text(encoding="utf-8")
    assert "approved by owner, 2026-12-24" in index
