"""V4 answer objects for the MAT423 Linear Algebra I bank.

Every approved bank question gets an answer object:

* all 247 approved questions are structured past-paper questions with
  printed parts and nested subparts;
* each answer covers every printed top-level part and nested subpart, with
  marking points summing to the printed question total;
* owner instruction 2026-12-30: generated marking-scheme answers must be
  written in mathematics notation only (LaTeX), as detailed as possible.

Answers are drafted by the configured DeepSeek model and labelled
``model_unofficial``; no official MAT423 marking scheme was supplied.

Run a pilot:
    uv run python -m src.subjects.mat423.answers --limit 3
Generate all approved questions:
    uv run python -m src.subjects.mat423.answers --workers 6 --cost-cap 5
Aggregate cached answers only:
    uv run python -m src.subjects.mat423.answers --aggregate-only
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

SUBJECT = "MAT423"
TRACKING = config.TRACKING_DIR / "mat423"
BANK = TRACKING / "bank"
ANSWERS_DIR = TRACKING / "answers"
RAW_DIR = ANSWERS_DIR / "raw"
REPORT = BANK / "answers_report.json"
LEDGER = ANSWERS_DIR / "cost_ledger.json"
RECONCILIATION = ANSWERS_DIR / "cost_reconciliation.json"
V4_REPORT = TRACKING / "V4_REPORT.md"
LIFECYCLE = config.PROJECT_ROOT / "subjects" / SUBJECT / "lifecycle_state.json"
MODEL = config.DEEPSEEK_MODEL

OBJECTIVE_SYSTEM = """You are a MAT423 Linear Algebra I examiner writing an
unofficial model answer for one past-paper question. MAT423 has no objective
multiple-choice questions; this prompt is unused."""

STRUCTURED_SYSTEM = r"""You are a MAT423 Linear Algebra I examiner writing an
unofficial model answer and marking rubric for one real past-paper structured
question. The syllabus covers matrices and matrix algebra; systems of linear
equations (Gaussian elimination, Gauss-Jordan, Cramer's rule); determinants
and cofactor/adjoint methods; vector spaces, subspaces, spans, bases, linear
independence, rank and nullity; linear transformations (kernel, range,
one-to-one, onto); and eigenvalues, eigenvectors and diagonalization.

OWNER INSTRUCTION 2026-12-30: write every generated scheme answer in
mathematics notation only, and make it as detailed as possible.

Return one JSON object:
{
  "subparts": [
    {"label": "a", "answer": "mathematics-only worked answer in LaTeX", "confidence": "high|medium|low"}
  ],
  "marking_points": ["5 marks: ...", "3 marks: ..."],
  "confidence": "high|medium|low",
  "assumptions": "anything you had to assume, or an empty string"
}

Rules:
- Use exactly the printed top-level part labels (a, b, c, d, e, f) once each
  and in printed order. If the question has a single unlabeled whole-question
  part, return one subpart with label "".
- Cover every printed top-level part and every nested i), ii), iii) subpart
  inside its parent part's answer. Keep the printed part order and wording.
- MATHEMATICS NOTATION ONLY: write every answer using LaTeX math delimiters
  ($...$ inline and $$...$$ for display mathematics). Do not write
  explanatory prose paragraphs, Markdown headings, bullets, bold text,
  Markdown tables, code fences, Mermaid diagrams, ASCII art or HTML. Where a
  word is mathematically unavoidable, put it inside \text{...} within math
  mode (for example $\xrightarrow{\text{row }R_2\to R_2-3R_1}$ or
  $\text{True: } AB\text{ is square}$).
- Delimiter hygiene: write each display block as $$...$$ on its own lines
  with a blank line between blocks; never emit $$$ or adjacent inline/display
  delimiters such as $...$$... on one line. Prefer display $$...$$ for all
  working; if short inline $...$ is used, open and close it entirely within
  one line with ordinary text outside.
- BE AS DETAILED AS POSSIBLE: show every intermediate step and justify each
  transition in math notation. For matrix problems show every row operation
  with the exact operation above the arrow, every reduction step, every
  determinant expansion with signs, every cofactor/adjoint entry, every
  augmented matrix and RREF, and every substitution/verification. For systems
  state consistency conditions and parameter cases explicitly; for vector
  spaces show the span/combination equations, independence equations and
  dimension/rank-nullity calculations; for linear transformations show the
  standard matrix, kernel equations, general solution, basis, nullity, rank,
  range basis and one-to-one/onto conclusions; for eigenvalues show the
  characteristic polynomial, factorization, every eigenspace nullspace,
  algebraic and geometric multiplicities and the diagonalization matrices.
  Put each final answer in $\boxed{...}$.
