"""V3 format profile and template check for ITT400.

The current format is taken from the two newest papers, ITT400-2019-DEC and
ITT400-2019-JUN:

* Part A — 30 objective questions, 1 mark each = 30 marks
* Part B — 6 structured questions with printed marks 7, 6, 6, 6, 8, 7 = 40
* Part C — 3 structured questions, 10 marks each = 30 marks

Total 100 marks, duration 3 HOURS.  No mark tolerance is assumed; every slot
uses the bank's printed marks.

Run:
    uv run python -m src.subjects.itt400.format_v3
"""
from __future__ import annotations

import html
import json
import re
import zipfile
from datetime import datetime, timezone
from pathlib import Path

import pymupdf

from src import config
from src.assemble.pdf_export import export_pdf
from src.assemble.recycle import (
    feasibility,
    requirements_from_sections,
)
from src.bank.store import BankStore, save_json
from src.subjects.templates import check_template

SUBJECT = "ITT400"
TRACKING = config.TRACKING_DIR / "itt400"
BANK = TRACKING / "bank"
FORMAT = TRACKING / "format_profile.json"
CHECK = TRACKING / "template_check.json"
FEASIBILITY = TRACKING / "feasibility.json"
PREVIEW = TRACKING / "templates_preview"
REFERENCE = config.subject_reference_dir(SUBJECT)
PAPER_TEMPLATE = REFERENCE / "ITT400 TEMPLATE.docx"
SCHEME_TEMPLATE = REFERENCE / "ITT400 SCHEME.docx"
LIFECYCLE = config.PROJECT_ROOT / "subjects" / SUBJECT / "lifecycle_state.json"

PART_B_MARKS = [7, 6, 6, 6, 8, 7]


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _today() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


def format_profile() -> dict:
    profile = {
        "schema_version": 3,
        "playbook_version": "3.0",
        "subject": SUBJECT,
        "era": "current",
        "source_papers": ["ITT400-2019-DEC", "ITT400-2019-JUN"],
        "sections": [
            {
                "key": "A",
                "questions": 30,
                "marks_per_slot": [1] * 30,
                "numbering": "PART A; objective questions 1..30; 1 mark each",
            },
            {
                "key": "B",
                "questions": 6,
                "marks_per_slot": PART_B_MARKS,
                "numbering": ("PART B; QUESTION 1..6; a), b), c); "
                              "marks as printed [7, 6, 6, 6, 8, 7]"),
            },
            {
                "key": "C",
                "questions": 3,
                "marks_per_slot": [10, 10, 10],
                "numbering": "PART C; QUESTION 1..3; a), b), c); 10 marks each",
            },
        ],
        "total_marks": 100,
        "duration": "3 HOURS",
        "numbering": {
            "parts": "PART A / PART B / PART C",
            "part_a": "1..30 objective questions",
            "part_b": "QUESTION 1..6 restarts in Part B",
            "part_c": "QUESTION 1..3 restarts in Part C",
            "subparts": "a), b), c), d)",
            "nested": "i), ii), iii)",
        },
        "cover_template": "data/reference/ITT400/ITT400 TEMPLATE.docx",
        "scheme_template": "data/reference/ITT400/ITT400 SCHEME.docx",
        "marks_policy": {
            "selection": "exact_slot_marks",
            "slot_marks": ("Part A 30 x 1; Part B 7,6,6,6,8,7; "
                           "Part C 10,10,10; total 100"),
            "target_total_marks": 100,
            "tolerance": 0,
            "basis": (
                "Both current papers (2019-DEC and 2019-JUN) use the same "
                "three-part structure and the same printed slot marks: "
                "30 objective questions of 1 mark, six Part B questions "
                "marked 7,6,6,6,8,7 and three Part C questions of 10 marks. "
                "Every slot is filled by an approved question with exactly "
                "that printed mark; no tolerance is assumed."),
        },
        "slot_policy": {
            "question_reuse_within_paper": "never",
            "topic_policy": ("prefer broad topic coverage; Part A covers "
                             "objective recall across topics"),
            "source_paper_distinctness": "prefer distinct source papers",
            "reuse_cap": 4,
            "reuse_cap_basis": (
                "Library size policy min(20, feasible); reuse cap 4 is the "
                "shared default and is confirmed at Gate B."),
        },
        "older_era": {
            "note": (
                "2014-2017 papers use a different Part A/B/C mark split "
                "(for example 20 objective questions and 10-mark structured "
                "questions). They remain approved bank questions and may "
                "fill compatible exact-mark slots, but they do not define "
                "the current format."),
            "examples": ["ITT400-2018-DEC", "ITT400-2017-JUL",
                         "ITT400-2014-DEC"],
        },
        "checked_on": _today(),
    }
    FORMAT.parent.mkdir(parents=True, exist_ok=True)
    FORMAT.write_text(json.dumps(profile, indent=2) + "\n", encoding="utf-8")
    return profile


