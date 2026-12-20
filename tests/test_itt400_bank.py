"""ITT400 V0-V2 guards and parser tests."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from src.subjects.lifecycle import load_state
from src.subjects.registry import get_subject

ROOT = Path(__file__).resolve().parents[1]
BANK = ROOT / "data" / "tracking" / "itt400" / "bank"


def test_itt400_contract_and_lifecycle():
    subject = get_subject("ITT400")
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
    state = load_state(ROOT, "ITT400")
    assert state["schema_version"] == 3
    assert state["lifecycle_status"] == "complete"
    assert state["stages"]["pre_v0"]["status"] == "done"
    assert state["stages"]["V0_intake"]["status"] == "done"
    assert state["stages"]["V2_bank"]["status"] == "done"
    assert state["stages"]["V5_seeds_1_3"]["status"] == "done"
    assert state["stages"]["V6_library"]["status"] == "done"
    assert state["stages"]["V7_publish"]["status"] == "done"
    assert state["stages"]["V8_close_out"]["status"] == "done"
    assert state["gates"]["A"]["status"] == "approved"
    assert state["gates"]["B"]["status"] == "approved"
    assert state["gates"]["C"]["status"] == "approved"


def test_part_a_inline_options_are_split():
    from src.subjects.itt400.bank_build import parse_part_a, _norm_key
    text = (
        "## PART A (2 MARKS)\n\n"
        "1. The physical path over which a message travels is the ____.\n"
        "A. medium B. sender C. receiver D. signal\n\n"
        "2. As data moves down the layers, headers are ____.\n"
        "A. added.\nB. removed.\nC. rearranged.\nD. modified.\n"
    )
    parts = {
        "A": {"header": "2 MARKS", "lines": text.splitlines()[1:]},
    }
    pages = {0: _norm_key(
        "The physical path over which a message travels is the ____. "
        "As data moves down the layers, headers are ____.")}
    unsure: list[dict] = []
    questions = parse_part_a(
        parts["A"], "ITT400-TEST", "test.pdf", [], pages, unsure)
    assert len(questions) == 2
    assert questions[0]["id"] == "ITT400-TEST-A1"
    assert questions[0]["marks"] == 1
    assert questions[0]["options"]["A"] == "medium"
    assert questions[0]["options"]["D"] == "signal"
    assert questions[1]["options"]["B"] == "removed."
    assert questions[0]["status"] == "extracted"
    assert questions[0]["subpart_marks"] == []


def test_structured_marks_sum_subparts():
    from src.subjects.itt400.bank_build import parse_structured, _norm_key
    text = (
        "## QUESTION 1\n\n"
        "a) Define data communication.\n\n(2 marks)\n\n"
        "b) Explain two components of a data communication system.\n\n"
        "i. Sender. (2 marks)\n\nii. Receiver. (2 marks)\n"
    )
    parts = {
        "B": {"header": "6 MARKS", "lines": text.splitlines()},
    }
    pages = {0: _norm_key("Define data communication. Explain two components")}
    unsure: list[dict] = []
    questions = parse_structured(
        "B", parts["B"], "ITT400-TEST", "test.pdf", [], pages, unsure)
    assert len(questions) == 1
    q = questions[0]
    assert q["id"] == "ITT400-TEST-B1"
    assert q["marks"] == 6
    assert [(p["label"], p["marks"]) for p in q["subpart_marks"]] == [
        ("a", 2), ("b", 4)]
    assert q["status"] == "extracted"
    assert q["subpart_marks"][1]["source"] == "mineru"
    assert q["stem"].startswith("a)") is False


def test_owner_html_is_extracted_from_a_decision_comment():
    from src.subjects.itt400.review_apply import _owner_html
    document, note = _owner_html(
        "Use this. <html><body><p>Signal</p></body></html> Done.")
    assert document.startswith("<html>")
    assert "Signal" in document
    assert note == "Use this.  Done."


def test_owner_recreation_wins_over_use_original_choice():
    from src.subjects.itt400.review_apply import _apply_asset
    asset = {
        "id": "ITT400-TEST-MU-B0001",
        "kind": "picture",
        "path": "C:/bank/assets/ITT400-TEST-MU-B0001.jpg",
        "review_original_path": "../assets/ITT400-TEST-MU-B0001.jpg",
        "verdict": "pending",
    }
    updated, document, note = _apply_asset(asset, {
        "choice": "use_original",
        "comment": "<!DOCTYPE html><html><body>Waveform</body></html>",
    })
    assert document.startswith("<!DOCTYPE html>")
    assert updated["review_choice"] == "use_recreation"
    assert updated["review_choice_original"] == "use_original"
    assert updated["owner_recreation_file"] == "ITT400-TEST-MU-B0001.png"
    assert updated["verdict"] == "pending"
    assert "recreation was selected" in note


def test_native_table_is_approved_as_recreation():
    from src.subjects.itt400.review_apply import _apply_asset
    asset = {
        "id": "ITT400-TEST-MU-B0002",
        "kind": "table",
        "path": "C:/bank/assets/ITT400-TEST-MU-B0002.jpg",
        "review_original_path": "../assets/ITT400-TEST-MU-B0002.jpg",
        "native_table": {"rows": [{"cells": [{"text": "Layers",
                                              "colspan": 1}]}]},
        "verdict": "pending",
    }
    updated, document, _note = _apply_asset(
        asset, {"choice": "use_recreation", "comment": ""})
    assert document == ""
    assert updated["verdict"] == "approved"
    assert updated["selected_treatment"] == "native_table"
    assert updated["treatment"] == "native_table"


def test_bank_build_is_valid_recyclable_bank():
    index_path = BANK / "index.json"
    if not index_path.is_file():
        pytest.skip("private ITT400 V2 bank is not present")
    index = json.loads(index_path.read_text(encoding="utf-8"))
    counts = index["counts"]
    assert counts["papers"] == 12
    assert counts["questions"] == counts["part_a"] + counts["part_b"] + counts["part_c"]
    assert counts["marks_total"] == 1200
    assert counts["approved"] == 427
    assert counts["needs_fix"] == 0
    assert counts["rejected"] == 0
    from src.bank.schema import validate_question
    files = sorted((BANK / "questions").glob("*.json"))
    assert len(files) == counts["questions"]
    statuses = {"approved": 0, "needs_fix": 0}
    for path in files:
        question = json.loads(path.read_text(encoding="utf-8"))
        assert validate_question(question, require_hash=True) == []
        assert question["status"] in statuses
        statuses[question["status"]] += 1
        assert question["marks"] >= 1
    assert statuses == {"approved": 427, "needs_fix": 0}
    assert (BANK / "review" / "index.html").is_file()
    assert (BANK / "review" / "review_decisions.json").is_file()
    assert (BANK / "review" / "review_decisions_round2.json").is_file()
    assert (BANK / "review" / "round2.html").is_file()
    assert (BANK / "gate1_report.md").is_file()
    assert (BANK / "gate1_report.json").is_file()
    approvals = json.loads(
        (BANK / "approvals.json").read_text(encoding="utf-8"))
    assert approvals["gate_a"]["status"] == "approved"
    assert approvals["gate_a"]["by"] == "owner"
    recreate = BANK / "review" / "owner_recreations"
    for aid in ("ITT400-2014-DEC-MU-B0066", "ITT400-2019-DEC-MU-B0046"):
        assert (recreate / f"{aid}.html").is_file()
        assert (recreate / f"{aid}.png").is_file()
        asset = json.loads(
            (BANK / "assets" / f"{aid}.json").read_text(encoding="utf-8"))
        assert asset["owner_recreation_file"] == f"{aid}.png"
        assert asset["treatment"] == "html_recreation"
        assert asset["verdict"] == "approved"
    final_sheet = (BANK / "review" / "index.html").read_text(encoding="utf-8")
    assert final_sheet.count('class="question"') == 427
    round2 = (BANK / "review" / "round2.html").read_text(encoding="utf-8")
    assert round2.count('class="question"') == 2
    assert "review_decisions_round2.json" in round2


def test_v3_format_and_templates_are_complete():
    tracking = ROOT / "data" / "tracking" / "itt400"
    profile_path = tracking / "format_profile.json"
    if not profile_path.is_file():
        pytest.skip("private ITT400 tracking data is not present")
    profile = json.loads(profile_path.read_text(encoding="utf-8"))
    assert profile["total_marks"] == 100
    assert profile["duration"] == "3 HOURS"
    sections = {row["key"]: row for row in profile["sections"]}
    assert sections["A"]["questions"] == 30
    assert sections["A"]["marks_per_slot"] == [1] * 30
    assert sections["B"]["questions"] == 6
    assert sections["B"]["marks_per_slot"] == [7, 6, 6, 6, 8, 7]
    assert sections["C"]["questions"] == 3
    assert sections["C"]["marks_per_slot"] == [10, 10, 10]
    check = json.loads(
        (tracking / "template_check.json").read_text(encoding="utf-8"))
    assert check["problems"] == []
    assert (ROOT / "data/reference/ITT400/ITT400 TEMPLATE.docx").is_file()
    assert (ROOT / "data/reference/ITT400/ITT400 SCHEME.docx").is_file()
    subject = json.loads(
        (ROOT / "subjects/ITT400/subject.json").read_text(encoding="utf-8"))
    assert subject["template_path"].endswith("ITT400 TEMPLATE.docx")
    assert subject["scheme_template_path"].endswith("ITT400 SCHEME.docx")
    feasibility = json.loads(
        (tracking / "feasibility.json").read_text(encoding="utf-8"))
    assert feasibility["distinct_seeds_without_reuse"] == 4
    assert feasibility["feasible_seeds"] == 16


def test_v4_answers_cover_every_approved_question():
    answers_path = BANK / "answers.json"
    if not answers_path.is_file():
        pytest.skip("private ITT400 V4 answers are not present")
    answers = json.loads(answers_path.read_text(encoding="utf-8"))["by_qid"]
    assert len(answers) == 427
    questions = {
        path.stem: json.loads(path.read_text(encoding="utf-8"))
        for path in (BANK / "questions").glob("*.json")}
    structured = 0
    for qid, answer in answers.items():
        question = questions[qid]
        assert question["status"] == "approved"
        assert answer["provenance"] == "model_unofficial"
        assert answer["usable"] is True
        if question["part"] == "A":
            assert answer["question_type"] == "objective"
            assert answer["answer_letter"] in (question.get("options") or {})
            assert answer["marking_points_total"] == 1
        else:
            structured += 1
            assert answer["question_type"] == "structured"
            expected = [str(part.get("label") or "").lower()
                        for part in question.get("parts") or []]
            got = [str(sub.get("label") or "").lower()
                   for sub in answer.get("subparts") or []]
            assert got == expected
            total = sum(int(point.split()[0]) for point in
                        answer["marking_points"])
            assert total == question["marks"]
    assert structured == 97
    report = json.loads(
        (BANK / "answers_report.json").read_text(encoding="utf-8"))
    assert report["answered"] == 427
    assert report["usable"] == 427
    assert report["missing"] == []


def test_v5_plans_meet_format_and_feasibility():
    if not (BANK / "index.json").is_file():
        pytest.skip("private ITT400 V2 bank is not present")
    if not (BANK / "answers.json").is_file():
        pytest.skip("private ITT400 V4 answers are not present")
    from src.subjects.itt400.assemble_v5 import build_plans
    plans = build_plans(20)
    assert len(plans) == 16
    assert len(build_plans(3)) == 3
    all_ids = set()
    all_clusters = set()
    for plan in plans[:3]:
        slots = plan["slots"]
        assert len(slots) == 39
        assert plan["total_marks"] == 100
        assert plan["distinct_papers"] == 12
        parts = {key: [s for s in slots if s["part"] == key]
                 for key in ("A", "B", "C")}
        assert len(parts["A"]) == 30
        assert len(parts["B"]) == 6
        assert len(parts["C"]) == 3
        assert [s["marks"] for s in parts["B"]] == [7, 6, 6, 6, 8, 7]
        assert [s["marks"] for s in parts["C"]] == [10, 10, 10]
        assert len({s["question_id"] for s in slots}) == 39
        assert len({s["duplicate_cluster"] for s in slots}) == 39
        ids = {s["question_id"] for s in slots}
        clusters = {s["duplicate_cluster"] for s in slots}
        assert ids.isdisjoint(all_ids)
        assert clusters.isdisjoint(all_clusters)
        all_ids |= ids
        all_clusters |= clusters
    assert len(all_ids) == 117
    assert len(all_clusters) == 117


def test_v5_seed_outputs_are_qa_clean_when_present():
    seeds = ROOT / "outputs" / "review" / "itt400_v2" / "seeds"
    if not (seeds / "seed_01" / "qa.json").is_file():
        pytest.skip("private ITT400 V5 seed outputs are not present")
    for seed in (1, 2, 3):
        root = seeds / f"seed_{seed:02d}"
        qa = json.loads((root / "qa.json").read_text(encoding="utf-8"))
        assert qa["problems"] == []
        assert qa["slots"] == 39
        assert qa["pieces"] == {"A": 30, "B": 6, "C": 3}
        assert qa["total_marks"] == 100
        assert qa["distinct_papers"] == 12
        for name in ("paper.docx", "paper.pdf", "scheme.docx",
                     "scheme.pdf", "plan.json", "meta.json"):
            assert (root / name).is_file()


def test_v6_library_manifest_and_plugin_when_present():
    cache = ROOT / "outputs" / "web_cache" / "ITT400"
    manifest_path = cache / "manifest.json"
    if not manifest_path.is_file():
        pytest.skip("private ITT400 V6 Library is not present")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    counts = manifest["counts"]
    assert manifest["subject"] == "ITT400"
    assert counts["seeds"] == 16
    assert counts["seed_cap"] == 16
    assert counts["total_papers"] == 16
    assert counts["total_marks"] == 1600
    assert counts["qa_problems"] == 0
    assert counts["max_question_reuse"] == 4
    assert counts["reuse_cap"] == 4
    assert counts["seeds_with_internal_duplicates"] == []
    assert counts["over_cap_questions"] == []
    reuse = json.loads((cache / "reuse_report.json").read_text(
        encoding="utf-8"))
    assert max(reuse["counts"].values()) == 4
    assert len(reuse["counts"]) == counts["distinct_questions_used"]
    for row in manifest["seeds"]:
        root = cache / f"seed_{row['seed']:02d}"
        assert row["qa"] == []
        assert row["total_marks"] == 100
        assert row["distinct_papers"] == 12
        assert len(row["questions"]) == 39
        assert len(set(row["questions"])) == 39
        for name in ("paper.docx", "paper.pdf", "scheme.docx",
                     "scheme.pdf", "plan.json", "qa.json", "meta.json"):
            assert (root / name).is_file()
        meta = json.loads((root / "meta.json").read_text(encoding="utf-8"))
        assert meta["subject"] == "ITT400"
        assert meta["total_marks"] == 100
        assert "2" in (meta.get("document_versions") or {})
    from src.subjects.itt400.plugin import (
        library_seeds, seed_cap, topic_labels)
    assert seed_cap() == 16
    assert library_seeds() == list(range(1, 17))
    labels = topic_labels()
    for tag in ("signals", "wireless", "ip_addressing",
                "encoding_modulation", "transmission_media"):
        assert tag in labels and labels[tag]
    subject = json.loads(
        (ROOT / "subjects/ITT400/subject.json").read_text(encoding="utf-8"))
    assert subject["documents"]["versions"] == [2]
    assert subject["documents"]["public_versions"] == [2]
    assert subject["plugins"]["library_seeds"].endswith(":library_seeds")
    assert subject["plugins"]["prebuild"].endswith(":build_seed")


def test_v7_public_bundle_is_v2_only_and_available():
    root = ROOT / "outputs" / "public_bundle"
    manifest_path = root / "library" / "ITT400" / "manifest.json"
    if not manifest_path.is_file():
        pytest.skip("private ITT400 public bundle is not present")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert manifest["subject"] == "ITT400"
    assert manifest["count"] == 16
    assert len(manifest["papers"]) == 16
    for paper in manifest["papers"]:
        assert [doc["version"] for doc in paper["documents"]] == [2]
        assert set(paper["files"]) == {
            "paper_v2_docx", "paper_v2_pdf",
            "scheme_v2_docx", "scheme_v2_pdf"}
        for rel in paper["files"].values():
            assert (root / rel).is_file()
    papers = list((root / "library" / "ITT400" / "papers").glob("*"))
    schemes = list((root / "library" / "ITT400" / "schemes").glob("*"))
    assert len(papers) == 32
    assert len(schemes) == 32
    assert all("(v2)" in path.name for path in papers + schemes)
    subject = json.loads(
        (root / "subjects" / "ITT400" / "subject.json").read_text(
            encoding="utf-8"))
    assert subject["status"] == "available"
    assert subject["paper_count"] == 16
    subjects = json.loads(
        (root / "subjects.json").read_text(encoding="utf-8"))["subjects"]
    itt = next(row for row in subjects if row["code"] == "ITT400")
    assert itt["available"] is True
    assert itt["papers"] == 16
    approval = ROOT / "outputs" / "review" / "itt400_v2" / "gate_c_approval.json"
    assert approval.is_file()
    state = load_state(ROOT, "ITT400")
    assert state["gates"]["C"]["status"] == "approved"
    assert state["stages"]["V7_publish"]["status"] == "done"
