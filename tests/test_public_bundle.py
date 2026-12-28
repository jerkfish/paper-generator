"""Public bundle subject filtering and paper-count text."""
from __future__ import annotations

import json

from src.subjects.registry import Subject


def test_mat133_library_is_twenty_seeds():
    from src.subjects.mat133.plugin import library_seeds

    assert library_seeds() == list(range(1, 21))


def test_public_subjects_excludes_unpublished(monkeypatch):
    from scripts import build_public_bundle as bundle

    published = Subject(
        code="PUB", title="Published", status="available",
        permissions={"publication": {"allowed": True}})
    unpublished = Subject(
        code="PRIV", title="Private", status="available",
        permissions={"publication": {"allowed": False}})
    stub = Subject(code="STUB", title="Stub", status="coming_soon")
    monkeypatch.setattr(bundle, "load_subjects", lambda: {
        "PUB": published, "PRIV": unpublished, "STUB": stub})

    assert [s.code for s in bundle._public_subjects()] == ["PUB", "STUB"]


def test_bundle_count_reads_existing_manifest(tmp_path):
    from scripts import build_public_bundle as bundle

    manifest = tmp_path / "library" / "MAT133" / "manifest.json"
    manifest.parent.mkdir(parents=True)
    manifest.write_text(json.dumps({"count": 20}), encoding="utf-8")

    assert bundle._bundle_count(tmp_path, "MAT133", 0) == 20
    assert bundle._bundle_count(tmp_path, "MAT133", 7) == 7
    assert bundle._bundle_count(tmp_path, "CSC662", 0) == 0


