"""
V4 answer objects for the CSC583 Artificial Intelligence Algorithms bank.

Every approved bank question gets an answer object:

* PART A (120 objective questions, 2 marks each) — selected option letter,
  option text and concise explanation;
* PART B and the older 2018-2019 QUESTION-stream structured questions
  (54 questions) — worked model answer per printed top-level part covering
  nested i), ii), ... subparts, marking points summing to the printed total;
* the LLM decides the answer form per structured question: concise text,
  Markdown tables, and Mermaid diagrams in ```mermaid fences for diagrams
  such as search trees, neural-network architectures, genetic-algorithm
  flowcharts and syntax trees.

Answers are drafted by the configured DeepSeek model and labelled
``model_unofficial``; no official CSC583 marking scheme was supplied.

Run a pilot:
    uv run python -m src.subjects.csc583.answers --limit 3
Generate all approved questions:
    uv run python -m src.subjects.csc583.answers --workers 6 --cost-cap 5
Aggregate cached answers only:
    uv run python -m src.subjects.csc583.answers --aggregate-only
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

SUBJECT = "CSC583"
TRACKING = config.TRACKING_DIR / "csc583"
BANK = TRACKING / "bank"
ANSWERS_DIR = TRACKING / "answers"
RAW_DIR = ANSWERS_DIR / "raw"
REPORT = BANK / "answers_report.json"
LEDGER = ANSWERS_DIR / "cost_ledger.json"
V4_REPORT = TRACKING / "V4_REPORT.md"
LIFECYCLE = config.PROJECT_ROOT / "subjects" / SUBJECT / "lifecycle_state.json"
MODEL = config.DEEPSEEK_MODEL

OBJECTIVE_SYSTEM = """You are a CSC583 Artificial Intelligence Algorithms
examiner writing an unofficial model answer for one real past-paper objective
question (2 marks). The syllabus covers AI fundamentals and intelligent
agents; search algorithms (uninformed/informed search, A*, heuristics, local
search, minimax/alpha-beta, constraint satisfaction); knowledge
representation and reasoning (logic, inference, uncertainty, expert systems);
evolutionary algorithms (genetic algorithms, genetic programming, particle
swarm and ant colony optimization); and machine learning (supervised and
unsupervised learning, neural networks, CNNs/RNNs and evaluation metrics).

Return one JSON object:
{
  "answer_letter": "A",
  "answer": "A. <option text> — concise explanation of why it is correct",
  "confidence": "high|medium|low",
  "assumptions": "anything you had to assume, or an empty string"
}

Rules:
- Read the question and options exactly as printed. Options may appear
  inline or as A./B./C./D. or a)/b)/c)/d); choose exactly one option letter
  A, B, C or D.
- Compute or trace carefully before choosing (truth tables, search traces,
  fitness/probability calculations, crossover/mutation results, neural
  network outputs, confusion-matrix metrics, complexity or algorithm
  properties).
- Explain briefly why the chosen option is correct and, where useful, why
  the main distractor is wrong.
- Do not invent missing options or marks. If options are genuinely missing or
  unreadable, state that in "assumptions" and choose the best supported option.
- Do not wrap the JSON in markdown fences.
"""

STRUCTURED_SYSTEM = """You are a CSC583 Artificial Intelligence Algorithms
examiner writing an unofficial model answer and marking rubric for one real
past-paper structured question. The syllabus covers AI fundamentals and
intelligent agents; search algorithms (BFS, DFS, informed search, A*,
heuristics, hill climbing, simulated annealing, minimax, alpha-beta pruning,
constraint satisfaction); knowledge representation and reasoning
(propositional/predicate logic, inference, uncertainty, expert systems);
evolutionary algorithms (genetic algorithms, genetic programming, particle
swarm optimization, ant colony optimization); and machine learning
(supervised/unsupervised learning, neural networks, CNN/RNN, evaluation).

