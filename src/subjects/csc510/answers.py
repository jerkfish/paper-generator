"""V4 notes-grounded answer objects for the CSC510 question bank.

Every approved bank question gets an answer object:
* PART A (120 objective questions, 2 marks) — selected option, concise
  explanation and notes citations;
* PART B / legacy structured questions (147) — worked model answer per
  printed top-level part covering nested subparts, marking points summing to
  the printed total, and notes citations.

Answers are grounded in the MinerU-parsed owner-supplied lecture notes corpus
(8 notes, 172 chunks) and carry structured citations (note id/title, slide,
quote).  For topics absent from the notes (grammars/automata and Hoare-triple
program correctness), the owner-approved notes fallback (2026-12-26) is
recorded explicitly with a disclosure.  No official CSC510 marking scheme
was supplied, so every answer remains ``model_unofficial``.

Run a pilot:
    uv run python -m src.subjects.csc510.answers --limit 3
Generate all approved questions:
    uv run python -m src.subjects.csc510.answers --workers 6 --cost-cap 5
Aggregate cached answers only:
    uv run python -m src.subjects.csc510.answers --aggregate-only
"""
from __future__ import annotations

import argparse
import html
import json
import re
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path

from src import config
from src.bank.store import BankStore, load_json, save_json
from src.llm import Usage, chat_json_result
from src.subjects.csc510.notes import format_notes_context, search_notes

SUBJECT = "CSC510"
TRACKING = config.TRACKING_DIR / "csc510"
BANK = TRACKING / "bank"
ANSWERS_DIR = TRACKING / "answers"
RAW_DIR = ANSWERS_DIR / "raw"
RAW_OBJECTIVE = RAW_DIR / "objective"
RAW_STRUCTURED = RAW_DIR / "structured"
REPORT = BANK / "answers_report.json"
LEDGER = ANSWERS_DIR / "cost_ledger.json"
V4_REPORT = TRACKING / "V4_REPORT.md"
LIFECYCLE = config.PROJECT_ROOT / "subjects" / SUBJECT / "lifecycle_state.json"
OWNER_DECISIONS = Path(__file__).with_name("owner_decisions.json")
MODEL = config.DEEPSEEK_MODEL

OBJECTIVE_SYSTEM = """You are a CSC510 Discrete Structures examiner writing an
unofficial model answer for one real past-paper objective question (2 marks).
Use the supplied CSC510 lecture note excerpts as the primary basis for the
explanation and answer. Topics include propositional logic, logical
equivalences (CNF/DNF, De Morgan, laws), predicate logic and quantifiers,
rules of inference and proofs, sets and set operations, relations and
functions, plus grammars/automata and Hoare-triple correctness.

Return one JSON object:
{
  "answer": "A",
  "explanation": "concise reason in 1-3 sentences, grounded in the supplied notes when available",
  "notes_used": [{"note_id": "CSC510-NOTE-XX", "note_title": "exact title", "slide": 12, "quote": "short exact excerpt from the supplied notes"}],
  "grounding_mode": "notes|notes_fallback",
  "confidence": "high|medium|low",
  "assumptions": "anything you had to assume, or an empty string"
}

Rules:
- "answer" must be exactly one letter A, B, C or D for the best option.
- Read the question and options A-D exactly as printed; compute truth tables,
  set operations, relations/function properties or logic derivations carefully
  before choosing the option.
- When notes excerpts are supplied, base the reasoning on them and cite the
  exact note_id/note_title/slide in "notes_used" with a short quote. Never
  invent a citation that is not in the supplied excerpts.
- If the question topic is grammar/automata or Hoare-triple program
  correctness (not present in the supplied notes), set "grounding_mode":
  "notes_fallback" and explain using standard Discrete Structures reasoning;
  the answer will carry an explicit owner-approved fallback disclosure.
- Do not wrap the JSON in markdown fences.
"""

STRUCTURED_SYSTEM = """You are a CSC510 Discrete Structures examiner writing an
unofficial model answer and marking rubric for one real past-paper structured
question. Solve the question exactly as printed. The syllabus covers
propositional logic, logical equivalences (CNF/DNF, truth tables, laws of
logic), predicate logic and quantifiers, rules of inference and proofs, sets
and set operations, relations (properties, matrices, closure), functions
(injective/surjective/bijective/inverse/composition), grammars and finite-state
automata, and Hoare-triple program correctness (weakest precondition, loop
invariants, strongest postcondition).

Return one JSON object:
{
  "subparts": [
    {"label": "a", "answer": "complete worked answer in Markdown covering every nested i), ii), ... subpart", "working": ["step 1"], "confidence": "high|medium|low"}
  ],
  "marking_points": ["2 marks: ...", "3 marks: ..."],
  "notes_used": [{"note_id": "CSC510-NOTE-XX", "note_title": "exact title", "slide": 12, "quote": "short exact excerpt from the supplied notes"}],
  "grounding_mode": "notes|notes_fallback",
  "confidence": "high|medium|low",
  "assumptions": "anything you had to assume, or an empty string"
}

Rules:
- Use exactly the printed top-level part labels (a, b, c, d, e, ...). If the
  question has a single unlabeled whole-question part, return one subpart
  with the label "" (the bank may label it "answer"; treat that as "").
- Cover every printed top-level part and every nested i), ii), iii) subpart
  inside its parent part's answer. Keep printed order; do not add or remove
  parts.
- "marking_points": every item starts with a mark value and mark/marks, e.g.
  "4 marks: ..."; leading values must sum EXACTLY to the question's printed
  total and allocate across the printed parts. A printed part with 0 marks
  (the accepted joint c/d attribution in CSC510-2014-JUN-Q2) is still
  answered; its shared marks are counted under the adjacent part as printed.
- Notes grounding: when CSC510 lecture notes excerpts are supplied, ground the
  solution in them and cite exact note_id/note_title/slide in "notes_used"
  with a short quote. Never invent a note or slide number. The notes cover
  propositional/predicate logic, logical equivalences, rules of inference,
  sets, relations and functions.
- For grammar/automata and Hoare-triple program-correctness questions (not in
  the supplied notes), set "grounding_mode": "notes_fallback" and answer with
  standard Discrete Structures reasoning; the scheme will show the explicit
  owner-approved fallback disclosure.
- Formatting: use clear Markdown with LaTeX for mathematics. Use GitHub-
  flavored Markdown tables for truth tables, state tables, set membership and
  relation matrices. For state diagrams, derivation trees or relation
  digraphs, include a Mermaid diagram inside a ```mermaid fence with classDef
  styling; never use ASCII art. Show working for truth tables, CNF/DNF steps,
  set operations, relation closure and Hoare-triple verification.
- Use supplied figure/table text (including state tables and DFA transition
  data). If an item is missing, state the assumption explicitly instead of
  inventing data.
- Do not wrap the JSON in markdown fences.
"""

