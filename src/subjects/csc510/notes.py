"""CSC510 lecture-notes MinerU extraction and grounding corpus.

Every owner-supplied CSC510 lecture note (PPTX or PDF) is parsed by the
shared MinerU pipeline.  The full ZIP/output tree is kept under
``data/tracking/csc510/notes/mineru/<note_id>/<model>_<options>/`` and
normalised into a searchable, citation-ready corpus used by V4 answers.

Run:
    uv run python -m src.subjects.csc510.notes --extract
    uv run python -m src.subjects.csc510.notes --summary-only
"""
from __future__ import annotations

import argparse
import html
import json
import re
import time
from collections import Counter
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path

from src import config
from src.subjects.parsers import mineru_client
from src.subjects.registry import get_subject

SUBJECT = "CSC510"
TRACKING = config.TRACKING_DIR / "csc510"
NOTES_ROOT = TRACKING / "notes"
MANIFEST = TRACKING / "notes_manifest.json"
STATUS = NOTES_ROOT / "notes_status.json"
CORPUS = NOTES_ROOT / "notes_corpus.json"
CORPUS_MD = NOTES_ROOT / "notes_corpus.md"
REPORT = TRACKING / "V1_NOTES_REPORT.md"
WORK_DIR = config.subject_lecture_decks_dir(SUBJECT)


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _load(path: Path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def _save(path: Path, payload) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
                    encoding="utf-8")


class _TableHTML(HTMLParser):
    def __init__(self):
        super().__init__()
        self.rows: list[list[str]] = []
        self._row: list[str] | None = None
        self._cell: list[str] | None = None

    def handle_starttag(self, tag, attrs):
        if tag == "tr":
            self._row = []
        elif tag in ("td", "th"):
            self._cell = []
        elif tag == "br" and self._cell is not None:
            self._cell.append(" ")

    def handle_data(self, data):
        if self._cell is not None:
            self._cell.append(data)

    def handle_endtag(self, tag):
        if tag in ("td", "th") and self._cell is not None and self._row is not None:
            self._row.append(" ".join("".join(self._cell).split()))
            self._cell = None
        elif tag == "tr" and self._row is not None:
            self.rows.append(self._row)
            self._row = None


def table_to_markdown(raw: str) -> str:
    parser = _TableHTML()
    try:
        parser.feed(raw or "")
    except Exception:
        return ""
    rows = [row for row in parser.rows if any(cell.strip() for cell in row)]
    if not rows:
        return ""
    width = max(len(row) for row in rows)
    rows = [row + [""] * (width - len(row)) for row in rows]
    def esc(value: str) -> str:
        return value.replace("|", "\\|").strip()
    lines = ["| " + " | ".join(esc(c) for c in rows[0]) + " |",
             "| " + " | ".join("---" for _ in range(width)) + " |"]
    lines += ["| " + " | ".join(esc(c) for c in row) + " |"
              for row in rows[1:]]
    return "\n".join(lines)


def _find_content_list(root: Path) -> Path | None:
    candidates = [p for p in root.rglob("*content_list*.json") if p.is_file()]
    for p in candidates:
        if "content_list_v2" not in p.name.lower():
            return p
    return candidates[0] if candidates else None


def require_notes_permission() -> dict:
    subject = get_subject(SUBJECT)
    perms = subject.permissions or {}
    slides = perms.get("slides") or {}
    cloud = perms.get("cloud_processing") or {}
    if not slides.get("allowed"):
        raise RuntimeError("CSC510: slides permission is not allowed")
    if not cloud.get("allowed"):
        raise RuntimeError("CSC510: cloud_processing permission is not allowed")
    return {"slides": slides, "cloud_processing": cloud}


def manifest_notes() -> list[dict]:
    payload = _load(MANIFEST, {})
    return list(payload.get("notes") or [])


def _source_path(note: dict) -> Path:
    candidate = WORK_DIR / note["canonical_name"]
    if candidate.is_file():
        return candidate
    raise FileNotFoundError(
        f"lecture note working copy missing: {candidate}")


def _clean_text(value) -> str:
    text = str(value or "")
    text = re.sub(r"(?i)<br\s*/?>", "\n", text)
    text = re.sub(r"<[^>]+>", " ", text)
    text = html.unescape(text)
    text = text.replace("**", "")
    lines = [" ".join(line.split()) for line in text.splitlines()]
    return "\n".join(line for line in lines if line).strip()


