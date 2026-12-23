"""Build the STA416 paper and scheme DOCX cover templates.

The owner approved the new uniform HTML cover standard (first used for
MAT421); the STA416 copies carry the STA416 fields:

* ``data/reference/STA416/coverpage_paper_v3.html``
* ``data/reference/STA416/coverpage_scheme_v3.html``

Both use the same A4 geometry, masthead, crest, title rules, course-details
box, footer rules and copyright line; the scheme adds the standard colons in
the course box and its marking-scheme notes.  This module mirrors those HTML
layouts as native Word VML text boxes positioned relative to the page, so the
resulting DOCX covers stay searchable, editable and exportable while matching
the HTML design.  The two HTML files are the standard source and are never
modified.

Run:
    uv run python -m src.subjects.sta416.template_build --apply
"""
from __future__ import annotations

import argparse
import base64
import io
import json
import re
from pathlib import Path
from xml.sax.saxutils import escape

import docx
import pymupdf
from docx.enum.text import WD_TAB_ALIGNMENT
from docx.oxml import parse_xml
from docx.oxml.ns import qn
from docx.shared import Mm, Pt

from src import config
from src.assemble.pdf_export import export_pdf
from src.subjects.templates import check_template

REFERENCE = config.subject_reference_dir("STA416")
PAPER_HTML = REFERENCE / "coverpage_paper_v3.html"
SCHEME_HTML = REFERENCE / "coverpage_scheme_v3.html"
PAPER_TARGET = REFERENCE / "STA416 TEMPLATE.docx"
SCHEME_TARGET = REFERENCE / "STA416 SCHEME.docx"
TRACKING = config.TRACKING_DIR / "sta416"
PREVIEW = TRACKING / "templates_preview"

PAPER_PAGE_COUNT = "4"
SCHEME_PAGE_COUNT = "10"
PAGE_W = 595.28
PAGE_H = 841.89

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
V_NS = "urn:schemas-microsoft-com:vml"
O_NS = "urn:schemas-microsoft-com:office:office"
R_NS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"


def _half(points: float) -> int:
    return max(1, int(round(points * 2)))


def _run_xml(text: str, *, font: str = "Arial", size: float = 9.68,
             color: str = "1C1C1C", bold: bool = False) -> str:
    half = _half(size)
    weight = "<w:b/><w:bCs/>" if bold else ""
    body = escape(text).replace(
        "\n", '</w:t><w:br/><w:t xml:space="preserve">')
    return (
        "<w:r><w:rPr>"
        f'<w:rFonts w:ascii="{font}" w:hAnsi="{font}" w:cs="{font}"/>'
        f'<w:color w:val="{color}"/>{weight}'
        f'<w:sz w:val="{half}"/><w:szCs w:val="{half}"/>'
        "</w:rPr>"
        f'<w:t xml:space="preserve">{body}</w:t></w:r>')


def _shape_id(name: str) -> str:
    return re.sub(r"[^A-Za-z0-9_]", "_", name)


def _textbox(name: str, text: str, x: float, y: float, *,
             font: str = "Arial", size: float = 9.68,
             color: str = "1C1C1C", bold: bool = False,
             dy: float = 0.0, width: float | None = None,
             align: str = "left", axis: float | None = None,
             line_height: float | None = None, z: int = 10) -> str:
    lines = text.count("\n") + 1
    top = y - 1.1607 * size + dy
    if align == "center" and axis is not None:
        width = 420.0
        left = axis - width / 2
    else:
        left = x
        if width is None:
            width = max(40.0, PAGE_W - left - 6.0)
    height = max(12.0, lines * (line_height or size * 1.45) + 4.0)
    line = (f'<w:spacing w:before="0" w:after="0" '
            f'w:line="{max(1, round((line_height or size * 1.45) * 20))}" '
            f'w:lineRule="exact"/>')
    jc = f'<w:jc w:val="{align}"/>'
    run = _run_xml(text, font=font, size=size, color=color, bold=bold)
    return (
        f'<v:shape id="{_shape_id(name)}" '
        f'style="position:absolute;margin-left:{left:.2f}pt;'
        f'margin-top:{top:.2f}pt;width:{width:.2f}pt;'
        f'height:{height:.2f}pt;z-index:{z};'
        'mso-position-horizontal-relative:page;'
        'mso-position-vertical-relative:page;v-text-anchor:top" '
        'filled="f" stroked="f">'
        '<v:textbox inset="0,0,0,0"><w:txbxContent>'
        f"<w:p><w:pPr>{line}{jc}</w:pPr>{run}</w:p>"
        "</w:txbxContent></v:textbox></v:shape>")