# Owner-approved notes fallback and topic retrieval vocabulary.
TOPIC_QUERIES = {
    "propositional_logic": (
        "propositional logic proposition negation conjunction disjunction "
        "implication biconditional truth table connectives"),
    "logical_equivalences": (
        "logical equivalences laws of logic De Morgan distributive identity "
        "domination CNF DNF truth table"),
    "predicate_logic": (
        "predicate logic quantifiers universal existential nested quantifiers "
        "domain universe"),
    "rules_of_inference": (
        "rules of inference modus ponens modus tollens hypothetical "
        "syllogism direct proof indirect proof contradiction"),
    "sets": (
        "sets set operations union intersection complement subset power set "
        "Cartesian product Venn diagram"),
    "relations": (
        "relations reflexive symmetric antisymmetric transitive equivalence "
        "relation matrix closure"),
    "functions": (
        "functions injective surjective bijective inverse composition "
        "one-to-one onto domain codomain range"),
    "general": "discrete structures logic sets relations functions",
}

ASSET_NOTES: dict[str, str] = {}

QUESTION_HINTS = {
    "CSC510-2014-JUN-Q2": (
        "Accepted joint-mark note for this question: the printed paper gives "
        "one (6 marks) line after part d); the approved bank attributes the "
        "joint 6 marks to part d) and part c) has 0 marks. Answer BOTH part "
        "c) (indirect proof) and part d) (direct proof), and make the "
        "marking_points total exactly 20 marks (for example 4 + 4 + 6 + 6 "
        "allocated across a, b, c+d joint, e; do not write a 0-mark rubric)."
    ),
}


def _owner_fallback() -> dict:
    payload = load_json(OWNER_DECISIONS, {})
    return dict(payload.get("notes_fallback") or {})


def _fallback_topics() -> set[str]:
    fallback = _owner_fallback()
    return {str(topic) for topic in fallback.get("applies_to_topics") or []}


def _retrieve_notes(question: dict) -> tuple[list[dict], list[str], str]:
    """Return (retrieved chunks, fallback topics, requested mode)."""
    tags = [str(tag) for tag in question.get("topic_tags") or []]
    fallback_set = _fallback_topics()
    fallback_topics = [tag for tag in tags if tag in fallback_set]
    covered = [tag for tag in tags if tag not in fallback_set]
    queries = [TOPIC_QUERIES.get(tag, tag.replace("_", " "))
               for tag in covered]
    if not queries and not fallback_topics:
        queries = [str(question.get("native_text") or "")[:400]]
    hits: list[dict] = []
    seen: set[tuple] = set()
    for query in queries:
        for chunk in search_notes(query, top_k=3):
            key = (chunk.get("note_id"), chunk.get("slide"))
            if key in seen:
                continue
            seen.add(key)
            hits.append(chunk)
    gets_best = lambda chunk: float(chunk.get("score") or 0)
    hits.sort(key=gets_best, reverse=True)
    hits = hits[:6]
    if not hits and not fallback_topics:
        for chunk in search_notes(
                str(question.get("native_text") or "")[:600], top_k=4):
            key = (chunk.get("note_id"), chunk.get("slide"))
            if key in seen:
                continue
            seen.add(key)
            hits.append(chunk)
    mode = "notes_fallback" if fallback_topics else "notes"
    return hits, fallback_topics, mode


def _notes_payload(question: dict) -> dict:
    hits, fallback_topics, mode = _retrieve_notes(question)
    fallback_owner = _owner_fallback()
    retrieved = [{
        "note_id": str(hit.get("note_id") or ""),
        "note_title": str(hit.get("note_title") or ""),
        "slide": int(hit.get("slide") or hit.get("page") or 0),
        "page": int(hit.get("page") or hit.get("slide") or 0),
        "score": float(hit.get("score") or 0),
        "quote": " ".join(str(hit.get("text") or "").split())[:800],
    } for hit in hits]
    fallback = None
    if mode == "notes_fallback":
        fallback = {
            "approved": bool(fallback_owner.get("approved")),
            "approved_by": str(fallback_owner.get("approved_by") or ""),
            "approved_on": str(fallback_owner.get("approved_on") or ""),
            "topics": fallback_topics,
            "rule": str(fallback_owner.get("rule") or ""),
            "disclosure": (
                "Owner-approved notes fallback (2026-12-26): this topic is "
                "not covered by the 8 supplied CSC510 lecture notes "
                f"({', '.join(fallback_topics) or 'uncovered topic'}); the "
                "answer uses standard Discrete Structures reasoning and is "
                "not claimed to be directly grounded in the notes."
            ),
        }
    return {
        "mode": mode,
        "fallback_topics": fallback_topics,
        "fallback": fallback,
        "retrieved": retrieved,
    }


