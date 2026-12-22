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
    assert subject.status == "available"
    assert subject.variants["enabled"] is False
    perms = subject.permissions
    assert perms["papers"]["allowed"] is True
    assert perms["cloud_processing"]["allowed"] is True
    assert perms["scheme"]["allowed"] is False
    assert perms["slides"]["allowed"] is False
    assert perms["publication"]["allowed"] is True
    state = load_state(ROOT, "MAT421")
    assert state["schema_version"] == 3
    assert state["lifecycle_status"] == "complete"
    assert state["stages"]["pre_v0"]["status"] == "done"
    assert state["stages"]["V0_intake"]["status"] == "done"
    assert state["stages"]["V1_extract"]["status"] == "done"
    assert state["stages"]["V2_bank"]["status"] == "done"
    assert state["gates"]["A"]["status"] == "approved"
    assert state["gates"]["A"]["by"] == "owner"
    assert state["gates"]["B"]["status"] == "approved"
    assert state["gates"]["B"]["by"] == "owner"
    assert state["gates"]["C"]["status"] == "approved"
    assert state["gates"]["C"]["by"] == "owner"
    assert state["bank"]["questions"] == 136
    assert state["bank"]["approved"] == 136
    assert state["bank"]["needs_fix"] == 0
    assert state["bank"]["assets"] == 33
    assert not any(item.get("blocking") for item in state["unsure"])
    assert any("not total 100 marks" in item["item"]
               for item in state["unsure"])
    assert len(state["parser_provenance"]) == 22
    assert abs(state["llm_cost"]["total_usd"] - 0.422211) < 1e-9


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
    assert counts["extracted"] == 0
    assert counts["approved"] == 136
    assert counts["needs_fix"] == 0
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
    statuses = {"approved": 0, "needs_fix": 0}
    for path in question_files:
        question = json.loads(path.read_text(encoding="utf-8"))
        assert validate_question(question, require_hash=True) == []
        assert question["status"] in statuses
        statuses[question["status"]] += 1
        assert question["marks"] > 0
        marks_total += question["marks"]
    assert marks_total == 2142
    assert statuses == {"approved": 136, "needs_fix": 0}
    asset_files = sorted((BANK / "assets").glob("*.json"))
    assert len(asset_files) == 33
    owner_dir = BANK / "review" / "owner_recreations"
    assert len(list(owner_dir.glob("*.html"))) == 33
    assert len(list(owner_dir.glob("*.png"))) == 33
    for path in asset_files:
        asset = json.loads(path.read_text(encoding="utf-8"))
        assert validate_asset(asset) == []
        assert asset["label"] != "Unlabelled figure"
        assert asset["verdict"] == "approved"
        assert asset["treatment"] == "html_recreation"
        assert asset["selected_treatment"] == "html_recreation"
        assert Path(asset["path"]).is_file()
        assert asset["owner_recreation_file"] == f"{asset['id']}.png"
        assert (owner_dir / asset["owner_recreation_file"]).is_file()
        original = (BANK / str(asset["review_original_path"]).replace(
            "../", "", 1))
        assert original.is_file()
    review = (BANK / "review" / "index.html").read_text(encoding="utf-8")
    assert review.count('class="question"') == 136
    assert review.count('class="asset"') == 33
    full_review = (BANK / "review" / "all.html").read_text(encoding="utf-8")
    assert full_review.count('class="question"') == 136
    assert full_review.count('class="asset"') == 33
    round3 = (BANK / "review" / "round3.html").read_text(encoding="utf-8")
    assert round3.count('class="question"') == 2
    assert (BANK / "review" / "index_by_paper.html").is_file()
    assert (BANK / "review" / "marks.csv").is_file()
    for name in ("review_decisions.json", "review_decisions_round2.json",
                 "review_decisions_round3.json",
                 "review_apply_report.json", "review_apply_report.md",
                 "review_apply_report_round2.json",
                 "review_apply_report_round2.md",
                 "review_apply_report_round3.json",
                 "review_apply_report_round3.md",
                 "round2.html", "round3.html", "ROUND2.md", "ROUND3.md"):
        assert (BANK / "review" / name).is_file(), name
    approvals = json.loads(
        (BANK / "approvals.json").read_text(encoding="utf-8"))
    assert approvals["gate_a"]["status"] == "approved"
    assert approvals["gate_a"]["by"] == "owner"
    report = json.loads(
        (BANK / "gate1_report.json").read_text(encoding="utf-8"))
    assert report["status"] == "approved"
    assert report["owner_approval"]["approved"] is True
    assert report["needs_fix"] == []
    assert report["source_anomalies"][0]["paper"] == "MAT421-2014-JUN"
    assert report["source_anomalies"][0]["owner_accepted"] is True
    unsure = json.loads((BANK / "unsure.json").read_text(encoding="utf-8"))
    assert not any(item.get("blocking") for item in unsure["items"])
    assert any("missing printed page" in item["item"]
               for item in unsure["items"])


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


def test_mat421_owner_html_is_extracted_from_a_decision_comment():
    from src.subjects.mat421.review_apply import _owner_html
    document, note = _owner_html(
        "```html\n<!DOCTYPE html><html><body><p>Curve</p></body></html>\n```")
    assert document.startswith("<!DOCTYPE html>")
    assert "Curve" in document
    assert note == "```html\n\n```" or note == ""


def test_mat421_owner_recreation_wins_over_use_original_choice():
    from src.subjects.mat421.review_apply import _apply_asset
    asset = {
        "id": "A-MAT421-TEST-Q1-F1",
        "kind": "figure",
        "path": "C:/bank/assets/A-MAT421-TEST-Q1-F1.png",
        "review_original_path": "../assets/A-MAT421-TEST-Q1-F1.png",
        "verdict": "pending",
    }
    updated, document, note = _apply_asset(asset, {
        "choice": "use_original",
        "comment": "<!DOCTYPE html><html><body>Curve</body></html>",
    })
    assert document.startswith("<!DOCTYPE html>")
    assert updated["review_choice"] == "use_recreation"
    assert updated["review_choice_original"] == "use_original"
    assert updated["owner_recreation_file"] == "A-MAT421-TEST-Q1-F1.png"
    assert updated["verdict"] == "pending"
    assert "recreation was selected" in note