def _rect(name: str, x: float, y: float, width: float, height: float,
          color: str, *, z: int = 2) -> str:
    return (
        f'<v:rect id="{_shape_id(name)}" '
        f'style="position:absolute;margin-left:{x:.2f}pt;'
        f'margin-top:{y:.2f}pt;width:{width:.2f}pt;'
        f'height:{height:.2f}pt;z-index:{z};'
        'mso-position-horizontal-relative:page;'
        'mso-position-vertical-relative:page" '
        f'fillcolor="#{color}" stroked="f"/>')


def _crest_shape(rid: str, x: float, y: float, width: float,
                 height: float) -> str:
    return (
        '<v:shape id="Crest" style="position:absolute;'
        f'margin-left:{x:.2f}pt;margin-top:{y:.2f}pt;'
        f'width:{width:.2f}pt;height:{height:.2f}pt;z-index:3;'
        'mso-position-horizontal-relative:page;'
        'mso-position-vertical-relative:page" filled="f" stroked="f">'
        f'<v:imagedata r:id="{rid}" o:title=""/></v:shape>')


def _crest_bytes() -> bytes:
    raw = PAPER_HTML.read_text(encoding="utf-8")
    match = re.search(r'src="data:image/jpeg;base64,([^"]+)"', raw)
    if not match:
        raise RuntimeError(f"crest image not found in {PAPER_HTML}")
    return base64.b64decode(match.group(1))


def _add_crest_picture(doc) -> str:
    paragraph = doc.add_paragraph()
    run = paragraph.add_run()
    run.add_picture(io.BytesIO(_crest_bytes()), width=Pt(43.55),
                    height=Pt(52.19))
    rid = None
    for node in paragraph._p.iter():
        if str(node.tag).endswith("}blip"):
            rid = node.get(f"{{{R_NS}}}embed")
            break
    paragraph._p.getparent().remove(paragraph._p)
    if not rid:
        raise RuntimeError("crest relationship id not found")
    return rid


def _add_cover_shapes(doc, shapes: list[str]) -> None:
    paragraph = doc.add_paragraph()
    pf = paragraph.paragraph_format
    pf.space_before = Pt(0)
    pf.space_after = Pt(0)
    pf.line_spacing = Pt(1)
    xml = (
        f'<w:r xmlns:w="{W_NS}" xmlns:v="{V_NS}" xmlns:o="{O_NS}" '
        f'xmlns:r="{R_NS}">'
        '<w:rPr><w:sz w:val="2"/><w:szCs w:val="2"/></w:rPr>'
        "<w:pict>" + "".join(shapes) + "</w:pict></w:r>")
    paragraph._p.append(parse_xml(xml))


def _configure_footer(footer, *, left_margin: float, right_margin: float,
                      copyright_x: float) -> None:
    paragraph = footer.paragraphs[0]
    paragraph.style = "Normal"
    existing_tabs = paragraph._p.pPr.find(qn("w:tabs")) if (
        paragraph._p.pPr is not None) else None
    if existing_tabs is not None:
        paragraph._p.pPr.remove(existing_tabs)
    paragraph.paragraph_format.space_before = Pt(0)
    paragraph.paragraph_format.space_after = Pt(0)
    paragraph.paragraph_format.left_indent = Pt(
        max(0.0, copyright_x - left_margin))
    target_right = 512.0 - left_margin
    paragraph.paragraph_format.tab_stops.add_tab_stop(
        Pt(max(10.0, target_right)), WD_TAB_ALIGNMENT.RIGHT)
    p = paragraph._p
    p.append(parse_xml(
        f'<w:r xmlns:w="{W_NS}"><w:rPr>'
        '<w:rFonts w:ascii="Arial" w:hAnsi="Arial"/>'
        '<w:color w:val="2D2F2F"/><w:sz w:val="16"/><w:szCs w:val="16"/>'
        '</w:rPr><w:t xml:space="preserve">© Hak Cipta Universiti '
        'Teknologi MARA</w:t></w:r>'))
    p.append(parse_xml(
        f'<w:r xmlns:w="{W_NS}"><w:rPr>'
        '<w:rFonts w:ascii="Arial" w:hAnsi="Arial"/>'
        '<w:color w:val="1C1C1C"/><w:sz w:val="19"/><w:szCs w:val="19"/>'
        '</w:rPr><w:tab/><w:t>CONFIDENTIAL</w:t></w:r>'))