def _caption(block: dict, *keys: str) -> str:
    for key in keys:
        value = block.get(key)
        if isinstance(value, list):
            value = " ".join(str(item) for item in value)
        cleaned = _clean_text(value)
        if cleaned:
            return cleaned
    return ""


def _note_blocks(content_list: list[dict]) -> tuple[list[dict], dict[int, list[dict]]]:
    blocks = []
    by_page: dict[int, list[dict]] = {}
    for index, block in enumerate(content_list):
        if not isinstance(block, dict):
            continue
        page = int(block.get("page_idx", 0))
        row = {
            "block_id": f"B{index + 1:04d}",
            "type": str(block.get("type", "") or "text").lower(),
            "page_idx": page,
            "bbox": block.get("bbox") or block.get("box"),
            "text": _clean_text(block.get("text")),
            "text_level": block.get("text_level"),
            "list_items": [_clean_text(item)
                           for item in (block.get("list_items") or [])
                           if _clean_text(item)],
            "caption": _caption(
                block, "image_caption", "table_caption", "chart_caption",
                "code_caption", "caption"),
            "footnote": _caption(
                block, "image_footnote", "table_footnote", "chart_footnote"),
            "content": _clean_text(block.get("content")),
            "code_body": _clean_text(block.get("code_body")),
            "img_path": str(block.get("img_path") or ""),
            "table_body": str(block.get("table_body") or block.get("html") or ""),
        }
        blocks.append(row)
        by_page.setdefault(page, []).append(row)
    return blocks, by_page


def normalize_note(note: dict, manifest: dict, cache_dir: Path,
                   model: str) -> dict:
    content_path = _find_content_list(cache_dir)
    if content_path is None:
        raise RuntimeError(f"MinerU content_list.json missing in {cache_dir}")
    raw = _load(content_path, [])
    blocks, by_page = _note_blocks(raw if isinstance(raw, list) else [])
    pages = sorted(by_page)
    page_count = max(pages) + 1 if pages else 0
    chunks: list[dict] = []
    page_summaries = []
    for page in pages:
        page_blocks = by_page[page]
        texts: list[str] = []
        equations: list[str] = []
        tables: list[dict] = []
        images: list[dict] = []
        headings: list[str] = []
        for block in page_blocks:
            kind = block["type"]
            text = block["text"]
            if kind == "equation" and text:
                latex = re.sub(r"^\$\$|\$\$$", "", text).strip()
                equations.append(latex or text)
            elif kind == "list":
                items = block.get("list_items") or []
                if items:
                    texts.append("\n".join(items))
                if text:
                    texts.append(text)
            elif kind == "table":
                md = table_to_markdown(block["table_body"])
                tables.append({
                    "block_id": block["block_id"],
                    "caption": block["caption"],
                    "markdown": md,
                    "html": block["table_body"],
                })
                if md:
                    texts.append((block["caption"] + "\n" if block["caption"] else "") + md)
                elif block["caption"]:
                    texts.append(block["caption"])
            elif kind in ("image", "chart"):
                images.append({
                    "block_id": block["block_id"],
                    "kind": kind,
                    "caption": block["caption"],
                    "img_path": block["img_path"],
                })
                pieces = [block["caption"], block["content"], block["footnote"]]
                joined = " ".join(p for p in pieces if p).strip()
                if joined:
                    texts.append(joined)
                else:
                    texts.append(f"[{kind.title()} on page/slide {page + 1}]")
            elif kind == "code":
                body = block["code_body"] or block["content"] or text
                if block["caption"]:
                    body = (block["caption"] + "\n" + body).strip()
                if body:
                    texts.append(body)
            elif text:
                if block.get("text_level") in (1, 2, 3):
                    headings.append(text)
                texts.append(text)
                if block["footnote"]:
                    texts.append(block["footnote"])
        # Preserve equations as readable LaTeX in the grounding text.
        if equations:
            texts.extend(equations)
        combined = "\n".join(line for line in texts if line).strip()
        if not combined:
            continue
        chunks.append({
            "chunk_id": f"{note['id']}::s{page + 1:02d}::1",
            "note_id": note["id"],
            "note_title": note["title"],
            "canonical_name": note["canonical_name"],
            "deck": Path(note["canonical_name"]).stem,
            "page": page + 1,
            "slide": page + 1,
            "headings": headings,
            "text": combined,
            "equations": equations,
            "tables": tables,
            "images": images,
            "block_ids": [b["block_id"] for b in page_blocks],
            "chars": len(combined),
        })
        page_summaries.append({
            "page": page + 1,
            "blocks": len(page_blocks),
            "chars": len(combined),
            "headings": headings,
            "tables": len(tables),
            "images": len(images),
            "equations": len(equations),
        })
    result = {
        "schema_version": 1,
        "subject": SUBJECT,
        "note_id": note["id"],
        "title": note["title"],
        "kind": note["kind"],
        "canonical_name": note["canonical_name"],
        "source_work": str(_source_path(note)),
        "sha256": note["sha256"],
        "model": model,
        "content_list": str(content_path),
        "cache_dir": str(cache_dir),
        "page_count": page_count,
        "expected_pages": int(note.get("pages") or 0),
        "block_count": len(blocks),
        "chunks": chunks,
        "pages": page_summaries,
    }
    review_dir = cache_dir / "review"
    _save(review_dir / "notes_note.json", result)
    return result


