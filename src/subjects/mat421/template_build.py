"""Build the MAT421 paper and scheme templates from the standard UTM covers.

Paper source: ``data/reference/standard/UTM_STANDARD_COVERv2.docx``.
Scheme source: ``data/reference/standard/UTM_STANDARD_MARKING_SCHEME.docx``.
The sources are copied and patched into ``data/reference/MAT421/``; they are
never modified.  The paper template keeps only the cover; the paper builder
appends the assembled questions.

Run:
    uv run python -m src.subjects.mat421.template_build --apply
"""
from __future__ import annotations

import argparse
import copy
import json
import re
import tempfile
import zipfile
from pathlib import Path

import docx
import pymupdf
from docx.oxml.ns import qn
from docx.shared import Emu
from docx.text.paragraph import Paragraph

from src import config
from src.assemble.pdf_export import export_pdf
from src.subjects.templates import check_template

PAPER_SOURCE = config.REFERENCE_DIR / "standard" / "UTM_STANDARD_COVERv2.docx"
SCHEME_SOURCE = (config.REFERENCE_DIR / "standard" /
                 "UTM_STANDARD_MARKING_SCHEME.docx")
REFERENCE = config.subject_reference_dir("MAT421")
PAPER_TARGET = REFERENCE / "MAT421 TEMPLATE.docx"
SCHEME_TARGET = REFERENCE / "MAT421 SCHEME.docx"
TRACKING = config.TRACKING_DIR / "mat421"
PREVIEW = TRACKING / "templates_preview"

COVER_MARKER = "DO NOT TURN THIS PAGE UNTIL YOU ARE TOLD TO DO SO"
COURSE_TITLE = "CALCULUS I"
PAPER_PAGE_COUNT = "5"
SCHEME_PAGE_COUNT = "10"

PAPER_REPLACEMENTS = {
    "CS/FEB": "CS/JUL",
    "2026/CSC662": "2026/MAT421",
    "FEBRUARY ": "JULY ",
    "COMPUTER ": "CALCULUS ",
    "SECURITY": "I",
    "CSC662": "MAT421",
}

SCHEME_REPLACEMENTS = {
    "OCTOBER 2026 (MOCK)": "JULY 2026",
    "CS/MOCK OCT": "CS/JUL",
    "CS/MOCK": "CS/JUL",
    "2026/CSC662": "2026/MAT421",
    "COMPUTER SECURITY": COURSE_TITLE,
    "CSC662": "MAT421",
}

SCHEME_PARAGRAPHS = {
    "This marking scheme accompanies": (
        "This marking scheme accompanies the MAT421 recycled mock papers "
        "(five questions, Q1-Q5)."),
    "Computed answers show working": (
        "Answers are model_unofficial; no official MAT421 marking scheme "
        "was supplied."),
    "Supported theory marking points": (
        "Each answer is generated from the approved past-paper question and "
        "carries its source paper and page."),
    "Part A =": (
        "Each seed has five recycled questions; marks are printed from the "
        "source questions; the owner accepted papers that do not total "
        "100 marks."),
    "Computed:": (
        "All 136 approved bank questions have model_unofficial answers."),
    "Near-copy rejection": (
        "Questions are recycled from the approved MAT421 past papers "
        "(2014-2026)."),
}

def _set_paragraph_text(paragraph, text: str) -> None:
    runs = paragraph.runs
    if runs:
        runs[0].text = text
        for run in runs[1:]:
            run.text = ""
    else:
        paragraph.add_run(text)


def _insert_paragraph_after(paragraph, text: str):
    new_p = copy.deepcopy(paragraph._p)
    paragraph._p.addnext(new_p)
    new_para = Paragraph(new_p, paragraph._parent)
    _set_paragraph_text(new_para, text)
    return new_para


def _rewrite_docx_xml(source: Path, target: Path,
                      replacements: dict[str, str]) -> None:
    with zipfile.ZipFile(source) as zin, zipfile.ZipFile(
            target, "w", zipfile.ZIP_DEFLATED) as zout:
        for item in zin.infolist():
            data = zin.read(item.filename)
            if (item.filename.startswith("word/")
                    and item.filename.endswith(".xml")):
                xml = data.decode("utf-8")
                for old, new in replacements.items():
                    xml = xml.replace(old, new)
                if "word/document.xml" in item.filename or (
                        "word/header" in item.filename
                        or "word/footer" in item.filename):
                    # Top-cover scheme field has separate runs "CS/MOCK",
                    # nbsp, "OCT", nbsp, "2026/CSC662"; after CS/MOCK is
                    # replaced with CS/DEC the standalone OCT run is dropped.
                    xml = re.sub(r"(<w:t(?:\s[^>]*)?>)OCT(</w:t>)",
                                 r"\g<1>\g<2>", xml)
                    xml = re.sub(r"(<w:t(?:\s[^>]*)?>)OCT(?=\s*</w:t>)",
                                 r"\g<1>", xml)
                data = xml.encode("utf-8")
            zout.writestr(item, data)