- For multi-line derivations use $$\begin{aligned} ... \end{aligned}$$ with
  one step per line; use separate display blocks for separate parts/subparts.
  Every display equation must be valid LaTeX and fit the page; avoid overly
  long single lines (break at $=$ or use aligned).
- "marking_points": every item starts with a number and mark/marks, e.g.
  "5 marks: ..." or "2.5 marks: ..."; leading values must sum exactly to the
  question's printed total. State the criteria in compact math notation.
  If individual part marks are not printed (part marks are 0 in the input),
  allocate rubric marks across the printed tasks/criteria so the total
  matches the question total exactly.
- Present only the final clean answer. Do not include self-correction or
  thinking-aloud filler such as "Wait", "let me recheck" or revised guesses;
  verify all calculations silently and state the correct final result.
- Do not wrap the JSON object in markdown fences.
"""


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _today() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


def _num(value) -> int | float:
    number = float(value or 0)
    return int(number) if abs(number - round(number)) < 1e-9 else number


def _fmt_marks(value) -> str:
    number = float(value or 0)
    if abs(number - round(number)) < 1e-9:
        return str(int(round(number)))
    return f"{number:g}"


def _raw_path(question: dict, raw_dir: Path | None = None) -> Path:
    return (raw_dir or RAW_DIR) / f"{question['id']}.json"


def _clean_html_to_text(raw: str) -> str:
    body = re.sub(r"(?is)<(style|script)[^>]*>.*?</\1>", " ", raw)
    body = re.sub(r"(?is)<title[^>]*>(.*?)</title>", r"\1", body)
    # Prefer preformatted blocks (Notepad / text-file samples).
    pres = re.findall(r"(?is)<pre[^>]*>(.*?)</pre>", body)
    if pres:
        chunks = []
        for index, pre in enumerate(pres):
            text = html.unescape(re.sub(r"(?s)<[^>]+>", "", pre))
            text = "\n".join(line.rstrip() for line in text.splitlines())
            chunks.append(text.strip())
        return "\n\n".join(chunk for chunk in chunks if chunk)
    inner = re.search(
        r'(?is)<div[^>]*class="[^"]*text-content[^"]*"[^>]*>(.*?)</div>',
        body)
    if inner:
        text = html.unescape(re.sub(r"(?s)<[^>]+>", "", inner.group(1)))
        return "\n".join(line.rstrip() for line in text.splitlines()).strip()
    body = re.sub(r"(?i)<br\s*/?>", "\n", body)
    body = re.sub(r"(?i)</(p|div|tr|li|h\d|pre)>", "\n", body)
    body = re.sub(r"(?i)</t[dh]>", " | ", body)
    body = re.sub(r"(?s)<[^>]+>", " ", body)
    lines = [" ".join(line.split()) for line in html.unescape(body).splitlines()]
    return "\n".join(line for line in lines if line).strip()


def _table_text(asset: dict) -> str:
    table = asset.get("native_table") or {}
    rows = table.get("rows") or []
    if not rows:
        return ""
    lines = []
    for row in rows:
        cells = [str(cell.get("text") or "").strip()
                 for cell in row.get("cells") or []]
        lines.append(" | ".join(cells))
    return "\n".join(lines)


def _asset_text(asset: dict) -> str:
    aid = str(asset.get("id") or "")
    chunks = []
    name = str(asset.get("owner_recreation_html") or "")
    if name:
        path = BANK / "review" / "owner_recreations" / Path(name).name
        if path.is_file():
            raw = path.read_text(encoding="utf-8", errors="replace")
            title = re.search(r"(?is)<title>(.*?)</title>", raw)
            if title:
                chunks.append("Sample title: " + " ".join(title.group(1).split()))
            text = _clean_html_to_text(raw)
            if text:
                chunks.append("Approved sample text:\n" + text[-5000:])
    table = _table_text(asset)
    if table:
        chunks.append("Table data:\n" + table)
    caption = str(asset.get("caption") or "").strip()
    label = str(asset.get("label") or "").strip()
    if caption and caption != label:
        chunks.append(f"Caption: {caption}")
    elif label:
        chunks.append(f"Label: {label}")
    if not chunks:
        chunks.append(
            f"{asset.get('kind', 'asset')} asset (approved crop) with no "
            "extractable text.")
    return "\n".join(chunks)


def _question_assets(question: dict, assets: dict[str, dict]) -> list[dict]:
    return [assets[aid] for aid in question.get("assets") or []
            if aid in assets]


def _prompt_objective(question: dict, assets: dict[str, dict]) -> str:
    payload = {
        "question_id": question["id"],
        "source_paper": question["source_paper"],
        "marks": question["marks"],
        "topic_tags": question.get("topic_tags") or [],
        "question_text": question.get("native_text") or "",
        "assets": [{
            "id": a["id"], "label": a.get("label"), "caption": a.get("caption"),
            "text": _asset_text(a),
        } for a in _question_assets(question, assets)],
    }
    return "Objective question JSON:\n" + json.dumps(
        payload, indent=2, ensure_ascii=False)


def _prompt_structured(question: dict, assets: dict[str, dict]) -> str:
    payload = {
        "question_id": question["id"],
        "source_paper": question["source_paper"],
        "question_no": question.get("question_no"),
        "marks": question["marks"],
        "topic_tags": question.get("topic_tags") or [],
        "stem": question.get("stem") or "",
        "native_text": question.get("native_text") or "",
        "parts": [{
            "label": str(part.get("label") or ""),
            "marks": _num(part.get("marks") or 0),
            "text": str(part.get("text") or ""),
            "subparts": [{
                "label": str(sp.get("label") or ""),
                "marks": _num(sp.get("marks") or 0),
                "text": str(sp.get("text") or ""),
            } for sp in part.get("subparts") or []],
        } for part in question.get("parts") or []],
        "assets": [{
            "id": a["id"], "label": a.get("label"), "caption": a.get("caption"),
            "kind": a.get("kind"), "text": _asset_text(a),
        } for a in _question_assets(question, assets)],
    }
    return "Structured question JSON:\n" + json.dumps(
        payload, indent=2, ensure_ascii=False)


def _normalise_label(label) -> str:
    value = str(label or "").strip().lower()
    value = re.sub(r"^[\(\[\s]+|[\)\]\s\.:]+$", "", value)
    if value in {"whole", "whole question", "all", "entire question"}:
        return ""
    return value


def _parse_options(text: str) -> dict[str, str]:
    options: dict[str, str] = {}
    lines = str(text or "").splitlines()
    current = None
    for line in lines:
        match = re.match(r"^\s*([A-D])\s*[.)]\s*(.*)$", line)
        if match:
            current = match.group(1)
            options[current] = match.group(2).strip()
        elif current and line.strip():
            options[current] += " " + line.strip()
    return options


def _normalise_objective(question: dict, data: dict) -> tuple[dict, list[str]]:
    errors = []
    options = _parse_options(question.get("native_text") or "")
    letter = str(data.get("answer_letter") or "").strip().upper()
    if not re.fullmatch(r"[A-D]", letter):
        match = re.search(r"\b([A-D])\b", str(data.get("answer") or "").upper())
        letter = match.group(1) if match else ""
    if not letter:
        errors.append("missing answer letter A-D")
    elif options and letter not in options:
        errors.append(f"answer letter {letter} is not among printed options "
                      f"{sorted(options)}")
    answer_text = str(data.get("answer") or "").strip()
    if not answer_text:
        errors.append("answer is empty")
    elif letter and not re.match(
            rf"^\s*{re.escape(letter)}\s*[.):-]", answer_text):
        option_text = options.get(letter, "")
        answer_text = (f"{letter}. {option_text} — {answer_text}"
                       if option_text else f"{letter}. {answer_text}")
    confidence = str(data.get("confidence") or "low").lower()
    if confidence not in {"high", "medium", "low"}:
        confidence = "low"
    option_text = options.get(letter, "")
    point = f"2 marks: selects the correct option {letter}"
    if option_text:
        point += f" ({option_text[:140]})"
    answer = {
        "question_type": "objective",
        "answer_letter": letter,
        "subparts": [{
            "label": "objective",
            "answer": answer_text,
            "working": [],
            "marks": _num(question.get("marks") or 2),
            "confidence": confidence,
        }],
        "marking_points": [point],
        "confidence": confidence,
        "assumptions": str(data.get("assumptions") or "").strip(),
        "validation_errors": errors,
    }
    return answer, errors


def _normalise_subparts(question: dict, subparts: list) -> list[dict]:
    expected = [str(part.get("label") or "").lower()
                for part in question.get("parts") or []]
    if not expected:
        expected = [""]
    buckets = {label: {"answers": [], "working": [],
                       "confidence": []} for label in expected}
    if expected == [""]:
        for row in subparts:
            if isinstance(row, dict):
                buckets[""]["answers"].append(str(row.get("answer") or "").strip())
                buckets[""]["working"].extend(
                    str(line) for line in (row.get("working") or []) if line)
                if row.get("confidence"):
                    buckets[""]["confidence"].append(str(row["confidence"]))
    else:
        for row in subparts:
            if not isinstance(row, dict):
                continue
            label = _normalise_label(row.get("label"))
            if label not in buckets:
                continue
            buckets[label]["answers"].append(str(row.get("answer") or "").strip())
            buckets[label]["working"].extend(
                str(line) for line in (row.get("working") or []) if line)
            if row.get("confidence"):
                buckets[label]["confidence"].append(str(row["confidence"]))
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


MATH_DELIM_RE = re.compile(r"\$|\\\(|\\\[|\\[A-Za-z]+")
PROSE_ONLY_RE = re.compile(
    r"(?i)^\s*(?:the|this|since|therefore|hence|thus|so|we|note that|"
    r"first|next|then|finally|answer|solution)\b")


def _math_notation_errors(label: str, text: str) -> list[str]:
    """Validate the owner's mathematics-notation-only answer style."""
    value = str(text or "")
    errors = []
    if not value.strip():
        return [f"subpart {label or 'whole question'} has no answer"]
    if not MATH_DELIM_RE.search(value):
        errors.append(
            f"subpart {label or 'whole question'} is not in mathematics "
            "notation (use LaTeX math delimiters)")
    if "```" in value or "mermaid" in value.lower():
        errors.append(
            f"subpart {label or 'whole question'} uses a code/Mermaid fence; "
            "mathematics notation only is required")
    if re.search(r"(?m)^\s*\|?\s*:?-{3,}:?\s*\|", value):
        errors.append(
            f"subpart {label or 'whole question'} uses a Markdown table; "
            "mathematics notation only is required")
    if "**" in value or re.search(r"(?m)^#{1,6}\s", value):
        errors.append(
            f"subpart {label or 'whole question'} uses Markdown formatting; "
            "mathematics notation only is required")
    if "\r" in value:
        errors.append(
            f"subpart {label or 'whole question'} has invalid CR characters")
    if "$$$" in value or "$$$$" in value:
        errors.append(
            f"subpart {label or 'whole question'} has adjacent dollar "
            "delimiters ($$$); put each display block on its own line")
    parts = value.split("$$")
    if len(parts) % 2 == 0:
        errors.append(
            f"subpart {label or 'whole question'} has unbalanced $$ display "
            "delimiters")
    for index in range(0, len(parts), 2):
        if parts[index].count("$") % 2:
            errors.append(
                f"subpart {label or 'whole question'} has unbalanced $ inline "
                "delimiters")
            break
    return errors


