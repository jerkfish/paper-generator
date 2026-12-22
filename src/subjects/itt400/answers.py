"""V4 answer objects for the ITT400 bank.

Every approved bank question gets an answer object:
* Part A (330 objective questions) — selected option + concise explanation;
* Part B/C (97 structured questions) — worked model answer per printed part
  with marking points that sum to the printed total.

Answers are drafted by the configured DeepSeek model and labelled
``model_unofficial``; no official ITT400 marking scheme was supplied.

Run a pilot:
    uv run python -m src.subjects.itt400.answers --limit 3
Generate all approved questions:
    uv run python -m src.subjects.itt400.answers --workers 6 --cost-cap 5
Aggregate cached answers only:
    uv run python -m src.subjects.itt400.answers --aggregate-only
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

SUBJECT = "ITT400"
TRACKING = config.TRACKING_DIR / "itt400"
BANK = TRACKING / "bank"
ANSWERS_DIR = TRACKING / "answers"
RAW_DIR = ANSWERS_DIR / "raw"
RAW_OBJECTIVE = RAW_DIR / "objective"
RAW_STRUCTURED = RAW_DIR / "structured"
REPORT = BANK / "answers_report.json"
LEDGER = ANSWERS_DIR / "cost_ledger.json"
V4_REPORT = TRACKING / "V4_REPORT.md"
LIFECYCLE = config.PROJECT_ROOT / "subjects" / SUBJECT / "lifecycle_state.json"
MODEL = config.DEEPSEEK_MODEL

OBJECTIVE_SYSTEM = """You are an ITT400 Introduction to Data Communication and
Networking examiner answering one real past-paper objective question (1 mark).
Use standard data communications and networking concepts (Forouzan-style
syllabus: components, topologies, OSI/TCP-IP, signals, encoding and
modulation, transmission media, multiplexing, error control, data link and
switching, wireless, IP addressing).

Return one JSON object:
{
  "answer": "A",
  "explanation": "concise reason in 1-3 sentences",
  "confidence": "high|medium|low",
  "assumptions": "anything you had to assume, or an empty string"
}

Rules:
- "answer" must be exactly one letter A, B, C or D for the best option.
- Read the supplied figure/table notes carefully; never invent figure data.
- Do not wrap the JSON in markdown fences.
"""

STRUCTURED_SYSTEM = """You are an ITT400 Introduction to Data Communication and
Networking examiner writing an unofficial model answer and marking scheme for
one real past-paper question. Solve the question exactly as printed. The
syllabus covers data communication components, networks and topologies,
OSI/TCP-IP models, signals, encoding and modulation (line coding, PCM,
ASK/FSK/PSK/QAM), transmission media, multiplexing, error detection and
correction, data link and switching, wireless networks and IP addressing.

Return one JSON object:
{
  "subparts": [
    {"label": "a", "answer": "final answer in Markdown", "working": ["step 1"], "confidence": "high|medium|low"}
  ],
  "marking_points": ["2 marks: ...", "1 mark: ..."],
  "confidence": "high|medium|low",
  "assumptions": "anything you had to assume, or an empty string"
}

Rules:
- Use only the top-level printed part labels a, b, c, d, e. If the question
  has no lettered parts, return one subpart with an empty label "".
- Cover every printed part exactly once. Keep the printed marks; do not add
  or remove parts.
- "marking_points": every item starts with an integer and mark/marks, e.g.
  "2 marks: ..."; the leading values must sum exactly to the question's
  printed total and allocate across the printed parts.
