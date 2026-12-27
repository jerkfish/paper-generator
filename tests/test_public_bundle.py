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
    assert 'id="elective-select"' in html
    assert 'data-code="CSC562" data-elective="true"' in html
    assert html.count('class="elective-label"') == 10
    index = json.loads((tmp_path / "subjects.json").read_text(
        encoding="utf-8"))
    rows = {row["code"]: row for row in index["subjects"]}
    assert rows["HBU131"]["status"] == "not_available"
    assert rows["HBU131"]["elective"] is True
    assert rows["CSC562"]["status"] == "not_available"
    assert rows["STA404"]["status"] == "not_available"
    assert rows["TMC401"]["elective"] is True
    assert rows["TMC451"]["elective"] is True
    assert rows["TMC501"]["elective"] is True
    assert "elective" not in rows["CSC402"]
    assert rows["CSC402"]["status"] == "available"
    assert not (tmp_path / "subjects" / "CSC402" / "subject.json").exists()


def test_targeted_subject_manifest_update_keeps_scope(tmp_path):
    from scripts import build_public_bundle as bundle

    bundle._render_pages(tmp_path, {})
    bundle._write_manifests(tmp_path, {}, only={"HBU131", "CSC562"})
    for code in ("HBU131", "CSC562"):
        data = json.loads((tmp_path / "subjects" / code / "subject.json")
                          .read_text(encoding="utf-8"))
        assert data["status"] == "not_available"
        assert data["elective"] is True
    assert not (tmp_path / "subjects" / "CSC402" / "subject.json").exists()
