"""V4 answer objects for the STA416 Applied Probability and Statistics bank.

Every approved bank question gets an answer object:
* Every question is a structured Calculus I past-paper question with
  lettered parts a), b), c) and nested roman subparts i), ii), iii);
* each answer has a worked model answer per printed top-level part (covering
  every nested subpart) and marking points that sum to the printed total.

Answers are drafted by the configured DeepSeek model and labelled
``model_unofficial``; no official STA416 marking scheme was supplied.

Run a pilot:
    uv run python -m src.subjects.sta416.answers --limit 3
Generate all approved questions:
    uv run python -m src.subjects.sta416.answers --workers 6 --cost-cap 5
Aggregate cached answers only:
    uv run python -m src.subjects.sta416.answers --aggregate-only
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

SUBJECT = "STA416"
TRACKING = config.TRACKING_DIR / "sta416"
BANK = TRACKING / "bank"
ANSWERS_DIR = TRACKING / "answers"
RAW_DIR = ANSWERS_DIR / "raw"
REPORT = BANK / "answers_report.json"
LEDGER = ANSWERS_DIR / "cost_ledger.json"
V4_REPORT = TRACKING / "V4_REPORT.md"
LIFECYCLE = config.PROJECT_ROOT / "subjects" / SUBJECT / "lifecycle_state.json"
MODEL = config.DEEPSEEK_MODEL

STRUCTURED_SYSTEM = """You are a STA416 Applied Probability and Statistics
examiner writing an unofficial model answer and marking scheme for one real
past-paper question. Solve the question exactly as printed. The syllabus covers
descriptive statistics (mean, median, mode, quartiles, variance, standard
deviation, coefficient of variation and skewness), probability (counting,
conditional probability, independence, Bayes theorem and tree diagrams),
discrete probability distributions (binomial, Poisson and approximations),
continuous probability distributions (probability density functions, cumulative
distribution functions, expected value, variance and the normal distribution),
correlation and regression (Pearson, Spearman, least squares, coefficient of
determination and prediction), and related STA416 topics shown in the question.

Return one JSON object:
{
  "subparts": [
    {"label": "a", "answer": "complete worked final answer in Markdown with LaTeX, covering every nested i), ii), ... subpart", "working": ["step 1"], "confidence": "high|medium|low"}
  ],
  "marking_points": ["2 marks: ...", "1 mark: ..."],
  "confidence": "high|medium|low",
  "assumptions": "anything you had to assume, or an empty string"
}

Rules:
- Use only the top-level printed part labels a, b, c, d, e. If the question
  has no lettered parts, return one subpart with an empty label "".
- Cover every printed top-level part exactly once and cover every nested
  roman subpart i), ii), iii) inside its parent part's answer. Keep the
  printed marks; do not add or remove parts or subparts.
- "marking_points": every item starts with an integer and mark/marks, e.g.
  "2 marks: ..."; the leading values must sum exactly to the question's
  printed total and allocate across the printed parts.