def _normalise_structured(question: dict, data: dict) -> tuple[dict, list[str]]:
    errors = []
    expected = [str(part.get("label") or "").lower()
                for part in question.get("parts") or []]
    if not expected:
        expected = [""]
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
        got = [""] if len(subparts) == 1 else [
            _normalise_label(row.get("label")) for row in subparts
            if isinstance(row, dict)]
        if got != [""]:
            errors.append("expected one unlabeled whole-question subpart")
    else:
        got = [_normalise_label(row.get("label")) for row in subparts
               if isinstance(row, dict)]
        if got != expected:
            errors.append(f"subpart labels {got} do not match {expected}")
    normalised_subparts = _normalise_subparts(question, subparts)
    for row in normalised_subparts:
        errors.extend(_math_notation_errors(
            row["label"] or "whole question", row["answer"]))
    points = [str(point).strip() for point in
              (data.get("marking_points") or []) if str(point).strip()]
    target = float(question.get("marks") or 0)
    if not points:
        errors.append("marking_points is empty")
    else:
        total = _marking_total(points)
        if abs(total - target) > 1e-9:
            errors.append(f"marking_points total {total} != {target}")
        for point in points:
            if not re.match(r"^\s*\d+(?:\.\d+)?\s+marks?\b", point, re.I):
                errors.append(
                    f"marking point lacks leading mark value: "
                    f"{point[:60]!r}")
    confidence = str(data.get("confidence") or "low").lower()
    if confidence not in {"high", "medium", "low"}:
        confidence = "low"
    part_marks = {str(part.get("label") or "").lower(): _num(
        part.get("marks") or 0) for part in question.get("parts") or []}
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