Return one JSON object:
{
  "subparts": [
    {"label": "a", "answer": "complete worked answer in Markdown; choose text, Markdown table and/or a ```mermaid diagram as appropriate for the question", "confidence": "high|medium|low"}
  ],
  "marking_points": ["5 marks: ...", "3 marks: ..."],
  "answer_form": "text|table|diagram|mixed",
  "confidence": "high|medium|low",
  "assumptions": "anything you had to assume, or an empty string"
}

Rules:
- Use exactly the printed top-level part labels (a, b, c, d, e, f) once each
  and in printed order. If the question has a single unlabeled whole-question
  part, return one subpart with label "".
- Cover every printed top-level part and every nested i), ii), iii) subpart
  inside its parent part's answer. Keep the printed part order and wording.
- Choose the answer form that best answers each printed question; not every
  answer must be all words. For questions that ask to draw, illustrate,
  sketch, demonstrate or show a diagram (for example search trees, state
  space graphs, game trees, neural network architectures, genetic algorithm
  or genetic programming flowcharts, syntax trees, crossover/mutation
  diagrams or truth tables), include a clean labelled Mermaid diagram inside
  a ```mermaid fenced block together with concise explanation and the required
  calculations. Let the question decide: purely descriptive parts stay
  concise structured text, and numerical traces/matrices such as truth
  tables, fitness tables, population chromosomes, confusion matrices or
  calculation traces may use GitHub-flavoured Markdown tables. Never use
  ASCII art for a diagram. Keep Mermaid syntax valid and labels concise
  (avoid raw HTML). Inside Mermaid labels do not use raw < or > comparison
  symbols; write words such as "fits" or HTML entities &lt; / &gt; instead.
- For calculations, show the formula/working and the final result clearly.
- Use the supplied approved table or figure text (including parameter tables,
  population tables, fitness values, training data, truth tables and network
  weights). If an item is genuinely missing, state the assumption explicitly
  instead of inventing data.
- "marking_points": every item starts with a number and mark/marks, e.g.
  "5 marks: ..." or "2.5 marks: ...". Their leading values must sum exactly
  to the question's printed total. If individual part marks are not printed
  (part marks are 0 in the input), allocate rubric marks across the printed
  tasks/criteria so the total matches the question total exactly.
- Present only the final clean answer. Do not include self-correction or
  thinking-aloud filler such as "Wait", "let me recheck" or revised guesses;
  verify the calculation silently and state the correct final result.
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
        "options": _parse_options(question.get("native_text") or ""),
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


def _select_option_markers(raw: str) -> list[re.Match]:
    pattern = re.compile(r"(?:(?<=^)|(?<=[\s]))([A-Da-d])[.)]\s+")
    matches = list(pattern.finditer(raw))
    expected = ["A", "B", "C", "D"]
    for index, match in enumerate(matches):
        if match.group(1).upper() != "A":
            continue
        selected = []
        for candidate in matches[index:]:
            letter = candidate.group(1).upper()
            if letter == expected[len(selected)]:
                selected.append(candidate)
                if len(selected) == 4:
                    break
        if len(selected) == 4:
            return selected
    return []


def _parse_options(text: str) -> dict[str, str]:
    """Parse options A-D printed inline, on lines, or as lowercase a)-d)."""
    raw = str(text or "")
    selected = _select_option_markers(raw)
    if not selected:
        return {}
    expected = ["A", "B", "C", "D"]
    options: dict[str, str] = {}
    for pos, marker in enumerate(selected):
        start = marker.end()
        end = selected[pos + 1].start() if pos + 1 < 4 else len(raw)
        value = " ".join(raw[start:end].split()).strip()
        if value:
            options[expected[pos]] = value
    return options if len(options) == 4 else {}


def split_question_options(text: str) -> tuple[str, dict[str, str]]:
    """Return (question stem before options, parsed options A-D)."""
    raw = str(text or "")
    selected = _select_option_markers(raw)
    if not selected:
        return raw.strip(), {}
    options = _parse_options(raw)
    if not options:
        return raw.strip(), {}
    return raw[:selected[0].start()].strip(), options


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
        if not row["answer"].strip():
            errors.append(
                f"subpart {row['label'] or 'whole question'} has no answer")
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


def _answer_form(text: str) -> str:
    raw = str(text or "")
    has_mermaid = "```mermaid" in raw
    has_table = bool(re.search(
        r"(?m)^\s*\|?\s*:?-{3,}:?\s*\|", raw))
    if has_mermaid and has_table:
        return "mixed"
    if has_mermaid:
        return "diagram"
    if has_table:
        return "table"
    return "text"