def _replace_page_count(xml_path: Path, source_count: str,
                        page_count: str) -> None:
    document = docx.Document(str(xml_path))
    for paragraph in document.paragraphs:
        text = paragraph.text
        if "printed pages" not in text:
            continue
        if not re.search(r"\b\d+\s+printed pages\b", text):
            continue
        updated = re.sub(r"\b\d+\s+printed pages\b",
                         f"{page_count} printed pages", text)
        if updated != text:
            _set_paragraph_text(paragraph, updated)
            break
    document.save(str(xml_path))


def _truncate_after_cover(document, marker: str) -> None:
    body = document.element.body
    children = list(body.iterchildren())
    keep_until = None
    seen = False
    for index, child in enumerate(children):
        if child.tag == qn("w:p"):
            text = "".join(node.text or "" for node in child.iter(qn("w:t")))
            if marker in text:
                seen = True
            if seen:
                ppr = child.find(qn("w:pPr"))
                if ppr is not None and ppr.find(qn("w:sectPr")) is not None:
                    keep_until = index
                    break
    if keep_until is None:
        raise RuntimeError(f"cover section break not found after {marker!r}")
    cover_sect = children[keep_until].find(qn("w:pPr")).find(qn("w:sectPr"))
    final_sect = body.find(qn("w:sectPr"))
    if final_sect is None:
        raise RuntimeError("final section properties are missing")
    replacement = copy.deepcopy(cover_sect)
    break_type = replacement.find(qn("w:type"))
    if break_type is not None:
        replacement.remove(break_type)
    body.replace(final_sect, replacement)
    for child in children[keep_until + 1:]:
        if child.tag == qn("w:sectPr"):
            continue
        body.remove(child)
    body.remove(children[keep_until])


def _render(docx_path: Path, name: str) -> tuple[Path, int, str]:
    PREVIEW.mkdir(parents=True, exist_ok=True)
    pdf = PREVIEW / f"{name}.pdf"
    png = PREVIEW / f"{name}_page_1.png"
    pages = export_pdf(docx_path, pdf)
    text = ""
    with pymupdf.open(str(pdf)) as document:
        if len(document):
            document[0].get_pixmap(dpi=110, alpha=False).save(str(png))
            text = " ".join(document[0].get_text().split())
    return png, pages, text