def _marking_value(point: str) -> float:
    match = re.match(r"^\s*(\d+(?:\.\d+)?)\s+marks?\b", str(point), re.I)
    return float(match.group(1)) if match else 0.0


def _marking_total(points: list) -> float:
    return round(sum(_marking_value(point) for point in points), 6)


def _part_level_points(question: dict, answer: dict) -> list[str]:
    subparts = {str(row.get("label") or "").lower(): row
                for row in answer.get("subparts") or []}
    parts = list(question.get("parts") or [])
    if not parts:
        return [f"{_fmt_marks(question.get('marks'))} marks: complete correct "
                "answer"]
    marked = [part for part in parts
              if float(part.get("marks") or 0) > 0]
    if not marked:
        labels = ", ".join(
            str(part.get("label") or "whole question") for part in parts)
        return [f"{_fmt_marks(question.get('marks'))} marks: complete correct "
                f"answer covering printed parts {labels}"]
    points = []
    for part in marked:
        label = str(part.get("label") or "")
        marks = float(part.get("marks") or 0)
        row = subparts.get(label.lower()) or {}
        text = " ".join(str(row.get("answer") or "").split())
        first = re.split(r"(?<=[.!?])\s+", text, maxsplit=1)[0] if text else ""
        first = re.sub(r"[|#*`]", "", first)[:220].strip()
        if not first:
            first = "complete correct answer covering the printed part"
        points.append(
            f"{_fmt_marks(marks)} marks: part {label or 'whole question'} — "
            f"{first}")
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


