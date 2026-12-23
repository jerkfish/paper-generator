"""V3 format profile and template check for STA416.

The current format follows the newest four-question papers (2023-2026):
four questions in printed role order Q1-Q4 with fixed printed marks
15, 13, 16 and 16 (total 60 marks), duration 2 HOURS.

Run:
    uv run python -m src.subjects.sta416.format_v3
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
from src.subjects.sta416 import roles
from src.subjects.templates import check_template

SUBJECT = "STA416"
TRACKING = config.TRACKING_DIR / "sta416"
FORMAT = TRACKING / "format_profile.json"
CHECK = TRACKING / "template_check.json"
FEASIBILITY = TRACKING / "feasibility.json"
PREVIEW = TRACKING / "templates_preview"
PAPER_TEMPLATE = (config.subject_reference_dir(SUBJECT) /
                  "STA416 TEMPLATE.docx")
SCHEME_TEMPLATE = config.subject_reference_dir(SUBJECT) / "STA416 SCHEME.docx"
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
        "source_papers": ["STA416-2026-FEB", "STA416-2025-JUL",
                          "STA416-2025-FEB"],
        "sections": [{
            "key": "Q",
            "questions": 4,
            "marks_per_slot": [15, 13, 16, 16],
            "marks_selection": "exact",
            "numbering": ("QUESTION 1..4; a), b), c); i), ii), iii.); "
                          "marks printed from the source question"),
        }],
        "total_marks": 60,
        "duration": "2 HOURS",
        "slot_roles": {
            role: [roles.ROLE_TITLES[role]] for role in roles.ROLE_ORDER
        },
        "role_order": list(roles.ROLE_ORDER),
        "role_policy": (
            "Fixed past-paper role order Q1-Q4: Q1 descriptive statistics, "
            "Q2 correlation and regression, Q3 discrete probability "
            "distributions, Q4 continuous probability distributions."),
        "numbering": {
            "question": "QUESTION n",
            "subparts": "a), b), c), d)",
            "nested": "i), ii), iii)",
        },
        "cover_template": "data/reference/STA416/STA416 TEMPLATE.docx",
        "scheme_template": "data/reference/STA416/STA416 SCHEME.docx",
        "marks_policy": {
            "selection": "exact",
            "marks_source": "printed source question marks",
            "target_total_marks": 60,
            "tolerance": None,
            "basis": (
                "Current-format 2023-2026 papers print four questions with "
                "marks 15, 13, 16 and 16 (total 60) and duration 2 HOURS; "
                "the assembler requires the printed slot marks exactly. "
                "Older 2013-2016 five-question 100-mark papers and "
                "2016-2022 four-question papers remain approved bank "
                "questions but are outside the current-format pool."),
        },
        "slot_policy": {
            "marks_selection": "exact",
            "question_reuse_within_paper": "never",
            "source_paper_distinctness": "required",
            "reuse_cap": roles.REUSE_CAP,
            "reuse_cap_basis": (
                "Library size policy min(20, feasible); reuse cap 4 is the "
                "shared default and is confirmed at Gate B."),
        },
        "older_era": {
            "note": (
                "The 2013-2016 five-question 100-mark papers, the 2016-2019 "
                "four-question 15-mark papers and the 2022-FEB 12/16/16/16 "
                "paper remain approved bank questions but are not selected "
                "by the current-format assembler."),
            "examples": ["STA416-2013-DEC", "STA416-2016-JUN",
                         "STA416-2018-JUN", "STA416-2022-FEB"],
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
            "APPLIED PROBABILITY AND STATISTICS", "STA416", "FEBRUARY 2026",
            "four (4) questions", "2 HOURS", "FINAL EXAMINATION",
            "two-page Appendix 1", "Statistical Table"):
        if required not in paper_all:
            problems.append(f"paper cover is missing: {required}")
    for required in (
            "APPLIED PROBABILITY AND STATISTICS", "STA416", "FEBRUARY 2026",
            "2 HOURS", "MARKING SCHEME", "MARKING SCHEME NOTES"):
        if required not in scheme_all:
            problems.append(f"scheme cover is missing: {required}")
    if paper.get("images", 0) < 1:
        problems.append("paper cover has no crest image")
    if scheme.get("images", 0) < 1:
        problems.append("scheme cover has no crest image")
    with zipfile.ZipFile(PAPER_TEMPLATE) as archive:
        paper_xml = archive.read("word/document.xml").decode("utf-8")
    for stale in ("CSC662", "MAT421", "CALCULUS I"):
        if stale in paper_xml:
            problems.append(f"paper template still contains {stale} text")
    with zipfile.ZipFile(SCHEME_TEMPLATE) as archive:
        scheme_xml = archive.read("word/document.xml").decode("utf-8")
    for stale in ("CSC662", "MAT421", "CALCULUS I"):
        if stale in scheme_xml:
            problems.append(f"scheme template still contains {stale} text")
    check = {
        "schema_version": 3,
        "subject": SUBJECT,
        "checked_on": _today(),
        "paper": paper,
        "scheme": scheme,
        "format_profile": str(FORMAT),
        "notes": (
            "Paper and scheme covers use the owner-approved new uniform HTML "
            "cover standard with STA416 fields (APPLIED PROBABILITY AND "
            "STATISTICS, STA416, February 2026, four questions, 2 HOURS, "
            "two-page Appendix 1 and Statistical Table); all answers remain "
            "model_unofficial."),
        "problems": problems,
    }
    CHECK.parent.mkdir(parents=True, exist_ok=True)
    CHECK.write_text(json.dumps(check, indent=2) + "\n", encoding="utf-8")
    return check


def write_feasibility(profile: dict) -> dict:
    report = roles.role_report()
    report.update({
        "generated_on": _now(),
        "format_profile": "data/tracking/sta416/format_profile.json",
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
    data["template_path"] = "data/reference/STA416/STA416 TEMPLATE.docx"
    data["scheme_template_path"] = "data/reference/STA416/STA416 SCHEME.docx"
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    return {"subject": str(path), "template_path": data["template_path"],
            "scheme_template_path": data["scheme_template_path"]}


def update_lifecycle(check: dict, feasible: dict) -> None:
    state = json.loads(LIFECYCLE.read_text(encoding="utf-8"))
    state["updated"] = _now()
    stage = state["stages"].setdefault("V3_format", {})
    stage["status"] = "done" if not check.get("problems") else "in_progress"
    stage["evidence"] = [
        "data/tracking/sta416/format_profile.json",
        "data/tracking/sta416/template_check.json",
        "data/tracking/sta416/feasibility.json",
        "data/tracking/sta416/templates_preview/paper_template_page_1.png",
        "data/tracking/sta416/templates_preview/scheme_template_page_1.png",
        "data/reference/STA416/STA416 TEMPLATE.docx",
        "data/reference/STA416/STA416 SCHEME.docx",
    ]
    stage["llm_cost_usd"] = 0.0
    stage["blockers"] = list(check.get("problems") or [])
    stage["notes"] = (
        "V3 current format from STA416-2026-FEB, STA416-2025-JUL and "
        "STA416-2025-FEB: four questions in printed role order Q1-Q4 with "
        "printed marks 15, 13, 16 and 16 (total 60 marks), 2 HOURS. "
        "Paper and scheme templates derived from the owner-approved standard "
        "HTML covers with STA416 fields. Feasibility: "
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
            {"key": section["key"], "questions": section["questions"],
             "marks_per_slot": section["marks_per_slot"],
             "marks_selection": section["marks_selection"]}
            for section in profile["sections"]],
        "feasibility": {
            "distinct_seeds_without_reuse":
                feasible.get("distinct_seeds_without_reuse"),
            "feasible_seeds": feasible.get("feasible_seeds"),
            "current_format_questions":
                feasible.get("current_format_questions"),
            "current_format_paper_count":
                feasible.get("current_format_paper_count"),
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
