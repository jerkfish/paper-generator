"""V3 format profile and template check for MAT421 Calculus I.

The current format follows the newest five-question papers
(MAT421-2026-JUL, MAT421-2026-FEB, MAT421-2025-JUL):

* five questions in the printed role order Q1-Q5;
* duration 3 HOURS;
* marks are printed from each recycled source question (usually a total of
  100, but the owner accepted papers that do not total 100 marks on
  2026-12-22), so marks are recorded but are not a selection parameter.

Run:
    uv run python -m src.subjects.mat421.format_v3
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
from src.subjects.mat421 import roles
from src.subjects.templates import check_template

SUBJECT = "MAT421"
TRACKING = config.TRACKING_DIR / "mat421"
FORMAT = TRACKING / "format_profile.json"
CHECK = TRACKING / "template_check.json"
FEASIBILITY = TRACKING / "feasibility.json"
PREVIEW = TRACKING / "templates_preview"
PAPER_TEMPLATE = (config.subject_reference_dir(SUBJECT) /
                  "MAT421 TEMPLATE.docx")
SCHEME_TEMPLATE = config.subject_reference_dir(SUBJECT) / "MAT421 SCHEME.docx"
LIFECYCLE = config.PROJECT_ROOT / "subjects" / SUBJECT / "lifecycle_state.json"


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
        "source_papers": ["MAT421-2026-JUL", "MAT421-2026-FEB",
                          "MAT421-2025-JUL"],
        "sections": [{
            "key": "Q",
            "questions": 5,
            "marks_per_slot": [],
            "marks_selection": "ignored",
            "numbering": ("QUESTION 1..5; a), b), c); i), ii), iii.); "
                          "marks printed from the source question"),
        }],
        "total_marks": None,
        "duration": "3 HOURS",
        "slot_roles": {
            role: [roles.ROLE_TITLES[role]] for role in roles.ROLE_ORDER
        },
        "role_order": list(roles.ROLE_ORDER),
        "role_policy": (
            "Fixed past-paper role order Q1-Q5: Q1 functions/limits/"
            "continuity, Q2 differentiation, Q3 applications of "
            "differentiation, Q4 integration/FTC, Q5 applications of "
            "integration."),
        "numbering": {
            "question": "QUESTION n",
            "subparts": "a), b), c), d)",
            "nested": "i), ii), iii)",
        },
        "cover_template": "data/reference/MAT421/MAT421 TEMPLATE.docx",
        "scheme_template": "data/reference/MAT421/MAT421 SCHEME.docx",
        "marks_policy": {
            "selection": "ignored",
            "marks_source": "printed source question marks",
            "target_total_marks": None,
            "tolerance": None,
            "basis": (
                "Owner decision 2026-12-22: papers with not a 100 marks are "
                "accepted. Marks are printed on each recycled question and "
                "travel with it; marks are not a selection constraint. "
                "Most five-question papers total 100; MAT421-2021-AUG "
                "totals 60 and MAT421-2014-JUN totals 82 from the available "
                "pages."),
        },
        "slot_policy": {
            "marks_selection": "ignored",
            "question_reuse_within_paper": "never",
            "source_paper_distinctness": "prefer distinct source papers",
            "reuse_cap": roles.REUSE_CAP,
            "reuse_cap_basis": (
                "Library size policy min(20, feasible); reuse cap 4 is the "
                "shared default and is confirmed at Gate B."),
        },
        "older_era": {
            "note": (
                "The 2018-2019 papers use an 11-13 short-question format "
                "and remain approved bank questions, but they are outside "
                "the current five-question role order and are not selected "
                "by the current-format assembler."),
            "examples": ["MAT421-2018-DEC", "MAT421-2018-JUN",
                         "MAT421-2019-DEC", "MAT421-2019-JUN"],
        },
        "incomplete_source": {
            "paper": "MAT421-2014-JUN",
            "note": ("Source PDF is missing printed page 5; 4 questions "
                     "(Q1-Q4) totalling 82 marks are approved; owner "
                     "accepted papers not totaling 100 marks on "
                     "2026-12-22."),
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
            "CALCULUS I", "MAT421", "JULY 2026",
            "five (5) questions", "3 HOURS", "FINAL EXAMINATION"):
        if required not in paper_all:
            problems.append(f"paper cover is missing: {required}")
    for required in (
            "CALCULUS I", "MAT421", "JULY 2026", "3 HOURS",
            "MARKING SCHEME", "MARKING SCHEME NOTES"):
        if required not in scheme_all:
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
            "Paper and scheme covers use the owner-supplied new standard HTML "
            "cover pages (coverpage_paper_v3.html and coverpage_scheme_v3.html) "
            "mirrored into native Word templates: CALCULUS I, MAT421, July "
            "2026, five questions, 3 HOURS, and the MAT421 marking-scheme "
            "notes; all answers remain model_unofficial."),
        "problems": problems,
    }
    CHECK.parent.mkdir(parents=True, exist_ok=True)
    CHECK.write_text(json.dumps(check, indent=2) + "\n", encoding="utf-8")
    return check


def write_feasibility(profile: dict) -> dict:
    report = roles.role_report()
    report.update({
        "generated_on": _now(),
        "format_profile": "data/tracking/mat421/format_profile.json",
        "sections": profile["sections"],
        "slot_roles": profile["slot_roles"],
        "note": report.pop("notes"),
    })
    FEASIBILITY.parent.mkdir(parents=True, exist_ok=True)
    FEASIBILITY.write_text(json.dumps(report, indent=2) + "\n",
                           encoding="utf-8")
    return report


def update_subject() -> dict:
    path = config.PROJECT_ROOT / "subjects" / SUBJECT / "subject.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    data["template_path"] = "data/reference/MAT421/MAT421 TEMPLATE.docx"
    data["scheme_template_path"] = "data/reference/MAT421/MAT421 SCHEME.docx"
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    return {"subject": str(path), "template_path": data["template_path"],
            "scheme_template_path": data["scheme_template_path"]}


def update_lifecycle(check: dict, feasible: dict) -> None:
    state = json.loads(LIFECYCLE.read_text(encoding="utf-8"))
    state["updated"] = _now()
    stage = state["stages"].setdefault("V3_format", {})
    stage["status"] = "done" if not check.get("problems") else "in_progress"
    stage["evidence"] = [
        "data/tracking/mat421/format_profile.json",
        "data/tracking/mat421/template_check.json",
        "data/tracking/mat421/feasibility.json",
        "data/tracking/mat421/templates_preview/paper_template_page_1.png",
        "data/tracking/mat421/templates_preview/scheme_template_page_1.png",
        "data/reference/MAT421/MAT421 TEMPLATE.docx",
        "data/reference/MAT421/MAT421 SCHEME.docx",
    ]
    stage["llm_cost_usd"] = 0.0
    stage["blockers"] = list(check.get("problems") or [])
    stage["notes"] = (
        "V3 current format from MAT421-2026-JUL, MAT421-2026-FEB and "
        "MAT421-2025-JUL: five questions in printed role order Q1-Q5, "
        "3 HOURS, marks printed from source questions and not a selection "
        "constraint. Owner decision 2026-12-22 accepted papers not totaling "
        "100 marks. Paper and scheme templates derived from standard UTM "
        "covers. Feasibility: "
        f"{feasible.get('distinct_seeds_without_reuse', 0)} distinct seeds "
        f"without reuse; {feasible.get('feasible_seeds', 0)} feasible with "
        f"reuse cap {roles.REUSE_CAP}.")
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
        "sections": [
            {"key": section["key"], "questions": section["questions"]}
            for section in profile["sections"]],
        "feasibility": {
            "distinct_seeds_without_reuse":
                feasible.get("distinct_seeds_without_reuse"),
            "feasible_seeds": feasible.get("feasible_seeds"),
            "current_format_questions":
                feasible.get("current_format_questions"),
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