def build_paper(apply: bool = True) -> dict:
    result = {
        "source": str(PAPER_SOURCE),
        "target": str(PAPER_TARGET),
        "replacements": PAPER_REPLACEMENTS,
        "course_title": COURSE_TITLE,
        "page_count": PAPER_PAGE_COUNT,
    }
    if not apply:
        result["would_write"] = True
        return result
    PAPER_TARGET.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        rewritten = Path(tmp) / "rewritten.docx"
        _rewrite_docx_xml(PAPER_SOURCE, rewritten, PAPER_REPLACEMENTS)
        document = docx.Document(str(rewritten))
        _truncate_after_cover(document, COVER_MARKER)
        for paragraph in list(document.paragraphs):
            text = paragraph.text.strip()
            if text.startswith("This question paper consists of two (2) parts"):
                _set_paragraph_text(
                    paragraph,
                    "This question paper consists of five (5) questions.")
            elif text.startswith("PART B (2 Questions)"):
                element = paragraph._element
                element.getparent().remove(element)
            elif text.startswith("Answer ALL questions in the Answer Booklet"):
                _set_paragraph_text(
                    paragraph,
                    "Answer ALL questions in the Answer Booklet. Start each "
                    "answer on a new page.")
            elif text.startswith("Answer ALL questions in English"):
                _set_paragraph_text(paragraph,
                                    "Answer ALL questions in English.")
            elif text.startswith("Please check to make sure"):
                pass
            elif text.startswith("ii)") and "Answer Booklet" in text:
                pass
        # Keep the short course title in the fixed course box.
        for node in document.element.body.iter(qn("w:t")):
            if str(node.text or "").strip() not in {
                    "CALCULUS", "I"}:
                continue
            run = node.getparent()
            rpr = run.find(qn("w:rPr")) if run is not None else None
            if rpr is None:
                continue
            for tag in ("w:sz", "w:szCs"):
                size = rpr.find(qn(tag))
                if size is not None:
                    size.set(qn("w:val"), "18")
        document.save(str(PAPER_TARGET))
    _replace_page_count(PAPER_TARGET, "6", PAPER_PAGE_COUNT)
    check = check_template(PAPER_TARGET)
    cover_png, pages, page1_text = _render(PAPER_TARGET, "paper_template")
    report = {
        **result,
        "check": check,
        "pages": pages,
        "page1_text": page1_text,
        "cover_png": str(cover_png),
        "problems": check.get("problems", []),
    }
    (TRACKING / "paper_template_check.json").write_text(
        json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return report


def build_scheme(apply: bool = True) -> dict:
    result = {
        "source": str(SCHEME_SOURCE),
        "target": str(SCHEME_TARGET),
        "replacements": SCHEME_REPLACEMENTS,
        "course_title": COURSE_TITLE,
        "page_count": SCHEME_PAGE_COUNT,
    }
    if not apply:
        result["would_write"] = True
        return result
    SCHEME_TARGET.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        rewritten = Path(tmp) / "rewritten.docx"
        _rewrite_docx_xml(SCHEME_SOURCE, rewritten, SCHEME_REPLACEMENTS)
        document = docx.Document(str(rewritten))
        for paragraph in list(document.paragraphs):
            text = paragraph.text.strip()
            replaced = False
            for prefix, replacement in SCHEME_PARAGRAPHS.items():
                if text.startswith(prefix):
                    _set_paragraph_text(paragraph, replacement)
                    replaced = True
                    break
            if replaced:
                continue
            if text.startswith("This marking scheme consists of"):
                _set_paragraph_text(
                    paragraph,
                    "This marking scheme consists of "
                    f"{SCHEME_PAGE_COUNT} printed pages")
        # The standard template's continuation paragraph for note 1 carries
        # an oversized left indent; align it with the other note text.
        for paragraph in document.paragraphs:
            left = paragraph.paragraph_format.left_indent
            if left is not None and left > Emu(1800000):
                paragraph.paragraph_format.left_indent = Emu(487045)
                paragraph.paragraph_format.first_line_indent = None
        # Shrink the long course title so it stays on one line inside the
        # cover's fixed course box.
        for node in document.element.body.iter(qn("w:t")):
            if str(node.text or "").strip() != COURSE_TITLE:
                continue
            run = node.getparent()
            rpr = run.find(qn("w:rPr")) if run is not None else None
            if rpr is None:
                continue
            for tag in ("w:sz", "w:szCs"):
                size = rpr.find(qn(tag))
                if size is not None:
                    size.set(qn("w:val"), "18")
        # The standard scheme box is only 2650 twips wide (sized for a short
        # course title).  Widen it to the outer border for the MAT421
        # title so all four fields fit on one line each.
        for shape in document.element.body.iter():
            if not str(shape.tag).endswith("}shape"):
                continue
            if shape.get("id") != "_x0000_s2071":
                continue
            style = str(shape.get("style") or "")
            if "width:2650" in style:
                shape.set("style", style.replace("width:2650", "width:6000"))
        document.save(str(SCHEME_TARGET))
    check = check_template(SCHEME_TARGET)
    cover_png, pages, page1_text = _render(SCHEME_TARGET, "scheme_template")
    report = {
        **result,
        "check": check,
        "pages": pages,
        "page1_text": page1_text,
        "cover_png": str(cover_png),
        "problems": check.get("problems", []),
    }
    (TRACKING / "scheme_template_check.json").write_text(
        json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return report


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    paper = build_paper(apply=args.apply)
    scheme = build_scheme(apply=args.apply)
    print(json.dumps({
        "paper": {k: paper.get(k) for k in (
            "target", "pages", "cover_png", "problems", "page1_text")},
        "scheme": {k: scheme.get(k) for k in (
            "target", "pages", "cover_png", "problems", "page1_text")},
    }, indent=2))
    if args.apply and (paper.get("problems") or scheme.get("problems")):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