def _normalise_grounding(data: dict, notes_payload: dict) -> dict:
    retrieved = list(notes_payload.get("retrieved") or [])
    valid = {(row["note_id"], int(row["slide"])): row for row in retrieved}
    raw_citations = data.get("notes_used") or data.get("citations") or []
    citations = []
    invalid = []
    for row in raw_citations if isinstance(raw_citations, list) else []:
        if not isinstance(row, dict):
            continue
        note_id = str(row.get("note_id") or "").strip()
        try:
            slide = int(row.get("slide") or row.get("page") or 0)
        except (TypeError, ValueError):
            slide = 0
        key = (note_id, slide)
        if key not in valid:
            invalid.append({"note_id": note_id, "slide": slide})
            continue
        source = valid[key]
        quote = str(row.get("quote") or "").strip() or source["quote"][:300]
        item = {
            "note_id": source["note_id"],
            "note_title": source["note_title"],
            "slide": source["slide"],
            "quote": quote[:500],
        }
        if item not in citations:
            citations.append(item)
    mode = notes_payload.get("mode") or "notes"
    source_label = "model"
    if mode == "notes" and not citations and retrieved:
        # The model was supplied these excerpts; attach the top excerpt as
        # the explicit retrieved-context citation rather than inventing one.
        top = retrieved[0]
        citations.append({
            "note_id": top["note_id"],
            "note_title": top["note_title"],
            "slide": top["slide"],
            "quote": top["quote"][:500],
        })
        source_label = "retrieved_context"
    grounding = {
        "mode": mode,
        "citations": citations,
        "retrieved": [{
            "note_id": row["note_id"],
            "note_title": row["note_title"],
            "slide": row["slide"],
            "score": row["score"],
        } for row in retrieved],
        "citation_source": source_label if mode == "notes" else "notes_fallback",
        "invalid_citations": invalid,
        "fallback": notes_payload.get("fallback"),
    }
    return grounding


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _today() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


def _raw_path(question: dict, raw_dir: Path | None = None) -> Path:
    base = raw_dir or RAW_DIR
    folder = RAW_OBJECTIVE if str(question.get("part")) == "A" else RAW_STRUCTURED
    if raw_dir is not None:
        folder = raw_dir
    return folder / f"{question['id']}.json"


def _table_text(asset: dict) -> str:
    table = asset.get("native_table") or {}
    rows = table.get("rows") or []
    if not rows:
        html_text = str(asset.get("table_html") or "")
        if not html_text:
            return ""
        text = html.unescape(re.sub(r"<[^>]+>", " ", html_text))
        return " ".join(text.split())
    lines = []
    for row in rows:
        cells = [str(cell.get("text") or "").strip() for cell in
                 row.get("cells") or []]
        lines.append(" | ".join(cells))
    return "\n".join(lines)


def _asset_text(asset: dict) -> str:
    aid = str(asset.get("id") or "")
    chunks = []
    if aid in ASSET_NOTES:
        chunks.append(ASSET_NOTES[aid])
    name = str(asset.get("owner_recreation_html") or "")
    if name:
        path = BANK / "review" / "owner_recreations" / name
        if path.is_file():
            raw = path.read_text(encoding="utf-8")
            title = re.search(r"(?is)<title>(.*?)</title>", raw)
            if title:
                chunks.append("Figure title: " + " ".join(
                    title.group(1).split()))
            raw = re.sub(r"(?is)<(script|style).*?</\1>", " ", raw)
            raw = re.sub(r"(?i)</t[dh]>", " | ", raw)
            raw = re.sub(r"(?i)</tr>", "\n", raw)
            raw = re.sub(r"(?s)<[^>]+>", " ", raw)
            visible = [" ".join(line.split()) for line in
                       html.unescape(raw).splitlines()]
            visible = [line for line in visible if line]
            if visible:
                chunks.append("Figure text: " + " / ".join(visible[:20]))
    table = _table_text(asset)
    if table:
        chunks.append("Table data:\n" + table)
    caption = str(asset.get("caption") or "").strip()
    label = str(asset.get("label") or "").strip()
    if caption and caption != label:
        chunks.append(f"Caption: {caption}")
    elif label:
        chunks.append(f"Label: {label}")
    if asset.get("kind") == "picture" and not chunks:
        chunks.append("Picture asset with no extractable text.")
    return "\n".join(chunks)


