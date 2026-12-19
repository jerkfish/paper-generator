"""Render ICT502 ERD answers as Mermaid diagrams.

The scheme answers keep the full entity/attribute text.  This module adds a
clear relationship diagram for every ERD question used in seeds 1-3: entity
names, relationship names and crow's-foot cardinality/modality.  Attributes
and keys remain in the scheme answer text.

Mermaid is installed locally under ``~/.cache/ict502_mermaid`` (override with
``ICT502_MERMAID_DIR``); install it once with ``bun add mermaid@11`` there.

Run:
    uv run python -m src.subjects.ict502.diagrams
"""
from __future__ import annotations

import functools
import http.server
import json
import os
import socketserver
import threading
from pathlib import Path

from PIL import Image, ImageChops

from src import config

TRACKING = config.TRACKING_DIR / "ict502"
OUT = TRACKING / "diagrams"
RENDER_ROOT = Path(os.environ.get(
    "ICT502_MERMAID_DIR",
    str(Path.home() / ".cache" / "ict502_mermaid")))
MERMAID = RENDER_ROOT / "node_modules" / "mermaid" / "dist" / \
    "mermaid.esm.min.mjs"

DIAGRAMS: dict[str, dict] = {
    "ICT502-2025-JUL-Q4-a": {
        "question_id": "ICT502-2025-JUL-Q4",
        "part": "a",
        "title": "SIMS ERD",
        "caption": ("ERD for the Student Internship Management System "
                    "(attributes and keys are listed in the answer above)."),
        "attributes": [
            ("INDUSTRY", "IndustryID PK, IndustryName"),
            ("COMPANY", "CompanyID PK, CompanyName, Address, IndustryID FK"),
            ("MEDICAL_COMPANY", "CompanyID PK/FK, LicenseNo, RegulatoryBody"),
            ("CONTACT_PERSON", "ContactID PK, ContactName, Phone, Email, CompanyID FK"),
            ("STUDENT", "StudentID PK, StudentName, Email, Programme, Year"),
            ("INTERNSHIP", "InternshipID PK, StartDate, EndDate, Duration, Status, StudentID FK, CompanyID FK, ContactID FK, LecturerID FK"),
            ("LECTURER", "LecturerID PK, LecturerName, Email, Department"),
            ("BACKUP", "LecturerID PK/FK, BackupLecturerID PK/FK"),
        ],
        "mmd": """erDiagram
  INDUSTRY ||--o{ COMPANY : "1..1 has 0..N"
  COMPANY ||--o{ CONTACT_PERSON : "1..1 has 0..N"
  COMPANY ||--o{ INTERNSHIP : "1..1 hosts 0..N"
  STUDENT ||--|{ INTERNSHIP : "1..1 has 1..N"
  CONTACT_PERSON ||--o{ INTERNSHIP : "1..1 supervises 0..N"
  LECTURER ||--o{ INTERNSHIP : "1..1 monitors 0..N"
  LECTURER ||--|| BACKUP : "1..1 has one backup"
  LECTURER ||--o{ BACKUP : "0..N is backup for"
  COMPANY ||--o| MEDICAL_COMPANY : "ISA optional"
""",
    },
    "ICT502-2026-FEB-Q1-a": {
        "question_id": "ICT502-2026-FEB-Q1",
        "part": "a",
        "title": "Jasin Medical Centre ERD",
        "caption": ("ERD for the Jasin Medical Centre (attributes and keys are "
                    "listed in the answer above)."),
        "attributes": [
            ("PATIENT", "PatientID PK, Name, DOB, Gender, BloodGroup, ContactNo"),
            ("ADMISSION", "AdmissionID PK, AdmissionDate, DischargeDate, PatientID FK, WardID FK, BedID FK, DoctorID FK"),
            ("WARD", "WardID PK, WardName, Capacity"),
            ("ICU_WARD", "WardID PK/FK, EquipmentDescription, VentilatorCount, ICULevel"),
            ("BED", "BedID PK, WardID FK, BedNo (unique within ward)"),
            ("DOCTOR", "DoctorID PK, Name, Specialization, DoctorRank"),
            ("TREATMENT_SESSION", "SessionID PK, SessionDate, Notes, AdmissionID FK, DoctorID FK"),
            ("SUPERVISION", "SupervisionID PK, JuniorDoctorID FK, SeniorDoctorID FK, StartDate, EndDate, Notes"),
        ],
        "mmd": """erDiagram
  PATIENT ||--o{ ADMISSION : "1..1 has 0..N"
  WARD ||--o{ ADMISSION : "1..1 receives 0..N"
  WARD ||--o{ BED : "1..1 contains 1..N"
  BED ||--o| ADMISSION : "0..1 occupied by 1..1"
  ADMISSION ||--|{ TREATMENT_SESSION : "1..1 has 1..N"
  DOCTOR ||--o{ ADMISSION : "1..1 primary for 0..N"
  DOCTOR ||--o{ TREATMENT_SESSION : "1..1 attends 0..N"
  DOCTOR ||--o{ SUPERVISION : "senior supervises 0..N"
  DOCTOR ||--|{ SUPERVISION : "junior guided by 1..N"
  WARD ||--o| ICU_WARD : "ISA optional"
""",
    },
    "ICT502-2018-DEC-Q4-c": {
        "question_id": "ICT502-2018-DEC-Q4",
        "part": "c",
        "title": "Intervention Photography ERD",
        "caption": ("ERD for Intervention Photography (attributes and keys are "
                    "listed in the answer above)."),
        "attributes": [
            ("CUSTOMER", "CustomerID PK, FullName, Email, Phone"),
            ("EVENT", "EventID PK, EventName, EventDate, Venue, EventType"),
            ("BIRTHDAY", "EventID PK/FK, Theme, AgeGroup"),
            ("CONVOCATION", "EventID PK/FK, University, Degree, GraduationYear"),
            ("BOOKING", "BookingID PK, BookingDate, Status, CustomerID FK, EventID FK, StaffID FK, PhotographerStaffID FK"),
            ("STAFF", "StaffID PK, StaffName, Role, Phone"),
            ("PHOTOGRAPHER", "StaffID PK/FK, Specialization"),
        ],
        "mmd": """erDiagram
  CUSTOMER ||--o{ BOOKING : "1..1 places 0..N"
  EVENT ||--o{ BOOKING : "1..1 booked in 0..N"
  STAFF ||--o{ BOOKING : "1..1 records 0..N"
  PHOTOGRAPHER ||--o{ BOOKING : "1..1 assigned 0..N"
  EVENT ||--o| BIRTHDAY : "ISA"
  EVENT ||--o| CONVOCATION : "ISA"
  STAFF ||--o| PHOTOGRAPHER : "ISA (staff photographer)"
""",
    },
}

