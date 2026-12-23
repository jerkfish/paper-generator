"""CSC435 Pre-V0–V2 contract, parser and bank guards."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from src.subjects.lifecycle import load_state
from src.subjects.registry import get_subject

ROOT = Path(__file__).resolve().parents[1]
BANK = ROOT / "data" / "tracking" / "csc435" / "bank"
AUDIT = ROOT / "src" / "subjects" / "csc435" / "mark_audit.json"


def test_csc435_contract_and_lifecycle():
    subject = get_subject("CSC435")
    assert subject.title == "Object-Oriented Programming"
    assert subject.subject_type == "D"
    assert subject.strategy == "recycle"
    assert subject.status == "coming_soon"
    assert subject.variants["enabled"] is False
    perms = subject.permissions
    assert perms["papers"]["allowed"] is True
    assert perms["cloud_processing"]["allowed"] is True
    assert perms["scheme"]["allowed"] is False
    assert perms["slides"]["allowed"] is False
    assert perms["publication"]["allowed"] is False
    state = load_state(ROOT, "CSC435")
    assert state["schema_version"] == 3
    assert state["lifecycle_status"] == "in_progress"
    assert state["stages"]["pre_v0"]["status"] == "done"
    assert state["stages"]["V0_intake"]["status"] == "done"
    assert state["stages"]["V1_extract"]["status"] == "done"
    assert state["stages"]["V2_bank"]["status"] == "in_progress"
    for stage in ("V3_format", "V4_answers", "V5_seeds_1_3", "V6_library",
                  "V7_publish", "V8_close_out"):
        assert state["stages"][stage]["status"] == "pending"
    assert state["gates"]["A"]["status"] == "pending"
    assert state["gates"]["B"]["status"] == "pending"
    assert state["gates"]["C"]["status"] == "pending"
    assert state["bank"]["questions"] == 542
    assert state["bank"]["approved"] == 0
    assert state["bank"]["needs_fix"] == 20
    assert state["bank"]["rejected"] == 0
    assert state["bank"]["assets"] == 146
    assert state["bank"]["duplicate_clusters"] == 1
    assert len(state["parser_provenance"]) == 26
    assert state["llm_cost"]["total_usd"] == 0.0
    assert "Gate A" in state["stop_reason"]
    assert any(item.get("blocking") for item in state["unsure"])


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
    assert counts["extracted"] == 522
    assert counts["needs_fix"] == 20
    assert counts["approved"] == 0
    assert counts["rejected"] == 0
    assert counts["marks_total"] == 2600
    assert counts["assets"] == 146
    assert counts["references"] == 42
    assert counts["unresolved_references"] == 0
    assert counts["duplicate_clusters"] == 1
    assert counts["near_duplicate_pairs"] == 25
    assert counts["unsure"] == 36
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
    statuses = {"extracted": 0, "needs_fix": 0}
    needs_fix_ids = []
    for path in question_files:
        question = json.loads(path.read_text(encoding="utf-8"))
        assert validate_question(question, require_hash=True) == []
        assert question["status"] in statuses
        statuses[question["status"]] += 1
        if question["status"] == "needs_fix":
            needs_fix_ids.append(question["id"])
        parts = question["parts"]
        for part in parts:
            for sub in part["subparts"]:
                assert sub["marks"] >= 0
    assert statuses == {"extracted": 522, "needs_fix": 20}
    assert sorted(needs_fix_ids) == [
        f"CSC435-2023-FEB-A{n:02d}" for n in range(1, 21)]
    assert len(list((BANK / "assets").glob("*.json"))) == 146
    for path in sorted((BANK / "assets").glob("*.json")):
        asset = json.loads(path.read_text(encoding="utf-8"))
        assert validate_asset(asset) == []
        assert asset["path"] and Path(asset["path"]).is_file()
        assert asset["verdict"] == "pending"
    review = (BANK / "review" / "index.html").read_text(encoding="utf-8")
    assert review.count('class="question"') == 542
    assert review.count('class="asset"') == 146
    assert (BANK / "review" / "index_by_paper.html").is_file()
    assert (BANK / "review" / "marks.csv").is_file()
    approvals = json.loads((BANK / "approvals.json").read_text(encoding="utf-8"))
    assert approvals["gate_a"]["status"] == "pending"
    report = json.loads((BANK / "gate1_report.json").read_text(
        encoding="utf-8"))
    assert report["status"] == "pending"
    assert report["owner_approval"]["required"] is True
    assert report["owner_approval"]["approved"] is False
    duplicates = json.loads((BANK / "duplicates.json").read_text(
        encoding="utf-8"))
    assert len(duplicates["exact"]) == 1
    assert set(duplicates["exact"][0]["ids"]) == {
        "CSC435-2025-FEB-A06", "CSC435-2025-JUL-A06"}
    unsure = json.loads((BANK / "unsure.json").read_text(encoding="utf-8"))
    assert len(unsure["items"]) == 36
    assert any(item.get("blocking") and "2023-FEB" in str(item.get("paper_id"))
               for item in unsure["items"])


def test_csc435_source_corrections_and_assets():
    if not (BANK / "questions" / "CSC435-2013-DEC-A09.json").is_file():
        pytest.skip("private CSC435 V2 bank is not present")

    def load(qid: str) -> dict:
        return json.loads(
            (BANK / "questions" / f"{qid}.json").read_text(encoding="utf-8"))

    q = load("CSC435-2013-DEC-A09")
    assert q["marks"] == 2 and q["status"] == "extracted"
    assert "advantages of Polymorphism" in q["native_text"]
    q = load("CSC435-2025-JUL-A16")
    assert "try blocks" in q["native_text"] and q["marks"] == 2
    q = load("CSC435-2026-JUL-A06")
    assert q["status"] == "extracted"
    assert "a) A1" in q["native_text"] and "d) D4" in q["native_text"]
    q = load("CSC435-2026-JUL-A05")
    assert "a) A1" not in q["native_text"]
    q = load("CSC435-2026-JUL-A16")
    assert "Device[] device = new Device[4];" in q["native_text"]
    assert "a) II only." in q["native_text"]
    q = load("CSC435-2026-JUL-Q3")
    assert "3Amirul Courier Services" in q["native_text"]
    assert q["marks"] == 15 and q["status"] == "extracted"

    q = load("CSC435-2013-JUN-Q3")
    assert q["marks"] == 17
    assert [(p["label"], p["marks"]) for p in q["parts"][:3]] == [
        ("a", 3), ("b", 2.5), ("c", 2.5)]
    q = load("CSC435-2008-APR-Q6")
    assert q["marks"] == 12 and q["status"] == "extracted"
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
    assert q["status"] == "needs_fix" and q["marks"] == 2
    assert q["marks_basis"]["section_total_source"] == "inferred_standard"
    assert q["marks_complete"] is False
