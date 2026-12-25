"""V3 format profile and template check for CSC435.

Current format follows the nine newest 2022-2026 papers:
PART A 20 objective questions x 2 marks (40 marks) and PART B three
structured questions Q1=15, Q2=30, Q3=15 (60 marks); total 100 marks,
3 HOURS.

The format profile also records the owner's presentation rules (updated
after Gate B rework):
- Java code in paper question stems/Part B prompts as formatted code blocks
  with VS Code Light+ syntax colours;
- Part A code options and scheme code answers plain indented text only;
- CLI / console output in dark code blocks;
- ``.txt`` / Notepad figure samples in Notepad-window style;
- extracted tables recreated as native Word tables;
- scheme Part A answer key first then reasons summary;
- 1.5 line spacing throughout Part A, Part B and the scheme.

Run:
    uv run python -m src.subjects.csc435.format_v3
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
from src.subjects.csc435 import roles
from src.subjects.templates import check_template

SUBJECT = "CSC435"
TRACKING = config.TRACKING_DIR / "csc435"
FORMAT = TRACKING / "format_profile.json"
CHECK = TRACKING / "template_check.json"
FEASIBILITY = TRACKING / "feasibility.json"
PALETTE = TRACKING / "code_palette.json"
PREVIEW = TRACKING / "templates_preview"
PAPER_TEMPLATE = (config.subject_reference_dir(SUBJECT) /
                  "CSC435 TEMPLATE.docx")
SCHEME_TEMPLATE = config.subject_reference_dir(SUBJECT) / "CSC435 SCHEME.docx"
LIFECYCLE = config.PROJECT_ROOT / "subjects" / SUBJECT / "lifecycle_state.json"

CODE_PALETTE = {
    "theme": "VS Code Light+",
    "font": "Consolas",
    "font_size_pt": 8.5,
    "background": "F6F8FA",
    "border": "007ACC",
    "indent_spaces": 4,
    "line_spacing": 1.5,
    "colors": {
        "keyword": "0000FF",
        "control_keyword": "AF00DB",
        "type": "267F99",
        "function": "795E26",
        "variable": "001080",
        "string": "A31515",
        "number": "098658",
        "comment": "008000",
        "operator": "000000",
        "punctuation": "000000",
        "error": "FF0000",
    },
}
CLI_PALETTE = {
    "font": "Consolas",
    "font_size_pt": 8.5,
    "background": "1E1E1E",
    "color": "D4D4D4",
    "prompt_color": "6A9955",
    "border": "007ACC",
    "indent_spaces": 0,
    "line_spacing": 1.5,
}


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
        "source_papers": ["CSC435-2026-JUL", "CSC435-2026-FEB",
                          "CSC435-2025-JUL"],
        "sections": [
            {
                "key": "A",
                "title": "PART A",
                "questions": roles.PART_A_COUNT,
                "marks_per_slot": [roles.PART_A_MARKS] * roles.PART_A_COUNT,
                "total_marks": roles.PART_A_TOTAL,
                "numbering": ("1..20 objective questions; options A, B, C, D; "
                              "2 marks each"),
            },
            {
                "key": "B",
                "title": "PART B",
                "questions": 3,
                "marks_per_slot": [15, 30, 15],
                "marks_selection": "exact",
                "total_marks": sum(roles.PART_B_MARKS.values()),
                "numbering": ("QUESTION 1..3; a), b), c); i), ii), iii); "
                              "marks printed from the source question"),
            },
        ],
        "total_marks": roles.TOTAL_MARKS,
        "duration": "3 HOURS",
        "instruction_fields": {
            "course": "OBJECT-ORIENTED PROGRAMMING",
            "course_code": "CSC435",
            "examination": "FEBRUARY 2026",
            "time": "3 HOURS",
            "paper_parts": "PART A (20 Questions) and PART B (3 Questions)",
        },
        "slot_roles": {
            "A": f"{roles.PART_A_COUNT} objective questions at "
                 f"{roles.PART_A_MARKS} marks each",
            **{role: [roles.PART_B_TITLES[role]]
               for role in roles.PART_B_ORDER},
        },
        "part_b_order": list(roles.PART_B_ORDER),
        "role_policy": (
            "PART A fills 20 slots with approved 2-mark objective questions. "
            "PART B uses the current-format printed question order Q1 (15 "
            "marks), Q2 (30 marks), Q3 (15 marks). Older structured questions "
            "with other marks remain approved bank questions outside the "
            "current Part B role order."),
        "numbering": {
            "part_a": "1..20 objective questions; options A) B) C) D)",
            "question": "QUESTION n",
            "subparts": "a), b), c), d)",
            "nested": "i), ii), iii)",
        },
        "cover_template": "data/reference/CSC435/CSC435 TEMPLATE.docx",
        "scheme_template": "data/reference/CSC435/CSC435 SCHEME.docx",
        "marks_policy": {
            "selection": "exact",
            "marks_source": "printed source question marks",
            "target_total_marks": roles.TOTAL_MARKS,
            "part_a": "20 x 2 = 40 marks exact",
            "part_b": "Q1 15, Q2 30, Q3 15 = 60 marks exact",
            "tolerance": None,
            "basis": (
                "The nine 2022-2026 papers print PART A (20 Questions) and "
                "PART B (3 Questions) with Q1 15, Q2 30, Q3 15; total 100 "
                "marks, 3 HOURS."),
        },
        "slot_policy": {
            "marks_selection": "exact",
            "question_reuse_within_paper": "never",
            "source_paper_distinctness": (
                "preferred for the 20 objective slots and required for the "
                "three structured slots"),
            "reuse_cap": roles.REUSE_CAP,
            "reuse_cap_basis": (
                "Library size policy min(20, feasible); reuse cap 4 is the "
                "shared default confirmed at Gate B."),
        },
        "formatting_rules": {
            "line_spacing": 1.5,
            "line_spacing_scope": (
                "all paper Part A/Part B question paragraphs, options, code "
                "blocks, Notepad windows, native tables, captions and all "
                "scheme answer paragraphs, answer key, summary and tables"),
            "code_blocks": {
                "treatment": (
                    "Paper question stems/Part B prompts only: formatted Java "
                    "code block with VS Code Light+ syntax colours. Part A "
                    "code options and scheme code answers are NOT code "
                    "blocks; they are plain black indented text (indentation "
                    "formatting only, no box, no syntax colour)."),
                "font": CODE_PALETTE["font"],
                "font_size_pt": CODE_PALETTE["font_size_pt"],
                "background": CODE_PALETTE["background"],
                "border": CODE_PALETTE["border"],
                "indent_spaces": CODE_PALETTE["indent_spaces"],
                "palette": CODE_PALETTE["colors"],
                "palette_file": "data/tracking/csc435/code_palette.json",
                "plain_code_options_and_scheme_answers": True,
            },
            "cli_output": {
                "treatment": (
                    "Non-file CLI / console output in a dark monospaced code "
                    "block"),
                "font": CLI_PALETTE["font"],
                "background": CLI_PALETTE["background"],
                "color": CLI_PALETTE["color"],
                "prompt_color": CLI_PALETTE["prompt_color"],
            },
            "notepad_txt_figures": {
                "treatment": (
                    "Any .txt / Notepad sample (approved asset or inline "
                    "sample.txt block) is rendered in a Notepad window style "
                    "(title bar, File/Edit/Format/View/Help menu, white "
                    "editor, status bar), never as a dark console block and "
                    "never as a screenshot image."),
                "font": CLI_PALETTE["font"],
                "background": "FFFFFF",
                "color": "000000",
                "template": "owner-supplied Notepad HTML template",
            },
            "tables": {
                "treatment": (
                    "Extracted tables are recreated as native Word tables "
                    "from native_table/approved HTML cell text with AutoFit "
                    "Window and 1.5 line spacing; embedded table images are "
                    "not used."),
            },
            "roman_statements": (
                "Roman-numbered statements (I., II., III., IV.) remain "
                "ordinary question prose and are never placed in code blocks."),
            "part_a_layout": {
                "question_spacing": "one blank spacer line between questions",
                "option_spacing": "A-D options use 1.5 line spacing and a "
                                  "small gap after each option",
            },
            "scheme_part_a": (
                "ANSWER KEY list (1. A, 2. B, ...) first, then ANSWER "
                "SUMMARY (REASONS) with source paper for each answer."),
            "source": (
                "Owner instructions 2026-12-23 (before seed generation) and "
                "2026-12-23 Gate B rework review."),
        },
        "older_era": {
            "note": (
                "The 2008-2019 papers with 15 objective questions (10 in "
                "2013-JUN) and four to six structured questions of varying "
                "marks remain approved bank questions. Their 2-mark objective "
                "questions join the Part A pool because the objective format "
                "is unchanged; their structured questions are outside the "
                "current Part B 15/30/15 role order."),
            "examples": ["CSC435-2008-APR", "CSC435-2013-DEC",
                         "CSC435-2018-JUN", "CSC435-2019-DEC"],
        },
        "checked_on": _today(),
    }
    FORMAT.parent.mkdir(parents=True, exist_ok=True)
    FORMAT.write_text(json.dumps(profile, indent=2) + "\n", encoding="utf-8")
    PALETTE.write_text(json.dumps({
        "subject": SUBJECT,
        "generated_on": _now(),
        "code": CODE_PALETTE,
        "cli_output": CLI_PALETTE,
        "notepad_txt_figures": {
            "font": "Consolas",
            "background": "FFFFFF",
            "color": "000000",
            "border": "000000",
            "line_spacing": 1.5,
            "style": "Notepad window (title bar, menu bar, editor, status bar)",
        },
    }, indent=2) + "\n", encoding="utf-8")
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
            "OBJECT-ORIENTED PROGRAMMING", "CSC435", "FEBRUARY 2026",
            "PART A (20 Questions)", "PART B (3 Questions)", "3 HOURS",
            "FINAL EXAMINATION", "Objective Answer Sheet",
            "Answer ALL questions in English"):
        if required not in paper_all:
            problems.append(f"paper cover is missing: {required}")
    for required in (
            "OBJECT-ORIENTED PROGRAMMING", "CSC435", "FEBRUARY 2026",
            "3 HOURS", "MARKING SCHEME", "MARKING SCHEME NOTES"):
        if required not in scheme_all:
            problems.append(f"scheme cover is missing: {required}")
    if paper.get("images", 0) < 1:
        problems.append("paper cover has no crest image")
    if scheme.get("images", 0) < 1:
        problems.append("scheme cover has no crest image")
    for label, path in (("paper", PAPER_TEMPLATE),
                        ("scheme", SCHEME_TEMPLATE)):
        with zipfile.ZipFile(path) as archive:
            xml = archive.read("word/document.xml").decode("utf-8")
        for stale in ("STA416", "MAT421", "APPLIED PROBABILITY AND STATISTICS",
                      "CALCULUS I", "CSC662", "2 HOURS"):
            if stale in xml:
                problems.append(
                    f"{label} template still contains {stale} text")
    check = {
        "schema_version": 3,
        "subject": SUBJECT,
        "checked_on": _today(),
        "paper": paper,
        "scheme": scheme,
        "format_profile": str(FORMAT),
        "notes": (
            "Paper and scheme covers use the owner-approved new uniform HTML "
            "cover standard with CSC435 fields (OBJECT-ORIENTED PROGRAMMING, "
            "CSC435, February 2026, PART A 20 Questions, PART B 3 Questions, "
            "3 HOURS). Formatting rules: VS Code Light+ coloured Java code "
            "blocks, CLI output code blocks, Notepad/.txt figures as code "
            "blocks, and 1.5 line spacing for questions."),
        "problems": problems,
    }
    CHECK.parent.mkdir(parents=True, exist_ok=True)
    CHECK.write_text(json.dumps(check, indent=2) + "\n", encoding="utf-8")
    return check


def write_feasibility(profile: dict) -> dict:
    report = roles.role_report()
    report.update({
        "generated_on": _now(),
        "format_profile": "data/tracking/csc435/format_profile.json",
        "sections": profile["sections"],
        "slot_roles_summary": profile["slot_roles"],
    })
    report["note"] = report.pop("notes")
    FEASIBILITY.parent.mkdir(parents=True, exist_ok=True)
    FEASIBILITY.write_text(json.dumps(report, indent=2) + "\n",
                           encoding="utf-8")
    return report


def update_subject() -> dict:
    path = config.PROJECT_ROOT / "subjects" / SUBJECT / "subject.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    data["template_path"] = "data/reference/CSC435/CSC435 TEMPLATE.docx"
    data["scheme_template_path"] = "data/reference/CSC435/CSC435 SCHEME.docx"
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    return {"subject": str(path), "template_path": data["template_path"],
            "scheme_template_path": data["scheme_template_path"]}


def update_lifecycle(check: dict, feasible: dict) -> None:
    state = json.loads(LIFECYCLE.read_text(encoding="utf-8"))
    state["updated"] = _now()
    stage = state["stages"].setdefault("V3_format", {})
    stage["status"] = "done" if not check.get("problems") else "in_progress"
    stage["evidence"] = [
        "data/tracking/csc435/format_profile.json",
        "data/tracking/csc435/code_palette.json",
        "data/tracking/csc435/template_check.json",
        "data/tracking/csc435/feasibility.json",
        "data/tracking/csc435/templates_preview/paper_template_page_1.png",
        "data/tracking/csc435/templates_preview/scheme_template_page_1.png",
        "data/reference/CSC435/CSC435 TEMPLATE.docx",
        "data/reference/CSC435/CSC435 SCHEME.docx",
    ]
    stage["llm_cost_usd"] = 0.0
    stage["blockers"] = list(check.get("problems") or [])
    stage["notes"] = (
        "V3 current format from the nine 2022-2026 papers: PART A 20 "
        "objective questions x 2 marks (40 marks), PART B Q1 15, Q2 30, Q3 "
        "15 (60 marks); total 100 marks, 3 HOURS. Templates derived from the "
        "owner-approved standard HTML covers with CSC435 fields. Formatting "
        "rules (updated after Gate B rework): paper question code blocks "
        "with VS Code Light+ colours; Part A code options and scheme code "
        "answers plain indented text (no block/colour); Roman statements "
        "prose only; native Word tables recreated from extracted cells; "
        ".txt/Notepad samples in Notepad-window style; CLI console output "
        "code blocks; scheme Part A answer key then reasons summary; 1.5 "
        "line spacing for Part A, Part B and scheme. "
        f"Feasibility: {feasible.get('distinct_seeds_without_reuse', 0)} "
        f"distinct seeds without reuse; {feasible.get('feasible_seeds', 0)} "
        f"feasible with reuse cap {roles.REUSE_CAP}.")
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
        "profile": str(FORMAT),
        "palette": str(PALETTE),
        "template_check": str(CHECK),
        "template_problems": check["problems"],
        "feasibility": {
            "distinct_seeds_without_reuse":
                feasible["distinct_seeds_without_reuse"],
            "feasible_seeds": feasible["feasible_seeds"],
            "part_a_questions":
                feasible["slot_roles"]["A"]["questions"],
            "part_b_questions": {
                role: feasible["slot_roles"][role]["questions"]
                for role in roles.PART_B_ORDER},
        },
        "subject": subject,
    }, indent=2))
    if check["problems"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