def _configure_header(header) -> None:
    paragraph = header.paragraphs[0]
    paragraph.style = "Normal"
    existing_tabs = paragraph._p.pPr.find(qn("w:tabs")) if (
        paragraph._p.pPr is not None) else None
    if existing_tabs is not None:
        paragraph._p.pPr.remove(existing_tabs)
    paragraph.paragraph_format.space_before = Pt(0)
    paragraph.paragraph_format.space_after = Pt(0)
    paragraph.paragraph_format.tab_stops.add_tab_stop(
        Pt(232.64), WD_TAB_ALIGNMENT.CENTER)
    paragraph.paragraph_format.tab_stops.add_tab_stop(
        Pt(465.28), WD_TAB_ALIGNMENT.RIGHT)
    rpr = (
        f'<w:rPr xmlns:w="{W_NS}">'
        '<w:rFonts w:ascii="Arial" w:hAnsi="Arial"/>'
        '<w:color w:val="1F2121"/><w:sz w:val="19"/><w:szCs w:val="19"/>'
        '</w:rPr>')
    paragraph._p.append(parse_xml(
        f'<w:r xmlns:w="{W_NS}">{rpr}<w:t>CONFIDENTIAL</w:t></w:r>'))
    paragraph._p.append(parse_xml(
        f'<w:r xmlns:w="{W_NS}">{rpr}<w:tab/></w:r>'))
    paragraph._p.append(parse_xml(
        f'<w:r xmlns:w="{W_NS}">{rpr}<w:fldChar w:fldCharType="begin"/>'
        '</w:r>'))
    paragraph._p.append(parse_xml(
        f'<w:r xmlns:w="{W_NS}">{rpr}'
        '<w:instrText xml:space="preserve"> PAGE </w:instrText></w:r>'))
    paragraph._p.append(parse_xml(
        f'<w:r xmlns:w="{W_NS}">{rpr}<w:fldChar w:fldCharType="separate"/>'
        '</w:r>'))
    paragraph._p.append(parse_xml(
        f'<w:r xmlns:w="{W_NS}">{rpr}<w:t>2</w:t></w:r>'))
    paragraph._p.append(parse_xml(
        f'<w:r xmlns:w="{W_NS}">{rpr}<w:fldChar w:fldCharType="end"/>'
        '</w:r>'))
    paragraph._p.append(parse_xml(
        f'<w:r xmlns:w="{W_NS}">{rpr}<w:tab/><w:t>CS/FEB 2026/STA416'
        '</w:t></w:r>'))


def _base_document() -> docx.Document:
    document = docx.Document()
    section = document.sections[0]
    section.page_width = Mm(210)
    section.page_height = Mm(297)
    section.left_margin = Pt(61.0)
    section.right_margin = Pt(65.0)
    section.top_margin = Pt(68.0)
    section.bottom_margin = Pt(85.0)
    section.header_distance = Pt(38.0)
    section.footer_distance = Pt(70.0)
    return document