def _render(docx_path: Path, name: str) -> tuple[str, str, int]:
    PREVIEW.mkdir(parents=True, exist_ok=True)
    pdf = PREVIEW / f"{name}.pdf"
    png = PREVIEW / f"{name}_page_1.png"
    pages = export_pdf(docx_path, pdf)
    text = ""
    with pymupdf.open(str(pdf)) as document:
        if len(document):
            document[0].get_pixmap(dpi=110, alpha=False).save(str(png))
            text = " ".join(document[0].get_text().split())
    return str(png), text, pages


def _xml_text(path: Path) -> str:
    with zipfile.ZipFile(path) as archive:
        parts = []
        for name in archive.namelist():
            if not (name.startswith("word/") and name.endswith(".xml")):
                continue
            xml = archive.read(name).decode("utf-8", errors="replace")
            for text in re.findall(r"<w:t(?:\s[^>]*)?>(.*?)</w:t>", xml,
                                   re.S):
                parts.append(html.unescape(text))
    return " ".join(" ".join(parts).split())


def template_check() -> dict:
    paper = check_template(PAPER_TEMPLATE)
    scheme = check_template(SCHEME_TEMPLATE)
    paper["cover_render"], paper_text, paper_pages = _render(
        PAPER_TEMPLATE, "paper_template")
    scheme["cover_render"], scheme_text, scheme_pages = _render(
        SCHEME_TEMPLATE, "scheme_template")
    paper["pages"] = paper_pages
    scheme["pages"] = scheme_pages
    paper_check_text = paper_text + " " + _xml_text(PAPER_TEMPLATE)
    scheme_check_text = scheme_text + " " + _xml_text(SCHEME_TEMPLATE)
    problems = list(paper.get("problems") or []) + list(
        scheme.get("problems") or [])
    for required in (
            "INTRODUCTION TO DATA COMMUNICATION AND NETWORKING",
            "ITT400", "DECEMBER 2019", "PART A (30 Questions)",
            "PART B (6 Questions)", "PART C (3 Questions)", "3 HOURS",
            "FINAL EXAMINATION"):
        if required not in paper_check_text:
            problems.append(f"paper cover is missing: {required}")
    for required in (
            "INTRODUCTION TO DATA COMMUNICATION AND NETWORKING",
            "ITT400", "DECEMBER 2019", "3 HOURS", "MARKING SCHEME",
            "MARKING SCHEME NOTES"):
        if required not in scheme_check_text:
            problems.append(f"scheme cover is missing: {required}")
    if paper.get("images", 0) < 1:
        problems.append("paper cover has no crest image")
    if scheme.get("images", 0) < 1:
        problems.append("scheme cover has no crest image")
    with zipfile.ZipFile(PAPER_TEMPLATE) as archive:
        paper_xml = archive.read("word/document.xml").decode("utf-8")
    if "CSC662" in paper_xml or "COMPUTER" in paper_xml:
        problems.append("paper template still contains CSC662 source text")
    with zipfile.ZipFile(SCHEME_TEMPLATE) as archive:
        scheme_xml = archive.read("word/document.xml").decode("utf-8")
    if "CSC662" in scheme_xml or "COMPUTER SECURITY" in scheme_xml:
        problems.append("scheme template still contains CSC662 source text")
    check = {
        "schema_version": 3,
        "subject": SUBJECT,
        "checked_on": _today(),
        "paper": paper,
        "scheme": scheme,
        "format_profile": str(FORMAT),
        "notes": (
            "Paper cover is derived from UTM_STANDARD_COVERv2.docx with the "
            "ITT400 course title, code, December 2019 session, three-part "
            "instructions, objective answer sheet item and 3 HOURS. Scheme "
            "cover is derived from UTM_STANDARD_MARKING_SCHEME.docx with the "
            "ITT400 fields and notes; all answers remain model_unofficial."),
        "problems": problems,
    }
    CHECK.parent.mkdir(parents=True, exist_ok=True)
    CHECK.write_text(json.dumps(check, indent=2) + "\n", encoding="utf-8")
    return check


