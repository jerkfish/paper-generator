"""MAT406 V6 Library cache and manifest guards."""
from __future__ import annotations

import json
from pathlib import Path, PureWindowsPath

import pytest

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / "outputs" / "web_cache" / "MAT406"
MANIFEST = CACHE / "manifest.json"


def _load(path: Path):
    if not path.is_file():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def _local(raw: str) -> Path:
    """Resolve a cache path recorded on another OS to this checkout."""
    path = Path(raw)
    if path.is_file() or path.is_dir():
        return path
    parts = PureWindowsPath(raw).parts
    if "web_cache" in parts:
        index = parts.index("web_cache") + 1
        return ROOT / "outputs" / "web_cache" / Path(*parts[index:])
    return path


def test_library_manifest_has_twelve_complete_seeds():
    manifest = _load(MANIFEST)
    if not manifest:
        pytest.skip("MAT406 Library is not built")
    assert manifest["counts"]["seeds"] == 12
    assert manifest["counts"]["qa_problems"] == 0
    assert manifest["counts"]["max_question_reuse"] <= 4
    assert manifest["seed_cap"] == 12
    for row in manifest["seeds"]:
        assert row["total_marks"] == 100
        assert len(row["questions"]) == 8
        assert not row["qa"]
        assert 6 <= row["distinct_papers"] <= 8
        assert row["paper_pages"] > 0 and row["scheme_pages"] > 0
        for key in ("paper_pdf", "scheme_pdf"):
            assert _local(row[key]).is_file()


def test_library_meta_uses_numeric_creation_time():
    manifest = _load(MANIFEST)
    if not manifest:
        pytest.skip("MAT406 Library is not built")
    for row in manifest["seeds"]:
        meta = _load(_local(row["path"]) / "meta.json")
        assert meta["subject"] == "MAT406"
        assert isinstance(meta["created"], (int, float))
        assert meta["year"] == 2026
        assert meta["files"]["paper_pdf"] == row["paper_pdf"]
        assert "2" in meta["document_versions"]


def test_mat406_publishes_v2_only():
    from src.subjects.registry import get_subject
    subject = get_subject("MAT406")
    assert subject.public_document_versions == {"2"}
    manifest = _load(MANIFEST)
    if not manifest:
        pytest.skip("MAT406 Library is not built")
    public = _load(ROOT / "outputs" / "public_bundle" / "library" /
                   "MAT406" / "manifest.json")
    if not public:
        pytest.skip("MAT406 public bundle is not built")
    for paper in public["papers"]:
        assert [doc["version"] for doc in paper["documents"]] == [2]


def test_library_plugin_cap_and_seed_list():
    from src.subjects.mat406.plugin import library_seeds, seed_cap
    assert seed_cap() == 12
    assert library_seeds() == list(range(1, 13))