HTML = """<!doctype html>
<html><head><meta charset="utf-8">
<style>
body {{ margin: 20px; background: #ffffff; font-family: Arial, sans-serif; }}
.mermaid {{ font-size: 24px; }}
</style>
<script type="module">
import mermaid from './node_modules/mermaid/dist/mermaid.esm.min.mjs';
mermaid.initialize({{
  startOnLoad: true,
  theme: 'base',
  themeVariables: {{
    fontFamily: 'Arial, Helvetica, sans-serif',
    fontSize: '24px',
    primaryColor: '#EAF2FB',
    primaryBorderColor: '#1F4E79',
    primaryTextColor: '#102A43',
    secondaryColor: '#FFF4D6',
    tertiaryColor: '#E8F5E9',
    lineColor: '#1F4E79'
  }},
  er: {{
    diagramPadding: 24,
    minEntityWidth: 130,
    minEntityHeight: 46,
    entityPadding: 12,
    useMaxWidth: false
  }}
}});
</script></head><body>
<pre class="mermaid">
{mmd}
</pre></body></html>
"""


def _trim(path: Path, padding: int = 20) -> None:
    with Image.open(path) as source:
        image = source.convert("RGB")
    background = Image.new("RGB", image.size, image.getpixel((0, 0)))
    box = ImageChops.difference(image, background).getbbox()
    if not box:
        return
    crop = image.crop(box)
    canvas = Image.new("RGB", (crop.width + 2 * padding,
                              crop.height + 2 * padding), "white")
    canvas.paste(crop, (padding, padding))
    canvas.save(path, "PNG")


class _Handler(http.server.SimpleHTTPRequestHandler):
    extensions_map = {
        **http.server.SimpleHTTPRequestHandler.extensions_map,
        ".mjs": "application/javascript",
        ".js": "application/javascript",
    }


