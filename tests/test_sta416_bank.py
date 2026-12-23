"""STA416 V0-V2 contract, parser and bank guards."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from src.subjects.lifecycle import load_state
from src.subjects.registry import get_subject

ROOT = Path(__file__).resolve().parents[1]
BANK = ROOT / "data" / "tracking" / "sta416" / "bank"
AUDIT = ROOT / "src" / "subjects" / "sta416" / "mark_audit.json"


def test_sta416_contract_and_lifecycle():
    subject = get_subject("STA416")
    assert subject.title == "Applied Probability and Statistics"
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
    assert perms["publication"]["confirmed_on"] == "2026-12-23"
    state = load_state(ROOT, "STA416")
    assert state["schema_version"] == 3
    assert state["lifecycle_status"] == "complete"
    assert state["stages"]["pre_v0"]["status"] == "done"
    assert state["stages"]["V0_intake"]["status"] == "done"
    assert state["stages"]["V1_extract"]["status"] == "done"
    assert state["stages"]["V2_bank"]["status"] == "done"
    assert state["stages"]["V3_format"]["status"] == "done"
    assert state["stages"]["V4_answers"]["status"] == "done"
    assert state["stages"]["V5_seeds_1_3"]["status"] == "done"
    assert state["stages"]["V6_library"]["status"] == "done"
    assert state["gates"]["A"]["status"] == "approved"
    assert state["gates"]["A"]["by"] == "owner"
    assert state["gates"]["B"]["status"] == "approved"
    assert state["gates"]["B"]["by"] == "owner"
    assert state["gates"]["C"]["status"] == "approved"
    assert state["gates"]["C"]["by"] == "owner"
    assert state["stages"]["V7_publish"]["status"] == "done"
    assert state["stages"]["V8_close_out"]["status"] == "done"
    assert state["bank"]["questions"] == 90
    assert state["bank"]["approved"] == 90
    assert state["bank"]["needs_fix"] == 0
    assert state["bank"]["assets"] == 9
    assert len(state["parser_provenance"]) == 21
    assert abs(state["llm_cost"]["total_usd"] - 0.441965) < 1e-9
    assert state["llm_cost"]["by_stage"]["V1_extract"] == 0.0
    assert state["llm_cost"]["by_stage"]["V2_bank"] == 0.0
    assert abs(state["llm_cost"]["by_stage"]["V4_answers"] - 0.441965) < 1e-9
    assert not any(item.get("blocking") for item in state["unsure"])
    assert any(not item.get("blocking") and "answer scheme" in item["item"]
               for item in state["unsure"])


def test_sta416_parser_helpers_and_audit_config():
    from src.subjects.sta416.bank_build import _sanitize_question, _strip_appendix

    text = (
        "Calculate the mean.\n(5 marks)\n"
        "APPENDIX 1\nFORMULA LIST\nNormal distribution table")
    assert _strip_appendix(text) == "Calculate the mean.\n(5 marks)"
    assert _strip_appendix(
        "The Ground Truth image displays a curve.\nMore") == ""
    question = {
        "stem": "Read the table.\nAPPENDIX\nformula list",
        "native_text": "Read the table.\nFORMULA LIST\nnormal table",
        "native_text_blocks": [{
            "type": "text", "text": "raw appendix", "normalised": "raw",
            "page": 3, "bbox": [1, 2, 3, 4]}],
        "parts": [{
            "label": "a", "text": "Read the table.\nFORMULA LIST\nx",
            "subparts": [{
                "label": "i", "text": "Find mean.\nAPPENDIX\nmore",
                "marks": 5}]}],
        "topic_tags": [], "content_hash": "",
    }
    cleaned = _sanitize_question(question)
    blob = json.dumps(cleaned).lower()
    assert "formula list" not in blob
    assert "appendix" not in blob
    assert "ground truth" not in blob
    assert cleaned["native_text_blocks"] == [{
        "type": "text",
        "text": "Read the table.",
        "normalised": cleaned["native_text_blocks"][0]["normalised"],
        "page": 3,
        "bbox": [1, 2, 3, 4],
    }]
    audit = json.loads(AUDIT.read_text(encoding="utf-8"))
    assert audit["subject"] == "STA416"
    assert len(audit["figure_captions"]) == 9
    assert len(audit["corrections"]) == 6
    assert len(audit["part_splits"]) == 1
    for entry in audit["corrections"]:
        assert "page_checks" in entry["evidence"]
    assert AUDIT.is_file()


def test_sta416_bank_is_complete_and_clean():
    index_path = BANK / "index.json"
    if not index_path.is_file():
        pytest.skip("private STA416 V2 bank is not present")
    index = json.loads(index_path.read_text(encoding="utf-8"))
    counts = index["counts"]
    assert counts["papers"] == 21
    assert counts["papers_missing"] == 0
    assert counts["papers_incomplete"] == 0
    assert counts["questions"] == 90
    assert counts["extracted"] == 0
    assert counts["approved"] == 90
    assert counts["needs_fix"] == 0
    assert counts["rejected"] == 0
    assert counts["marks_total"] == 1500
    assert counts["assets"] == 9
    assert counts["references"] == 0
    assert counts["unresolved_references"] == 0
    assert counts["duplicate_clusters"] == 0
    assert counts["near_duplicate_pairs"] == 0
    assert counts["unsure"] == 1

    from src.bank.schema import validate_asset, validate_question
    question_files = sorted((BANK / "questions").glob("*.json"))
    assert len(question_files) == 90
    marks_total = 0
    paper_marks: dict[str, int] = {}
    statuses = {"approved": 0, "needs_fix": 0}
    needs_fix_ids = []
    for path in question_files:
        question = json.loads(path.read_text(encoding="utf-8"))
        assert validate_question(question, require_hash=True) == []
        assert question["status"] in statuses
        statuses[question["status"]] += 1
        if question["status"] == "needs_fix":
            needs_fix_ids.append(question["id"])
        assert question["marks"] > 0
        assert question["marks_complete"] is True
        marks_total += question["marks"]
        paper_marks[question["source_paper"]] = (
            paper_marks.get(question["source_paper"], 0) + question["marks"])
        blob = json.dumps(question).lower()
        for term in ("ground truth", "formula list", "appendix"):
            assert term not in blob, (question["id"], term)
        for part in question["parts"]:
            assert part["marks"] > 0
            for sub in part["subparts"]:
                assert sub["marks"] > 0
    assert marks_total == 1500
    assert statuses == {"approved": 90, "needs_fix": 0}
    assert needs_fix_ids == []
    assert len(paper_marks) == 21
    assert sorted(paper_marks.values()).count(100) == 6
    assert sorted(paper_marks.values()).count(60) == 15

    asset_files = sorted((BANK / "assets").glob("*.json"))
    assert len(asset_files) == 9
    owner_dir = BANK / "review" / "owner_recreations"
    assert len(list(owner_dir.glob("*.html"))) == 9
    assert len(list(owner_dir.glob("*.png"))) == 9
    approved_assets = []
    for path in asset_files:
        asset = json.loads(path.read_text(encoding="utf-8"))
        assert validate_asset(asset) == []
        assert asset["label"] and asset["label"] != "Unlabelled figure"
        assert asset["kind"] == "figure"
        assert asset["selected_treatment"] == "html_recreation"
        assert asset["treatment"] == "html_recreation"
        assert asset["owner_recreation_file"] == f"{asset['id']}.png"
        assert (owner_dir / asset["owner_recreation_file"]).is_file()
        assert Path(asset["path"]).is_file()
        assert asset["verdict"] == "approved"
        approved_assets.append(asset["id"])
    assert len(approved_assets) == 9

    review = (BANK / "review" / "index.html").read_text(encoding="utf-8")
    assert review.count('class="question"') == 90
    assert review.count('class="asset"') == 9
    full_review = (BANK / "review" / "all.html").read_text(encoding="utf-8")
    assert full_review.count('class="question"') == 90
    assert full_review.count('class="asset"') == 9
    round2 = (BANK / "review" / "round2.html").read_text(encoding="utf-8")
    assert round2.count('class="question"') == 7
    assert (BANK / "review" / "index_by_paper.html").is_file()
    assert (BANK / "review" / "marks.csv").is_file()
    for name in ("review_decisions.json", "review_apply_report.json",
                 "review_apply_report.md", "ROUND2.md",
                 "review_decisions_round2.json",
                 "review_apply_report_round2.json",
                 "review_apply_report_round2.md"):
        assert (BANK / "review" / name).is_file(), name
    approvals = json.loads((BANK / "approvals.json").read_text(encoding="utf-8"))
    assert approvals["gate_a"]["status"] == "approved"
    assert approvals["gate_a"]["by"] == "owner"
    report = json.loads((BANK / "gate1_report.json").read_text(encoding="utf-8"))
    assert report["status"] == "approved"
    assert report["needs_fix"] == []
    assert report["owner_approval"]["approved"] is True
    unsure = json.loads((BANK / "unsure.json").read_text(encoding="utf-8"))
    assert not any(item.get("blocking") for item in unsure["items"])
    assert any(not item.get("blocking") and "answer scheme" in item["item"]
               for item in unsure["items"])


def test_sta416_source_corrections_and_chart_assets():
    if not (BANK / "questions" / "STA416-2014-JUN-Q1.json").is_file():
        pytest.skip("private STA416 V2 bank is not present")
    load = lambda qid: json.loads(
        (BANK / "questions" / f"{qid}.json").read_text(encoding="utf-8"))

    q = load("STA416-2014-JUN-Q1")
    assert q["marks"] == 20
    part_b = q["parts"][1]
    assert [(sp["label"], sp["marks"]) for sp in part_b["subparts"]] == [
        ("i", 1), ("ii", 1), ("iii", 1), ("iv", 1)]
    assert part_b["subparts"][3]["text"] == (
        "Marital status of lecturers at UiTM Shah Alam.")
    part_c = q["parts"][2]
    assert part_c["subparts"][0]["text"] == (
        "Calculate the mean daily commuting time.")
    assert "<table>" in part_c["text"]
    assert "<table>" not in part_c["subparts"][0]["text"]

    q = load("STA416-2014-DEC-Q2")
    assert q["marks"] == 20
    part_b = q["parts"][1]
    assert part_b["text"].endswith("Determine")
    assert part_b["subparts"][0]["text"] == "$P(B)$"
    assert [(sp["label"], sp["marks"]) for sp in part_b["subparts"]] == [
        ("i", 4), ("ii", 2), ("iii", 2)]

    q = load("STA416-2014-DEC-Q5")
    assert q["marks"] == 20
    assert [(p["label"], p["marks"]) for p in q["parts"]] == [
        ("a", 5), ("b", 15)]
    assert [(sp["label"], sp["marks"])
            for sp in q["parts"][1]["subparts"]] == [
        ("i", 6), ("ii", 5), ("iii", 2), ("iv", 2)]

    q = load("STA416-2016-JUN-Q1")
    assert q["marks"] == 20
    assert q["parts"][2]["subparts"][2]["marks"] == 3
    q = load("STA416-2016-JUN-Q2")
    assert q["marks"] == 20
    assert [(sp["label"], sp["marks"])
            for sp in q["parts"][2]["subparts"]] == [
        ("i", 3), ("ii", 3), ("iii", 3)]

    q = load("STA416-2022-FEB-Q4")
    assert q["marks"] == 16
    assert [(p["label"], p["marks"]) for p in q["parts"]] == [
        ("a", 4), ("b", 5), ("c", 2), ("d", 2), ("e", 3)]
    assert q["parts"][4]["text"].startswith("Predict the life time")

    q = load("STA416-2023-FEB-Q4")
    assert q["marks"] == 16
    assert q["stem"] == ""
    assert q["parts"][0]["text"].startswith("Let $X$ be a random variable")

    q = load("STA416-2024-JAN-Q1")
    assert q["marks"] == 15
    assert q["parts"][2]["subparts"][2]["marks"] == 2
    assert "A-STA416-2024-JAN-Q1-F1" in q["assets"]
    assert "[Ogive for Cloud Computing Score]" in (
        q["parts"][2]["subparts"][1]["text"])

    assert load("STA416-2013-DEC-Q5")["assets"] == [
        "A-STA416-2013-DEC-Q5-F1"]
    assert load("STA416-2014-JUN-Q5")["assets"] == [
        "A-STA416-2014-JUN-Q5-F1"]
    assert load("STA416-2024-JAN-Q2")["assets"] == [
        "A-STA416-2024-JAN-Q2-F1"]
    assert load("STA416-2025-FEB-Q2")["assets"] == [
        "A-STA416-2025-FEB-Q2-F1", "A-STA416-2025-FEB-Q2-F2"]
    assert load("STA416-2025-JUL-Q1")["assets"] == [
        "A-STA416-2025-JUL-Q1-F1"]


def test_sta416_review_apply_owner_recreation_wins():
    from src.subjects.sta416.review_apply import _apply_asset, _owner_html
    document, _note = _owner_html(
        "<!DOCTYPE html><html><body><p>Chart</p></body></html>")
    assert document.startswith("<!DOCTYPE html>")
    assert "Chart" in document
    asset = {
        "id": "A-STA416-TEST-Q1-F1",
        "kind": "figure",
        "path": "C:/bank/assets/A-STA416-TEST-Q1-F1.png",
        "review_original_path": "../assets/A-STA416-TEST-Q1-F1.png",
        "verdict": "pending",
    }
    updated, document, _note = _apply_asset(asset, {
        "choice": "use_original",
        "comment": "<!DOCTYPE html><html><body><p>Chart</p></body></html>",
    })
    assert document.startswith("<!DOCTYPE html>")
    assert updated["review_choice"] == "use_recreation"
    assert updated["review_choice_original"] == "use_original"
    assert updated["owner_recreation_file"] == "A-STA416-TEST-Q1-F1.png"
    assert updated["selected_treatment"] == "html_recreation"
    assert updated["verdict"] == "pending"
    assert "recreation was selected" in updated["review_note_text"]
