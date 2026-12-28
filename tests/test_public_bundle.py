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
    assert "<th>Category</th>" in html
    assert 'id="elective-select"' not in html
    assert 'id="subject-CSC562"' in html
    assert 'data-code="CSC562" data-elective="true"' in html
    assert 'id="elective-menu-TMC401"' in html
    assert html.count('class="elective-label elective-toggle"') == 25
    assert html.count('class="elective-dropdown-row"') == 25
    index = json.loads((tmp_path / "subjects.json").read_text(
        encoding="utf-8"))
    rows = {row["code"]: row for row in index["subjects"]}
    assert len(rows) == 59
    assert rows["HBU131"]["status"] == "not_available"
    assert rows["HBU131"]["elective"] is True
    assert rows["HBU131"]["elective_group"] == "other"
    assert rows["CSC562"]["status"] == "not_available"
    assert rows["CSC562"]["elective_group"] == "other"
    assert rows["STA404"]["status"] == "not_available"
    assert rows["TMC401"]["elective"] is True
    assert rows["TMC401"]["elective_group"] == "language"
    assert rows["TMC451"]["elective"] is True
    assert rows["TMC451"]["elective_group"] == "language"
    assert rows["TMC501"]["elective"] is True
    assert rows["TMC501"]["elective_group"] == "language"
    for code in ("CSC557", "CSC566", "CSC574", "CSC585", "CSC658",
                 "CSC669", "DSC651", "ISP565", "ISP610"):
        assert rows[code]["status"] == "not_available"
        assert rows[code]["elective"] is True
        assert rows[code]["elective_group"] == "other"
    for code in ("TAC401", "TFC401", "TGC401", "TIC401", "TJC401",
                 "TKC401"):
        assert rows[code]["status"] == "not_available"
        assert rows[code]["elective"] is True
        assert rows[code]["elective_group"] == "language"
    assert "elective" not in rows["CSC402"]
    assert "elective_group" not in rows["CSC402"]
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
    assert other["elective_group"] == "other"
    assert not (tmp_path / "subjects" / "CSC402" / "subject.json").exists()