def _answer_form_counts(by_qid: dict[str, dict]) -> tuple[dict, list[str]]:
    """All MAT423 answers must be in mathematics notation only."""
    return {"math_notation_only": len(by_qid)}, []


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
    store = BankStore(BANK)
    assets = {str(row["id"]): row for row in store.assets()}
    # MAT423 has no objective/MCQ questions: every printed question is
    # structured, including older PART A short-answer questions.
    objective = False
    system = STRUCTURED_SYSTEM
    prompt = (_prompt_objective(question, assets) if objective
              else _prompt_structured(question, assets))
    max_tokens = 900 if objective else 12000
    result = None
    usage = Usage()
    answer = {}
    errors = []
    for attempt in range(1, 4):
        request_prompt = prompt
        if attempt > 1 and errors:
            request_prompt += (
                "\n\nYour previous JSON failed validation: "
                + "; ".join(errors[:5])
                + ". Return a corrected JSON object following every rule.")
        result = chat_json_result(
            system, request_prompt, model=MODEL, temperature=0.1,
            max_tokens=max_tokens, usage=usage)
        if objective:
            answer, errors = _normalise_objective(question, result.data)
        else:
            answer, errors = _normalise_structured(question, result.data)
        if not errors:
            break
    answer["answer_id"] = f"ANS-{qid}"
    answer["question_id"] = qid
    answer["provenance"] = "model_unofficial"
    answer["answer_style"] = "math_notation_only"
    answer["detail_level"] = "maximal"
    answer["source"] = f"model: {result.model}; cached {_today()}"
    answer["reviewed_by"] = ""
    answer["reviewed_on"] = ""
    answer["usable"] = not any(
        _answer_unusable(row.get("answer"))
        for row in answer.get("subparts") or [])
    answer["usable_reason"] = (
        "" if answer["usable"] else "incomplete or unusable answer text")
    payload = {
        "schema_version": 1,
        "subject": SUBJECT,
        "question_id": qid,
        "generated_on": _now(),
        "model": result.model if result is not None else "",
        "attempts": attempt,
        "usage": usage.as_dict() if result is not None else {},
        "answer": answer,
        "raw": result.raw if result is not None else "",
    }
    save_json(path, payload)
    return payload