def _common_shapes(shapes: list[str], *, kind: str) -> None:
    scheme = kind == "scheme"
    if scheme:
        shapes.append(_textbox(
            "Confidential", "CONFIDENTIAL", 61.02, 80.34, size=9.67,
            bold=True, dy=0.95, z=10))
        shapes.append(_textbox(
            "PaperId", "CS/FEB 2026/STA416", 425.86, 80.34, size=9.67,
            bold=True, dy=0.95, z=10))
    else:
        shapes.append(_textbox(
            "Confidential", "CONFIDENTIAL", 72.84, 80.22, size=9.68,
            dy=0.72, z=10))
        shapes.append(_textbox(
            "PaperId", "CS/FEB 2026/STA416", 417.94, 80.22, size=9.68,
            dy=0.72, z=10))
    if scheme:
        shapes.append(_rect("RuleTitle1", 177.90, 130.50, 236.90, 1.44,
                            "34342F", z=2))
        shapes.append(_rect("RuleTitle2", 177.20, 174.23, 237.60, 1.44,
                            "34342F", z=2))
        shapes.append(_textbox(
            "Title1", "UNIVERSITI TEKNOLOGI MARA", 0, 149.24, size=11.79,
            align="center", axis=296.30, z=10))
        shapes.append(_textbox(
            "Title2", "MARKING SCHEME", 0, 165.08, size=11.79,
            align="center", axis=296.05, z=10))
        box_left, box_top = 68.25, 189.30
        row_tops = (34.64, 55.10, 75.50, 95.96)
        label_width, colon_width = 106.52, 24.54
    else:
        shapes.append(_rect("RuleTitle1", 177.90, 130.27, 236.90, 1.44,
                            "34342F", z=2))
        shapes.append(_rect("RuleTitle2", 177.20, 173.94, 237.60, 1.44,
                            "34342F", z=2))
        shapes.append(_textbox(
            "Title1", "UNIVERSITI TEKNOLOGI MARA", 0, 149.12, size=11.79,
            align="center", axis=297.10, z=10))
        shapes.append(_textbox(
            "Title2", "FINAL EXAMINATION", 0, 164.96, size=11.79,
            align="center", axis=296.65, z=10))
        box_left, box_top = 66.95, 189.21
        row_tops = (33.99, 56.02, 77.81, 99.19)
        label_width, colon_width = 131.06, 0.0
    shapes.append(_rect("BoxTop", box_left, box_top + 0.72, 455.75, 2.16,
                        "2B2B2B", z=2))
    shapes.append(_rect("BoxLeft", box_left + 0.54, box_top + 0.35, 2.52,
                        125.65, "232323", z=2))
    shapes.append(_rect("BoxRight", box_left + 452.87, box_top, 2.16,
                        126.70, "282828", z=2))
    shapes.append(_rect("BoxBottom", box_left, box_top + 123.12, 455.75,
                        2.16, "1F1F1F", z=2))
    rows = (
        ("COURSE", "APPLIED PROBABILITY AND STATISTICS"),
        ("COURSE CODE", "STA416"),
        ("EXAMINATION", "FEBRUARY 2026"),
        ("TIME", "2 HOURS"),
    )
    for index, ((label, value), row_top) in enumerate(zip(rows, row_tops)):
        y_base = box_top + row_top
        shapes.append(_textbox(
            f"MetaLabel{index}", label, box_left + 15.43, y_base,
            size=11.52, color="2D2F2F", width=label_width + 20, z=10))
        if scheme:
            shapes.append(_textbox(
                f"MetaColon{index}", ":", box_left + 15.45 + label_width,
                y_base, size=11.52, color="2D2F2F", width=colon_width,
                z=10))
        value_x = box_left + 15.43 + label_width + (
            colon_width if scheme else 0.0)
        shapes.append(_textbox(
            f"MetaValue{index}", value, value_x, y_base, size=11.52,
            width=300, z=10))
    if scheme:
        shapes.append(_textbox(
            "NotesTitle", "MARKING SCHEME NOTES", 71.28, 346.78,
            size=9.68, color="2D2F2F", z=10))
        shapes.append(_textbox(
            "NoteNo1", "1.", 71.28, 369.38, size=9.50, color="2D2F2F",
            dy=0.55, z=10))
        shapes.append(_textbox(
            "NoteText1",
            "This marking scheme accompanies the STA416 recycled mock papers "
            "(four questions, Q1-Q4).\nAnswers are model_unofficial; no "
            "official STA416 marking scheme was supplied.",
            99.36, 369.38, size=9.68, dy=-0.22, line_height=11.75,
            width=475, z=10))
        shapes.append(_textbox(
            "NoteNo2", "2.", 70.56, 403.96, size=9.50, color="2D2F2F",
            dy=0.80, z=10))
        shapes.append(_textbox(
            "NoteText2",
            "Each answer is generated from the approved past-paper question "
            "and carries its source paper and\npage.",
            99.36, 403.96, size=9.68, color="444644", dy=0.60,
            line_height=10.92, width=475, z=10))
        shapes.append(_textbox(
            "NoteNo3", "3.", 70.56, 449.50, size=9.50, color="2D2F2F", z=10))
        shapes.append(_textbox(
            "NoteText3",
            "Each seed has four recycled questions; marks are printed from "
            "the source questions\n(Q1 15, Q2 13, Q3 16, Q4 16; total 60 "
            "marks).",
            100.08, 449.50, size=9.68, color="2D2F2F", dy=0.65,
            line_height=11.16, width=475, z=10))
        shapes.append(_textbox(
            "NoteNo4", "4.", 70.20, 483.94, size=9.50, color="2D2F2F", z=10))
        shapes.append(_textbox(
            "NoteText4",
            "All 90 approved bank questions have model_unofficial answers.",
            102.32, 483.94, size=9.68, color="2D2F2F", dy=0.32,
            width=475, z=10))
        shapes.append(_textbox(
            "Note4Sub",
            "Questions and answers are for local study use only.",
            110.18, 495.82, size=10.13, color="2D2F2F", dy=0.55,
            width=460, z=10))
        shapes.append(_textbox(
            "NoteNo5", "5.", 70.56, 518.86, size=9.50, color="2D2F2F", z=10))
        shapes.append(_textbox(
            "NoteText5",
            "Questions are recycled from the approved STA416 past papers "
            "(2013-2026).",
            99.36, 518.86, size=9.94, color="2D2F2F", dy=0.36,
            width=475, z=10))
        shapes.append(_rect("FootRule1", 69.90, 666.50, 450.75, 1.44,
                            "2F2F2F", z=2))
        shapes.append(_rect("FootRule2", 69.25, 688.85, 451.45, 1.44,
                            "2F2F2F", z=2))
        shapes.append(_textbox(
            "ForMarkers", "FOR MARKERS' USE ONLY", 0, 682.20, size=9.68,
            align="center", axis=295.14, z=10))
        shapes.append(_textbox(
            "PrintedPages",
            f"This marking scheme consists of {SCHEME_PAGE_COUNT} printed "
            "pages", 0, 701.52, font="Calibri", size=10.98, color="000000",
            align="center", axis=295.11, z=10))
    else:
        shapes.append(_textbox(
            "InstructionsTitle", "INSTRUCTIONS TO CANDIDATES", 71.28,
            347.38, size=9.68, z=10))
        shapes.append(_textbox(
            "NoteNo1", "1.", 71.28, 369.98, size=9.50, color="2D2F2F",
            dy=0.45, z=10))
        shapes.append(_textbox(
            "NoteText1",
            "This question paper consists of four (4) questions.",
            99.78, 369.98, size=9.68, dy=0.45, width=475, z=10))
        shapes.append(_textbox(
            "NoteNo2", "2.", 70.56, 393.04, size=9.50, color="2D2F2F", z=10))
        shapes.append(_textbox(
            "NoteText2",
            "Answer ALL questions in the Answer Booklet. Start each answer "
            "on a new page.",
            99.36, 393.04, size=9.68, color="444644", dy=0.80,
            width=475, z=10))
        shapes.append(_textbox(
            "NoteNo3", "3.", 70.56, 427.66, size=9.50, color="2D2F2F",
            dy=0.30, z=10))
        shapes.append(_textbox(
            "NoteText3",
            "Do not bring any material into the examination room unless "
            "permission is given by the\ninvigilator.",
            100.08, 427.66, size=9.68, dy=0.90, line_height=11.16,
            width=475, z=10))
        shapes.append(_textbox(
            "NoteNo4", "4.", 70.20, 462.16, size=9.50, color="2D2F2F",
            dy=0.30, z=10))
        shapes.append(_textbox(
            "NoteText4",
            "Please check to make sure that this examination pack consists "
            "of:", 102.32, 462.16, size=9.68, dy=0.90, width=475, z=10))
        shapes.append(_textbox(
            "SubNo1", "i)", 112.34, 484.66, size=9.50, dy=0.30, z=10))
        shapes.append(_textbox(
            "SubText1", "the Question Paper", 144.74, 484.66, size=9.68,
            dy=0.90, width=400, z=10))
        shapes.append(_textbox(
            "SubNo2", "ii)", 110.18, 496.48, size=9.50, color="2D2F2F",
            dy=0.30, z=10))
        shapes.append(_textbox(
            "SubText2", "a two-page Appendix 1",
            144.74, 496.48, size=9.94, width=400, z=10))
        shapes.append(_textbox(
            "SubNo3", "iii)", 109.10, 508.30, size=9.50, color="2D2F2F",
            dy=0.30, z=10))
        shapes.append(_textbox(
            "SubText3", "an Answer Booklet - provided by the Faculty",
            144.74, 508.30, size=9.68, dy=0.90, width=420, z=10))
        shapes.append(_textbox(
            "SubNo4", "iv)", 110.18, 520.12, size=9.50, color="2D2F2F",
            dy=0.30, z=10))
        shapes.append(_textbox(
            "SubText4", "a Statistical Table - provided by the Faculty",
            144.74, 520.12, size=9.68, dy=0.90, width=420, z=10))
        shapes.append(_textbox(
            "NoteNo5", "5.", 70.56, 545.20, size=9.50, color="2D2F2F",
            dy=0.55, z=10))
        shapes.append(_textbox(
            "NoteText5", "Answer ALL questions in English.", 99.36,
            545.20, size=9.94, color="2D2F2F", dy=0.30, width=420, z=10))
        shapes.append(_rect("FootRule1", 69.90, 667.37, 450.75, 1.44,
                            "2F2F2F", z=2))
        shapes.append(_rect("FootRule2", 69.25, 689.72, 451.45, 1.44,
                            "2F2F2F", z=2))
        shapes.append(_textbox(
            "DoNotTurn", "DO NOT TURN THIS PAGE UNTIL YOU ARE TOLD TO DO SO",
            0, 682.86, size=9.68, align="center", axis=295.40, z=10))
        shapes.append(_textbox(
            "PrintedPages",
            f"This examination paper consists of {PAPER_PAGE_COUNT} printed "
            "pages", 0, 702.18, font="Calibri", size=10.98, color="000000",
            align="center", axis=295.14, z=10))


