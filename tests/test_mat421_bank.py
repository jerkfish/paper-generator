"""MAT421 V0-V2 contract, parser and bank guards."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from src.subjects.lifecycle import load_state
from src.subjects.registry import get_subject

ROOT = Path(__file__).resolve().parents[1]
BANK = ROOT / "data" / "tracking" / "mat421" / "bank"


def test_mat421_contract_and_lifecycle():
    subject = get_subject("MAT421")
    assert subject.title == "Calculus I"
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
    state = load_state(ROOT, "MAT421")
    assert state["schema_version"] == 3
    assert state["lifecycle_status"] == "in_progress"
    assert state["stages"]["pre_v0"]["status"] == "done"
    assert state["stages"]["V0_intake"]["status"] == "done"
    assert state["stages"]["V1_extract"]["status"] == "done"
    assert state["stages"]["V2_bank"]["status"] == "in_progress"
    assert state["gates"]["A"]["status"] == "pending"
    assert state["gates"]["B"]["status"] == "pending"
    assert state["gates"]["C"]["status"] == "pending"
    assert state["bank"]["questions"] == 136
    assert state["bank"]["approved"] == 0
    assert len(state["parser_provenance"]) == 22
    assert state["llm_cost"]["total_usd"] == 0.0


def test_mat421_parser_helpers():
    from src.subjects.mat421.bank_build import (
        _eq_label, _extract_marks, _strip_noise_lines)
    assert _strip_noise_lines(
        "© Hak Cipta Universiti Teknologi MARA CONFIDENTIAL "
        "c) A rectangular box") == "c) A rectangular box"
    text = "Find the limit. (4 marks)\nState your reason. (2 marks)"
    cleaned, marks = _extract_marks(text)
    assert marks == [4, 2]
    assert "marks" not in cleaned.lower()
    kind, label, cleaned_eq = _eq_label(
        "$$\n\\text { ii) } \\quad \\int x dx\n$$")
    assert kind == "roman"
    assert label == "ii"
    assert cleaned_eq == "$$\n\\int x dx\n$$"


def test_mat421_bank_is_complete_and_recyclable():
    index_path = BANK / "index.json"
    if not index_path.is_file():
        pytest.skip("private MAT421 V2 bank is not present")
    index = json.loads(index_path.read_text(encoding="utf-8"))
    counts = index["counts"]
    assert counts["papers"] == 22
    assert counts["questions"] == 136
    assert counts["extracted"] == 136
    assert counts["needs_fix"] == 0
    assert counts["approved"] == 0
    assert counts["rejected"] == 0
    assert counts["marks_total"] == 2142
    assert counts["assets"] == 33
    assert counts["references"] == 33
    assert counts["unresolved_references"] == 0
    assert counts["papers_incomplete"] == 1
    from src.bank.schema import validate_asset, validate_question
    question_files = sorted((BANK / "questions").glob("*.json"))
    assert len(question_files) == 136
    marks_total = 0
    for path in question_files:
        question = json.loads(path.read_text(encoding="utf-8"))
        assert validate_question(question, require_hash=True) == []
        assert question["status"] == "extracted"
        assert question["marks"] > 0
        marks_total += question["marks"]
    assert marks_total == 2142
    asset_files = sorted((BANK / "assets").glob("*.json"))
    assert len(asset_files) == 33
    for path in asset_files:
        asset = json.loads(path.read_text(encoding="utf-8"))
        assert validate_asset(asset) == []
        assert Path(asset["path"]).is_file()
        assert asset["label"] != "Unlabelled figure"
        assert asset["verdict"] == "pending"
    review = (BANK / "review" / "index.html").read_text(encoding="utf-8")
    assert review.count('class="question"') == 136
    assert review.count('class="asset"') == 33
    assert (BANK / "review" / "index_by_paper.html").is_file()
    assert (BANK / "review" / "marks.csv").is_file()
    assert (BANK / "gate1_report.md").is_file()
    assert (BANK / "gate1_report.json").is_file()
    approvals = json.loads(
        (BANK / "approvals.json").read_text(encoding="utf-8"))
    assert approvals["gate_a"]["status"] == "pending"
    report = json.loads(
        (BANK / "gate1_report.json").read_text(encoding="utf-8"))
    assert report["status"] == "pending"
    assert report["owner_approval"]["approved"] is False
    assert report["source_anomalies"][0]["paper"] == "MAT421-2014-JUN"
    unsure = json.loads((BANK / "unsure.json").read_text(encoding="utf-8"))
    assert any(item.get("blocking") and "missing printed page" in item["item"]
               for item in unsure["items"])
    assert report["needs_fix"] == []


def test_mat421_structural_fixes_and_audit():
    if not (BANK / "questions" / "MAT421-2016-JUN-Q4.json").is_file():
        pytest.skip("private MAT421 V2 bank is not present")
    load = lambda qid: json.loads(
        (BANK / "questions" / f"{qid}.json").read_text(encoding="utf-8"))
    q = load("MAT421-2014-DEC-Q3")
    assert q["marks"] == 28
    assert [(p["label"], p["marks"]) for p in q["parts"]] == [
        ("a", 5), ("b", 17), ("c", 6)]
    assert [sp["label"] for sp in q["parts"][1]["subparts"]] == [
        "i", "ii", "iii", "iv", "v", "vi"]
    q = load("MAT421-2015-JUN-Q4")
    assert q["marks"] == 20
    assert [(sp["label"], sp["marks"]) for sp in q["parts"][1]["subparts"]] == [
        ("i", 7), ("ii", 2)]
    q = load("MAT421-2016-JUN-Q4")
    assert q["marks"] == 20
    assert [(p["label"], p["marks"]) for p in q["parts"]] == [
        ("a", 8), ("b", 7), ("c", 5)]
    q = load("MAT421-2018-JUN-Q2")
    assert q["marks"] == 10
    assert [(p["label"], p["marks"]) for p in q["parts"]] == [
        ("a", 3), ("b", 4), ("c", 3)]
    q = load("MAT421-2018-JUN-Q10")
    assert q["marks"] == 7
    assert [(p["label"], p["marks"]) for p in q["parts"]] == [
        ("a", 3), ("b", 4)]
    q = load("MAT421-2026-FEB-Q1")
    assert q["marks"] == 21
    part_c = q["parts"][2]
    assert part_c["label"] == "c"
    assert part_c["marks"] == 7
    assert [(sp["label"], sp["marks"]) for sp in part_c["subparts"]] == [
        ("i", 3), ("ii", 4)]
    # 2014-JUN is incomplete: page 6 blocks were not merged into Q4.
    q = load("MAT421-2014-JUN-Q4")
    assert q["marks"] == 20
    assert [(p["label"], p["marks"]) for p in q["parts"]] == [
        ("a", 10), ("b", 5), ("c", 5)]
    assert q["source_complete"] is False
    assert q["source_gaps"][0]["missing_printed_pages"] == [5]