def render_sources(sources: dict[str, str], out_dir: Path) -> dict[str, Path]:
    """Render arbitrary Mermaid sources to ``out_dir``.

    ``sources`` maps a safe key to Mermaid source.  Cached PNGs are reused
    when the matching ``.mmd`` file is unchanged, so a scheme rebuild only
    pays for diagrams that actually changed.
    """
    out_dir.mkdir(parents=True, exist_ok=True)
    RENDER_ROOT.mkdir(parents=True, exist_ok=True)
    pending: dict[str, str] = {}
    written: dict[str, Path] = {}
    for key, source in sources.items():
        text = source.strip() + "\n"
        mmd_path = out_dir / f"{key}.mmd"
        png_path = out_dir / f"{key}.png"
        previous = (mmd_path.read_text(encoding="utf-8")
                    if mmd_path.is_file() else None)
        mmd_path.write_text(text, encoding="utf-8")
        written[key] = png_path
        if not (png_path.is_file() and previous == text):
            pending[key] = text
    if not pending:
        return written

    if not MERMAID.is_file():
        raise SystemExit(
            f"Mermaid is missing at {MERMAID}; run `bun add mermaid@11` in "
            f"{RENDER_ROOT}")
    from playwright.sync_api import sync_playwright

    handler = functools.partial(_Handler, directory=str(RENDER_ROOT))
    httpd = socketserver.TCPServer(("127.0.0.1", 0), handler)
    port = httpd.server_address[1]
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    try:
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(headless=True)
            page = browser.new_page(viewport={"width": 1700, "height": 1100},
                                    device_scale_factor=2)
            for key, source in pending.items():
                html_path = RENDER_ROOT / f"{key}.html"
                html_path.write_text(HTML.format(mmd=source),
                                     encoding="utf-8")
                page.goto(f"http://127.0.0.1:{port}/{key}.html")
                page.wait_for_timeout(700)
                body_text = page.inner_text("body")
                if "Syntax error in text" in body_text:
                    raise RuntimeError(
                        f"{key}: Mermaid syntax error: {body_text[:400]}")
                element = page.query_selector("svg")
                if element is None:
                    raise RuntimeError(f"{key}: Mermaid produced no SVG")
                target = out_dir / f"{key}.png"
                element.screenshot(path=str(target))
                _trim(target)
            browser.close()
    finally:
        httpd.shutdown()
    return written


def render() -> dict:
    if not MERMAID.is_file():
        raise SystemExit(
            f"Mermaid is missing at {MERMAID}; run `bun add mermaid@11` in "
            f"{RENDER_ROOT}")
    OUT.mkdir(parents=True, exist_ok=True)
    RENDER_ROOT.mkdir(parents=True, exist_ok=True)
    from playwright.sync_api import sync_playwright

    handler = functools.partial(_Handler, directory=str(RENDER_ROOT))
    httpd = socketserver.TCPServer(("127.0.0.1", 0), handler)
    port = httpd.server_address[1]
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    written = []
    try:
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(headless=True)
            page = browser.new_page(viewport={"width": 1700, "height": 1100},
                                    device_scale_factor=2)
            for key, spec in DIAGRAMS.items():
                mmd = spec["mmd"].strip()
                (OUT / f"{key}.mmd").write_text(mmd + "\n", encoding="utf-8")
                html_path = RENDER_ROOT / f"{key}.html"
                html_path.write_text(HTML.format(mmd=mmd), encoding="utf-8")
                page.goto(f"http://127.0.0.1:{port}/{key}.html")
                page.wait_for_timeout(700)
                element = page.query_selector("svg")
                if element is None:
                    raise RuntimeError(f"{key}: Mermaid produced no SVG")
                target = OUT / f"{key}.png"
                element.screenshot(path=str(target))
                _trim(target)
                with Image.open(target) as image:
                    size = image.size
                written.append({"key": key, "path": str(target),
                                "width": size[0], "height": size[1]})
            browser.close()
    finally:
        httpd.shutdown()
    index = {
        "schema_version": 1,
        "subject": "ICT502",
        "renderer": "mermaid@11.17.2",
        "by_question": {},
    }
    for key, spec in DIAGRAMS.items():
        index["by_question"].setdefault(
            spec["question_id"], []).append({
                "part": spec["part"],
                "title": spec["title"],
                "caption": spec["caption"],
                "path": str(OUT / f"{key}.png"),
                "source": str(OUT / f"{key}.mmd"),
                "attributes": spec.get("attributes") or [],
            })
    (OUT / "index.json").write_text(
        json.dumps(index, indent=2) + "\n", encoding="utf-8")
    return {"written": written, "index": str(OUT / "index.json")}


def main() -> None:
    print(json.dumps(render(), indent=2))


if __name__ == "__main__":
    main()