def _prompt_objective(question: dict, notes_payload: dict) -> str:
    notes_context = format_notes_context([
        {"note_id": row["note_id"], "note_title": row["note_title"],
         "page": row["slide"], "text": row["quote"]}
        for row in notes_payload.get("retrieved") or []])
    payload = {
        "question_id": question["id"],
        "source_paper": question["source_paper"],
        "marks": question.get("marks"),
        "topic_tags": question.get("topic_tags") or [],
        "question_text": question.get("native_text") or "",
        "options": question.get("options") or {},
        "assets": [{
            "id": asset.get("id"),
            "kind": asset.get("kind"),
            "text": _asset_text(asset),
        } for asset in question.get("_asset_records") or []],
        "notes_grounding_mode": notes_payload.get("mode"),
        "notes_fallback": notes_payload.get("fallback"),
        "notes_excerpts": notes_payload.get("retrieved") or [],
    }
    prompt = (
        "Answer this CSC510 Discrete Structures objective question. Choose "
        "exactly one option letter A-D. Base your explanation on the supplied "
        "lecture note excerpts when they are present and return notes_used "
        "citations in the required JSON format.\n\n"
        + json.dumps(payload, indent=2, ensure_ascii=False))
    if notes_context:
        prompt += (
            "\n\nSupplied CSC510 lecture note excerpts (cite from these "
            "only):\n" + notes_context)
    if notes_payload.get("mode") == "notes_fallback":
        prompt += (
            "\n\nNotes fallback: this topic is absent from the 8 supplied "
            "lecture notes. Set grounding_mode to notes_fallback and solve "
            "using standard Discrete Structures reasoning; do not invent "
            "note citations.")
    return prompt


def _part_labels(question: dict) -> list[str]:
    labels = []
    for part in question.get("parts") or []:
        label = str(part.get("label") or "").strip().lower()
        if label in {"answer", "whole", "whole question", "all"}:
            label = ""
        labels.append(label)
    return labels or [""]


def _prompt_structured(question: dict, notes_payload: dict) -> str:
    labels = _part_labels(question)
    parts = []
    for part, label in zip(question.get("parts") or [], labels):
        parts.append({
            "label": label,
            "marks": int(part.get("marks") or 0),
            "text": str(part.get("text") or ""),
            "subparts": [{
                "label": str(sp.get("label") or ""),
                "marks": int(sp.get("marks") or 0),
                "text": str(sp.get("text") or ""),
            } for sp in part.get("subparts") or []],
        })
    notes_context = format_notes_context([
        {"note_id": row["note_id"], "note_title": row["note_title"],
         "page": row["slide"], "text": row["quote"]}
        for row in notes_payload.get("retrieved") or []])
    payload = {
        "question_id": question["id"],
        "source_paper": question["source_paper"],
        "part": question.get("part"),
        "marks": question.get("marks"),
        "topic_tags": question.get("topic_tags") or [],
        "parts": parts,
        "question_text": question.get("native_text") or "",
        "assets": [{
            "id": asset.get("id"),
            "kind": asset.get("kind"),
            "label": asset.get("label"),
            "text": _asset_text(asset),
        } for asset in question.get("_asset_records") or []],
        "notes_grounding_mode": notes_payload.get("mode"),
        "notes_fallback": notes_payload.get("fallback"),
        "notes_excerpts": notes_payload.get("retrieved") or [],
    }
    prompt = (
        "Write the notes-grounded model answer and marking points for this "
        "CSC510 Discrete Structures structured question. The printed parts "
        "and marks are the contract; do not add or remove them. Cover every "
        "nested i), ii), ... subpart inside its parent answer.\n\n"
        + json.dumps(payload, indent=2, ensure_ascii=False))
    if notes_context:
        prompt += (
            "\n\nSupplied CSC510 lecture note excerpts (cite from these "
            "only):\n" + notes_context)
    if notes_payload.get("mode") == "notes_fallback":
        prompt += (
            "\n\nNotes fallback: this topic is absent from the 8 supplied "
            "lecture notes. Set grounding_mode to notes_fallback and solve "
            "using standard Discrete Structures reasoning; do not invent "
            "note citations.")
    hint = QUESTION_HINTS.get(str(question.get("id") or ""))
    if hint:
        prompt += "\n\n" + hint
    return prompt


def _normalise_labels(value) -> str:
    return str(value or "").strip().strip("()").strip().lower()


def _normalise_objective(question: dict, data: dict) -> tuple[dict, list[str]]:
    errors = []
    options = {str(k).upper(): str(v).strip()
               for k, v in (question.get("options") or {}).items()}
    raw = str(data.get("answer") or "").strip()
    letter = ""
    match = re.match(r"^\s*\**\(?([A-Da-d])\)?[\.\:]?(?:\s|$)", raw)
    if match:
        letter = match.group(1).upper()
    if not letter:
        lowered = raw.lower().strip(" .")
        for key, text in options.items():
            if lowered == text.lower().strip(" ."):
                letter = key
                break
    if not letter and raw.upper() in options:
        letter = raw.upper()
    if letter not in options:
        errors.append(
            f"objective answer {raw!r} does not select option A-D from "
            f"{sorted(options)}")
    explanation = str(data.get("explanation") or "").strip()
    if not explanation:
        errors.append("objective explanation is empty")
    confidence = str(data.get("confidence") or "low").lower()
    if confidence not in {"high", "medium", "low"}:
        confidence = "low"
    answer_text = options.get(letter, "")
    answer_literal = f"{letter}. {answer_text}".strip() if letter else raw
    answer_marks = int(question.get("marks") or 2)
    answer = {
        "question_type": "objective",
        "subparts": [{
            "label": "",
            "answer": answer_literal,
            "working": [explanation] if explanation else [],
            "marks": answer_marks,
            "confidence": confidence,
        }],
        "marking_points": [
            f"{answer_marks} marks: correct option {letter or '?'} — "
            f"{answer_text}"
        ],
        "marking_points_source": "objective_option",
        "confidence": confidence,
        "assumptions": str(data.get("assumptions") or "").strip(),
        "answer_letter": letter,
        "answer_text": answer_text,
        "validation_errors": errors,
    }
    return answer, errors