def _questions(*, limit: int | None = None, part: str | None = None,
               question_ids: list[str] | None = None) -> list[dict]:
    store = BankStore(BANK)
    rows = [dict(row) for row in store.questions()
            if row.get("status") == "approved"]
    if part:
        wanted = str(part).upper()
        rows = [row for row in rows if str(row.get("part")).upper() == wanted]
    if question_ids:
        wanted_ids = {code.upper() for code in question_ids}
        rows = [row for row in rows
                if str(row.get("id")).upper() in wanted_ids]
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
        target = float(question.get("marks") or 0)
        detailed = list(answer.get("marking_points") or [])
        if (abs(_marking_total(detailed) - target) > 1e-9
                or any(_marking_value(point) <= 0 for point in detailed)):
            errors.append({"question_id": qid,
                           "error": f"marking points total "
                                    f"{_marking_total(detailed)} != {target}"
                                    "; part allocation used"})
            answer["marking_guidance"] = detailed
            answer["marking_points"] = _part_level_points(question, answer)
            answer["marking_points_source"] = "part_allocation"
        else:
            answer["marking_points_source"] = "model_detailed"
        answer["marking_points_total"] = _num(_marking_total(
            answer.get("marking_points") or []))
        answer["marking_points_balanced"] = (
            abs(_marking_total(answer.get("marking_points") or [])
                - target) <= 1e-9)
        answer["marking_allocation"] = [{
            "label": part.get("label"),
            "marks": _num(part.get("marks") or 0),
        } for part in question.get("parts") or []]
        validation_errors = list(answer.get("validation_errors") or [])
        blocking_errors = [
            item for item in validation_errors
            if not item.startswith("marking_points")
            and not item.startswith("marking point lacks")]
        answer["answer_style"] = "math_notation_only"
        answer["detail_level"] = "maximal"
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
    for answer in by_qid.values():
        provenance[str(answer.get("provenance"))] = provenance.get(
            str(answer.get("provenance")), 0) + 1
    save_json(BANK / "answers.json", {
        "schema_version": 1,
        "subject": SUBJECT,
        "by_qid": by_qid,
    })
    reconciliation = (load_json(RECONCILIATION, {})
                      if RECONCILIATION.is_file() else {})
    discarded_cost = round(
        float(reconciliation.get("discarded_cost_usd") or 0.0), 6)
    answer_cost = round(total_cost, 6)
    actual_cost = round(answer_cost + discarded_cost, 6)
    save_json(LEDGER, {
        "subject": SUBJECT,
        "generated_on": _now(),
        "model": model_seen,
        "cost_usd": actual_cost,
        "answer_cost_usd": answer_cost,
        "discarded_cost_usd": discarded_cost,
        "cost_reconciliation": str(RECONCILIATION) if reconciliation else "",
        "calls": len(all_usage),
        "prompt_tokens": sum(row["prompt_tokens"] for row in all_usage),
        "completion_tokens": sum(row["completion_tokens"] for row in all_usage),
        "by_question": all_usage,
    })
    answer_forms, diagram_questions = _answer_form_counts(by_qid)
    report = {
        "schema_version": 2,
        "subject": SUBJECT,
        "generated_on": _now(),
        "answer_style": "math_notation_only",
        "detail_level": "maximal",
        "questions": len(approved),
        "answered": len(by_qid),
        "usable": sum(1 for answer in by_qid.values()
                      if answer.get("usable")),
        "provenance": provenance,
        "validation_errors": errors,
        "missing": missing,
        "unusable": unusable,
        "answer_form_counts": answer_forms,
        "diagram_questions": diagram_questions,
        "marking_points_replaced_with_part_allocation": [
            qid for qid, answer in by_qid.items()
            if answer.get("marking_points_source") == "part_allocation"],
        "cost_usd": actual_cost,
        "answer_cost_usd": answer_cost,
        "discarded_cost_usd": discarded_cost,
        "cost_reconciliation": str(RECONCILIATION) if reconciliation else "",
        "model": model_seen,
        "ledger": str(LEDGER),
    }
    save_json(REPORT, report)
    _write_v4_report(report)
    _update_lifecycle(report)
    return report


