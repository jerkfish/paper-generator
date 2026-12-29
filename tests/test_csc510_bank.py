"""CSC510 Pre-V0, V0, V1 notes pipeline and V2 Gate A bank guards."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from src.subjects.lifecycle import load_state
from src.subjects.registry import get_subject

ROOT = Path(__file__).resolve().parents[1]
TRACKING = ROOT / "data" / "tracking" / "csc510"
BANK = TRACKING / "bank"
NOTES = TRACKING / "notes"
DECKS = ROOT / "data" / "lecturedecks" / "CSC510"
PAGE_CHECKS = TRACKING / "page_checks"
AUDIT = ROOT / "src" / "subjects" / "csc510" / "mark_audit.json"


def test_csc510_contract_and_lifecycle_gate_a_approved():
    subject = get_subject("CSC510")
    assert subject.title == "Discrete Structures"
    assert subject.subject_type == "D"
    assert subject.strategy == "recycle"
    assert subject.status == "available"
    assert subject.variants["enabled"] is False
    perms = subject.permissions
    assert perms["papers"]["allowed"] is True
    assert perms["slides"]["allowed"] is True
    assert perms["cloud_processing"]["allowed"] is True
    assert perms["scheme"]["allowed"] is False
    assert perms["publication"]["allowed"] is True
    assert perms["publication"]["confirmed_by"] == "owner"
    assert perms["publication"]["confirmed_on"] == "2026-12-26"
    raw = json.loads((ROOT / "subjects" / "CSC510" / "subject.json")
                     .read_text(encoding="utf-8"))
    assert raw["capabilities"]["notes_grounded_answers"] is True
    assert raw["answers"]["sources"] == ["model_unofficial", "solver_verified"]
    assert raw["answers"]["notes_grounding"] == "required"
    fallback = raw["answers"]["fallback"]
    assert fallback["approved"] is True
    assert fallback["approved_by"] == "owner"
    assert fallback["approved_on"] == "2026-12-26"
    assert fallback["applies_to_topics"] == [
        "grammars_automata", "program_correctness"]
    assert "notes-fallback disclosure" in fallback["rule"]
    assert raw["notes"]["parser"] == "mineru"
    assert raw["notes"]["model"] == "vlm"
    assert raw["notes"]["originals_read_only"] is True
    assert raw["notes"]["fallback_approved"] is True
    assert raw["notes"]["fallback_approved_on"] == "2026-12-26"
    assert raw["extraction"]["method"] == "mineru"
    for name in ("subject_v1.json", "lifecycle_state_v1.json"):
        assert (ROOT / "docs" / "archive" / "csc510_v1" / name).is_file()
    state = load_state(ROOT, "CSC510")
    assert state["schema_version"] == 3
    assert state["lifecycle_status"] == "complete"
    for stage in ("pre_v0", "V0_intake", "V1_extract", "V2_bank",
                  "V3_format", "V4_answers", "V5_seeds_1_3", "V6_library",
                  "V7_publish", "V8_close_out"):
        assert state["stages"][stage]["status"] == "done"
    assert state["stages"]["V5_seeds_1_3"]["human_approval"]["required"] is True
    assert state["stages"]["V5_seeds_1_3"]["human_approval"]["approved"] is True
    assert state["stages"]["V5_seeds_1_3"]["human_approval"]["by"] == "owner"
    assert state["stages"]["V5_seeds_1_3"]["human_approval"]["on"] == (
        "2026-12-26")
    assert state["stages"]["V5_seeds_1_3"]["blockers"] == []
    assert all(stage["status"] == "done"
               for stage in state["stages"].values())
    assert state["gates"]["A"]["status"] == "approved"
    assert state["gates"]["A"]["by"] == "owner"
    assert state["gates"]["A"]["on"] == "2026-12-26"
    assert state["gates"]["B"]["status"] == "approved"
    assert state["gates"]["B"]["by"] == "owner"
    assert state["gates"]["B"]["on"] == "2026-12-26"
    assert state["gates"]["C"]["status"] == "approved"
    assert state["gates"]["C"]["by"] == "owner"
    assert state["gates"]["C"]["on"] == "2026-12-26"
    assert state["bank"] == {
        "questions": 267,
        "approved": 267,
        "needs_fix": 0,
        "rejected": 0,
        "assets": 12,
        "duplicate_clusters": 0,
    }
    assert state["answers"] == {
        "official": 0, "solver_verified": 0,
        "model_unofficial": 267, "human_checked": 0,
    }
    assert state["llm_cost"]["total_usd"] == 0.618938
    assert state["llm_cost"]["by_stage"]["V4_answers"] == 0.618938
    assert state["llm_cost"]["by_stage"]["V3_format"] == 0.0
    assert state["llm_cost"]["by_stage"]["V5_seeds_1_3"] == 0.0
    assert state["llm_cost"]["by_stage"]["V6_library"] == 0.0
    assert state["llm_cost"]["by_stage"]["V7_publish"] == 0.0
    assert state["llm_cost"]["by_stage"]["V8_close_out"] == 0.0
    assert len(state["parser_provenance"]) == 21
    assert len(state["notes_parser_provenance"]) == 8
    assert state["stop_reason"] == (
        "Complete: published library-only under Gate C; V8 close-out done.")
    assert state["notes_fallback"]["approved"] is True
    assert state["notes_fallback"]["approved_by"] == "owner"
    assert state["notes_fallback"]["approved_on"] == "2026-12-26"
    assert len(state["owner_resolutions"]) == 2
    assert state["owner_resolutions"][0]["question_id"] == (
        "CSC510-2014-JUN-Q2")
    assert state["owner_resolutions"][0]["decision"] == (
        "accept joint attribution")
    assert state["owner_resolutions"][1]["decision"] == (
        "approve notes fallback")
    assert len(state["unsure"]) == 1
    assert state["unsure"][0]["blocking"] is False
    assert "No official CSC510 marking scheme" in state["unsure"][0]["item"]
    assert state["lifecycle_status"] == "complete"
    assert raw["status"] == "available"
    for stage in ("pre_v0", "V0_intake", "V1_extract"):
        for evidence in state["stages"][stage]["evidence"]:
            if evidence.startswith(("http://", "https://")):
                continue
            assert (ROOT / evidence).exists(), evidence
    for stage in ("V0_intake", "V1_extract", "V2_bank"):
        for evidence in state["stages"][stage]["evidence"]:
            if evidence.startswith(("http://", "https://")):
                continue
            assert (ROOT / evidence).exists(), evidence
    for evidence in state["gates"]["A"]["evidence"]:
        if evidence.startswith(("http://", "https://")):
            continue
        assert (ROOT / evidence).exists(), evidence
    for stage in ("V3_format", "V4_answers", "V5_seeds_1_3",
                  "V6_library", "V7_publish", "V8_close_out"):
        for evidence in state["stages"][stage]["evidence"]:
            if evidence.startswith(("http://", "https://")):
                continue
            assert (ROOT / evidence).exists(), evidence
    for gate in ("B", "C"):
        for evidence in state["gates"][gate]["evidence"]:
            assert (ROOT / evidence).exists(), evidence
    documents = raw.get("documents") or {}
    assert documents["versions"] == [2]
    assert documents["public_versions"] == [2]
    assert documents["v2_status"] == (
        "V8 complete; published library-only under Gate C")
    assert documents["v2_built_seeds"] == list(range(1, 21))
    assert documents["v2_publication"] == (
        "published library-only on 2026-12-26 under Gate C; v1 is legacy "
        "and not public")


def test_csc510_parser_helpers_and_audit_config():
    from src.subjects.csc510.bank_build import (
        _clean_header_footer, _eq_label, _split_options)

    assert _clean_header_footer("(4 marks) CONFIDENTIAL") == "(4 marks)"
    assert _clean_header_footer("(6 marks)") == "(6 marks)"
    assert _clean_header_footer("CONFIDENTIAL") == ""
    assert _clean_header_footer(
        "CONFIDENTIAL PART B (70 MARKS) 5 CS/FEB 2026/CSC510 TERDJKA"
    ) == "PART B (70 MARKS)"
    assert _clean_header_footer("© Hak Cipta Universiti Teknologi MARA") == ""
    assert _clean_header_footer("e") == ""
    assert _clean_header_footer("}") == ""
    assert _eq_label(r"\mathbf {c}) \quad R \rightarrow P") == (
        "part", "c", r"R \rightarrow P")
    assert _eq_label(r"ⓑ) \quad (A \cup B) ^ {c}") == (
        "part", "b", r"(A \cup B) ^ {c}")
    assert _eq_label(r"$$ a) \quad f(x) = 2x + 1") == (
        "part", "a", "f(x) = 2x + 1")
    assert _eq_label(r"$$ \mathrm{d)} \quad (A \cup B)") == (
        "part", "d", r"(A \cup B)")
    array_label = _eq_label(
        r"$$ \begin{array}{l} \text {b)} \quad \text {Prove that:} \\ x \end{array}$$")
    assert array_label[0] == "part" and array_label[1] == "b"
    assert "Prove that:" in array_label[2]
    assert _eq_label(r"$$ \mathrm{A} \rightarrow \mathrm{B}$$") == (
        "", "", r"$$ \mathrm{A} \rightarrow \mathrm{B}$$")
    stem, options, missing = _split_options(
        "Negation of statement $(A \\to B) \\to (B \\land C)$ is ____\n"
        "A. $(A \\to B) \\land \\neg (B \\land C)$ "
        "B. $\\neg (A \\land B) \\lor (B \\lor C)$ "
        "C. $(A \\to B) \\land (\\neg B \\land C)$ "
        "D. None of the above")
    assert missing == []
    assert options["A"] == "$(A \\to B) \\land \\neg (B \\land C)$"
    assert options["B"] == "$\\neg (A \\land B) \\lor (B \\lor C)$"
    assert options["C"] == "$(A \\to B) \\land (\\neg B \\land C)$"
    assert options["D"] == "None of the above"
    assert stem.endswith("____")
    regex_stem, regex_options, regex_missing = _split_options(
        "The regular expression representing the set of all strings over "
        "{ A, B } ending with AA and begin with B is,\n"
        "A. AA (A + B) \\* B\n"
        "B. BB (A + B) \\* AA\n"
        "C. B (A + B) \\* AA\n"
        "D. B (AB) \\* BB")
    assert regex_missing == []
    assert regex_options["A"] == "AA (A + B) \\* B"
    assert regex_options["B"] == "BB (A + B) \\* AA"
    assert regex_options["C"] == "B (A + B) \\* AA"
    assert regex_options["D"] == "B (AB) \\* BB"
    assert "regular expression" in regex_stem
    audit = json.loads(AUDIT.read_text(encoding="utf-8"))
    assert audit["subject"] == "CSC510"
    assert len(audit["corrections"]) == 11
    assert len(audit["rewrites"]) == 2
    assert len(audit["question_notes"]) == 1
    assert len(audit["unsure"]) == 1
    entries = list(audit["corrections"]) + list(audit["rewrites"])
    entries += list(audit["question_notes"])
    for entry in entries:
        evidence = entry.get("evidence")
        assert evidence, entry
        if isinstance(evidence, list):
            assert evidence
            for item in evidence:
                if PAGE_CHECKS.exists():
                    assert (ROOT / item).is_file(), item
        elif PAGE_CHECKS.exists():
            assert (ROOT / evidence).is_file(), evidence
    owner = json.loads((ROOT / "src" / "subjects" / "csc510" /
                        "owner_decisions.json")
                       .read_text(encoding="utf-8"))
    assert owner["subject"] == "CSC510"
    joint = owner["joint_attribution_acceptance"]
    assert joint["question_id"] == "CSC510-2014-JUN-Q2"
    assert joint["decision"] == "accept joint attribution"
    fallback = owner["notes_fallback"]
    assert fallback["approved"] is True
    assert fallback["approved_by"] == "owner"
    assert fallback["approved_on"] == "2026-12-26"
    assert fallback["applies_to_topics"] == [
        "grammars_automata", "program_correctness"]
    from src.subjects.csc510.review_apply import (
        _delete_or_keep, _owner_html, _plain_note)
    assert _delete_or_keep("not a Figure ignore this.")[0] == "delete"
    assert _delete_or_keep("ignore ths")[0] == "delete"
    assert _delete_or_keep("use extracted table") == (
        "keep", "use extracted table")
    document, note = _owner_html(
        "<!DOCTYPE html><html><body><p>diagram</p></body></html>")
    assert document.startswith("<!DOCTYPE html>") and note == ""
    assert _plain_note("<p>hello</p>") == "hello"
    document, note = _owner_html(
        "please use this <!DOCTYPE html><html><body>x</body></html>")
    assert document.startswith("<!DOCTYPE html>")
    assert "please use this" in note


def test_csc510_notes_pipeline_and_manifest():
    manifest_path = TRACKING / "notes_manifest.json"
    if not manifest_path.is_file():
        pytest.skip("private CSC510 notes manifest is not present")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert manifest["subject"] == "CSC510"
    assert manifest["count"] == 8
    assert manifest["total_pages"] == 172
    assert manifest["originals_read_only"] is True
    assert len(manifest["notes"]) == 8
    assert sum(1 for item in manifest["notes"]
               if item["kind"] == "pptx") == 5
    assert sum(1 for item in manifest["notes"]
               if item["kind"] == "pdf") == 3
    for item in manifest["notes"]:
        assert item["originals_match"] is True
        copy = DECKS / item["canonical_name"]
        if copy.is_file():
            assert hashlib.sha256(copy.read_bytes()).hexdigest() == item["sha256"]
        assert (DECKS / item["canonical_name"]).is_file()
    status = json.loads((NOTES / "notes_status.json")
                        .read_text(encoding="utf-8"))
    summary = status["summary"]
    assert summary["notes_total"] == 8
    assert summary["done"] == 8
    assert summary["failed"] == 0
    assert summary["pages"] == 172
    assert summary["chunks"] == 172
    assert summary["cost_usd"] == 0.0
    for note_id, entry in status["notes"].items():
        assert entry["status"] == "done"
        assert entry["model"] == "vlm"
        assert Path(entry["cache_dir"]).is_dir()
        assert Path(entry["zip"]).is_file()
        assert (Path(entry["cache_dir"]) / "review" / "notes_note.json").is_file()
    corpus = json.loads((NOTES / "notes_corpus.json")
                        .read_text(encoding="utf-8"))
    assert corpus["subject"] == "CSC510"
    assert corpus["parser"] == "mineru"
    assert corpus["model"] == "vlm"
    assert corpus["notes_count"] == 8
    assert corpus["chunk_count"] == 172
    assert len(corpus["chunks"]) == 172
    assert {chunk["note_id"] for chunk in corpus["chunks"]} == {
        f"CSC510-NOTE-{index:02d}" for index in range(1, 9)}
    for chunk in corpus["chunks"]:
        assert chunk["note_title"]
        assert chunk["text"].strip()
        assert chunk["page"] == chunk["slide"]
    from src.subjects.csc510.notes import format_notes_context, search_notes
    hits = search_notes("De Morgan logical equivalence CNF", top_k=3)
    assert hits and any(hit.get("note_id") == "CSC510-NOTE-03" for hit in hits)
    set_hits = search_notes("union intersection sets", top_k=3)
    assert set_hits and set_hits[0].get("note_id") == "CSC510-NOTE-06"
    rel_hits = search_notes(
        "reflexive symmetric transitive equivalence relation", top_k=3)
    assert any(hit.get("note_id") == "CSC510-NOTE-07" for hit in rel_hits)
    fn_hits = search_notes(
        "injective surjective bijective function", top_k=3)
    assert any(hit.get("note_id") == "CSC510-NOTE-08" for hit in fn_hits)
    context = format_notes_context(hits[:2])
    assert "CSC510-NOTE-03" in context


def test_csc510_bank_gate_a_package():
    index_path = BANK / "index.json"
    if not index_path.is_file():
        pytest.skip("private CSC510 V2 bank is not present")
    index = json.loads(index_path.read_text(encoding="utf-8"))
    counts = index["counts"]
    assert counts["papers"] == 21
    assert counts["papers_expected"] == 21
    assert counts["papers_missing"] == 0
    assert counts["papers_incomplete"] == 0
    assert counts["questions"] == 267
    assert counts["objective_questions"] == 120
    assert counts["structured_questions"] == 147
    assert counts["approved"] == 267
    assert counts["needs_fix"] == 0
    assert counts["rejected"] == 0
    assert counts["extracted"] == 0
    assert counts["marks_total"] == 2100
    assert counts["assets"] == 12
    assert counts["rejected_assets"] == 4
    assert counts["duplicate_clusters"] == 0
    assert counts["near_duplicate_pairs"] == 20
    assert counts["unsure"] == 1
    assert len(index["papers"]) == 21
    assert all(row["marks"] == 100 for row in index["papers"])
    assert sum(1 for row in index["papers"]
               if row["format"].startswith("current")) == 8
    assert sum(1 for row in index["papers"]
               if row["format"].startswith("legacy")) == 13

    from src.bank.schema import validate_asset, validate_question
    question_files = sorted((BANK / "questions").glob("*.json"))
    assert len(question_files) == 267
    statuses = {"extracted": 0, "needs_fix": 0, "approved": 0, "rejected": 0}
    objective_count = 0
    for path in question_files:
        question = json.loads(path.read_text(encoding="utf-8"))
        assert validate_question(question, require_hash=True) == []
        statuses[question["status"]] += 1
        assert "�" not in question["native_text"]
        if question["part"] == "A":
            objective_count += 1
            options = question.get("options") or {}
            assert set(options) == {"A", "B", "C", "D"}
            assert all(options[letter].strip() for letter in "ABCD")
    assert objective_count == 120
    assert statuses == {
        "extracted": 0, "needs_fix": 0, "approved": 267, "rejected": 0}
    asset_files = sorted((BANK / "assets").glob("*.json"))
    assert len(asset_files) == 16
    verdicts = {"approved": 0, "pending": 0, "rejected": 0}
    for path in asset_files:
        asset = json.loads(path.read_text(encoding="utf-8"))
        assert validate_asset(asset) == []
        assert asset["source_file"]
        assert asset["source_paper"].startswith("CSC510-")
        assert "<table" not in str(asset.get("caption") or "")
        verdicts[asset["verdict"]] += 1
        if asset["verdict"] == "rejected":
            assert asset["selected_treatment"] == "deleted"
            assert asset["rejected_reason"]
        else:
            assert Path(asset["path"]).is_file()
        if asset.get("selected_treatment") == "html_recreation":
            assert asset["owner_recreation_html"] == f"{asset['id']}.html"
            assert asset["owner_recreation_file"] == f"{asset['id']}.png"
            html_path = (BANK / "review" / "owner_recreations" /
                         asset["owner_recreation_html"])
            png_path = Path(asset["path"])
            assert html_path.is_file()
            assert png_path.is_file()
            assert png_path.parent == BANK / "review" / "owner_recreations"
    assert verdicts == {"approved": 12, "pending": 0, "rejected": 4}
    review = (BANK / "review" / "index.html").read_text(encoding="utf-8")
    assert review.count('class="question"') == 267
    assert review.count('class="asset"') == 12
    full_review = (BANK / "review" / "all.html").read_text(encoding="utf-8")
    assert full_review.count('class="question"') == 267
    assert full_review.count('class="asset"') == 12
    round2_review = (BANK / "review" / "round2.html").read_text(
        encoding="utf-8")
    assert round2_review.count('class="question"') == 11
    assert round2_review.count('class="asset"') == 8
    assert (BANK / "review" / "index_by_paper.html").is_file()
    assert (BANK / "review" / "marks.csv").is_file()
    assert (BANK / "review" / "ROUND2.md").is_file()
    assert (BANK / "review" / "review_decisions.json").is_file()
    assert (BANK / "review" / "review_decisions_round2.json").is_file()
    assert (BANK / "review" / "owner_decisions_round1.json").is_file()
    assert (BANK / "review" / "review_apply_report.md").is_file()
    assert (BANK / "review" / "review_apply_report.json").is_file()
    assert (BANK / "review" / "review_apply_report_round2.md").is_file()
    assert (BANK / "review" / "review_apply_report_round2.json").is_file()
    assert len(list((BANK / "review" / "owner_recreations").glob("*.html"))) == 8
    assert len(list((BANK / "review" / "owner_recreations").glob("*.png"))) == 8
    approvals = json.loads((BANK / "approvals.json").read_text(
        encoding="utf-8"))
    assert approvals["gate_a"]["status"] == "approved"
    assert approvals["gate_a"]["by"] == "owner"
    assert approvals["gate_a"]["on"] == "2026-12-26"
    assert approvals["review_round"] == 2
    assert len(approvals["by_qid"]) == 267
    assert set(approvals["by_qid"].values()) == {"approved"}
    assert approvals["notes_fallback"]["approved"] is True
    assert len(approvals["owner_resolutions"]) == 2
    report = json.loads((BANK / "gate1_report.json").read_text(
        encoding="utf-8"))
    assert report["status"] == "approved"
    assert report["review_round"] == 2
    assert report["next_review_round"] is None
    assert report["owner_approval"]["required"] is True
    assert report["owner_approval"]["approved"] is True
    assert report["owner_approval"]["by"] == "owner"
    assert report["owner_approval"]["on"] == "2026-12-26"
    assert report["counts"] == counts
    assert report["needs_fix"] == []
    assert report["audit"]["applied"] == {
        "corrections": 11, "rewrites": 2, "notes": 1}
    assert report["notes"]["notes_count"] == 8
    assert report["notes"]["chunk_count"] == 172
    assert report["notes_fallback"]["approved"] is True
    assert len(report["owner_resolutions"]) == 2
    assert Path(report["review_sheet"]).name == "index.html"
    assert Path(report["all_review_sheet"]).name == "all.html"
    apply_report = json.loads((BANK / "review" / "review_apply_report.json")
                              .read_text(encoding="utf-8"))
    assert apply_report["counts"]["owner_approved"] == 255
    assert apply_report["counts"]["owner_needs_fix"] == 12
    assert apply_report["counts"]["owner_override_approved"] == 1
    assert apply_report["counts"]["asset_recreation_html"] == 8
    assert apply_report["counts"]["asset_rendered"] == 8
    assert apply_report["counts"]["asset_render_failed"] == 0
    assert apply_report["counts"]["asset_deleted"] == 4
    assert apply_report["gate_a"] == "pending round 2 re-review"
    round2_report = json.loads(
        (BANK / "review" / "review_apply_report_round2.json")
        .read_text(encoding="utf-8"))
    assert round2_report["counts"]["decisions"] == 11
    assert round2_report["counts"]["owner_approved"] == 11
    assert round2_report["counts"]["owner_needs_fix"] == 0
    assert round2_report["counts"]["asset_recreation_approved"] == 8
    assert round2_report["counts"]["bank_approved"] == 267
    assert round2_report["counts"]["assets_approved"] == 12
    assert round2_report["counts"]["assets_pending"] == 0
    assert round2_report["gate_a"] == "approved"
    corrections = json.loads((BANK / "corrections.json").read_text(
        encoding="utf-8"))
    assert corrections["applied"] == {
        "corrections": 11, "rewrites": 2, "notes": 1}
    assert len(corrections["corrections"]) == 11
    assert len(corrections["rewrites"]) == 2
    duplicates = json.loads((BANK / "duplicates.json").read_text(
        encoding="utf-8"))
    assert duplicates["exact"] == []
    assert len(duplicates["near"]) == 20
    unsure = json.loads((BANK / "unsure.json").read_text(encoding="utf-8"))
    assert len(unsure["items"]) == 1
    assert unsure["items"][0]["blocking"] is False
    assert "No official CSC510 marking scheme" in unsure["items"][0]["item"]
    assert not any("Lecture notes coverage gap" in item["item"]
                   for item in unsure["items"])


def test_csc510_bank_source_corrections_applied():
    if not (BANK / "questions" / "CSC510-2022-FEB-Q5.json").is_file():
        pytest.skip("private CSC510 V2 bank is not present")

    def load(qid: str) -> dict:
        return json.loads((BANK / "questions" / f"{qid}.json")
                          .read_text(encoding="utf-8"))

    q5 = load("CSC510-2022-FEB-Q5")
    assert q5["marks"] == 20
    assert [(part["label"], part["marks"])
            for part in q5["subpart_marks"]] == [
                ("a", 7), ("b", 7), ("c", 6)]
    assert q5["status"] == "approved"
    assert "5x³ + 1" in q5["native_text"]
    assert "B ∩ C" in q5["native_text"]
    parts_q5 = {part["label"]: part for part in q5["parts"]}
    assert [sub["label"] for sub in parts_q5["a"]["subparts"]] == [
        "i", "ii", "iii"]
    assert [sub["marks"] for sub in parts_q5["b"]["subparts"]] == [2, 2, 3]
    q7 = load("CSC510-2022-FEB-Q7")
    assert q7["marks"] == 14
    assert q7["status"] == "approved"
    assert [(part["label"], part["marks"])
            for part in q7["subpart_marks"]] == [
                ("a", 4), ("b", 4), ("c", 6)]
    parts_q7 = {part["label"]: part for part in q7["parts"]}
    assert parts_q7["b"]["subparts"] == []
    assert [sub["label"] for sub in parts_q7["c"]["subparts"]] == [
        "i", "ii", "iii"]
    assert [sub["marks"] for sub in parts_q7["c"]["subparts"]] == [2, 2, 2]
    assert "c)\ni. Find the loop invariant" in q7["native_text"]
    assert "z ≥ 10" in q7["native_text"]

    a01 = load("CSC510-2024-JUL-A01")
    assert a01["options"] == {
        "A": "$(A \\to B) \\land \\neg (B \\land C)$",
        "B": "$\\neg (A \\land B) \\lor (B \\lor C)$",
        "C": "$(A \\to B) \\land (\\neg B \\land C)$",
        "D": "None of the above",
    }
    a14 = load("CSC510-2026-JUL-A14")
    assert a14["options"]["A"] == "AA (A + B) \\* B"
    assert a14["options"]["B"] == "BB (A + B) \\* AA"

    q_2014_dec = load("CSC510-2014-DEC-Q5")
    assert q_2014_dec["marks"] == 20
    assert [(part["label"], part["marks"])
            for part in q_2014_dec["subpart_marks"]] == [
                ("a", 2), ("b", 10), ("c", 8)]
    q_2015_dec = load("CSC510-2015-DEC-Q5")
    assert q_2015_dec["marks"] == 18
    parts_2015 = {part["label"]: part for part in q_2015_dec["parts"]}
    assert [sub["marks"] for sub in parts_2015["b"]["subparts"]] == [4, 2]
    q_2018_jun = load("CSC510-2018-JUN-Q5")
    assert q_2018_jun["marks"] == 6
    assert [(part["label"], part["marks"])
            for part in q_2018_jun["subpart_marks"]] == [
                ("a", 3), ("b", 3)]
    q_2019_jun = load("CSC510-2019-JUN-Q5")
    assert q_2019_jun["marks"] == 6
    assert [(part["label"], part["marks"])
            for part in q_2019_jun["subpart_marks"]] == [
                ("a", 2), ("b", 2), ("c", 2)]
    q_2019_jun_q6 = load("CSC510-2019-JUN-Q6")
    assert q_2019_jun_q6["marks"] == 12
    parts_q6 = {part["label"]: part for part in q_2019_jun_q6["parts"]}
    for label in ("a", "b"):
        assert [sub["marks"] for sub in parts_q6[label]["subparts"]] == [
            2, 2, 2]
    q_2014_jun = load("CSC510-2014-JUN-Q2")
    assert q_2014_jun["status"] == "approved"
    assert q_2014_jun["parse_notes"] == []
    assert q_2014_jun["marks"] == 20
    assert [(part["label"], part["marks"])
            for part in q_2014_jun["subpart_marks"]] == [
                ("a", 4), ("b", 4), ("c", 0), ("d", 6), ("e", 6)]
    assert q_2014_jun["owner_resolution"]["decision"] == (
        "accept joint attribution")
    assert q_2014_jun["owner_joint_attribution"] == {
        "shared_marks": 6,
        "attributed_to": "d",
        "unallocated_parts": ["c"],
        "accepted_on": "2026-12-26",
    }
    assert "joint attribution" in q_2014_jun["review_note_text"]
    for qid in ("CSC510-2026-FEB-Q4", "CSC510-2026-JUL-Q1"):
        ignored = load(qid)
        assert ignored["status"] == "approved"
        assert ignored["assets"] == []
        assert "[Figure]" not in ignored["native_text"]
    a15 = load("CSC510-2026-FEB-A15")
    assert a15["status"] == "approved"
    assert a15["assets"] == []
    q3 = load("CSC510-2026-JUL-Q3")
    assert q3["status"] == "approved"
    assert q3["assets"] == ["A-CSC510-2026-JUL-Q3-T1"]
    asset_q3 = json.loads((BANK / "assets" /
                           "A-CSC510-2026-JUL-Q3-T1.json")
                          .read_text(encoding="utf-8"))
    assert asset_q3["review_choice_original"] == "use_original"
    assert asset_q3["review_choice"] == "use_recreation"
    assert asset_q3["selected_treatment"] == "html_recreation"
    assert asset_q3["verdict"] == "approved"
    assert "round 2" in asset_q3["review_note_text"]
    rejected = json.loads((BANK / "assets" /
                           "A-CSC510-2026-FEB-Q4-F1.json")
                          .read_text(encoding="utf-8"))
    assert rejected["verdict"] == "rejected"
    assert rejected["selected_treatment"] == "deleted"
    for qid, aid in (
            ("CSC510-2014-DEC-Q5", "A-CSC510-2014-DEC-Q5-F1"),
            ("CSC510-2015-DEC-Q5", "A-CSC510-2015-DEC-Q5-T1"),
            ("CSC510-2016-JUN-Q6", "A-CSC510-2016-JUN-Q6-F1"),
            ("CSC510-2018-JUN-Q8", "A-CSC510-2018-JUN-Q8-F1"),
            ("CSC510-2023-JUL-A12", "A-CSC510-2023-JUL-A12-T1"),
            ("CSC510-2024-JUL-Q3", "A-CSC510-2024-JUL-Q3-T1"),
            ("CSC510-2026-FEB-Q3", "A-CSC510-2026-FEB-Q3-T1")):
        assert load(qid)["status"] == "approved"
        recreation = json.loads((BANK / "assets" / f"{aid}.json")
                                .read_text(encoding="utf-8"))
        assert recreation["verdict"] == "approved"
        assert recreation["selected_treatment"] == "html_recreation"
        assert "round 2" in recreation["review_note_text"]


def test_csc510_v3_v4_v5_pipeline_and_gate_b_package():
    format_path = TRACKING / "format_profile.json"
    if not format_path.is_file():
        pytest.skip("private CSC510 V3-V5 artifacts are not present")
    from src.subjects.csc510 import roles
    from src.subjects.csc510.assemble_v5 import build_plans

    report = roles.role_report()
    assert report["subject"] == "CSC510"
    assert report["current_format_paper_count"] == 8
    assert report["total_marks"] == 100
    assert report["part_a_slots"] == 15
    assert report["part_a_marks_each"] == 2
    assert report["part_a_total"] == 30
    assert report["part_b_slots"] == 4
    assert report["part_b_total"] == 70
    slot_b = report["slot_roles"]["B"]
    assert report["slot_roles"]["A"]["questions"] == 120
    assert slot_b["questions"] == 32
    assert slot_b["valid_combinations_sum_70"] == 810
    assert report["distinct_seeds_without_reuse"] == 6
    assert report["feasible_seeds"] == 20

    profile = json.loads(format_path.read_text(encoding="utf-8"))
    assert profile["subject"] == "CSC510"
    assert profile["total_marks"] == 100
    assert profile["duration"] == "3 HOURS"
    assert [section["key"] for section in profile["sections"]] == [
        "A", "B"]
    assert profile["sections"][0]["questions"] == 15
    assert profile["sections"][0]["marks_per_slot"] == [2] * 15
    assert profile["sections"][0]["total_marks"] == 30
    assert profile["sections"][1]["marks_selection"] == "sum_exact"
    assert profile["sections"][1]["total_marks"] == 70
    assert profile["marks_policy"]["selection"] == "sum_exact_structured"
    assert profile["marks_policy"]["tolerance"] is None
    assert profile["cover_template"] == (
        "data/reference/CSC510/CSC510 TEMPLATE.docx")
    assert profile["scheme_template"] == (
        "data/reference/CSC510/CSC510 SCHEME.docx")
    check = json.loads(
        (TRACKING / "template_check.json").read_text(encoding="utf-8"))
    assert check["problems"] == []
    for rel in (profile["cover_template"], profile["scheme_template"]):
        assert (ROOT / rel).is_file()
    reference = ROOT / "data" / "reference" / "CSC510"
    paper_html = reference / "coverpage_paper_v3.html"
    scheme_html = reference / "coverpage_scheme_v3.html"
    assert paper_html.is_file()
    assert scheme_html.is_file()
    paper_source = paper_html.read_text(encoding="utf-8")
    scheme_source = scheme_html.read_text(encoding="utf-8")
    for marker in ("DISCRETE STRUCTURES", "CSC510", "JULY 2026",
                   "PART A (15 Questions)", "PART B (4 Questions)",
                   "3 HOURS", "FINAL EXAMINATION", "CS/JUL 2026/CSC510"):
        assert marker in paper_source, marker
    for marker in ("DISCRETE STRUCTURES", "CSC510", "JULY 2026",
                   "3 HOURS", "MARKING SCHEME", "MARKING SCHEME NOTES",
                   "267 approved bank questions"):
        assert marker in scheme_source, marker
    import re as _re
    for source in (paper_source, scheme_source):
        assert _re.search(r"\.meta\s*\{[^}]*font-size:\s*11\.5pt",
                          source, _re.S)
    import zipfile as _zipfile
    for template_name in ("CSC510 TEMPLATE.docx", "CSC510 SCHEME.docx"):
        with _zipfile.ZipFile(reference / template_name) as archive:
            xml = archive.read("word/document.xml").decode("utf-8")
        assert "DISCRETE STRUCTURES" in xml
        sizes = set()
        for block in _re.findall(r"<w:r\b[^>]*>.*?</w:r>", xml, _re.S):
            if "DISCRETE STRUCTURES" in block:
                sizes.update(_re.findall(r'<w:sz w:val="(\d+)"/>', block))
        assert "23" in sizes, (template_name, sizes)
    feasibility = json.loads(
        (TRACKING / "feasibility.json").read_text(encoding="utf-8"))
    assert feasibility["feasible_seeds"] == 20
    assert feasibility["distinct_seeds_without_reuse"] == 6
    assert feasibility["slot_roles"]["B"]["valid_combinations_sum_70"] == 810

    answer_report = json.loads(
        (BANK / "answers_report.json").read_text(encoding="utf-8"))
    assert answer_report["questions"] == 267
    assert answer_report["answered"] == 267
    assert answer_report["usable"] == 267
    assert answer_report["provenance"] == {
        "official": 0, "solver_verified": 0,
        "model_unofficial": 267, "human_checked": 0}
    assert answer_report["model"] == "deepseek-flash"
    assert answer_report["cost_usd"] == pytest.approx(0.618938)
    grounding = answer_report["notes_grounding"]
    assert grounding["mode_counts"] == {"notes": 193, "notes_fallback": 74}
    assert grounding["missing_citations"] == []
    assert grounding["fallback_approval"]["approved"] is True
    assert grounding["fallback_approval"]["approved_by"] == "owner"
    assert grounding["fallback_approval"]["approved_on"] == "2026-12-26"
    assert set(grounding["fallback_approval"]["applies_to_topics"]) == {
        "grammars_automata", "program_correctness"}
    answers = json.loads(
        (BANK / "answers.json").read_text(encoding="utf-8"))["by_qid"]
    assert len(answers) == 267
    assert all(answer["usable"] for answer in answers.values())
    assert all(answer["provenance"] == "model_unofficial"
               for answer in answers.values())
    modes: dict[str, int] = {}
    for answer in answers.values():
        mode = answer["notes_grounding"]["mode"]
        modes[mode] = modes.get(mode, 0) + 1
        if mode == "notes_fallback":
            fallback = answer["notes_grounding"]["fallback"]
            assert fallback["approved"] is True
            assert fallback["topics"]
            assert set(fallback["topics"]) <= {
                "grammars_automata", "program_correctness"}
        else:
            assert answer["notes_grounding"]["citations"]
    assert modes == {"notes": 193, "notes_fallback": 74}

    plans = build_plans(3)
    assert len(plans) == 3
    all_ids: list[str] = []
    for plan in plans:
        slots = plan["slots"]
        assert len(slots) == 19
        assert plan["total_marks"] == 100
        assert plan["part_a_marks"] == 30
        assert plan["part_b_marks"] == 70
        assert plan["distinct_papers"] == 8
        assert len([row for row in slots if row["part"] == "A"]) == 15
        assert all(row["marks"] == 2 for row in slots
                   if row["part"] == "A")
        part_b = [row for row in slots if row["part"] == "B"]
        assert len(part_b) == 4
        assert sum(row["marks"] for row in part_b) == 70
        assert len({row["source_paper"] for row in part_b}) == 4
        all_ids.extend(row["question_id"] for row in slots)
    assert len(all_ids) == 57
    assert len(set(all_ids)) == 57

    summary = json.loads(
        (TRACKING / "build_summary.json").read_text(encoding="utf-8"))
    assert summary["subject"] == "CSC510"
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
    assert counts["slots_across_seeds"] == 57
    assert counts["max_reuse_seed_1_3"] == 1
    assert counts["qa_problems"] == 0
    assert counts["model_unofficial_answers"] == 267
    assert counts["notes_grounded_answers"] == 193
    assert counts["notes_fallback_answers"] == 74
    assert counts["v4_cost_usd"] == pytest.approx(0.618938)
    assert counts["paper_code_blocks"] >= 13
    assert counts["paper_code_block_lines"] >= 92
    assert counts["paper_code_syntax_runs"] >= 840
    for seed in (1, 2, 3):
        root = (ROOT / "outputs" / "review" / "csc510_v2" / "seeds" /
                f"seed_{seed:02d}")
        for name in ("plan.json", "paper.docx", "paper.pdf", "scheme.docx",
                     "scheme.pdf", "qa.json", "meta.json", "evidence.json"):
            path = root / name
            assert path.is_file(), name
            assert path.stat().st_size > 0
        qa = json.loads((root / "qa.json").read_text(encoding="utf-8"))
        assert qa["problems"] == []
        assert qa["slots"] == 19
        assert qa["pieces"] == {"A": 15, "B": 4}
        assert qa["total_marks"] == 100
        assert qa["part_a_marks"] == 30
        assert qa["part_b_marks"] == 70
        assert qa["distinct_papers"] == 8
        assert qa["paper_pages"] >= 1
        assert qa["scheme_pages"] >= 1
        assert qa["code_blocks"] >= 1
        assert qa["code_block_lines"] >= 1
        assert qa["code_syntax_runs"] >= 1
        with _zipfile.ZipFile(root / "paper.docx") as archive:
            paper_xml = archive.read("word/document.xml").decode("utf-8")
        with _zipfile.ZipFile(root / "scheme.docx") as archive:
            scheme_xml = archive.read("word/document.xml").decode("utf-8")
        assert 'w:fill="F6F8FA"' in paper_xml
        assert "Consolas" in paper_xml
        assert 'w:sz w:val="23"' in paper_xml
        assert "Marking points" not in scheme_xml
        assert "ANSWER KEY" in scheme_xml
        assert "ANSWER EXPLANATIONS" in scheme_xml
        scheme_text = "\n".join(
            _re.findall(r"<w:t(?:\s[^>]*)?>(.*?)</w:t>", scheme_xml, _re.S))
        key_block = scheme_text.split("ANSWER KEY", 1)[1].split(
            "ANSWER EXPLANATIONS", 1)[0]
        assert len(_re.findall(r"\b\d+\.\s*[A-D]\b", key_block)) == 15
        assert "DISCRETE STRUCTURES" in paper_xml
        assert "DISCRETE STRUCTURES" in scheme_xml
    for rel in (
            "data/tracking/csc510/V4_REPORT.md",
            "data/tracking/csc510/V5_REPORT.md",
            "data/tracking/csc510/GATE_B_REPORT.md",
            "data/tracking/csc510/answer_sample_review.md",
            "outputs/review/csc510_v2/GATE_B.md",
            "outputs/review/csc510_v2/index.html",
            "outputs/review/csc510_v2/feasibility.json"):
        assert (ROOT / rel).is_file(), rel
    gate_md = (ROOT / "outputs" / "review" / "csc510_v2" /
               "GATE_B.md").read_text(encoding="utf-8")
    assert "Status: **approved by owner, 2026-12-26**" in gate_md
    assert "Gate B is **approved** by the owner on 2026-12-26" in gate_md
    assert "pending owner approval" not in gate_md
    approval = json.loads(
        (ROOT / "outputs" / "review" / "csc510_v2" /
         "gate_b_approval.json").read_text(encoding="utf-8"))
    assert approval["subject"] == "CSC510"
    assert approval["gate"] == "B"
    assert approval["status"] == "approved"
    assert approval["by"] == "owner"
    assert approval["on"] == "2026-12-26"
    state = load_state(ROOT, "CSC510")
    assert state["gates"]["B"]["status"] == "approved"
    assert state["stages"]["V5_seeds_1_3"]["status"] == "done"
    assert state["stages"]["V5_seeds_1_3"]["human_approval"]["approved"] is True
    assert state["stages"]["V6_library"]["status"] == "done"
    assert state["stages"]["V7_publish"]["status"] == "done"
    assert state["stages"]["V8_close_out"]["status"] == "done"
    assert state["gates"]["C"]["status"] == "approved"

def test_csc510_v6_library_and_gate_c_pending():
    import re
    import zipfile

    from src.subjects.csc510 import plugin

    assert plugin.seed_cap() == 20
    assert plugin.library_seeds() == list(range(1, 21))
    labels = plugin.topic_labels()
    assert labels["grammars_automata"] == "GRAM"
    assert labels["program_correctness"] == "CORR"
    assert labels["sets"] == "SET"

    web = ROOT / "outputs" / "web_cache" / "CSC510"
    manifest_path = web / "manifest.json"
    assert manifest_path.is_file()
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert manifest["subject"] == "CSC510"
    assert manifest["title"] == "Discrete Structures"
    assert manifest["seed_cap"] == 20
    counts = manifest["counts"]
    assert counts["seeds"] == 20
    assert counts["seed_cap"] == 20
    assert counts["questions_per_seed"] == 19
    assert counts["part_a_per_seed"] == 15
    assert counts["part_b_per_seed"] == 4
    assert counts["marks_per_seed"] == [100] * 20
    assert counts["total_papers"] == 20
    assert counts["total_marks"] == 2000
    assert counts["distinct_questions_used"] == 149
    assert counts["distinct_clusters_used"] == 149
    assert counts["max_question_reuse"] == 3
    assert counts["max_cluster_reuse"] == 3
    assert counts["reuse_cap"] == 4
    assert counts["qa_problems"] == 0
    assert counts["seeds_with_internal_duplicates"] == []
    assert counts["over_cap_questions"] == []
    assert counts["over_cap_clusters"] == []
    assert counts["code_blocks"] == 103
    assert counts["code_block_lines"] == 507
    assert counts["code_syntax_runs"] == 4582
    feasibility = manifest["feasibility"]
    assert feasibility["seeds_possible"] == 20
    assert feasibility["plans_available_max_20"] == 20
    assert feasibility["distinct_seeds_without_reuse"] == 6
    assert feasibility["feasible_seeds_with_cap"] == 20
    assert manifest["answers"]["provenance"] == "model_unofficial"
    assert manifest["answers"]["model"] == "deepseek-flash"
    assert manifest["answers"]["cost_usd"] == pytest.approx(0.618938)
    assert manifest["answers"]["notes_grounding_mode_counts"] == {
        "notes": 193, "notes_fallback": 74}
    assert manifest["cost_usd"] == 0.0
    assert len(manifest["seeds"]) == 20
    assert [row["seed"] for row in manifest["seeds"]] == list(range(1, 21))

    all_questions = []
    all_clusters = []
    for row in manifest["seeds"]:
        seed = row["seed"]
        root = web / f"seed_{seed:02d}"
        for name in ("paper.docx", "paper.pdf", "scheme.docx", "scheme.pdf",
                     "plan.json", "qa.json", "meta.json", "evidence.json"):
            path = root / name
            assert path.is_file(), (seed, name)
            assert path.stat().st_size > 0
        qa = json.loads((root / "qa.json").read_text(encoding="utf-8"))
        assert qa["problems"] == [], (seed, qa["problems"])
        assert qa["slots"] == 19
        assert qa["pieces"] == {"A": 15, "B": 4}
        assert qa["total_marks"] == 100
        assert qa["part_a_marks"] == 30
        assert qa["part_b_marks"] == 70
        assert qa["distinct_papers"] == 8
        assert qa["code_blocks"] >= 1
        assert qa["code_block_lines"] >= 1
        assert qa["code_syntax_runs"] >= 1
        plan = json.loads((root / "plan.json").read_text(encoding="utf-8"))
        assert len(plan["slots"]) == 19
        assert plan["total_marks"] == 100
        assert plan["distinct_papers"] == 8
        slots = plan["slots"]
        assert len([s for s in slots if s["part"] == "A"]) == 15
        part_b = [s for s in slots if s["part"] == "B"]
        assert len(part_b) == 4
        assert sum(s["marks"] for s in part_b) == 70
        assert len({s["source_paper"] for s in part_b}) == 4
        assert len({s["question_id"] for s in slots}) == 19
        assert len({s["duplicate_cluster"] for s in slots}) == 19
        all_questions.extend(s["question_id"] for s in slots)
        all_clusters.extend(s["duplicate_cluster"] for s in slots)
        meta = json.loads((root / "meta.json").read_text(encoding="utf-8"))
        assert meta["subject"] == "CSC510"
        assert meta["seed"] == seed
        assert meta["mode"] == "recycle"
        assert meta["cost_usd"] == 0.0
        assert meta["total_marks"] == 100
        assert meta["paper_pages"] == qa["paper_pages"]
        assert meta["scheme_pages"] == qa["scheme_pages"]
        assert meta["formatting"]["marking_points"] is False
        assert meta["formatting"]["cover_standard"] == "uniform_html_v3"
        assert meta["formatting"]["course_meta_pt"] == 11.5
        assert meta["formatting"]["scheme_part_a"] == (
            "answer_key_then_explanations")
        assert "document_versions" in meta
        assert "2" in meta["document_versions"]
        assert sorted(meta["document_versions"]["2"]["files"]) == [
            "paper_docx", "paper_pdf", "scheme_docx", "scheme_pdf"]
        assert row["qa"] == []
        assert row["slots"] == 19
        assert row["part_a_slots"] == 15
        assert row["part_b_slots"] == 4
        assert row["total_marks"] == 100
        assert row["distinct_papers"] == 8
        with zipfile.ZipFile(root / "paper.docx") as archive:
            paper_xml = archive.read("word/document.xml").decode("utf-8")
        with zipfile.ZipFile(root / "scheme.docx") as archive:
            scheme_xml = archive.read("word/document.xml").decode("utf-8")
        assert 'w:fill="F6F8FA"' in paper_xml
        assert "Consolas" in paper_xml
        assert "Marking points" not in scheme_xml
        assert "ANSWER KEY" in scheme_xml
        assert "ANSWER EXPLANATIONS" in scheme_xml
        assert "DISCRETE STRUCTURES" in paper_xml
        assert "DISCRETE STRUCTURES" in scheme_xml
        assert 'w:sz w:val="23"' in paper_xml
        scheme_text = "\n".join(re.findall(
            r"<w:t(?:\s[^>]*)?>(.*?)</w:t>", scheme_xml, re.S))
        key_block = scheme_text.split("ANSWER KEY", 1)[1].split(
            "ANSWER EXPLANATIONS", 1)[0]
        assert len(re.findall(r"\b\d+\.\s*[A-D]\b", key_block)) == 15
    assert len(all_questions) == 380
    assert len(set(all_questions)) == 149
    assert len(set(all_clusters)) == 149

    for name in ("manifest.json", "library_manifest.json",
                 "library_manifest.md", "reuse_report.json",
                 "qa_summary.json"):
        assert (web / name).is_file(), name
    assert (web / "library_manifest.json").read_text(
        encoding="utf-8") == manifest_path.read_text(encoding="utf-8")
    reuse = json.loads((web / "reuse_report.json").read_text(
        encoding="utf-8"))
    assert reuse["subject"] == "CSC510"
    assert reuse["seeds"] == 20
    assert reuse["reuse_cap"] == 4
    assert reuse["max_reuse"] == 3
    assert reuse["max_cluster_reuse"] == 3
    assert reuse["distinct_questions_used"] == 149
    assert reuse["over_cap_questions"] == []
    assert len(reuse["counts"]) == 149
    qa_summary = json.loads((web / "qa_summary.json").read_text(
        encoding="utf-8"))
    assert qa_summary["seeds"] == 20
    assert qa_summary["qa_problems"] == 0
    assert qa_summary["internal_duplicates"] == []
    assert len(qa_summary["per_seed"]) == 20
    assert all(row["problems"] == [] for row in qa_summary["per_seed"])
    assert (TRACKING / "V6_REPORT.md").is_file()
    report = (TRACKING / "V6_REPORT.md").read_text(encoding="utf-8")
    assert "V6 — Library" in report
    assert "QA problems: **0**" in report

    state = load_state(ROOT, "CSC510")
    assert state["stages"]["V5_seeds_1_3"]["status"] == "done"
    assert state["stages"]["V6_library"]["status"] == "done"
    assert state["stages"]["V6_library"]["blockers"] == []
    assert state["stages"]["V6_library"]["llm_cost_usd"] == 0.0
    assert state["lifecycle_status"] == "complete"
    assert state["stages"]["V7_publish"]["status"] == "done"
    assert state["stages"]["V8_close_out"]["status"] == "done"
    assert state["gates"]["B"]["status"] == "approved"
    assert state["gates"]["C"]["status"] == "approved"
    assert state["gates"]["C"]["by"] == "owner"
    assert state["gates"]["C"]["on"] == "2026-12-26"
    assert state["stop_reason"] == (
        "Complete: published library-only under Gate C; V8 close-out done.")
    assert state["llm_cost"]["total_usd"] == pytest.approx(0.618938)
    assert state["llm_cost"]["by_stage"]["V6_library"] == 0.0
    assert state["llm_cost"]["by_stage"]["V7_publish"] == 0.0
    assert state["llm_cost"]["by_stage"]["V8_close_out"] == 0.0
    for evidence in state["stages"]["V6_library"]["evidence"]:
        assert (ROOT / evidence).exists(), evidence
    assert (ROOT / "outputs" / "review" / "csc510_v2" /
            "gate_c_approval.json").is_file()
    raw = json.loads((ROOT / "subjects" / "CSC510" / "subject.json")
                     .read_text(encoding="utf-8"))
    assert raw["status"] == "available"
    assert raw["permissions"]["publication"]["allowed"] is True
    assert raw["permissions"]["publication"]["confirmed_by"] == "owner"
    assert raw["permissions"]["publication"]["confirmed_on"] == "2026-12-26"
    assert raw["documents"]["v2_status"] == (
        "V8 complete; published library-only under Gate C")
    assert raw["documents"]["v2_built_seeds"] == list(range(1, 21))
    assert raw["documents"]["v2_publication"] == (
        "published library-only on 2026-12-26 under Gate C; v1 is legacy "
        "and not public")
    assert raw["plugins"]["prebuild"] == (
        "src.subjects.csc510.plugin:build_seed")
    assert raw["plugins"]["seed_cap"] == (
        "src.subjects.csc510.plugin:seed_cap")
    assert raw["plugins"]["library_seeds"] == (
        "src.subjects.csc510.plugin:library_seeds")
    assert raw["plugins"]["library_metadata"] == (
        "src.subjects.csc510.plugin:library_metadata")

def test_csc510_gate_c_publish_and_close_out():
    review = ROOT / "outputs" / "review" / "csc510_v2"
    approval = json.loads(
        (review / "gate_c_approval.json").read_text(encoding="utf-8"))
    assert approval["subject"] == "CSC510"
    assert approval["gate"] == "C"
    assert approval["status"] == "approved"
    assert approval["by"] == "owner"
    assert approval["on"] == "2026-12-26"
    assert "approved continue" in approval["note"].lower()
    assert "v2" in approval["scope"]
    assert (review / "GATE_C_REVIEW.md").is_file()
    assert (review / "GATE_C_REPORT.md").is_file()
    assert (review / "gate_c" / "index.html").is_file()
    assert (review / "gate_c" / "live_checks.json").is_file()
    assert (TRACKING / "GATE_C_REPORT.md").is_file()
    assert (TRACKING / "live_checks.json").is_file()
    live = json.loads(
        (review / "gate_c" / "live_checks.json").read_text(
            encoding="utf-8"))
    assert live["all_ok"] is True
    assert len(live["checks"]) == 14
    assert all(row["ok"] for row in live["checks"])

    bundle = ROOT / "outputs" / "public_bundle"
    manifest = json.loads(
        (bundle / "library" / "CSC510" / "manifest.json").read_text(
            encoding="utf-8"))
    assert manifest["subject"] == "CSC510"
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
    assert len(list((bundle / "library" / "CSC510" / "papers").iterdir())) == 40
    assert len(list((bundle / "library" / "CSC510" / "schemes").iterdir())) == 40
    subject_public = json.loads(
        (bundle / "subjects" / "CSC510" / "subject.json").read_text(
            encoding="utf-8"))
    assert subject_public["status"] == "available"
    assert subject_public["paper_count"] == 20
    assert subject_public["title"] == "Discrete Structures"
    assert subject_public["documents"]["versions"] == [2]
    public_index = json.loads(
        (bundle / "library" / "manifest.json").read_text(encoding="utf-8"))
    row = next(x for x in public_index["subjects"] if x["code"] == "CSC510")
    assert row["status"] == "available" and row["papers"] == 20
    subjects_index = json.loads(
        (bundle / "subjects.json").read_text(encoding="utf-8"))
    row = next(x for x in subjects_index["subjects"] if x["code"] == "CSC510")
    assert row["available"] is True and row["papers"] == 20
    assert row["route"] == "csc510"
    for rel in ("csc510/index.html", "csc510/library/index.html",
                "csc510/generate/index.html"):
        assert (bundle / rel).is_file(), rel
    assert "CSC510" in (bundle / "index.html").read_text(encoding="utf-8")
    assert "CSC510" in (bundle / "subjects.json").read_text(encoding="utf-8")

    subject = json.loads(
        (ROOT / "subjects" / "CSC510" / "subject.json").read_text(
            encoding="utf-8"))
    assert subject["status"] == "available"
    assert subject["permissions"]["publication"]["allowed"] is True
    assert subject["permissions"]["publication"]["confirmed_by"] == "owner"
    assert subject["permissions"]["publication"]["confirmed_on"] == "2026-12-26"
    for key in ("prebuild", "seed_cap", "library_seeds", "library_metadata"):
        assert key in subject["plugins"]
    state = load_state(ROOT, "CSC510")
    assert state["lifecycle_status"] == "complete"
    for gate in ("A", "B", "C"):
        assert state["gates"][gate]["status"] == "approved"
    assert state["gates"]["C"]["by"] == "owner"
    assert state["gates"]["C"]["on"] == "2026-12-26"
    assert state["stages"]["V7_publish"]["status"] == "done"
    assert state["stages"]["V8_close_out"]["status"] == "done"
    assert state["stop_reason"] == (
        "Complete: published library-only under Gate C; V8 close-out done.")
    assert state["llm_cost"]["total_usd"] == pytest.approx(0.618938)
    for stage in ("V7_publish", "V8_close_out"):
        for evidence in state["stages"][stage]["evidence"]:
            if evidence.startswith(("http://", "https://")):
                continue
            assert (ROOT / evidence).exists(), evidence
    for evidence in state["gates"]["C"]["evidence"]:
        assert (ROOT / evidence).exists(), evidence
    assert "outputs/public_bundle_backups/20261226T154251Z/" in (
        state["stages"]["V7_publish"]["evidence"])
    docs = (ROOT / "docs" / "CSC510.md").read_text(encoding="utf-8")
    assert "published library-only 2026-12-26 under Gate C" in docs
    assert "V8 close-out" in docs
    assert "Next stage\n\nNone — CSC510 is complete" in docs
    assert "https://uitmpapergen.download/csc510/" in docs
    ledger = json.loads(
        (ROOT / "outputs" / "r2_quota_ledger.json").read_text(
            encoding="utf-8"))
    assert ledger["objects"] == 1489
    assert ledger["bytes"] == 431224791
    assert ledger["month"] == "2026-12"
    assert ledger["class_a"] == 1105
    sync_state = json.loads(
        (ROOT / "outputs" / "r2_sync_state.json").read_text(
            encoding="utf-8"))
    assert "library/CSC510/manifest.json" in sync_state["objects"]
    assert "subjects/CSC510/subject.json" in sync_state["objects"]
    assert "csc510/local" not in sync_state["objects"]