def write_feasibility(profile: dict) -> dict:
    store = BankStore(BANK)
    questions = list(store.questions())
    requirements = requirements_from_sections(profile["sections"])
    report = feasibility(questions, requirements, reuse_cap=4, max_seeds=20)
    report.update({
        "schema_version": 1,
        "subject": SUBJECT,
        "generated_on": _now(),
        "format_profile": "data/tracking/itt400/format_profile.json",
        "sections": profile["sections"],
        "reuse_cap": 4,
        "library_size_policy": "min(20, feasible)",
    })
    save_json(FEASIBILITY, report)
    return report


def update_subject() -> dict:
    path = config.PROJECT_ROOT / "subjects" / SUBJECT / "subject.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    data["template_path"] = "data/reference/ITT400/ITT400 TEMPLATE.docx"
    data["scheme_template_path"] = "data/reference/ITT400/ITT400 SCHEME.docx"
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    return {"subject": str(path), "template_path": data["template_path"],
            "scheme_template_path": data["scheme_template_path"]}


def update_lifecycle(check: dict, feasible: dict) -> None:
    state = json.loads(LIFECYCLE.read_text(encoding="utf-8"))
    state["updated"] = _now()
    stage = state["stages"].setdefault("V3_format", {})
    stage["status"] = "done" if not check.get("problems") else "in_progress"
    stage["evidence"] = [
        "data/tracking/itt400/format_profile.json",
        "data/tracking/itt400/template_check.json",
        "data/tracking/itt400/feasibility.json",
        "data/tracking/itt400/templates_preview/paper_template_page_1.png",
        "data/tracking/itt400/templates_preview/scheme_template_page_1.png",
        "data/reference/ITT400/ITT400 TEMPLATE.docx",
        "data/reference/ITT400/ITT400 SCHEME.docx",
    ]
    stage["llm_cost_usd"] = 0.0
    stage["blockers"] = list(check.get("problems") or [])
    stage["notes"] = (
        "V3 current format from ITT400-2019-DEC and ITT400-2019-JUN: "
        "Part A 30 x 1 mark (30), Part B 6 x [7,6,6,6,8,7] (40), "
        "Part C 3 x 10 marks (30) = 100 marks, 3 HOURS. Exact slot marks, "
        "no tolerance. Paper and scheme templates derived from the standard "
        "UTM cover and marking-scheme templates. Feasibility: "
        f"{feasible.get('distinct_seeds_without_reuse', 0)} distinct seeds; "
        f"{feasible.get('feasible_seeds', 0)} feasible with reuse cap 4.")
    if not check.get("problems"):
        state["stop_reason"] = "V3 format done; V4 answers next."
    LIFECYCLE.write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")


def main() -> None:
    profile = format_profile()
    check = template_check()
    feasible = write_feasibility(profile)
    subject = update_subject()
    update_lifecycle(check, feasible)
    print(json.dumps({
        "format": str(FORMAT),
        "total_marks": profile["total_marks"],
        "sections": [
            {"key": section["key"], "questions": section["questions"],
             "marks": sum(section["marks_per_slot"])}
            for section in profile["sections"]],
        "feasibility": {
            "distinct_seeds_without_reuse":
                feasible.get("distinct_seeds_without_reuse"),
            "feasible_seeds": feasible.get("feasible_seeds"),
            "missing_classes": feasible.get("missing_classes"),
        },
        "template_check": str(CHECK),
        "problems": check["problems"],
        "paper_cover": check["paper"]["cover_render"],
        "scheme_cover": check["scheme"]["cover_render"],
        "subject": subject,
    }, indent=2))
    if check["problems"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