- Formatting: any comparative, multi-attribute, or numeric data must be a
  GitHub-flavored Markdown table. Any process, flow, architecture, layered
  interaction, topology, or relationship answer must include a Mermaid
  diagram inside a ```mermaid fence with classDef colour styling; never use
  ASCII/CLI art. For waveforms or line coding, use a Markdown table of bit
  intervals and signal levels plus a clear text description (no ASCII art).
- Show calculations and check arithmetic. For drawings, describe every
  required label and relationship clearly.
- Use supplied figure/table text. If an item is missing, state the assumption
  explicitly instead of inventing data.
- Do not wrap the JSON in markdown fences.
"""

# Facts read from the two owner-approved line-encoding recreations.  The
# model is text-only, so it receives a plain description of the approved
# figure alongside the question.
ASSET_NOTES = {
    "ITT400-2014-DEC-MU-B0066": (
        "Approved Figure 1 recreation: an amplitude-versus-time diagram for "
        "bit stream 10100001. The waveform uses three signal levels "
        "(positive, zero, negative) while the bit stream has two data levels "
        "(0 and 1)."
    ),
    "ITT400-2019-DEC-MU-B0046": (
        "Approved Figure 1 recreation: waveform for bit stream 01001011 with "
        "three signal levels. Zeros stay at the zero level; successive 1 "
        "bits alternate between positive and negative levels (the 1s are at "
        "positions 2, 5, 7 and 8 and alternate +, -, +, -). This is "
        "Alternate Mark Inversion (AMI)."
    ),
}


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


def _prompt_objective(question: dict) -> str:
    payload = {
        "question_id": question["id"],
        "source_paper": question["source_paper"],
        "topic_tags": question.get("topic_tags") or [],
        "question_text": question.get("native_text") or "",
        "options": question.get("options") or {},
        "assets": [{
            "id": asset.get("id"),
            "kind": asset.get("kind"),
            "text": _asset_text(asset),
        } for asset in question.get("_asset_records") or []],
    }
    return (
        "Answer this ITT400 objective question. Choose exactly one option "
        "letter A-D.\n\n"
        + json.dumps(payload, indent=2, ensure_ascii=False))


def _prompt_structured(question: dict) -> str:
    parts = [{
        "label": str(part.get("label") or ""),
        "marks": int(part.get("marks") or 0),
        "text": str(part.get("text") or ""),
    } for part in question.get("parts") or []]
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
    }
    return (
        "Write the model answer and marking points for this ITT400 "
        "structured question. The printed parts and marks are the contract; "
        "do not add or remove them.\n\n"
        + json.dumps(payload, indent=2, ensure_ascii=False))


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
    answer = {
        "question_type": "objective",
        "subparts": [{
            "label": "",
            "answer": answer_literal,
            "working": [explanation] if explanation else [],
            "marks": 1,
            "confidence": confidence,
        }],
        "marking_points": [
            f"1 mark: correct option {letter or '?'} — {answer_text}"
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
    expected = [str(part.get("label") or "").lower()
                for part in question.get("parts") or []]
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
    expected = [str(part.get("label") or "").lower()
                for part in question.get("parts") or []]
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
    part_marks = {str(part.get("label") or "").lower(): int(
        part.get("marks") or 0) for part in question.get("parts") or []}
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
    points = []
    for part in question.get("parts") or []:
        label = str(part.get("label") or "")
        marks = int(part.get("marks") or 0)
        row = subparts.get(label.lower()) or {}
        text = " ".join(str(row.get("answer") or "").split())
        first = re.split(r"(?<=[.!?])\s+", text, maxsplit=1)[0] if text else ""
        first = re.sub(r"[|#*`]", "", first)[:220].strip()
        if not first:
            first = "complete correct answer covering the printed part"
        points.append(
            f"{marks} marks: part {label or 'whole question'} — {first}")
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
    prompt = _prompt_objective(question) if objective else _prompt_structured(
        question)
    max_tokens = 1200 if objective else 6000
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
            answer["marking_points"] = [
                "1 mark: correct option "
                f"{letter or '?'} — {(question.get('options') or {}).get(letter, '')}"
            ]
            answer["marking_points_source"] = "objective_option"
            answer["marking_points_total"] = 1
            answer["marking_points_balanced"] = target == 1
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
        "# ITT400 V4 — answers",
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
        "",
        "All answers are model_unofficial; no official ITT400 marking scheme "
        "was supplied. Part A answers carry the chosen option and a concise "
        "explanation. Part B/C answers cover every printed part with worked "
        "Markdown (GFM tables and coloured Mermaid diagrams where required) "
        "and marking points summing to the printed total.",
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
        "- `data/tracking/itt400/bank/answers.json`",
        "- `data/tracking/itt400/bank/answers_report.json`",
        "- `data/tracking/itt400/answers/cost_ledger.json`",
        "- `data/tracking/itt400/answers/raw/`",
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
        "data/tracking/itt400/bank/answers.json",
        "data/tracking/itt400/bank/answers_report.json",
        "data/tracking/itt400/V4_REPORT.md",
        "data/tracking/itt400/answers/cost_ledger.json",
        "data/tracking/itt400/answers/raw/",
    ]
    stage["llm_cost_usd"] = round(float(report["cost_usd"]), 6)
    stage["blockers"] = [] if complete else [
        "Unanswered or unusable V4 answers remain."]
    stage["notes"] = (
        f"V4 answers: {report['answered']}/{report['questions']} answered, "
        f"{report['usable']} usable, all model_unofficial (no official ITT400 "
        f"scheme); model {report['model']}; cost ${report['cost_usd']:.6f}.")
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
    parser.add_argument("--part", choices=["A", "B", "C"], default=None)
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