def extract_notes(note_ids: list[str] | None = None, *, model: str = "vlm",
                  force: bool = False, workers: int = 3) -> dict:
    from concurrent.futures import ThreadPoolExecutor, as_completed

    require_notes_permission()
    notes = manifest_notes()
    if not notes:
        raise SystemExit(f"notes manifest missing: {MANIFEST}")
    wanted = {n.upper() for n in note_ids or []}
    status = _load(STATUS, {"subject": SUBJECT, "model": model, "notes": {}})
    status["model"] = model
    pending = []
    for note in notes:
        if wanted and note["id"].upper() not in wanted:
            continue
        entry = (status.get("notes") or {}).get(note["id"]) or {}
        if entry.get("status") == "done" and entry.get("model") == model \
                and not force:
            print(f"{note['id']}: cached notes dossier", flush=True)
            continue
        pending.append(note)

    def extract_one(note: dict) -> dict:
        started = time.time()
        try:
            source = _source_path(note)
            base = mineru_client.load_config()
            options = mineru_client.MineruOptions(
                model_version=model,
                language=base.options.language,
                timeout_seconds=600,
                poll_interval=3.0,
                retries=3,
                concurrency=2,
            )
            config_data = mineru_client.MineruConfig(
                api_key=base.api_key,
                page_budget=max(base.page_budget, int(note.get("pages") or 0)),
                request_timeout=600,
                options=options,
            )
            with mineru_client.MineruClient(config_data) as client:
                manifest = client.parse(
                    code=SUBJECT,
                    paper_path=source,
                    paper_id=note["id"],
                    page_count=int(note.get("pages") or 0),
                    options=options,
                    tracking=NOTES_ROOT,
                )
            cache_dir = Path(manifest["zip"]).parent
            normalized = normalize_note(note, manifest, cache_dir, model)
            entry = {
                "status": "done",
                "note_id": note["id"],
                "title": note["title"],
                "kind": note["kind"],
                "canonical_name": note["canonical_name"],
                "pages": int(note.get("pages") or 0),
                "model": model,
                "batch_id": manifest.get("batch_id", ""),
                "cache_dir": str(cache_dir),
                "zip": manifest.get("zip", ""),
                "page_count": normalized.get("page_count", 0),
                "block_count": normalized.get("block_count", 0),
                "chunks": len(normalized.get("chunks") or []),
                "duration_seconds": round(time.time() - started, 2),
                "cost_usd": 0.0,
                "finished_at": _now(),
            }
            print(f"{note['id']}: {entry['page_count']} pages, "
                  f"{entry['chunks']} chunks", flush=True)
            return entry
        except Exception as error:
            return {
                "status": "failed",
                "note_id": note["id"],
                "title": note["title"],
                "kind": note["kind"],
                "canonical_name": note["canonical_name"],
                "pages": int(note.get("pages") or 0),
                "model": model,
                "error": f"{type(error).__name__}: {error}",
                "duration_seconds": round(time.time() - started, 2),
                "cost_usd": 0.0,
                "finished_at": _now(),
            }

    if pending:
        with ThreadPoolExecutor(max_workers=max(1, int(workers))) as pool:
            futures = {pool.submit(extract_one, note): note for note in pending}
            for future in as_completed(futures):
                note = futures[future]
                entry = future.result()
                status.setdefault("notes", {})[note["id"]] = entry
                _save(STATUS, status)
    done = [n for n in status.get("notes", {}).values()
            if n.get("status") == "done"]
    failed = [n for n in status.get("notes", {}).values()
              if n.get("status") == "failed"]
    status["summary"] = {
        "subject": SUBJECT,
        "model": model,
        "notes_total": len(notes),
        "done": len(done),
        "failed": len(failed),
        "pages": sum(int(n.get("pages") or 0) for n in done),
        "chunks": sum(int(n.get("chunks") or 0) for n in done),
        "cost_usd": 0.0,
    }
    _save(STATUS, status)
    build_corpus()
    return status["summary"]


