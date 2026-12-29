"""Phase 1: subject registry, download names and subject-scoped pages."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from src.app import jobs, main
from src.app.filenames import (content_disposition, download_filename,
                               utc_year)
from src.subjects.registry import get_subject, load_subjects


def test_registry_discovers_csc402_and_stubs():
    subjects = load_subjects()
    assert list(subjects)[0] == "CSC402"
    assert subjects["CSC402"].available
    assert subjects["CSC662"].available
    assert subjects["CSC662"].enabled_computed_generators
    assert subjects["CSC662"].topic_deck_allowlist
    for code in ("CSC580", "CSC645"):
        assert subjects[code].status == "coming_soon"
        assert subjects[code].available is False
        assert subjects[code].enabled_computed_generators == []
    assert get_subject("csc662").code == "CSC662"
    assert subjects["MAT133"].available
    assert len(subjects["MAT133"].enabled_computed_generators) == 57


def test_registry_order_follows_curriculum():
    subjects = load_subjects()
    codes = list(subjects)
    assert codes[:16] == [
        "CSC402", "CSC413", "CSC429", "ICT450", "MAT406", "CSC404",
        "ICT502", "ITT400", "MAT421", "STA416", "CSC435", "CSC510",
        "CSC520", "CSC583", "CSC662", "MAT133"]
    expected_stubs = [
        "CTU552", "HBU111",
        "CTU554", "HBU121",
        "HBU131", "LCC401", "MAT423", "TMC401", "CSC508", "CSC569",
        "CSC575", "CSC577", "CSC584", "LCC500", "TMC451", "CSC580",
        "CSC645", "CSC649", "CSP600", "ENT600", "STA404", "TMC501",
        "CSC562", "CSC683", "CSP650", "EET699", "ICT652", "CST688",
        "CSC557", "CSC566", "CSC574", "CSC585", "CSC658", "CSC669",
        "DSC651", "ISP565", "ISP610",
        "TAC401", "TFC401", "TGC401", "TIC401", "TJC401", "TKC401",
        "CSC116", "CSC126", "MAT210", "CTU101", "ELC121", "CSC186",
        "CSC159", "MAT183", "ACC117", "CTU152", "ELC151", "CSC248",
        "CSC204", "ICT200", "CSC253", "STA116", "CTU211", "ELC231",
        "ITT300", "CSC264", "ISP250", "CSC305", "ITT320", "ENT300",
        "MGT162", "ITT270", "CSC301",
        "TAC451", "TFC451", "TGC451", "TIC451", "TJC451", "TKC451",
        "TAC501", "TFC501", "TGC501", "TIC501", "TJC501", "TKC501",
    ]
    assert codes[16:] == expected_stubs
    assert subjects["ITT400"].available
    assert subjects["MAT421"].available
    assert subjects["STA416"].available
    assert subjects["CSC435"].available
    assert subjects["CSC510"].available
    assert subjects["CSC520"].available
    assert subjects["CSC583"].available
    assert subjects["ICT450"].available
    assert len(subjects) == 98
    assert subjects["CSC580"].title == "Parallel Processing"
    assert subjects["CSC645"].title == "Algorithm Analysis and Design"
    assert subjects["CSC662"].order == 38
    assert subjects["MAT133"].order == 44


def test_public_subject_dict_hides_internal_paths():
    public = get_subject("CSC662").public_dict()
    assert public["code"] == "CSC662"
    assert "template_path" not in public
    assert "deck_map" not in public
    assert "topic_deck_allowlist" not in public


def test_download_names_cover_unusual_seeds():
    assert (download_filename("CSC662", 7, 2026, "pdf")
            == "CSC662 Seed 07 2026.pdf")
    assert (download_filename("CSC662", 12345, 2026, "docx")
            == "CSC662 Seed 12345 2026.docx")
    assert (download_filename("CSC662", 7, 2026, "pdf", scheme=True)
            == "CSC662 Seed 07 2026 - Marking Scheme.pdf")
    assert (download_filename("CSC662", 7, 2026, "pdf", practice_marks=14)
            == "CSC662 Seed 07 2026 (practice 14).pdf")
    assert (download_filename("CSC662", 7, 2026, "docx", scheme=True,
                              practice_marks=0)
            == "CSC662 Seed 07 2026 - Marking Scheme (practice 0).docx")
    with pytest.raises(ValueError):
        download_filename("CSC662", 0, 2026, "pdf")
    with pytest.raises(ValueError):
        download_filename("CSC662", 7, 2026, "exe")


def test_content_disposition_has_ascii_and_rfc5987_forms():
    header = content_disposition(download_filename("CSC662", 7, 2026, "pdf"))
    assert 'filename="CSC662 Seed 07 2026.pdf"' in header
    assert "filename*=UTF-8''CSC662%20Seed%2007%202026.pdf" in header


def test_utc_year_boundary():
    assert utc_year(1767225599) == 2025  # 2025-12-31 23:59:59 UTC
    assert utc_year(1767225600) == 2026  # 2026-01-01 00:00:00 UTC


def test_cache_key_is_subject_specific(monkeypatch, tmp_path):
    monkeypatch.setattr(jobs.config, "WEB_CACHE_DIR", tmp_path / "cache")
    a = jobs.cache_path("realistic", 7, None, subject="CSC662")
    b = jobs.cache_path("realistic", 7, None, subject="CSC580")
    assert a.parent.name == "CSC662"
    assert b.parent.name == "CSC580"
    assert a.name != b.name


def test_health_endpoint():
    from fastapi.testclient import TestClient
    response = TestClient(main.app).get("/health")
    assert response.status_code == 200
    assert response.json()["ok"] is True


def test_gallery_share_proxy_validates_input():
    from fastapi.testclient import TestClient
    client = TestClient(main.app)
    assert client.post("/api/gallery/share",
                       json={"subject": "NOPE", "mode": "realistic",
                             "seed": 1}).status_code == 400
    assert client.post("/api/gallery/share",
                       json={"subject": "CSC662", "mode": "realistic",
                             "seed": 0}).status_code == 400
    assert client.post("/api/gallery/share",
                       json={"subject": "CSC662", "mode": "practice",
                             "seed": 1}).status_code == 400


def test_gallery_share_proxy_forwards_to_public_worker(monkeypatch):
    from fastapi.testclient import TestClient
    captured = {}

    class FakeResponse:
        status_code = 200

        def json(self):
            return {"id": "abc", "gallery_url": "/gallery"}

    class FakeClient:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

        async def post(self, url, json):
            captured["url"] = url
            captured["json"] = json
            return FakeResponse()

    monkeypatch.setattr(main.httpx, "AsyncClient",
                        lambda **kwargs: FakeClient())
    response = TestClient(main.app).post(
        "/api/gallery/share",
        json={"subject": "CSC662", "mode": "realistic", "seed": 7})
    assert response.status_code == 200
    assert captured["url"].endswith("/api/gallery/share")
    assert captured["json"] == {
        "subject": "CSC662", "mode": "realistic", "seed": 7}


def test_local_generate_shortcut_and_nav(monkeypatch, tmp_path):
    from fastapi.testclient import TestClient
    monkeypatch.setattr(jobs.config, "WEB_CACHE_DIR", tmp_path / "cache")
    monkeypatch.setattr(jobs.config, "OUTPUTS_DIR", tmp_path)
    client = TestClient(main.app)
    response = client.get("/generate", follow_redirects=False)
    assert response.status_code == 307
    assert response.headers["location"] == "/csc402/generate"
    html = client.get("/").text
    assert "Available subjects (16)" in html
    assert 'href="/csc402"' in html
    assert 'href="/csc662"' in html
    assert 'href="/mat133"' in html
    assert 'href="/csc662/generate"' not in html
    subject_html = client.get("/csc662").text
    assert 'href="/csc662/generate"' in subject_html
    assert 'href="/csc662/library"' in subject_html


def test_subject_pages_and_coming_soon(monkeypatch, tmp_path):
    from fastapi.testclient import TestClient
    monkeypatch.setattr(jobs.config, "WEB_CACHE_DIR", tmp_path / "cache")
    monkeypatch.setattr(jobs.config, "OUTPUTS_DIR", tmp_path)
    client = TestClient(main.app)
    assert client.get("/").status_code == 200
    assert client.get("/csc662").status_code == 200
    assert client.get("/csc662/library").status_code == 200
    assert client.get("/csc662/generate").status_code == 200
    assert client.get("/mat133").status_code == 200
    assert client.get("/mat133/library").status_code == 200
    assert client.get("/mat133/generate").status_code == 200
    assert client.get("/csc580").status_code == 200
    assert client.get("/csc580/library").status_code == 404
    assert client.get("/missing").status_code == 404


def test_library_download_uses_pretty_name(monkeypatch, tmp_path):
    from fastapi.testclient import TestClient
    monkeypatch.setattr(jobs.config, "WEB_CACHE_DIR", tmp_path / "cache")
    out = jobs.cache_path("practice", 7, 14, subject="CSC662")
    out.mkdir(parents=True)
    paper = out / "paper.pdf"
    paper.write_bytes(b"%PDF-fake")
    (out / "meta.json").write_text(json.dumps({
        "subject": "CSC662", "seed": 7, "mode": "practice",
        "computed_marks": 14, "created": 1767225600, "year": 2026,
        "accepted": 20, "placeholders": 0, "model": "fake",
        "files": {"paper_pdf": str(paper)},
        "summary": {}, "progress": [],
    }), encoding="utf-8")
    client = TestClient(main.app)
    resp = client.get("/csc662/library/7/paper_pdf")
    assert resp.status_code == 200
    header = resp.headers["content-disposition"]
    assert 'filename="CSC662 Seed 07 2026 (practice 14).pdf"' in header
    assert "practice%2014" in header


def test_library_filter_by_computed_topic_and_placeholders():
    items = [
        {"seed": 1, "mode": "realistic", "computed_display": 0,
         "topic_marks": {"attacks/malware": 24}, "topic_mix": "ATK 24",
         "placeholders": 0},
        {"seed": 2, "mode": "realistic", "computed_display": 6,
         "topic_marks": {"classical ciphers": 6}, "topic_mix": "CIP 6",
         "placeholders": 2},
    ]
    assert [i["seed"] for i in jobs.filter_library(items, computed="6")] == [2]
    assert [i["seed"] for i in jobs.filter_library(
        items, topic="attacks/malware")] == [1]
    assert [i["seed"] for i in jobs.filter_library(
        items, placeholders="1+")] == [2]
    assert [i["seed"] for i in jobs.filter_library(items, q="cip")] == [2]


def test_r2_quota_guard_and_incremental_plan(tmp_path):
    from scripts import r2_sync
    bundle = tmp_path / "bundle"
    (bundle / "library").mkdir(parents=True)
    (bundle / "index.html").write_text("home", encoding="utf-8")
    (bundle / "library" / "paper.pdf").write_bytes(b"%PDF")
    files = r2_sync.bundle_files(bundle)
    assert [f["key"] for f in files] == ["index.html", "library/paper.pdf"]
    est = r2_sync.estimate(files)
    assert est == {"objects": 2, "bytes": 8}
    assert r2_sync.quota_errors(est, r2_sync._fresh_ledger()) == []
    too_big = {"objects": r2_sync.MAX_OBJECTS + 1,
               "bytes": r2_sync.MAX_STORAGE_BYTES + 1}
    assert len(r2_sync.quota_errors(too_big, r2_sync._fresh_ledger())) == 2
    over_ledger = {"month": r2_sync._month(),
                   "class_a": r2_sync.MAX_CLASS_A + 1,
                   "class_b": r2_sync.MAX_CLASS_B + 1}
    assert len(r2_sync.quota_errors(est, over_ledger)) == 2
    state = {"objects": {files[0]["key"]: {"sha256": files[0]["sha256"]}}}
    row = r2_sync.plan(files, state, upload=True)
    assert len(row["changed"]) == 1
    assert row["unchanged"] == 1
    assert row["class_a"] == 2  # one LIST + one PUT


def test_job_download_name_and_subject_guard(monkeypatch, tmp_path):
    from fastapi.testclient import TestClient
    from src.app.jobs import Job, manager

    runs = tmp_path / "runs"
    monkeypatch.setattr(jobs.config, "WEB_RUNS_DIR", runs)
    monkeypatch.setattr(jobs.config, "WEB_CACHE_DIR", tmp_path / "cache")
    path = runs / "phase1job" / "paper.pdf"
    path.parent.mkdir(parents=True)
    path.write_bytes(b"%PDF")
    job = Job(id="phase1job", mode="practice", seed=7, computed_marks=14,
              subject="CSC662", year=2026)
    job.files = {"paper_pdf": str(path)}
    manager._jobs[job.id] = job
    try:
        client = TestClient(main.app)
        resp = client.get("/csc662/downloads/phase1job/paper_pdf")
        assert resp.status_code == 200
        assert ('filename="CSC662 Seed 07 2026 (practice 14).pdf"'
                in resp.headers["content-disposition"])
        # A job cannot be downloaded through another subject's route.
        assert client.get(
            "/csc580/downloads/phase1job/paper_pdf").status_code == 404
    finally:
        manager._jobs.pop(job.id, None)


def test_coming_soon_subject_cannot_generate(monkeypatch):
    manager = jobs.JobManager()
    with pytest.raises(ValueError, match="coming soon"):
        manager.create("realistic", 7, None, subject="CSC580")


def test_migration_copies_flat_cache(monkeypatch, tmp_path):
    from scripts.migrate_cache_subjects import migrate
    root = tmp_path / "cache"
    old = root / "oldhash"
    old.mkdir(parents=True)
    paper = old / "paper.pdf"
    paper.write_bytes(b"%PDF")
    (old / "meta.json").write_text(json.dumps({
        "seed": 7, "mode": "realistic", "computed_marks": None,
        "created": 1767225600, "accepted": 1, "placeholders": 0,
        "files": {"paper_pdf": str(paper)}, "summary": {}, "progress": [],
    }), encoding="utf-8")
    monkeypatch.setattr(jobs.config, "WEB_CACHE_DIR", root)
    monkeypatch.setattr(jobs.config, "OUTPUTS_DIR", tmp_path)
    rows = migrate(root)
    assert len(rows) == 1
    new = jobs.cache_path("realistic", 7, None, subject="CSC662")
    meta = json.loads((new / "meta.json").read_text(encoding="utf-8"))
    assert meta["subject"] == "CSC662"
    assert meta["files"]["paper_pdf"] == str(new / "paper.pdf")
    assert (new / "paper.pdf").exists()
    assert old.exists()  # copy, not move


def test_generate_route_renders_cached_job(monkeypatch, tmp_path):
    from fastapi.testclient import TestClient
    monkeypatch.setattr(jobs.config, "WEB_CACHE_DIR", tmp_path / "cache")
    monkeypatch.setattr(jobs.config, "WEB_RUNS_DIR", tmp_path / "runs")
    monkeypatch.setattr(jobs.config, "OUTPUTS_DIR", tmp_path)
    out = jobs.cache_path("realistic", 7, None, subject="CSC662")
    out.mkdir(parents=True)
    paper = out / "paper.pdf"
    paper.write_bytes(b"%PDF")
    (out / "meta.json").write_text(json.dumps({
        "subject": "CSC662", "seed": 7, "mode": "realistic",
        "computed_marks": None, "created": 1767225600, "year": 2026,
        "accepted": 22, "placeholders": 0, "model": "fake",
        "files": {"paper_pdf": str(paper)}, "summary": {}, "progress": [],
    }), encoding="utf-8")
    client = TestClient(main.app)
    resp = client.post("/csc662/generate",
                       data={"mode": "realistic", "seed": "7",
                             "computed_marks": ""})
    assert resp.status_code == 200
    assert "DONE" in resp.text
    assert "CSC662 Seed 07 2026.pdf" in resp.text
    assert "/csc662/downloads/" in resp.text
    assert 'class="xp-progress' in resp.text
    assert "Share this paper to the public gallery" in resp.text
    assert 'class="share-job"' in resp.text


def test_r2_remote_state_detects_missing_and_changed_objects():
    from scripts import r2_sync
    files = [{"key": "a.pdf", "size": 4, "sha256": "abc"},
             {"key": "b.pdf", "size": 4, "sha256": "def"}]
    state = {"objects": {"a.pdf": {"size": 4, "sha256": "abc",
                                   "etag": "e1"},
                         "b.pdf": {"size": 4, "sha256": "def",
                                   "etag": "old"}}}
    remote = {"a.pdf": {"size": 4, "etag": "e1"},
              "b.pdf": {"size": 4, "etag": "new"}}
    changed = r2_sync._changed_after_listing(files, state, remote)
    assert [f["key"] for f in changed] == ["b.pdf"]
    assert [f["key"] for f in r2_sync._changed_after_listing(
        files, state, {})] == ["a.pdf", "b.pdf"]


def test_library_table_is_sortable_and_filterable(monkeypatch, tmp_path):
    from fastapi.testclient import TestClient
    monkeypatch.setattr(jobs.config, "WEB_CACHE_DIR", tmp_path / "cache")
    monkeypatch.setattr(jobs.config, "OUTPUTS_DIR", tmp_path)
    src = tmp_path / "eval_final_deepseek"
    src.mkdir(parents=True)
    (src / "seed_01_theory.json").write_text("{}", encoding="utf-8")
    out = jobs.cache_path("realistic", 1, None, subject="CSC662")
    out.mkdir(parents=True)
    paper = out / "paper.pdf"
    paper.write_bytes(b"%PDF")
    (out / "meta.json").write_text(json.dumps({
        "subject": "CSC662", "seed": 1, "mode": "realistic",
        "computed_marks": None, "created": 1767225600, "year": 2026,
        "accepted": 20, "placeholders": 0, "model": "fake",
        "topic_marks": {"attacks/malware": 24},
        "files": {"paper_pdf": str(paper)}, "summary": {}, "progress": [],
    }), encoding="utf-8")
    client = TestClient(main.app)
    html = client.get("/csc662/library").text
    assert 'id="library-table"' in html
    assert 'id="library-filter"' in html
    assert "/static/library.js" in html
    for key in ("seed", "mode", "computed", "topics", "placeholders",
                "paper", "scheme"):
        assert f'data-sort="{key}"' in html
    assert "aria-sort=\"none\"" in html
    assert 'data-topics=' in html


def test_public_urls_are_percent_encoded():
    from scripts.build_public_bundle import _urls
    item = {"downloads": {
        "paper_docx": "CSC662 Seed 07 2026.docx",
        "paper_pdf": "CSC662 Seed 07 2026.pdf",
        "scheme_docx": "CSC662 Seed 07 2026 - Marking Scheme.docx",
        "scheme_pdf": "CSC662 Seed 07 2026 - Marking Scheme.pdf",
    }}
    urls = _urls(item, subject="CSC662")
    assert urls["paper_pdf"] == (
        "/library/CSC662/papers/CSC662%20Seed%2007%202026.pdf")
    assert urls["scheme_pdf"] == (
        "/library/CSC662/schemes/"
        "CSC662%20Seed%2007%202026%20-%20Marking%20Scheme.pdf")
    mat133 = _urls(item, subject="MAT133")
    assert mat133["paper_pdf"].startswith(
        "/library/MAT133/papers/CSC662%20Seed%2007%202026.pdf")


def test_public_bundle_validation_rejects_forbidden_paths(tmp_path):
    from scripts.build_public_bundle import validate
    out = tmp_path / "bundle"
    out.mkdir()
    (out / "index.html").write_text("ok", encoding="utf-8")
    (out / "data").mkdir()
    (out / "data" / "paper.pdf").write_bytes(b"%PDF")
    problems = validate(out)
    assert any("forbidden path" in p for p in problems)


def test_gallery_page_uses_worker_api():
    from fastapi.testclient import TestClient
    client = TestClient(main.app)
    html = client.get("/gallery").text
    assert 'id="gallery-table"' in html
    assert 'id="gallery-empty"' in html
    assert "/static/gallery.js" in html
    assert "auto-delete" in html or "deleted automatically" in html


def test_pages_include_logo_and_unofficial_disclaimer():
    from fastapi.testclient import TestClient
    client = TestClient(main.app)
    html = client.get("/").text
    assert 'rel="icon"' in html
    assert "/static/logo.svg" in html
    lower = html.lower()
    assert "unofficial paper generator" in lower
    assert "not affiliated with" in lower
    assert "universiti teknologi mara" in lower


def test_subject_input_folders_are_per_subject():
    from src import config
    from src.subjects.registry import get_subject
    if not (config.PROJECT_ROOT / "data" / "papers").is_dir():
        import pytest
        pytest.skip("private past-paper inputs are not present")
    subject = get_subject("CSC662")
    template = config.PROJECT_ROOT / subject.template_path
    assert template.exists()
    assert template.parent == config.subject_reference_dir("CSC662")
    assert config.subject_reference_dir("CSC580").is_dir()
    assert config.subject_reference_dir("CSC645").is_dir()
    assert config.subject_papers_dir("CSC662").is_dir()
    assert any(config.subject_papers_dir("CSC662").glob("*.pdf"))
    assert config.LECTURE_DECKS_ROOT.is_dir()


def test_cache_entry_prefers_newest_duplicate_seed(monkeypatch, tmp_path):
    cache = tmp_path / "cache"
    monkeypatch.setattr(jobs.config, "WEB_CACHE_DIR", cache)
    old = jobs.cache_path("realistic", 5, None, subject="CSC402")
    new = cache / "CSC402" / "rev2_seed05"
    for path, created, label in ((old, 100, "old"), (new, 200, "new")):
        path.mkdir(parents=True, exist_ok=True)
        paper = path / "paper.pdf"
        paper.write_bytes(b"%PDF")
        (path / "meta.json").write_text(json.dumps({
            "subject": "CSC402", "seed": 5, "mode": "realistic",
            "created": created, "year": 2026, "accepted": 22,
            "placeholders": 0, "files": {"paper_pdf": str(paper)},
            "summary": {}, "progress": [], "revision": label,
        }), encoding="utf-8")
    path, meta = jobs._cache_entry(5, "CSC402")
    assert path == new
    assert meta["revision"] == "new"


def test_subjects_without_past_papers_are_marked():
    assert get_subject("CSC429").has_past_papers is True
    assert get_subject("CTU552").has_past_papers is False
    assert get_subject("HBU111").has_past_papers is False


def test_only_flagged_subjects_get_no_past_papers_highlight():
    assert get_subject("CTU552").highlight_no_past_papers is True
    assert get_subject("HBU111").highlight_no_past_papers is True
    assert get_subject("ICT450").highlight_no_past_papers is False
    assert get_subject("CSC429").highlight_no_past_papers is False


FLAGGED_NOT_AVAILABLE = (
    "HBU131", "LCC401", "TMC401", "TMC451", "TMC501", "CSC575",
    "CSC577", "LCC500", "CSP600", "CSP650", "ENT600", "STA404",
    "CSC562", "CSC683", "EET699", "ICT652", "CST688",
    "CSC557", "CSC566", "CSC574", "CSC585", "CSC658", "CSC669",
    "DSC651", "ISP565", "ISP610",
    "TAC401", "TFC401", "TGC401", "TIC401", "TJC401", "TKC401",
    "TAC451", "TFC451", "TGC451", "TIC451", "TJC451", "TKC451",
    "TAC501", "TFC501", "TGC501", "TIC501", "TJC501", "TKC501",
    "ACC117", "CSC253", "CSC305", "ITT320", "CSC301",
)
ELECTIVE_CODES = (
    "HBU111", "HBU121", "HBU131", "TMC401", "TMC451", "TMC501",
    "CSC575", "STA404", "CSC562", "CSC683",
    "CSC557", "CSC566", "CSC574", "CSC585", "CSC658", "CSC669",
    "DSC651", "ISP565", "ISP610",
    "TAC401", "TFC401", "TGC401", "TIC401", "TJC401", "TKC401",
    "TAC451", "TFC451", "TGC451", "TIC451", "TJC451", "TKC451",
    "TAC501", "TFC501", "TGC501", "TIC501", "TJC501", "TKC501",
    "ACC117", "CSC253", "CSC305", "ITT320", "CSC301",
)
CS110_ONLY_CODES = (
    "CSC116", "CSC126", "MAT210", "CTU101", "ELC121", "CSC186",
    "CSC159", "MAT183", "ACC117", "CTU152", "ELC151", "CSC248",
    "CSC204", "ICT200", "CSC253", "STA116", "CTU211", "ELC231",
    "ITT300", "CSC264", "ISP250", "CSC305", "ITT320", "ENT300",
    "MGT162", "ITT270", "CSC301",
)
CS110_COMING_SOON = (
    "CSC116", "CSC126", "MAT210", "CTU101", "ELC121", "CSC186",
    "CSC159", "MAT183", "CTU152", "ELC151", "CSC248", "CSC204",
    "ICT200", "STA116", "CTU211", "ELC231", "ITT300", "CSC264",
    "ISP250", "ENT300", "MGT162", "ITT270",
)
SHARED_COURSE_CODES = ("MAT133", "HBU111", "HBU121", "HBU131")
LANGUAGE_ELECTIVES = (
    "TAC401", "TFC401", "TGC401", "TIC401", "TJC401", "TKC401",
    "TMC401", "TMC451", "TMC501",
    "TAC451", "TFC451", "TGC451", "TIC451", "TJC451", "TKC451",
    "TAC501", "TFC501", "TGC501", "TIC501", "TJC501", "TKC501",
)


def test_flagged_subjects_are_not_available():
    subjects = load_subjects()
    for code in FLAGGED_NOT_AVAILABLE:
        subject = subjects[code]
        assert subject.status == "not_available", code
        assert subject.available is False, code
        assert subject.status_note, code
    for code in subjects:
        assert subjects[code].status in {"available", "coming_soon",
                                         "not_available"}


LANGUAGE_BY_CODE = {
    "TAC401": "Arabic",
    "TFC401": "French",
    "TGC401": "German",
    "TIC401": "Italian",
    "TJC401": "Japanese",
    "TKC401": "Korean",
    "TMC401": "Mandarin",
    "TMC451": "Mandarin",
    "TMC501": "Mandarin",
    "TAC451": "Arabic",
    "TFC451": "French",
    "TGC451": "German",
    "TIC451": "Italian",
    "TJC451": "Japanese",
    "TKC451": "Korean",
    "TAC501": "Arabic",
    "TFC501": "French",
    "TGC501": "German",
    "TIC501": "Italian",
    "TJC501": "Japanese",
    "TKC501": "Korean",
}


def test_elective_metadata_is_exposed_only_for_electives():
    subjects = load_subjects()
    assert {code for code, subject in subjects.items()
            if subject.elective} == set(ELECTIVE_CODES)
    for code in ELECTIVE_CODES:
        assert subjects[code].elective is True
        public = subjects[code].public_dict()
        assert public.get("elective") is True
        assert public.get("elective_group") == subjects[code].elective_group
        if code in LANGUAGE_BY_CODE:
            assert subjects[code].elective_language == LANGUAGE_BY_CODE[code]
            assert public.get("elective_language") == LANGUAGE_BY_CODE[code]
    assert {code for code, subject in subjects.items()
            if subject.elective_group == "language"} == set(LANGUAGE_ELECTIVES)
    assert {code for code, subject in subjects.items()
            if subject.elective and subject.elective_group == "other"} == (
                set(ELECTIVE_CODES) - set(LANGUAGE_ELECTIVES))
    assert subjects["CSC402"].elective is False
    assert subjects["CSC402"].elective_group == ""
    assert subjects["CSC402"].elective_language == ""
    assert "elective" not in subjects["CSC402"].public_dict()
    assert "elective_group" not in subjects["CSC402"].public_dict()
    assert "elective_language" not in subjects["CSC402"].public_dict()
    assert "elective_language" not in subjects["CSC562"].public_dict()


def test_homepage_navigation_sorting_and_elective_groups(monkeypatch,
                                                        tmp_path):
    from fastapi.testclient import TestClient
    monkeypatch.setattr(jobs.config, "WEB_CACHE_DIR", tmp_path / "cache")
    monkeypatch.setattr(jobs.config, "OUTPUTS_DIR", tmp_path)
    html = TestClient(main.app).get("/").text

    # Compact nav: only a dropdown of available subjects, no long link list.
    assert '<nav class="nav" aria-label="Main navigation">' in html
    assert 'class="nav-dropdown"' in html
    assert "Available subjects (16)" in html
    nav_start = html.index('<nav class="nav"')
    nav = html[nav_start:html.index("</nav>", nav_start)]
    assert nav.count('<details class="nav-dropdown">') == 1
    panel_start = nav.index('class="nav-dropdown-panel"')
    panel = nav[panel_start:nav.index("</details>", panel_start)]
    for code in ("CSC402", "CSC510", "CSC662", "MAT133"):
        assert f'href="/{code.lower()}"' in panel

    # Sortable table headers and row data attributes.
    assert 'id="subjects-table"' in html
    for key, label in (("code", "Code"), ("title", "Subject"),
                       ("category", "Category"), ("status", "Status"),
                       ("papers", "Papers")):
        assert f'data-sort="{key}"' in html
        assert f'>{label}<span class="sort-mark"' in html
    assert 'data-sort="status" data-type="boolean"' in html
    assert 'data-sort="papers" data-type="number"' in html
    assert "function defaultDir(type)" in html
    assert 'return (type === "number" || type === "boolean") ? -1 : 1;' in html
    assert 'table.querySelectorAll("thead button.sort")' in html
    assert 'th.setAttribute("aria-sort"' in html
    assert "tbody.appendChild(row)" in html

    # Language electives are consecutive at the end, grouped by language.
    import re as _re
    row_codes = _re.findall(r'<tr id="subject-([A-Z0-9]+)"', html)
    expected_language_rows = []
    for prefix in ("TAC", "TFC", "TGC", "TIC", "TJC", "TKC", "TMC"):
        for suffix in ("401", "451", "501"):
            expected_language_rows.append(f"{prefix}{suffix}")
    assert row_codes[-21:] == expected_language_rows
    assert set(expected_language_rows) == set(LANGUAGE_ELECTIVES)
    assert len(row_codes) == 98
    # Elective dropdowns are gone; all electives are visible rows.
    assert 'id="elective-select"' not in html
    assert "elective-dropdown" not in html
    assert "elective-toggle" not in html
    assert "elective-related-link" not in html
    assert "Select an elective subject row" not in html
    assert html.count('class="elective-label') == len(ELECTIVE_CODES)

    def row_html(code):
        marker = f'<tr id="subject-{code}"'
        assert marker in html
        return html[html.index(marker):html.index("</tr>",
                                                  html.index(marker))]

    core = row_html("CSC402")
    assert 'data-category="core"' in core
    assert 'data-status="1"' in core
    assert 'data-papers="0"' in core
    assert 'data-elective="false"' in core
    assert "elective-label" not in core
    assert 'class="ok"' in core

    for code in ELECTIVE_CODES:
        row = row_html(code)
        assert 'data-elective="true"' in row
        assert 'class="elective-label' in row
        if code in LANGUAGE_BY_CODE:
            language = LANGUAGE_BY_CODE[code]
            assert f'data-category="language {language.lower()}"' in row
            assert f"Elective &middot; {language}" in row
        else:
            assert 'data-category="elective"' in row
            assert 'class="elective-label">Elective</span>' in row

    for code in FLAGGED_NOT_AVAILABLE:
        row = row_html(code)
        assert "no-past-papers-row" in row
        assert "not available" in row
        assert 'data-status="0"' in row
        assert 'data-papers="0"' in row
        if code in ELECTIVE_CODES:
            assert 'data-elective="true"' in row
        else:
            assert 'data-elective="false"' in row

    for code in CS110_COMING_SOON:
        row = row_html(code)
        assert "no-past-papers-row" not in row
        assert "coming soon" in row
        assert 'data-status="0"' in row
        assert 'data-papers="0"' in row
        assert 'data-courses="CS110"' in row
        assert 'data-elective="false"' in row
        assert "no-past-papers-badge" not in row
        assert "not available" not in row


def test_subject_page_nav_is_compact(monkeypatch, tmp_path):
    from fastapi.testclient import TestClient
    monkeypatch.setattr(jobs.config, "WEB_CACHE_DIR", tmp_path / "cache")
    monkeypatch.setattr(jobs.config, "OUTPUTS_DIR", tmp_path)
    client = TestClient(main.app)
    html = client.get("/csc662").text
    nav_start = html.index('<nav class="nav"')
    nav = html[nav_start:html.index("</nav>", nav_start)]
    assert "Available subjects (16)" in nav
    assert '<span class="nav-current">CSC662</span>' in nav
    assert 'href="/csc662"' in nav
    assert 'href="/csc662/library"' in nav
    assert 'href="/csc662/generate"' in nav
    assert "CSC662" in nav and "Overview" in nav
    assert nav.count('class="nav-current"') == 1
    stub_html = client.get("/csc580").text
    assert 'class="nav-current">CSC580</span>' in stub_html
    assert '(coming soon)' in stub_html


def test_brand_course_dropdown_filters_subjects(monkeypatch, tmp_path):
    from fastapi.testclient import TestClient
    from src.subjects.registry import Subject, course_options

    monkeypatch.setattr(jobs.config, "WEB_CACHE_DIR", tmp_path / "cache")
    monkeypatch.setattr(jobs.config, "OUTPUTS_DIR", tmp_path)
    client = TestClient(main.app)
    html = client.get("/").text
    brand = html[html.index('<div class="brand">'):html.index("</div>",
                                                             html.index('<div class="brand">'))]
    assert '<select id="course-select" class="course-select"' in brand
    assert '<option value="CS230" selected>CS230</option>' in brand
    assert '<option value="CS110">CS110</option>' in brand
    assert brand.count("<option ") == 2
    assert 'data-courses="CS230"' in html
    assert 'class="nav-subject-link" href="/csc402" data-courses="CS230"' in html
    assert 'id="nav-available-summary"' in html
    assert 'window.localStorage' in html
    assert 'function filterSubjects(course)' in html
    assert 'window.location.href = "/?course=" + encodeURIComponent(chosen)' in html
    assert "data-courses" in html
    assert 'data-courses="CS110"' in html
    assert 'data-courses="CS110 CS230"' in html

    subjects = get_subject("CSC402").course_codes
    assert subjects == ("CS230",)
    mixed = {
        "CSC402": Subject(code="CSC402", title="Programming I",
                          status="available", course_codes=("CS230",)),
        "CSC1101": Subject(code="CSC1101", title="Intro",
                           status="available", course_codes=("CS110",)),
        "SHARED": Subject(code="SHARED", title="Shared",
                          status="coming_soon",
                          course_codes=("CS110", "CS230")),
    }
    assert course_options(mixed, ("CS230",)) == ("CS230", "CS110")
    assert course_options(mixed, ()) == ("CS110", "CS230")

    monkeypatch.setattr(main, "load_subjects", lambda: mixed)
    multi_html = client.get("/").text
    assert '<option value="CS230" selected>CS230</option>' in multi_html
    assert '<option value="CS110">CS110</option>' in multi_html
    assert 'data-courses="CS230"' in multi_html
    assert 'data-courses="CS110"' in multi_html
    assert 'data-courses="CS110 CS230"' in multi_html


def test_all_registry_subjects_have_course_codes():
    subjects = load_subjects()
    assert set(subjects) == {code for code, subject in subjects.items()
                             if subject.course_codes}
    for code, subject in subjects.items():
        if code in SHARED_COURSE_CODES:
            assert subject.course_codes == ("CS110", "CS230"), code
        elif code in CS110_ONLY_CODES:
            assert subject.course_codes == ("CS110",), code
        else:
            assert subject.course_codes == ("CS230",), code
    assert {code for code, subject in subjects.items()
            if "CS110" in subject.course_codes} == (
        set(SHARED_COURSE_CODES) | set(CS110_ONLY_CODES))
    assert len(SHARED_COURSE_CODES) + len(CS110_ONLY_CODES) == 31


def test_shared_and_cs110_code_aliases():
    assert get_subject("MAT133").course_codes == ("CS110", "CS230")
    assert get_subject("MAT133").status == "available"
    assert get_subject("HBU111").course_codes == ("CS110", "CS230")
    assert get_subject("HBU111").code_aliases == ("HB01111",)
    assert get_subject("HBU121").code_aliases == ("HB0121",)
    assert get_subject("HBU131").code_aliases == ("HB0131",)
    assert get_subject("CSC116").code_aliases == ("CSC118",)
    assert get_subject("CSC116").public_dict()["code_aliases"] == ["CSC118"]
    assert get_subject("CSC186").code_aliases == ("CSC166",)
    assert get_subject("ENT300").code_aliases == ("ENT200",)
    assert get_subject("CSC301").code_aliases == ()
    assert get_subject("CSC301").elective is True
    assert get_subject("CSC305").elective is True
    assert get_subject("ITT320").elective is True
    assert get_subject("ACC117").elective is True
    assert get_subject("CSC253").elective is True
    assert get_subject("CSC253").title == "Interactive Multimedia"
    assert get_subject("CSC253").course_codes == ("CS110",)
    assert "LCC111" in get_subject("ELC121").code_aliases
    assert "LCC111" in get_subject("ELC231").code_aliases


def test_all_cs230_languages_have_three_levels():
    subjects = load_subjects()
    languages = {
        "Arabic": "TAC", "French": "TFC", "German": "TGC",
        "Italian": "TIC", "Japanese": "TJC", "Korean": "TKC",
        "Mandarin": "TMC",
    }
    for language, prefix in languages.items():
        for suffix, level in (("401", "I"), ("451", "II"), ("501", "III")):
            code = f"{prefix}{suffix}"
            subject = subjects[code]
            assert subject.title == (
                f"Introductory {language} (Level {level})")
            assert subject.elective is True
            assert subject.elective_group == "language"
            assert subject.elective_language == language
            assert subject.course_codes == ("CS230",)
            assert subject.status == "not_available"