def _normalise_subparts(question: dict, subparts: list) -> list[dict]:
    expected = _part_labels(question)
    buckets = {label: {"answers": [], "working": [], "confidence": []}
               for label in expected}
    whole = expected == [""]
    current = expected[0] if expected else ""
    for row in subparts:
        if not isinstance(row, dict):
            continue
        raw = _normalise_labels(row.get("label"))
        if whole:
            current = ""
        elif raw and raw[0] in buckets:
            current = raw[0]
        elif raw and len(raw) > 1 and raw[:2] in buckets:
            current = raw[:2]
        if current not in buckets:
            continue
        buckets[current]["answers"].append(str(row.get("answer") or "").strip())
        buckets[current]["working"].extend(
            str(line) for line in (row.get("working") or []) if str(line))
        if row.get("confidence"):
            buckets[current]["confidence"].append(str(row["confidence"]))
    normalised = []
    for label in expected:
        bucket = buckets[label]
        answers = [value for value in bucket["answers"] if value]
        normalised.append({
            "label": label,
            "answer": "\n\n".join(answers),
            "working": bucket["working"],
            "confidence": (bucket["confidence"][0]
                           if bucket["confidence"] else ""),
        })
    return normalised


def _normalise_structured(question: dict, data: dict) -> tuple[dict, list[str]]:
    errors = []
    expected = _part_labels(question)
    subparts = data.get("subparts")
    if not isinstance(subparts, list) or not subparts:
        return {
            "question_type": "structured",
            "subparts": [],
            "marking_points": [],
            "confidence": "low",
            "assumptions": "",
            "validation_errors": ["model returned no subparts"],
        }, ["model returned no subparts"]
    if expected == [""]:
        got = [""]
    else:
        got = [_normalise_labels(row.get("label"))
               for row in subparts if isinstance(row, dict)]
        # Allow one whole-question subpart when the printed part has no
        # letter label; otherwise labels must match in order.
        if got != expected:
            errors.append(f"subpart labels {got} do not match {expected}")
    by_label = {_normalise_labels(row.get("label")): row
                for row in subparts if isinstance(row, dict)}
    for label in expected:
        row = by_label.get(label) or {}
        if not str(row.get("answer") or "").strip():
            errors.append(f"subpart {label or 'whole question'} has no answer")
    points = [str(point).strip() for point in
              (data.get("marking_points") or []) if str(point).strip()]
    if not points:
        errors.append("marking_points is empty")
    else:
        target = int(question.get("marks") or 0)
        if _marking_total(points) != target:
            errors.append(
                f"marking_points total {_marking_total(points)} != {target}")
        for point in points:
            if not re.match(r"^\s*\d+\s+marks?\b", point, re.I):
                errors.append(f"marking point lacks leading mark value: "
                              f"{point[:60]!r}")
    confidence = str(data.get("confidence") or "low").lower()
    if confidence not in {"high", "medium", "low"}:
        confidence = "low"
    part_marks = {label: int(part.get("marks") or 0)
                  for part, label in zip(question.get("parts") or [],
                                         _part_labels(question))}
    normalised_subparts = _normalise_subparts(question, subparts)
    answer = {
        "question_type": "structured",
        "subparts": [{
            "label": row["label"],
            "answer": row["answer"],
            "working": row["working"],
            "marks": part_marks.get(row["label"], 0),
            "confidence": str(row.get("confidence") or confidence),
        } for row in normalised_subparts],
        "marking_points": points,
        "confidence": confidence,
        "assumptions": str(data.get("assumptions") or "").strip(),
        "validation_errors": errors,
    }
    return answer, errors


def _marking_value(point: str) -> int:
    match = re.match(r"^\s*(\d+)\s+marks?\b", str(point), re.I)
    return int(match.group(1)) if match else 0


def _marking_total(points: list) -> int:
    return sum(_marking_value(point) for point in points)


def _part_level_points(question: dict, answer: dict) -> list[str]:
    subparts = {str(row.get("label") or "").lower(): row
                for row in answer.get("subparts") or []}
    labels = _part_labels(question)
    points = []
    parts = list(question.get("parts") or [])
    for part, label in zip(parts, labels):
        marks = int(part.get("marks") or 0)
        if marks <= 0:
            continue
        row = subparts.get(label.lower()) or {}
        text = " ".join(str(row.get("answer") or "").split())
        first = re.split(r"(?<=[.!?])\s+", text, maxsplit=1)[0] if text else ""
        first = re.sub(r"[|#*`]", "", first)[:220].strip()
        if not first:
            first = "complete correct answer covering the printed part"
        points.append(
            f"{marks} marks: part {label or 'whole question'} — {first}")
    if not points:
        total = int(question.get("marks") or 0)
        points = [f"{total} marks: complete correct answer"]
    return points


def _answer_unusable(value) -> bool:
    text = " ".join(str(value or "").lower().split())
    if not text:
        return True
    if text.startswith(("cannot determine", "cannot be determined",
                        "insufficient information", "not enough information")):
        return True
    return any(phrase in text for phrase in (
        "is missing from the question", "are missing from the question",
        "question is incomplete", "question text is incomplete",
        "not fully printed", "not printed in the question",
        "cannot be answered because", "unable to answer",
        "i cannot answer", "i can't answer",
    ))