def build_corpus() -> dict:
    status = _load(STATUS, {})
    notes = manifest_notes()
    note_rows = []
    all_chunks = []
    for note in notes:
        entry = (status.get("notes") or {}).get(note["id"]) or {}
        if entry.get("status") != "done":
            continue
        cache = Path(entry.get("cache_dir") or "")
        note_json = _load(cache / "review" / "notes_note.json", {})
        if not note_json:
            continue
        note_rows.append({
            "note_id": note["id"],
            "title": note["title"],
            "kind": note["kind"],
            "canonical_name": note["canonical_name"],
            "source_work": str(_source_path(note)),
            "sha256": note["sha256"],
            "pages": int(note.get("pages") or 0),
            "page_count": int(note_json.get("page_count") or 0),
            "block_count": int(note_json.get("block_count") or 0),
            "chunks": len(note_json.get("chunks") or []),
            "cache_dir": str(cache),
            "zip": entry.get("zip", ""),
            "batch_id": entry.get("batch_id", ""),
        })
        all_chunks.extend(note_json.get("chunks") or [])
    corpus = {
        "schema_version": 1,
        "subject": SUBJECT,
        "generated_on": _now(),
        "parser": "mineru",
        "model": status.get("model", "vlm"),
        "source_manifest": "data/tracking/csc510/notes_manifest.json",
        "notes_count": len(note_rows),
        "chunk_count": len(all_chunks),
        "notes": note_rows,
        "chunks": all_chunks,
    }
    _save(CORPUS, corpus)
    lines = [
        "# CSC510 — lecture notes corpus (MinerU parsed)",
        "",
        f"Generated: {corpus['generated_on']}",
        f"Parser: MinerU `{corpus['model']}`; notes: **{len(note_rows)}**; "
        f"chunks: **{len(all_chunks)}**.",
        "",
    ]
    for note in note_rows:
        lines += [
            f"## {note['note_id']} — {note['title']}",
            "",
            f"- File: `{note['canonical_name']}` ({note['kind']}, "
            f"{note['pages']} pages/slides)",
            f"- MinerU cache: `{note['cache_dir']}`",
            f"- SHA-256: `{note['sha256']}`",
            "",
        ]
        note_chunks = [c for c in all_chunks if c["note_id"] == note["note_id"]]
        for chunk in note_chunks:
            lines += [
                f"### Page/slide {chunk['page']}",
                "",
                chunk["text"],
                "",
            ]
    CORPUS_MD.write_text("\n".join(lines), encoding="utf-8")
    _write_report(corpus)
    return corpus


