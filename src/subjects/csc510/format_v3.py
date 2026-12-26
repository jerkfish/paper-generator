"""V3 format profile and template check for CSC510 Discrete Structures.

The current format follows the eight newest papers (2023-2026):

* PART A — 15 objective questions x 2 marks = 30 marks;
* PART B — 4 structured questions whose printed marks total 70 marks;
* Total 100 marks, duration 3 HOURS.

The printed marks per structured question vary across current papers
(14/15/16/20), but every current paper's four structured questions total 70;
the assembler requires four distinct-source-paper structured questions whose
printed marks sum exactly to 70 (no tolerance).

Paper and scheme covers are derived from the standard UTM covers
(``UTM_STANDARD_COVERv2.docx`` and ``UTM_STANDARD_MARKING_SCHEME.docx``) and
patched with the CSC510 fields; the standard sources are never modified.

Run:
    uv run python -m src.subjects.csc510.format_v3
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
from src.subjects.csc510 import roles
from src.subjects.templates import check_template

SUBJECT = "CSC510"
TRACKING = config.TRACKING_DIR / "csc510"
FORMAT = TRACKING / "format_profile.json"
CHECK = TRACKING / "template_check.json"
FEASIBILITY = TRACKING / "feasibility.json"
PREVIEW = TRACKING / "templates_preview"
REFERENCE_DIR = config.subject_reference_dir(SUBJECT)
PAPER_TEMPLATE = REFERENCE_DIR / "CSC510 TEMPLATE.docx"
SCHEME_TEMPLATE = REFERENCE_DIR / "CSC510 SCHEME.docx"
PAPER_HTML = REFERENCE_DIR / "coverpage_paper_v3.html"
SCHEME_HTML = REFERENCE_DIR / "coverpage_scheme_v3.html"
LIFECYCLE = config.PROJECT_ROOT / "subjects" / SUBJECT / "lifecycle_state.json"


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _today() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


def format_profile() -> dict:
    formatted = roles.formatted_paper_marks(roles.approved_questions())
    marks_by_paper = {
        paper: row["part_b_marks"] for paper, row in sorted(formatted.items())
    }
    profile = {
        "schema_version": 3,
        "playbook_version": "3.0",
        "subject": SUBJECT,
        "era": "current",
        "source_papers": ["CSC510-2026-JUL", "CSC510-2026-FEB",
                          "CSC510-2025-JUL"],
        "sections": [
            {
                "key": "A",
                "title": "PART A",
                "questions": roles.PART_A_COUNT,
                "marks_per_slot": [roles.PART_A_MARKS] * roles.PART_A_COUNT,
                "total_marks": roles.PART_A_TOTAL,
                "numbering": ("1..15 objective questions; options A, B, C, D; "
                              "2 marks each"),
            },
            {
                "key": "B",
                "title": "PART B",
                "questions": roles.PART_B_COUNT,
                "marks_per_slot": [],
                "marks_selection": "sum_exact",
                "total_marks": roles.PART_B_TOTAL,
                "numbering": ("QUESTION 1..4; a), b), c); i), ii), iii); "
                              "marks printed from the source question"),
            },
        ],
        "total_marks": roles.TOTAL_MARKS,
        "duration": roles.DURATION,
        "instruction_fields": {
            "course": "DISCRETE STRUCTURES",
            "course_code": "CSC510",
            "examination": "JULY 2026",
            "time": "3 HOURS",
            "paper_parts": "PART A (15 Questions) and PART B (4 Questions)",
        },
        "slot_roles": {
            "A": "15 objective questions at 2 marks each (30 marks exact)",
            "B": ("4 structured questions from four distinct current-format "
                  "source papers whose printed marks sum exactly to 70"),
        },
        "numbering": {
            "parts": "PART A / PART B",
            "part_a": "1..15 objective questions; options A, B, C, D",
            "part_b": "QUESTION 1..4",
            "subparts": "a), b), c), d)",
            "nested": "i), ii), iii)",
        },
        "cover_template": "data/reference/CSC510/CSC510 TEMPLATE.docx",
        "scheme_template": "data/reference/CSC510/CSC510 SCHEME.docx",
        "cover_paper_html": "data/reference/CSC510/coverpage_paper_v3.html",
        "cover_scheme_html": "data/reference/CSC510/coverpage_scheme_v3.html",
        "source_marks_by_paper": marks_by_paper,
        "marks_policy": {
            "selection": "sum_exact_structured",
            "marks_source": "printed source question marks",
            "target_total_marks": roles.TOTAL_MARKS,
            "part_a": "15 x 2 = 30 marks exact",
            "part_b": ("4 structured questions whose printed marks sum "
                       "exactly to 70 marks"),
            "tolerance": None,
            "basis": (
                "All eight 2023-2026 papers print PART A (15 objective "
                "questions x 2 marks = 30) and PART B (four structured "
                "questions totalling 70 marks), total 100 marks, 3 HOURS. "
                "The structured marks vary by paper "
                f"({marks_by_paper}); the assembler requires four structured "
                "questions from distinct source papers whose printed marks "
                "sum exactly to 70, with no tolerance."),
        },
        "slot_policy": {
            "marks_selection": "sum_exact_structured",
            "question_reuse_within_paper": "never",
            "source_paper_distinctness": (
                "four distinct source papers for Part B structured "
                "questions; Part A prefers distinct source papers and broad "
                "topic coverage"),
            "topic_policy": (
                "prefer broad topic coverage across logic, sets, relations, "
                "functions, grammars/automata and program correctness"),
            "reuse_cap": roles.REUSE_CAP,
            "reuse_cap_basis": (
                "Library size policy min(20, feasible); reuse cap 4 is the "
                "shared default and will be confirmed at Gate B."),
        },
        "older_era": {
            "note": (
                "The 2014-2022 legacy papers are structured QUESTION 1..N "
                "papers without PART A objective questions; their marks and "
                "question counts differ. They remain approved bank questions, "
                "but they are outside the current-format pool and are not "
                "selected by the current-format assembler."),
            "examples": ["CSC510-2014-DEC", "CSC510-2018-JUN",
                         "CSC510-2022-FEB"],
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
            "DISCRETE STRUCTURES", "CSC510", "JULY 2026",
            "PART A (15 Questions)", "PART B (4 Questions)", "3 HOURS",
            "FINAL EXAMINATION"):
        if required not in paper_all:
            problems.append(f"paper cover is missing: {required}")
    for required in (
            "DISCRETE STRUCTURES", "CSC510", "JULY 2026", "3 HOURS",
            "MARKING SCHEME", "MARKING SCHEME NOTES"):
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
                      "CSC435"):
            if stale in xml:
                problems.append(
                    f"{label} template still contains {stale} text")
        sizes = _run_sizes_for_text(path, "DISCRETE STRUCTURES")
        if "23" not in sizes:
            problems.append(
                f"{label} cover COURSE name is not 11.5pt "
                f"(w:sz values: {sorted(sizes)})")
    html_markers = {
        PAPER_HTML: (
            "DISCRETE STRUCTURES", "CSC510", "JULY 2026",
            "PART A (15 Questions)", "PART B (4 Questions)",
            "3 HOURS", "FINAL EXAMINATION", "CS/JUL 2026/CSC510",
        ),
        SCHEME_HTML: (
            "DISCRETE STRUCTURES", "CSC510", "JULY 2026", "3 HOURS",
            "MARKING SCHEME", "MARKING SCHEME NOTES",
            "CS/JUL 2026/CSC510", "267 approved bank questions",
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
            "mirrored into CSC510 TEMPLATE.docx and CSC510 SCHEME.docx as "
            "native Word VML; course-details meta text is 11.5pt (default). "
            "All answers remain model_unofficial and notes-grounded under "
            "the approved fallback for uncovered topics."),
        "problems": problems,
    }
    CHECK.parent.mkdir(parents=True, exist_ok=True)
    CHECK.write_text(json.dumps(check, indent=2) + "\n", encoding="utf-8")
    return check


def write_feasibility(profile: dict) -> dict:
    report = roles.role_report()
    report.update({
        "generated_on": _now(),
        "format_profile": "data/tracking/csc510/format_profile.json",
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
    data["template_path"] = "data/reference/CSC510/CSC510 TEMPLATE.docx"
    data["scheme_template_path"] = "data/reference/CSC510/CSC510 SCHEME.docx"
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    return {"subject": str(path), "template_path": data["template_path"],
            "scheme_template_path": data["scheme_template_path"]}


def update_lifecycle(check: dict, feasible: dict) -> None:
    state = json.loads(LIFECYCLE.read_text(encoding="utf-8"))
    state["updated"] = _now()
    stage = state["stages"].setdefault("V3_format", {})
    stage["status"] = "done" if not check.get("problems") else "in_progress"
    stage["evidence"] = [
        "data/tracking/csc510/format_profile.json",
        "data/tracking/csc510/template_check.json",
        "data/tracking/csc510/feasibility.json",
        "data/tracking/csc510/templates_preview/paper_template_page_1.png",
        "data/tracking/csc510/templates_preview/scheme_template_page_1.png",
        "data/reference/CSC510/CSC510 TEMPLATE.docx",
        "data/reference/CSC510/CSC510 SCHEME.docx",
        "data/reference/CSC510/coverpage_paper_v3.html",
        "data/reference/CSC510/coverpage_scheme_v3.html",
    ]
    stage["llm_cost_usd"] = 0.0
    stage["blockers"] = list(check.get("problems") or [])
    stage["notes"] = (
        "V3 current format from the eight 2023-2026 papers: PART A 15 "
        "objective questions x 2 marks (30) + PART B 4 structured questions "
        "whose printed marks total 70; total 100 marks, 3 HOURS. Structured "
        "per-question marks vary 14-20; selection requires four distinct "
        "current-format source papers whose printed marks sum exactly to 70 "
        "(no tolerance). Paper and scheme covers use the new uniform HTML "
        "cover standard mirrored into DOCX templates (course name 11.5pt, "
        "scheme cover notes cleanly laid out). Feasibility: "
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
            "valid_structured_combinations":
                feasible.get("slot_roles", {}).get("B", {}).get(
                    "valid_combinations_sum_70"),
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