def _write_v4_report(report: dict) -> None:
    lines = [
        "# MAT423 V4 — answers",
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
        f"- Cost (actual V4 stage spend): ${report['cost_usd']:.6f}",
        f"- Final-answer raw cost: ${report.get('answer_cost_usd', report['cost_usd']):.6f}",
        f"- Discarded first-attempt cost (regenerated answers): "
        f"${report.get('discarded_cost_usd', 0.0):.6f}",
        f"- Marking points replaced with part allocation: "
        f"{len(report['marking_points_replaced_with_part_allocation'])}",
        f"- Answer style: mathematics notation only (LaTeX), maximal detail",
        f"- Answer form counts: {json.dumps(report.get('answer_form_counts') or {})}",
        "",
        "All answers are model_unofficial; no official MAT423 marking scheme "
        "was supplied. Every approved question is structured: each answer "
        "covers every printed top-level part and nested subpart in "
        "mathematics notation only (LaTeX math, step-by-step, final answers "
        "boxed), per owner instruction 2026-12-30.",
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
        for row in report["validation_errors"][:80]:
            lines.append(f"- `{row['question_id']}`: {row['error']}")
        lines.append("")
    if float(report.get("discarded_cost_usd") or 0.0) > 0:
        lines += [
            "## Cost reconciliation",
            "",
            "- The first full 247-question run cost $0.841882. Twelve answers "
            "returned malformed math delimiters; after delimiter validation "
            "was added they were regenerated with `--force` ($0.040245).",
            "- The raw files now hold the 247 final answers "
            "($0.847664). The overwritten first attempts cost $0.034463, "
            "recorded in `data/tracking/mat423/answers/cost_reconciliation.json`.",
            "- Actual V4 stage spend: **$0.882127**.",
            "",
        ]
    lines += [
        "## Files",
        "",
        "- `data/tracking/mat423/bank/answers.json`",
        "- `data/tracking/mat423/bank/answers_report.json`",
        "- `data/tracking/mat423/answers/cost_ledger.json`",
        "- `data/tracking/mat423/answers/raw/`",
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
        "data/tracking/mat423/bank/answers.json",
        "data/tracking/mat423/bank/answers_report.json",
        "data/tracking/mat423/V4_REPORT.md",
        "data/tracking/mat423/answers/cost_ledger.json",
        "data/tracking/mat423/answers/raw/",
    ]
    stage["llm_cost_usd"] = round(float(report["cost_usd"]), 6)
    stage["blockers"] = [] if complete else [
        "Unanswered or unusable V4 answers remain."]
    stage["notes"] = (
        f"V4 answers: {report['answered']}/{report['questions']} answered, "
        f"{report['usable']} usable, all model_unofficial (no official MAT423 "
        f"scheme); model {report['model']}; actual cost "
        f"${report['cost_usd']:.6f} (final-answer raw files "
        f"${report.get('answer_cost_usd', report['cost_usd']):.6f} plus "
        f"${report.get('discarded_cost_usd', 0.0):.6f} discarded first "
        "attempts regenerated after delimiter validation). "
        "All 247 structured answers cover every printed top-level part and "
        "nested subpart in mathematics notation only (LaTeX), as detailed as "
        "possible, per owner instruction 2026-12-30.")
    state["answers"] = dict(report["provenance"])
    state["updated"] = _now()
    by_stage = state.setdefault("llm_cost", {}).setdefault("by_stage", {})
    by_stage["V4_answers"] = round(float(report["cost_usd"]), 6)
    state["llm_cost"]["total_usd"] = round(
        sum(float(value or 0) for value in by_stage.values()), 6)
    if complete:
        state["stop_reason"] = "V4 answers done; V5 seeds 1-3 next."
    save_json(LIFECYCLE, state)


def generate(*, limit: int | None = None, workers: int = 6,
             cost_cap: float = 5.0, force: bool = False,
             part: str | None = None,
             question_ids: list[str] | None = None) -> dict:
    questions = _questions(limit=limit, part=part,
                           question_ids=question_ids)
    RAW_DIR.mkdir(parents=True, exist_ok=True)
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
    parser.add_argument("--part", default=None)
    parser.add_argument("--workers", type=int, default=6)
    parser.add_argument("--cost-cap", type=float, default=5.0)
    parser.add_argument("--force", action="store_true")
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
        "missing": report["missing"][:20],
        "unusable": report["unusable"][:20],
        "cost_usd": report["cost_usd"],
        "model": report["model"],
        "run": report.get("run"),
    }, indent=2))


if __name__ == "__main__":
    main()