def _write_report(corpus: dict) -> None:
    lines = [
        "# CSC510 V1 — lecture notes MinerU extraction",
        "",
        f"Generated: {corpus['generated_on']}",
        "",
        f"- Working copies: `{WORK_DIR}` (8 owner-supplied files; originals "
        "unchanged, SHA-256 recorded in `data/tracking/csc510/notes_manifest.json`).",
        f"- Parser: MinerU Cloud API v4, model **{corpus['model']}** "
        "(PPTX uploaded directly; PDFs uploaded directly).",
        f"- Notes extracted: **{corpus['notes_count']}**; total chunks: "
        f"**{corpus['chunk_count']}**; cost: **$0.00** (MinerU free tier).",
        "- Full ZIP trees and normalised per-note dossiers: "
        "`data/tracking/csc510/notes/mineru/<note_id>/<model>_<options>/`.",
        "- Searchable corpus: `data/tracking/csc510/notes/notes_corpus.json`; "
        "readable corpus: `data/tracking/csc510/notes/notes_corpus.md`.",
        "",
        "| Note | Title | Kind | Pages/slides | Blocks | Chunks |",
        "|---|---|---|---:|---:|---:|",
    ]
    for note in corpus.get("notes") or []:
        lines.append(
            f"| `{note['note_id']}` | {note['title']} | {note['kind']} | "
            f"{note['pages']} | {note['block_count']} | {note['chunks']} |")
    lines += [
        "",
        "The parsed notes corpus is the grounding source for CSC510 answers. "
        "Answers must cite the note title and page/slide number; they remain "
        "`model_unofficial` unless independently `solver_verified`.",
        "",
    ]
    REPORT.write_text("\n".join(lines), encoding="utf-8")


def _tokens(text: str) -> list[str]:
    return [t for t in re.findall(r"[a-z0-9]+", str(text or "").lower())
            if len(t) > 1]


def search_notes(query: str, top_k: int = 5) -> list[dict]:
    """Lightweight keyword/TF-IDF retrieval over the parsed notes corpus."""
    corpus = _load(CORPUS, {})
    chunks = corpus.get("chunks") or []
    if not chunks:
        return []
    q = Counter(_tokens(query))
    if not q:
        return []
    df = Counter()
    chunk_tokens = []
    for chunk in chunks:
        tokens = Counter(_tokens(chunk.get("text", "")))
        chunk_tokens.append(tokens)
        for token in tokens:
            df[token] += 1
    total = len(chunks)
    import math
    scored = []
    for chunk, tokens in zip(chunks, chunk_tokens):
        score = 0.0
        for token, qcount in q.items():
            if token in tokens:
                idf = math.log((total + 1) / (df[token] + 1)) + 1.0
                score += qcount * tokens[token] * idf
        if score > 0:
            scored.append((score, chunk))
    scored.sort(key=lambda item: item[0], reverse=True)
    out = []
    for score, chunk in scored[:top_k]:
        row = dict(chunk)
        row["score"] = round(score, 4)
        out.append(row)
    return out


def format_notes_context(chunks: list[dict]) -> str:
    parts = []
    for chunk in chunks:
        parts.append(
            f"[{chunk['note_id']} | {chunk['note_title']} | slide/page "
            f"{chunk['page']}]\n{chunk['text']}")
    return "\n\n".join(parts)


def summary() -> dict:
    status = _load(STATUS, {})
    rows = list((status.get("notes") or {}).values())
    done = [r for r in rows if r.get("status") == "done"]
    failed = [r for r in rows if r.get("status") == "failed"]
    return {
        "schema_version": 1,
        "subject": SUBJECT,
        "model": status.get("model", ""),
        "counts": {
            "notes_total": len(manifest_notes()),
            "done": len(done),
            "failed": len(failed),
            "pages": sum(int(r.get("pages") or 0) for r in done),
            "chunks": sum(int(r.get("chunks") or 0) for r in done),
            "cost_usd": 0.0,
        },
        "failed": [{"note_id": r.get("note_id"), "error": r.get("error", "")}
                   for r in failed],
        "report": str(REPORT),
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--extract", action="store_true")
    ap.add_argument("--notes", nargs="*", default=None)
    ap.add_argument("--model", default="vlm")
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--workers", type=int, default=3)
    ap.add_argument("--summary-only", action="store_true")
    ap.add_argument("--rebuild-corpus", action="store_true")
    args = ap.parse_args()
    if args.summary_only:
        print(json.dumps(summary(), indent=2, ensure_ascii=False))
        return
    if args.rebuild_corpus:
        corpus = build_corpus()
        print(json.dumps({"notes": corpus["notes_count"],
                          "chunks": corpus["chunk_count"]}, indent=2))
        return
    print(json.dumps(extract_notes(args.notes, model=args.model,
                                   force=args.force, workers=args.workers),
                     indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