def test_shared_public_pages_include_electives_and_availability(tmp_path):
    from scripts import build_public_bundle as bundle

    bundle._render_pages(tmp_path, {})
    bundle._write_manifests(tmp_path, {}, only=set())
    html = (tmp_path / "index.html").read_text(encoding="utf-8")
    assert 'id="subjects-table"' in html
    assert 'data-sort="code"' in html
    assert 'data-sort="papers" data-type="number"' in html
    assert 'data-sort="status" data-type="boolean"' in html
    assert 'class="nav-dropdown"' in html
    assert "Available subjects (14)" in html
    assert '<select id="course-select" class="course-select"' in html
    assert '<option value="CS230" selected>CS230</option>' in html
    assert '<option value="CS110">CS110</option>' in html
    assert 'data-courses="CS230"' in html
    assert 'data-courses="CS110"' in html
    assert 'data-courses="CS110 CS230"' in html
    assert 'function filterSubjects(course)' in html
    assert 'id="elective-select"' not in html
    assert "elective-dropdown" not in html
    assert "elective-toggle" not in html
    assert 'id="subject-CSC562"' in html
    assert 'data-category="elective"' in html
    assert 'data-category="language mandarin"' in html
    assert "Elective &middot; Mandarin" in html
    assert "Elective &middot; Arabic" in html
    assert html.count('class="elective-label') == 42
    import re as _re
    row_codes = _re.findall(r'<tr id="subject-([A-Z0-9]+)"', html)
    expected_language_rows = [
        f"{prefix}{suffix}"
        for prefix in ("TAC", "TFC", "TGC", "TIC", "TJC", "TKC", "TMC")
        for suffix in ("401", "451", "501")
    ]
    assert row_codes[-21:] == expected_language_rows
    index = json.loads((tmp_path / "subjects.json").read_text(
        encoding="utf-8"))
    rows = {row["code"]: row for row in index["subjects"]}
    assert len(rows) == 98
    assert rows["HBU131"]["status"] == "not_available"
    assert rows["HBU131"]["elective"] is True
    assert rows["HBU131"]["elective_group"] == "other"
    assert rows["HBU131"]["course_codes"] == ["CS110", "CS230"]
    assert rows["HBU131"]["code_aliases"] == ["HB0131"]
    assert rows["MAT133"]["status"] == "available"
    assert rows["MAT133"]["course_codes"] == ["CS110", "CS230"]
    assert rows["CSC116"]["status"] == "coming_soon"
    assert rows["CSC116"]["course_codes"] == ["CS110"]
    assert rows["CSC116"]["code_aliases"] == ["CSC118"]
    for code in ("CSC116", "CSC126", "MAT210", "CTU101", "ELC121",
                 "CSC186", "CSC159", "MAT183", "CTU152", "ELC151",
                 "CSC248", "CSC204", "ICT200", "STA116", "CTU211",
                 "ELC231", "ITT300", "CSC264", "ISP250", "ENT300",
                 "MGT162", "ITT270"):
        assert rows[code]["status"] == "coming_soon"
        assert rows[code]["course_codes"] == ["CS110"]
    for code in ("ACC117", "CSC253", "CSC305", "ITT320", "CSC301"):
        assert rows[code]["status"] == "not_available"
    assert rows["CSC301"]["elective"] is True
    assert "code_aliases" not in rows["CSC301"]
    assert rows["ACC117"]["elective"] is True
    assert rows["CSC253"]["elective"] is True
    assert rows["CSC305"]["elective"] is True
    assert rows["ITT320"]["elective"] is True
    assert rows["CSC253"]["title"] == "Interactive Multimedia"
    assert "elective_language" not in rows["HBU131"]
    assert rows["CSC562"]["status"] == "not_available"
    assert rows["CSC562"]["elective_group"] == "other"
    assert rows["STA404"]["status"] == "not_available"
    assert rows["TMC401"]["elective"] is True
    assert rows["TMC401"]["elective_group"] == "language"
    assert rows["TMC401"]["elective_language"] == "Mandarin"
    assert rows["TMC451"]["elective"] is True
    assert rows["TMC451"]["elective_group"] == "language"
    assert rows["TMC451"]["elective_language"] == "Mandarin"
    assert rows["TMC501"]["elective"] is True
    assert rows["TMC501"]["elective_group"] == "language"
    assert rows["TMC501"]["elective_language"] == "Mandarin"
    for code in ("CSC557", "CSC566", "CSC574", "CSC585", "CSC658",
                 "CSC669", "DSC651", "ISP565", "ISP610"):
        assert rows[code]["status"] == "not_available"
        assert rows[code]["elective"] is True
        assert rows[code]["elective_group"] == "other"
    for code, language in (("TAC401", "Arabic"), ("TFC401", "French"),
                           ("TGC401", "German"), ("TIC401", "Italian"),
                           ("TJC401", "Japanese"), ("TKC401", "Korean"),
                           ("TAC451", "Arabic"), ("TFC451", "French"),
                           ("TGC451", "German"), ("TIC451", "Italian"),
                           ("TJC451", "Japanese"), ("TKC451", "Korean"),
                           ("TAC501", "Arabic"), ("TFC501", "French"),
                           ("TGC501", "German"), ("TIC501", "Italian"),
                           ("TJC501", "Japanese"), ("TKC501", "Korean")):
        assert rows[code]["status"] == "not_available"
        assert rows[code]["elective"] is True
        assert rows[code]["elective_group"] == "language"
        assert rows[code]["elective_language"] == language
        assert rows[code]["course_codes"] == ["CS230"]
    assert "elective" not in rows["CSC402"]
    assert "elective_group" not in rows["CSC402"]
    assert "elective_language" not in rows["CSC402"]
    assert rows["CSC402"]["course_codes"] == ["CS230"]
    assert rows["CSC402"]["status"] == "available"
    assert not (tmp_path / "subjects" / "CSC402" / "subject.json").exists()


def test_targeted_subject_manifest_update_keeps_scope(tmp_path):
    from scripts import build_public_bundle as bundle

    bundle._render_pages(tmp_path, {})
    bundle._write_manifests(tmp_path, {}, only={"HBU131", "TMC401"})
    for code in ("HBU131", "TMC401"):
        data = json.loads((tmp_path / "subjects" / code / "subject.json")
                          .read_text(encoding="utf-8"))
        assert data["status"] == "not_available"
        assert data["elective"] is True
    language = json.loads((tmp_path / "subjects" / "TMC401" / "subject.json")
                          .read_text(encoding="utf-8"))
    other = json.loads((tmp_path / "subjects" / "HBU131" / "subject.json")
                       .read_text(encoding="utf-8"))
    assert language["elective_group"] == "language"
    assert language["elective_language"] == "Mandarin"
    assert language["course_codes"] == ["CS230"]
    assert other["elective_group"] == "other"
    assert other["course_codes"] == ["CS110", "CS230"]
    assert other["code_aliases"] == ["HB0131"]
    assert "elective_language" not in other
    assert not (tmp_path / "subjects" / "CSC402" / "subject.json").exists()