def generate_one(question: dict, *, force: bool = False,
                 raw_dir: Path | None = None) -> dict:
    qid = question["id"]
    path = _raw_path(question, raw_dir)
    if path.is_file() and not force:
        try:
            cached = json.loads(path.read_text(encoding="utf-8"))
            if cached.get("answer"):
                return cached
        except Exception:
            pass
    objective = str(question.get("part")) == "A"
    system = OBJECTIVE_SYSTEM if objective else STRUCTURED_SYSTEM
    notes_payload = _notes_payload(question)
    prompt = (_prompt_objective(question, notes_payload) if objective
              else _prompt_structured(question, notes_payload))
    max_tokens = 1200 if objective else 12000
    result = None
    usage = Usage()
    answer = {}
    errors = []
    for attempt in range(1, 3):
        request_prompt = prompt
        if attempt > 1 and errors:
            request_prompt += (
                "\n\nYour previous JSON failed validation: "
                + "; ".join(errors[:5])
                + ". Return a corrected JSON object following every rule.")
        result = chat_json_result(
            system, request_prompt, model=MODEL, temperature=0.1,
            max_tokens=max_tokens, usage=usage)
        data = result.data
        if objective:
            answer, errors = _normalise_objective(question, data)
        else:
            answer, errors = _normalise_structured(question, data)
        grounding = _normalise_grounding(data, notes_payload)
        if not errors:
            break
    answer["notes_grounding"] = grounding
    answer["answer_id"] = f"ANS-{qid}"
    answer["question_id"] = qid
    answer["provenance"] = "model_unofficial"
    if grounding.get("mode") == "notes_fallback":
        ground_label = "notes_fallback (owner-approved 2026-12-26)"
    else:
        cites = grounding.get("citations") or []
        ground_label = ("notes: " + "; ".join(
            f"{row['note_id']} slide {row['slide']}" for row in cites[:2])
            if cites else "notes")
    answer["source"] = (
        f"model: {result.model}; grounding: {ground_label}; "
        f"cached {_today()}")
    answer["reviewed_by"] = ""
    answer["reviewed_on"] = ""
    answer["usable"] = not any(
        _answer_unusable(row.get("answer"))
        for row in answer.get("subparts") or [])
    answer["usable_reason"] = (
        "" if answer["usable"] else "incomplete or unusable answer text")
    usage = result.usage.as_dict() if result is not None else {}
    payload = {
        "schema_version": 1,
        "subject": SUBJECT,
        "question_id": qid,
        "generated_on": _now(),
        "model": result.model if result is not None else "",
        "attempts": attempt,
        "usage": usage,
        "answer": answer,
        "raw": result.raw if result is not None else "",
    }
    save_json(path, payload)
    return payload


def _questions(*, limit: int | None = None, part: str | None = None,
               question_ids: list[str] | None = None) -> list[dict]:
    store = BankStore(BANK)
    assets = {str(row["id"]): row for row in store.assets()}
    rows = []
    for row in store.questions():
        if row.get("status") != "approved":
            continue
        if part and str(row.get("part")) != str(part).upper():
            continue
        row = dict(row)
        row["_asset_records"] = [
            assets[aid] for aid in row.get("assets") or [] if aid in assets]
        rows.append(row)
    if question_ids:
        wanted = {code.upper() for code in question_ids}
        rows = [row for row in rows
                if str(row.get("id")).upper() in wanted]
    rows.sort(key=lambda row: str(row.get("id")))
    if limit is not None:
        rows = rows[:int(limit)]
    return rows