def _answer_form_counts(by_qid: dict[str, dict]) -> tuple[dict, list[str]]:
    counts = {"text": 0, "table": 0, "diagram": 0, "mixed": 0}
    diagrams: list[str] = []
    for qid, answer in sorted(by_qid.items()):
        text = "\n".join(str(row.get("answer") or "")
                         for row in answer.get("subparts") or [])
        form = _answer_form(text)
        counts[form] += 1
        if form in {"diagram", "mixed"}:
            diagrams.append(qid)
    return counts, diagrams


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
    objective = str(question.get("part") or "").upper() == "A"
    system = OBJECTIVE_SYSTEM if objective else STRUCTURED_SYSTEM
    prompt = (_prompt_objective(question, assets) if objective
              else _prompt_structured(question, assets))
    max_tokens = 900 if objective else 9000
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
        if objective:
            answer, errors = _normalise_objective(question, result.data)
        else:
            answer, errors = _normalise_structured(question, result.data)
        if not errors:
            break
    answer["answer_id"] = f"ANS-{qid}"
    answer["question_id"] = qid
    answer["provenance"] = "model_unofficial"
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
    answer_forms, diagram_questions = _answer_form_counts(by_qid)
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
        "answer_form_counts": answer_forms,
        "diagram_questions": diagram_questions,
        "marking_points_replaced_with_part_allocation": [
            qid for qid, answer in by_qid.items()
            if answer.get("marking_points_source") == "part_allocation"],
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
        "# CSC583 V4 — answers",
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
        f"- Answer forms: {json.dumps(report.get('answer_form_counts') or {})}",
        f"- Diagram/mixed answers: "
        f"{len(report.get('diagram_questions') or [])}",
        "",
        "All answers are model_unofficial; no official CSC583 marking scheme "
        "was supplied. Part A answers select one option A-D with a concise "
        "explanation; Part B and legacy structured answers cover every "
        "printed top-level part and nested subpart. The LLM decided each "
        "structured answer form: concise text, Markdown tables and "
        "```mermaid diagrams where a drawing best answers the question.",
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
    lines += [
        "## Files",
        "",
        "- `data/tracking/csc583/bank/answers.json`",
        "- `data/tracking/csc583/bank/answers_report.json`",
        "- `data/tracking/csc583/answers/cost_ledger.json`",
        "- `data/tracking/csc583/answers/raw/`",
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
        "data/tracking/csc583/bank/answers.json",
        "data/tracking/csc583/bank/answers_report.json",
        "data/tracking/csc583/V4_REPORT.md",
        "data/tracking/csc583/answers/cost_ledger.json",
        "data/tracking/csc583/answers/raw/",
    ]
    stage["llm_cost_usd"] = round(float(report["cost_usd"]), 6)
    stage["blockers"] = [] if complete else [
        "Unanswered or unusable V4 answers remain."]
    stage["notes"] = (
        f"V4 answers: {report['answered']}/{report['questions']} answered, "
        f"{report['usable']} usable, all model_unofficial (no official CSC583 "
        f"scheme); model {report['model']}; cost ${report['cost_usd']:.6f}. "
        "120 objective Part A answers select option A-D with explanation; 54 "
        "structured answers cover every printed part and nested subpart "
        "(text, Markdown tables or Mermaid diagrams where appropriate; "
        f"{len(report.get('diagram_questions') or [])} diagram/mixed "
        "answers).")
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
