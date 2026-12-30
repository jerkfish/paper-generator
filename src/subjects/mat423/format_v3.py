"""
V3 format profile and template check for MAT423 Linear Algebra I.

The current format follows the ten 2021-2026 papers:

* five (5) structured questions, QUESTION 1..5;
* per-question printed marks vary (11-27), always summing to 100 marks;
* duration 3 HOURS.

The assembler requires five structured questions from five distinct
current-format source papers whose printed marks sum exactly to 100
(no tolerance).  Older 2004-2007 two-part papers and 2012-2019
seven-question papers remain approved bank questions outside the current
pool.

Paper and scheme covers use the owner-approved uniform HTML cover standard
(``coverpage_paper_v3.html`` and ``coverpage_scheme_v3.html``) patched with
the MAT423 fields; the standard sources are never modified.

Run:
    uv run python -m src.subjects.mat423.format_v3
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
from src.bank.store import save_json
from src.subjects.mat423 import roles
from src.subjects.templates import check_template

SUBJECT = "MAT423"
TRACKING = config.TRACKING_DIR / "mat423"
FORMAT = TRACKING / "format_profile.json"
CHECK = TRACKING / "template_check.json"
FEASIBILITY = TRACKING / "feasibility.json"
PREVIEW = TRACKING / "templates_preview"
REFERENCE_DIR = config.subject_reference_dir(SUBJECT)
PAPER_TEMPLATE = REFERENCE_DIR / "MAT423 TEMPLATE.docx"
SCHEME_TEMPLATE = REFERENCE_DIR / "MAT423 SCHEME.docx"
PAPER_HTML = REFERENCE_DIR / "coverpage_paper_v3.html"
SCHEME_HTML = REFERENCE_DIR / "coverpage_scheme_v3.html"
LIFECYCLE = config.PROJECT_ROOT / "subjects" / SUBJECT / "lifecycle_state.json"

EXAMINATION = "JANUARY 2027"
PAPER_ID = "CS/JAN 2027/MAT423"


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _today() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


def format_profile() -> dict:
    formatted = roles.formatted_paper_marks(roles.approved_questions())
    marks_by_paper = {
        paper: row["marks"] for paper, row in sorted(formatted.items())
    }
    profile = {
        "schema_version": 3,
        "playbook_version": "3.0",
        "subject": SUBJECT,
        "era": "current",
        "source_papers": [
            "MAT423-2026-JUL",
            "MAT423-2026-FEB",
            "MAT423-2025-JUL",
        ],
        "current_format_papers": sorted(formatted),
        "sections": [
            {
                "key": "Q",
                "title": "QUESTIONS",
                "questions": roles.QUESTION_COUNT,
                "marks_per_slot": [],
                "marks_selection": "sum_exact",
                "total_marks": roles.TOTAL_MARKS,
                "numbering": (
                    "QUESTION 1..5; a), b), c), d); i), ii), iii); marks "
                    "printed from the source question"),
            },
        ],
        "total_marks": roles.TOTAL_MARKS,
        "duration": roles.DURATION,
        "instruction_fields": {
            "course": "LINEAR ALGEBRA I",
            "course_code": "MAT423",
            "examination": EXAMINATION,
            "time": "3 HOURS",
            "paper_parts": "five (5) questions",
        },
        "slot_roles": {
            "Q": (
                "5 structured questions from five distinct current-format "
                "source papers whose printed marks sum exactly to 100"),
        },
        "numbering": {
            "question": "QUESTION 1..5",
            "subparts": "a), b), c), d)",
            "nested": "i), ii), iii)",
        },
        "cover_template": "data/reference/MAT423/MAT423 TEMPLATE.docx",
        "scheme_template": "data/reference/MAT423/MAT423 SCHEME.docx",
        "cover_paper_html": "data/reference/MAT423/coverpage_paper_v3.html",
        "cover_scheme_html": "data/reference/MAT423/coverpage_scheme_v3.html",
        "source_marks_by_paper": marks_by_paper,
        "marks_policy": {
            "selection": "sum_exact_structured",
            "marks_source": "printed source question marks",
            "target_total_marks": roles.TOTAL_MARKS,
            "question_count": roles.QUESTION_COUNT,
            "per_question_marks_range": [11, 27],
            "tolerance": None,
            "basis": (
                "The ten 2021-2026 papers print five (5) questions with "
                "total 100 marks, 3 HOURS. Per-question marks vary (11-27) "
                "but every paper's five questions total 100. The assembler "
                "requires five structured questions from five distinct "
                "current-format papers whose printed marks sum exactly to "
                "100, with no tolerance."),
        },
        "slot_policy": {
            "marks_selection": "sum_exact_structured",
            "question_reuse_within_paper": "never",
            "source_paper_distinctness": (
                "five distinct current-format source papers per seed (one "
                "question per source paper)"),
            "topic_policy": (
                "prefer broad topic coverage across matrices, systems of "
                "linear equations, determinants, vector spaces, linear "
                "transformations and eigenvalues; order generated questions "
                "in that topic progression"),
            "reuse_cap": roles.REUSE_CAP,
            "reuse_cap_basis": (
                "Library size policy min(20, feasible); reuse cap 4 is the "
                "shared default confirmed at Gate B."),
        },
        "formatting_rules": {
            "line_spacing": 1.5,
            "answer_style": (
                "Owner instruction 2026-12-30: generated marking-scheme "
                "answers must be written in mathematics notation only "
                "(LaTeX), as detailed as possible, with every intermediate "
                "step shown. No Markdown tables, Mermaid diagrams or "
                "ASCII art."),
        },
        "older_era": {
            "note": (
                "The 2004-2007 two-part papers (PART A 8 questions / 40 "
                "marks; PART B 5 questions / 60 marks) and 2012-2019 "
                "seven-question papers use different formats; they remain "
                "approved bank questions, but they are outside the "
                "current-format five-question 100-mark pool and are not "
                "selected by the current-format assembler."),
            "examples": [
                "MAT423-2004-MAR",
                "MAT423-2007-OCT",
                "MAT423-2012-JAN",
                "MAT423-2018-JUN",
                "MAT423-2019-DEC",
            ],
        },
        "checked_on": _today(),
    }
    FORMAT.parent.mkdir(parents=True, exist_ok=True)
    FORMAT.write_text(json.dumps(profile, indent=2) + "\n", encoding="utf-8")
    return profile


def _docx_text(path: Path) -> str:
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


def _render_cover(docx_path: Path, name: str) -> tuple[str, str, int]:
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


def _run_sizes_for_text(path: Path, needle: str) -> set[str]:
    """Return w:sz half-point sizes for runs containing ``needle``."""
    with zipfile.ZipFile(path) as archive:
        xml = archive.read("word/document.xml").decode(
            "utf-8", errors="replace")
    sizes: set[str] = set()
    for match in re.finditer(r"<w:r\b[^>]*>.*?</w:r>", xml, re.S):
        block = match.group(0)
        if needle not in block:
            continue
        for size in re.findall(r'<w:sz w:val="(\d+)"/>', block):
            sizes.add(size)
    return sizes


def template_check() -> dict:
    paper = check_template(PAPER_TEMPLATE)
    scheme = check_template(SCHEME_TEMPLATE)
    paper["cover_render"], paper_text, paper_pages = _render_cover(
        PAPER_TEMPLATE, "paper_template")
    scheme["cover_render"], scheme_text, scheme_pages = _render_cover(
        SCHEME_TEMPLATE, "scheme_template")
    paper["pages"] = paper_pages
    scheme["pages"] = scheme_pages
    paper_all = paper_text + " " + _docx_text(PAPER_TEMPLATE)
    scheme_all = scheme_text + " " + _docx_text(SCHEME_TEMPLATE)
    problems = list(paper.get("problems") or []) + list(
        scheme.get("problems") or [])
    for required in (
            "LINEAR ALGEBRA I", "MAT423", EXAMINATION,
            "five (5) questions", "3 HOURS", "FINAL EXAMINATION"):
        if required not in paper_all:
            problems.append(f"paper cover is missing: {required}")
    for required in (
            "LINEAR ALGEBRA I", "MAT423", EXAMINATION,
            "3 HOURS", "MARKING SCHEME", "MARKING SCHEME NOTES"):
        if required not in scheme_all:
            problems.append(f"scheme cover is missing: {required}")
    if paper.get("images", 0) < 1:
        problems.append("paper cover has no crest image")
    if scheme.get("images", 0) < 1:
        problems.append("scheme cover has no crest image")
    for label, path in (("paper", PAPER_TEMPLATE), ("scheme", SCHEME_TEMPLATE)):
        with zipfile.ZipFile(path) as archive:
            xml = archive.read("word/document.xml").decode("utf-8")
        for stale in ("CSC662", "ITT400", "MAT421", "COMPUTER SECURITY",
                      "CSC435", "CSC510", "DISCRETE STRUCTURES", "JULY 2026"):
            if stale in xml:
                problems.append(
                    f"{label} template still contains {stale} text")
        sizes = _run_sizes_for_text(path, "LINEAR ALGEBRA I")
        if "23" not in sizes:
            problems.append(
                f"{label} cover COURSE name is not 11.5pt "
                f"(w:sz values: {sorted(sizes)})")
    html_markers = {
        PAPER_HTML: (
            "LINEAR ALGEBRA I", "MAT423", EXAMINATION,
            "five (5) questions", "3 HOURS", "FINAL EXAMINATION", PAPER_ID,
        ),
        SCHEME_HTML: (
            "LINEAR ALGEBRA I", "MAT423", EXAMINATION,
            "3 HOURS", "MARKING SCHEME", "MARKING SCHEME NOTES", PAPER_ID,
            "247 approved bank questions", "33 approved MAT423 past papers",
        ),
    }
    for html_path, required_markers in html_markers.items():
        if not html_path.is_file():
            problems.append(f"HTML cover is missing: {html_path.name}")
            continue
        html_text = html_path.read_text(encoding="utf-8")
        for marker in required_markers:
            if marker not in html_text:
                problems.append(
                    f"{html_path.name} is missing: {marker}")
        if not re.search(
                r"\.meta\s*\{[^}]*font-size:\s*11\.5pt", html_text,
                re.S):
            problems.append(
                f"{html_path.name} course-details meta is not 11.5pt")
    if not paper.get("headers") and not paper.get("footers"):
        problems.append("paper cover has no header or footer")
    if not scheme.get("headers") and not scheme.get("footers"):
        problems.append("scheme cover has no header or footer")
    check = {
        "schema_version": 3,
        "subject": SUBJECT,
        "checked_on": _today(),
        "paper": paper,
        "scheme": scheme,
        "format_profile": str(FORMAT),
        "notes": (
            "Paper and scheme covers use the owner-approved new uniform HTML "
            "cover standard (coverpage_paper_v3.html, coverpage_scheme_v3.html) "
            "mirrored into MAT423 TEMPLATE.docx and MAT423 SCHEME.docx as "
            "native Word VML; course-details meta text is 11.5pt (default). "
            "The paper cover states five (5) questions, 3 HOURS, and the "
            "scheme cover notes model_unofficial answers with no official "
            "MAT423 scheme supplied."),
        "problems": problems,
    }
    CHECK.parent.mkdir(parents=True, exist_ok=True)
    CHECK.write_text(json.dumps(check, indent=2) + "\n", encoding="utf-8")
    return check


def write_feasibility(profile: dict) -> dict:
    report = roles.role_report()
    report.update({
        "generated_on": _now(),
        "format_profile": "data/tracking/mat423/format_profile.json",
        "sections": profile["sections"],
        "slot_roles": report.get("slot_roles"),
        "library_size_policy": "min(20, feasible)",
        "note": report.pop("notes"),
    })
    save_json(FEASIBILITY, report)
    return report


def update_subject() -> dict:
    path = config.PROJECT_ROOT / "subjects" / SUBJECT / "subject.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    data["template_path"] = "data/reference/MAT423/MAT423 TEMPLATE.docx"
    data["scheme_template_path"] = "data/reference/MAT423/MAT423 SCHEME.docx"
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    return {"subject": str(path), "template_path": data["template_path"],
            "scheme_template_path": data["scheme_template_path"]}


def update_lifecycle(check: dict, feasible: dict) -> None:
    state = json.loads(LIFECYCLE.read_text(encoding="utf-8"))
    state["updated"] = _now()
    stage = state["stages"].setdefault("V3_format", {})
    stage["status"] = "done" if not check.get("problems") else "in_progress"
    stage["evidence"] = [
        "data/tracking/mat423/format_profile.json",
        "data/tracking/mat423/template_check.json",
        "data/tracking/mat423/feasibility.json",
        "data/tracking/mat423/templates_preview/paper_template_page_1.png",
        "data/tracking/mat423/templates_preview/scheme_template_page_1.png",
        "data/reference/MAT423/MAT423 TEMPLATE.docx",
        "data/reference/MAT423/MAT423 SCHEME.docx",
        "data/reference/MAT423/coverpage_paper_v3.html",
        "data/reference/MAT423/coverpage_scheme_v3.html",
    ]
    stage["llm_cost_usd"] = 0.0
    stage["blockers"] = list(check.get("problems") or [])
    stage["notes"] = (
        "V3 current format from the ten 2021-2026 five-question papers: "
        "5 structured questions from five distinct current-format source "
        "papers whose printed marks sum exactly to 100 marks (per-question "
        "marks vary 11-27), duration 3 HOURS, no tolerance. Paper and scheme "
        "covers use the owner-approved uniform HTML cover standard mirrored "
        "into DOCX templates (course name 11.5pt; MAT423 paper instructions "
        "for five questions; scheme notes reference 247 approved bank "
        "questions and 33 approved past papers). Generated scheme answers "
        "must use mathematics notation only (owner instruction 2026-12-30). "
        "Feasibility: "
        f"{feasible.get('distinct_seeds_without_reuse', 0)} distinct seeds "
        "without reuse; "
        f"{feasible.get('feasible_seeds', 0)} feasible with reuse cap "
        f"{roles.REUSE_CAP}.")
    if (not check.get("problems")
            and state.get("stages", {}).get("V4_answers", {}).get(
                "status") != "done"):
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
             "total_marks": section["total_marks"]}
            for section in profile["sections"]],
        "feasibility": {
            "distinct_seeds_without_reuse":
                feasible.get("distinct_seeds_without_reuse"),
            "feasible_seeds": feasible.get("feasible_seeds"),
            "valid_combinations_sum_100":
                feasible.get("slot_roles", {}).get("Q", {}).get(
                    "valid_combinations_sum_100"),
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