def aggregate() -> dict:
    store = BankStore(BANK)
    approved = {str(row["id"]): row for row in store.questions()
                if row.get("status") == "approved"}
    by_qid = {}
    all_usage: list[dict] = []
    errors = []
    total_cost = 0.0
    model_seen = ""
    for qid in sorted(approved):
        question = approved[qid]
        path = _raw_path(question)
        if not path.is_file():
            continue
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except Exception as exc:
            errors.append({"question_id": qid, "error": str(exc)})
            continue
        answer = payload.get("answer") or {}
        if not answer:
            continue
        model_seen = str(payload.get("model") or model_seen)
        usage = payload.get("usage") or {}
        cost = float(usage.get("cost_usd") or 0)
        total_cost += cost
        all_usage.append({
            "question_id": qid,
            "model": payload.get("model") or "",
            "prompt_tokens": int(usage.get("prompt_tokens") or 0),
            "completion_tokens": int(usage.get("completion_tokens") or 0),
            "cost_usd": cost,
            "attempts": payload.get("attempts", 1),
        })
        target = int(question.get("marks") or 0)
        if answer.get("question_type") == "objective":
            letter = str(answer.get("answer_letter") or "")
            if letter not in (question.get("options") or {}):
                errors.append({"question_id": qid,
                               "error": "invalid objective option"})
            objective_marks = int(question.get("marks") or 2)
            answer["marking_points"] = [
                f"{objective_marks} marks: correct option "
                f"{letter or '?'} — {(question.get('options') or {}).get(letter, '')}"
            ]
            answer["marking_points_source"] = "objective_option"
            answer["marking_points_total"] = objective_marks
            answer["marking_points_balanced"] = target == objective_marks
        else:
            detailed = list(answer.get("marking_points") or [])
            if (_marking_total(detailed) != target
                    or any(_marking_value(point) <= 0 for point in detailed)):
                errors.append({"question_id": qid,
                               "error": f"marking points total "
                                        f"{_marking_total(detailed)} != {target}"
                                        "; part allocation used"})
                answer["marking_guidance"] = detailed
                answer["marking_points"] = _part_level_points(
                    question, answer)
                answer["marking_points_source"] = "part_allocation"
            else:
                answer["marking_points_source"] = "model_detailed"
            answer["marking_points_total"] = _marking_total(
                answer.get("marking_points") or [])
            answer["marking_points_balanced"] = (
                answer["marking_points_total"] == target)
            answer["marking_allocation"] = [
                {"label": part.get("label"), "marks": part.get("marks")}
                for part in question.get("parts") or []]
        validation_errors = list(answer.get("validation_errors") or [])
        # Marking-total issues are repaired above; label/answer issues remain.
        blocking_errors = [
            item for item in validation_errors
            if not item.startswith("marking_points")
            and not item.startswith("marking point lacks")]
        answer["validation_errors"] = blocking_errors
        answer["usable"] = (
            not blocking_errors
            and bool(answer.get("subparts"))
            and not any(_answer_unusable(row.get("answer"))
                        for row in answer.get("subparts") or []))
        answer["usable_reason"] = (
            "" if answer["usable"] else
            "; ".join(blocking_errors) or "incomplete or unusable answer")
        by_qid[qid] = answer
    missing = sorted(set(approved) - set(by_qid))
    unusable = sorted(qid for qid, answer in by_qid.items()
                      if not answer.get("usable"))
    provenance = {"official": 0, "solver_verified": 0,
                  "model_unofficial": 0, "human_checked": 0}
    notes_mode_counts = {"notes": 0, "notes_fallback": 0}
    fallback_questions = []
    notes_missing_citations = []
    citation_sources = {"model": 0, "retrieved_context": 0,
                        "notes_fallback": 0}
    for qid, answer in by_qid.items():
        provenance[str(answer.get("provenance"))] = provenance.get(
            str(answer.get("provenance")), 0) + 1
        grounding = answer.get("notes_grounding") or {}
        mode = str(grounding.get("mode") or "")
        if mode in notes_mode_counts:
            notes_mode_counts[mode] += 1
        if mode == "notes_fallback":
            fallback_questions.append(qid)
        if mode == "notes" and not grounding.get("citations"):
            notes_missing_citations.append(qid)
        source_kind = str(grounding.get("citation_source") or "")
        if source_kind in citation_sources:
            citation_sources[source_kind] += 1
    save_json(BANK / "answers.json", {
        "schema_version": 1,
        "subject": SUBJECT,
        "by_qid": by_qid,
    })
    save_json(LEDGER, {
        "subject": SUBJECT,
        "generated_on": _now(),
        "model": model_seen,
        "cost_usd": round(total_cost, 6),
        "calls": len(all_usage),
        "prompt_tokens": sum(row["prompt_tokens"] for row in all_usage),
        "completion_tokens": sum(row["completion_tokens"] for row in all_usage),
        "by_question": all_usage,
    })
    report = {
        "schema_version": 2,
        "subject": SUBJECT,
        "generated_on": _now(),
        "questions": len(approved),
        "answered": len(by_qid),
        "usable": sum(1 for answer in by_qid.values()
                      if answer.get("usable")),
        "provenance": provenance,
        "validation_errors": errors,
        "missing": missing,
        "unusable": unusable,
        "marking_points_replaced_with_part_allocation": [
            qid for qid, answer in by_qid.items()
            if answer.get("marking_points_source") == "part_allocation"],
        "notes_grounding": {
            "mode_counts": notes_mode_counts,
            "fallback_questions": sorted(fallback_questions),
            "missing_citations": sorted(notes_missing_citations),
            "citation_sources": citation_sources,
            "fallback_approval": _owner_fallback(),
        },
        "cost_usd": round(total_cost, 6),
        "model": model_seen,
        "ledger": str(LEDGER),
    }
    save_json(REPORT, report)
    _write_v4_report(report)
    _update_lifecycle(report)
    return report


def _write_v4_report(report: dict) -> None:
    lines = [
        "# CSC510 V4 — notes-grounded answers",
        "",
        f"Generated: {report['generated_on']}",
        "",
        f"- Approved questions: {report['questions']}",
        f"- Answered: {report['answered']}",
        f"- Usable: {report['usable']}",
        f"- Missing: {len(report['missing'])}",
        f"- Unusable: {len(report['unusable'])}",
        f"- Provenance: {json.dumps(report['provenance'])}",
        f"- Model: {report['model']}",
        f"- Cost: ${report['cost_usd']:.6f}",
        f"- Marking points replaced with part allocation: "
        f"{len(report['marking_points_replaced_with_part_allocation'])}",
        f"- Notes-grounded answers (mode notes): "
        f"{report['notes_grounding']['mode_counts'].get('notes', 0)}",
        f"- Owner-approved notes fallback answers: "
        f"{report['notes_grounding']['mode_counts'].get('notes_fallback', 0)}",
        f"- Notes answers missing citations: "
        f"{len(report['notes_grounding']['missing_citations'])}",
        "",
        "All answers are model_unofficial; no official CSC510 marking scheme "
        "was supplied. Answers are grounded in the MinerU-parsed CSC510 "
        "lecture notes corpus (8 notes, 172 chunks) with structured "
        "citations (note title + slide/page + quote). For topics absent from "
        "the notes (grammars/automata and Hoare-triple program correctness), "
        "the owner-approved notes fallback (2026-12-26) is recorded with an "
        "explicit disclosure. Part A answers carry the chosen option and a "
        "concise explanation; structured answers cover every printed part "
        "with worked Markdown and marking points summing to the printed "
        "total.",
        "",
    ]
    if report["notes_grounding"]["fallback_questions"]:
        lines += [
            "## Notes fallback questions",
            "",
            *[f"- `{qid}`" for qid in
              report["notes_grounding"]["fallback_questions"]],
            "",
        ]
    if report["missing"]:
        lines += ["## Missing", ""] + [
            f"- `{qid}`" for qid in report["missing"]] + [""]
    if report["unusable"]:
        lines += ["## Unusable", ""] + [
            f"- `{qid}`" for qid in report["unusable"]] + [""]
    if report["validation_errors"]:
        lines += ["## Validation notes", ""]
        for row in report["validation_errors"][:50]:
            lines.append(f"- `{row['question_id']}`: {row['error']}")
        lines.append("")
    lines += [
        "## Files",
        "",
        "- `data/tracking/csc510/bank/answers.json`",
        "- `data/tracking/csc510/bank/answers_report.json`",
        "- `data/tracking/csc510/answers/cost_ledger.json`",
        "- `data/tracking/csc510/answers/raw/`",
        "",
    ]
    V4_REPORT.write_text("\n".join(lines), encoding="utf-8")