def _build_document(kind: str) -> docx.Document:
    document = _base_document()
    section = document.sections[0]
    if kind == "scheme":
        section.left_margin = Pt(64.0)
        section.right_margin = Pt(66.0)
        section.top_margin = Pt(84.0)
        section.bottom_margin = Pt(81.0)
        section.header_distance = Pt(70.0)
        section.footer_distance = Pt(70.0)
    rid = _add_crest_picture(document)
    shapes: list[str] = []
    if kind == "scheme":
        shapes.append(_crest_shape(rid, 267.80, 72.10, 43.60, 52.20))
    else:
        shapes.append(_crest_shape(rid, 276.87, 72.01, 43.55, 52.19))
    _common_shapes(shapes, kind=kind)
    _add_cover_shapes(document, shapes)
    if kind == "scheme":
        section.different_first_page_header_footer = True
        _configure_footer(section.footer, left_margin=64.0,
                          right_margin=66.0, copyright_x=69.90)
        first_footer = section.first_page_footer
        first_footer.is_linked_to_previous = False
        _configure_footer(first_footer, left_margin=64.0,
                          right_margin=66.0, copyright_x=69.90)
        _configure_header(section.header)
        first_header = section.first_page_header
        first_header.is_linked_to_previous = False
        for paragraph in list(first_header.paragraphs):
            paragraph._p.getparent().remove(paragraph._p)
        first_header.add_paragraph()
    else:
        _configure_footer(section.footer, left_margin=61.0,
                          right_margin=65.0, copyright_x=69.90)
    return document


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
        "source": str(PAPER_HTML),
        "target": str(PAPER_TARGET),
        "course_title": "APPLIED PROBABILITY AND STATISTICS",
        "page_count": PAPER_PAGE_COUNT,
    }
    if not apply:
        result["would_write"] = True
        return result
    PAPER_TARGET.parent.mkdir(parents=True, exist_ok=True)
    document = _build_document("paper")
    document.save(str(PAPER_TARGET))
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
        "source": str(SCHEME_HTML),
        "target": str(SCHEME_TARGET),
        "course_title": "APPLIED PROBABILITY AND STATISTICS",
        "page_count": SCHEME_PAGE_COUNT,
    }
    if not apply:
        result["would_write"] = True
        return result
    SCHEME_TARGET.parent.mkdir(parents=True, exist_ok=True)
    document = _build_document("scheme")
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