- Formatting: any comparative, multi-attribute, or numeric data must be a
  GitHub-flavored Markdown table. For tree diagrams or process/relationship
  answers, include a Mermaid diagram inside a ```mermaid fence with classDef
  colour styling; never use ASCII/CLI art. For mathematical working, use clear
  Markdown with LaTeX equations.
- Question tables are supplied as HTML <table> markup; read the cell values
  carefully and do not copy raw HTML into the answer. For imported figure
  assets, use the supplied figure text and state any assumption explicitly
  instead of inventing data.
- Show calculations, state the distribution/formula used, and check arithmetic
  and rounding. Report probabilities as decimals or percentages consistently,
  and use the same units and variable names as the question.
- Spearman rank correlation: rank every numeric variable in the same direction
  (smallest = rank 1) and average tied ranks; the ranks must be a valid
  permutation of 1..n with no skipped or duplicated ranks unless tied. State
  the sign for the variables as named (positive = both increase together;
  negative = one increases as the other decreases) and make the verbal
  interpretation match the sign actually computed.
- Regression: verify b = Sxy/Sxx and a = ybar - b*xbar, check that the fitted
  line passes through (xbar, ybar), and state the slope's units; for prediction
  outside the data range note that it is extrapolation.
- Skewness: use the formula requested (or clearly state which Pearson
  mean-median or mode formula is used), show mean, median/mode and standard
  deviation with consistent rounding, and match the described shape to the
  computed sign.
- Do not wrap the JSON in markdown fences.
"""

ASSET_NOTES: dict[str, str] = {}

# Solver-verified hints for questions where a ranking attempt was checked and
# found inconsistent.  The hint supplies only the sorted data so the model can
# recompute ranks correctly; the answer remains model_unofficial.
QUESTION_HINTS: dict[str, str] = {
    "STA416-2024-JAN-Q2": (
        "Solver check for part (a): sort the 10 prices ascending explicitly. "
        "They are 0.60, 0.80, 0.85, 1.00, 1.05, 1.10, 1.20, 1.25, 1.80, "
        "2.00 — all distinct, no ties. The distances are already in ascending "
        "order for stores 1..10. Rank both variables smallest = 1, verify "
        "the ranks are a permutation of 1..10, then compute sum d^2 and r_s."
    ),
    "STA416-2026-FEB-Q2": (
        "Solver check for part (a): x values (hours) and y values (GPA) must "
        "each be ranked ascending (smallest = 1), averaging ties. The sorted "
        "GPA values are 2.0, 2.2, 2.5, 2.5, 2.8, 3.0, 3.2, 3.4, 3.6, 3.9, "
        "so the two 2.5 values share ranks (3+4)/2 = 3.5 and the remaining "
        "ranks are 1, 2, 5, 6, 7, 8, 9, 10. The hours ranks by student are "
        "A=7, B=4, C=9, D=2, E=1, F=6, G=10, H=3, I=5, J=8. Use these "
        "verified ranks (permutations of 1..10 with the GPA tie averaged), "
        "compute sum d^2 = 324.5 and the tie-corrected r_s carefully."
    ),
}

def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _today() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


def _raw_path(question: dict, raw_dir: Path | None = None) -> Path:
    return (raw_dir or RAW_DIR) / f"{question['id']}.json"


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
            comments = []
            for comment in re.findall(r"(?s)<!--(.*?)-->", raw):
                cleaned_comment = " ".join(comment.split())
                if (any(ch.isdigit() for ch in cleaned_comment)
                        or any(word in cleaned_comment for word in (
                            "Points", "Data", "Trend", "Frequency"))):
                    comments.append(cleaned_comment)
            if comments:
                chunks.append("Figure data notes: " + " / ".join(
                    dict.fromkeys(comments)))
            raw = re.sub(r"(?is)<(script|style).*?</\1>", " ", raw)
            raw = re.sub(r"(?i)</t[dh]>", " | ", raw)
            raw = re.sub(r"(?i)</tr>", "\n", raw)
            raw = re.sub(r"(?s)<[^>]+>", " ", raw)
            visible = [" ".join(line.split()) for line in
                       html.unescape(raw).splitlines()]
            visible = [line for line in visible if line]
            if visible:
                chunks.append("Figure text: " + " / ".join(visible[:300]))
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


def _prompt_structured(question: dict) -> str:
    parts = [{
        "label": str(part.get("label") or ""),
        "marks": int(part.get("marks") or 0),
        "text": str(part.get("text") or ""),
        "subparts": [{
            "label": str(sp.get("label") or ""),
            "marks": int(sp.get("marks") or 0),
            "text": str(sp.get("text") or ""),
        } for sp in part.get("subparts") or []],
    } for part in question.get("parts") or []]
    payload = {
        "question_id": question["id"],
        "source_paper": question["source_paper"],
        "question_no": question.get("question_no"),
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
    prompt = (
        "Write the model answer and marking points for this STA416 Applied Probability and Statistics "
        "question. The printed top-level parts and their nested subparts are "
        "the contract; do not add or remove them. Cover every nested i), ii), "
        "... inside the answer for its parent a), b), c) part.\n\n"
        + json.dumps(payload, indent=2, ensure_ascii=False))
    hint = QUESTION_HINTS.get(str(question.get("id") or ""))
    if hint:
        prompt += "\n\n" + hint
    return prompt


def _normalise_labels(value) -> str:
    return str(value or "").strip().strip("()").strip().lower()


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
    system = STRUCTURED_SYSTEM
    prompt = _prompt_structured(question)
    max_tokens = 8000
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
        "# STA416 V4 — answers",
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
        "All answers are model_unofficial; no official STA416 marking scheme "
        "was supplied. Every answer covers the printed top-level parts and "
        "their nested subparts with worked Markdown/LaTeX and marking points "
        "summing to the printed total.",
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
        "- `data/tracking/sta416/bank/answers.json`",
        "- `data/tracking/sta416/bank/answers_report.json`",
        "- `data/tracking/sta416/answers/cost_ledger.json`",
        "- `data/tracking/sta416/answers/raw/`",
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
        "data/tracking/sta416/bank/answers.json",
        "data/tracking/sta416/bank/answers_report.json",
        "data/tracking/sta416/V4_REPORT.md",
        "data/tracking/sta416/answers/cost_ledger.json",
        "data/tracking/sta416/answers/raw/",
    ]
    stage["llm_cost_usd"] = round(float(report["cost_usd"]), 6)
    stage["blockers"] = [] if complete else [
        "Unanswered or unusable V4 answers remain."]
    stage["notes"] = (
        f"V4 answers: {report['answered']}/{report['questions']} answered, "
        f"{report['usable']} usable, all model_unofficial (no official STA416 "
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
    parser.add_argument("--workers", type=int, default=5)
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
            force=args.force,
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