def _update_lifecycle(report: dict) -> None:
    state = load_json(LIFECYCLE, {})
    if not state:
        return
    stage = state.setdefault("stages", {}).setdefault("V4_answers", {})
    complete = (
        report["answered"] == report["questions"]
        and report["usable"] == report["questions"]
        and not report["missing"])
    stage["status"] = "done" if complete else "in_progress"
    stage["evidence"] = [
        "data/tracking/csc510/bank/answers.json",
        "data/tracking/csc510/bank/answers_report.json",
        "data/tracking/csc510/V4_REPORT.md",
        "data/tracking/csc510/answers/cost_ledger.json",
        "data/tracking/csc510/answers/raw/",
    ]
    stage["llm_cost_usd"] = round(float(report["cost_usd"]), 6)
    stage["blockers"] = [] if complete else [
        "Unanswered or unusable V4 answers remain."]
    stage["notes"] = (
        f"V4 answers: {report['answered']}/{report['questions']} answered, "
        f"{report['usable']} usable, all model_unofficial (no official CSC510 "
        f"scheme); model {report['model']}; cost ${report['cost_usd']:.6f}; "
        f"notes grounding modes {report['notes_grounding']['mode_counts']}.")
    state["answers"] = dict(report["provenance"])
    state["updated"] = _now()
    by_stage = state.setdefault("llm_cost", {}).setdefault("by_stage", {})
    by_stage["V4_answers"] = round(float(report["cost_usd"]), 6)
    state["llm_cost"]["total_usd"] = round(
        sum(float(value or 0) for value in by_stage.values()), 6)
    if complete:
        state["stop_reason"] = "V4 answers done; V5 seeds 1-3 next."
    save_json(LIFECYCLE, state)


def generate(*, limit: int | None = None, workers: int = 5,
             cost_cap: float = 5.0, force: bool = False,
             part: str | None = None,
             question_ids: list[str] | None = None) -> dict:
    questions = _questions(limit=limit, part=part,
                           question_ids=question_ids)
    RAW_OBJECTIVE.mkdir(parents=True, exist_ok=True)
    RAW_STRUCTURED.mkdir(parents=True, exist_ok=True)
    total_cost = 0.0
    done = []
    failed = []
    with ThreadPoolExecutor(max_workers=max(1, int(workers))) as pool:
        futures = {
            pool.submit(generate_one, question, force=force): question
            for question in questions}
        for future in as_completed(futures):
            question = futures[future]
            try:
                payload = future.result()
                cost = float((payload.get("usage") or {}).get("cost_usd") or 0)
                total_cost += cost
                done.append(question["id"])
                answer_ok = (payload.get("answer") or {}).get("usable", True)
                print(f"{question['id']}: ${cost:.5f} "
                      f"{'ok' if answer_ok else 'CHECK'}", flush=True)
            except Exception as error:
                failed.append({"question_id": question["id"],
                               "error": f"{type(error).__name__}: {error}"})
                print(f"{question['id']}: FAILED {error}", flush=True)
            if total_cost > cost_cap:
                for pending in futures:
                    pending.cancel()
                break
    report = aggregate()
    report["run"] = {
        "requested": len(questions),
        "done": len(done),
        "failed": failed,
        "run_cost_usd": round(total_cost, 6),
        "cost_cap_usd": cost_cap,
        "workers": workers,
        "finished_on": _now(),
    }
    save_json(REPORT, report)
    return report


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument("--workers", type=int, default=5)
    parser.add_argument("--cost-cap", type=float, default=5.0)
    parser.add_argument("--force", action="store_true")
    parser.add_argument("--part", choices=["A", "B"], default=None)
    parser.add_argument("--question-ids", nargs="*", default=None)
    parser.add_argument("--aggregate-only", action="store_true")
    args = parser.parse_args()
    if args.aggregate_only:
        report = aggregate()
    else:
        report = generate(
            limit=args.limit, workers=args.workers, cost_cap=args.cost_cap,
            force=args.force, part=args.part,
            question_ids=args.question_ids)
    print(json.dumps({
        "questions": report["questions"],
        "answered": report["answered"],
        "usable": report["usable"],
        "missing": report["missing"],
        "unusable": report["unusable"],
        "cost_usd": report["cost_usd"],
        "model": report["model"],
        "run": report.get("run"),
    }, indent=2))


if __name__ == "__main__":
    main()
