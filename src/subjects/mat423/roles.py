"""
Current-format layout, feasibility and deterministic plans for MAT423 Linear
Algebra I.

The current MAT423 format follows the ten 2021-2026 papers that consist of
five (5) structured questions with a printed total of 100 marks and a
3 HOURS duration:

    QUESTIONS  5 structured questions, printed marks 11-27 each, total 100
    Duration   3 HOURS

The per-question marks vary by paper and by question, but every current
paper's five questions sum to 100 marks.  The assembler therefore requires
five structured questions from five distinct current-format source papers
whose printed marks sum exactly to 100 (no tolerance).  Generated papers
order their five recycled questions in the broad topic progression of the
past papers (matrices, systems of linear equations, determinants, vector
spaces, linear transformations, eigenvalues).

All selections derive from approved bank records; no question is invented.
"""
from __future__ import annotations

import hashlib
import itertools
from collections import Counter, defaultdict

from src import config
from src.bank.store import BankStore

SUBJECT = "MAT423"
TRACKING = config.TRACKING_DIR / "mat423"
BANK = TRACKING / "bank"
REUSE_CAP = 4

QUESTION_COUNT = 5
TOTAL_MARKS = 100
DURATION = "3 HOURS"

# Broad topic progression observed in the current-format MAT423 papers.
TOPIC_ORDER = {
    "matrices": 10,
    "systems_linear_equations": 20,
    "determinants": 30,
    "vector_spaces": 40,
    "linear_transformations": 50,
    "eigenvalues": 60,
    "general": 35,
}

# Cap on candidate complete combinations examined per seed search.
SEARCH_SOLUTION_LIMIT = 600


def approved_questions() -> list[dict]:
    store = BankStore(BANK)
    return [question for question in store.questions()
            if question.get("status") == "approved"]


def _paper_groups(questions: list[dict]) -> dict[str, list[dict]]:
    groups: dict[str, list[dict]] = defaultdict(list)
    for question in questions:
        if question.get("status") != "approved":
            continue
        groups[str(question.get("source_paper") or "")].append(question)
    return groups


def formatted_paper_marks(questions: list[dict]) -> dict[str, dict]:
    """Return marks for current-format papers (5 questions summing to 100)."""
    result: dict[str, dict] = {}
    for paper, rows in sorted(_paper_groups(questions).items()):
        if len(rows) != QUESTION_COUNT:
            continue
        ordered = sorted(rows, key=lambda row: int(row.get("question_no") or 0))
        numbers = [int(row.get("question_no") or 0) for row in ordered]
        marks = [int(row.get("marks") or 0) for row in ordered]
        if numbers != list(range(1, QUESTION_COUNT + 1)):
            continue
        if any(mark <= 0 for mark in marks) or sum(marks) != TOTAL_MARKS:
            continue
        result[paper] = {
            "questions": len(ordered),
            "marks": marks,
            "total_marks": sum(marks),
            "subparts": sorted({
                len(row.get("parts") or []) for row in ordered}),
        }
    return result


def current_format_papers(questions: list[dict] | None = None) -> set[str]:
    questions = questions if questions is not None else approved_questions()
    return set(formatted_paper_marks(questions))


def structured_pool(questions: list[dict] | None = None) -> list[dict]:
    questions = questions if questions is not None else approved_questions()
    current = current_format_papers(questions)
    return sorted(
        [row for row in questions
         if row.get("status") == "approved"
         and str(row.get("source_paper") or "") in current
         and int(row.get("marks") or 0) > 0],
        key=lambda row: str(row.get("id")))


def role_pools(questions: list[dict] | None = None) -> dict[str, list[dict]]:
    return {"Q": structured_pool(questions)}


def valid_combination_count(questions: list[dict] | None = None) -> int:
    """Count five-question, five-distinct-paper combinations summing to 100."""
    questions = questions if questions is not None else approved_questions()
    current = current_format_papers(questions)
    by_paper: dict[str, list[int]] = {}
    for paper in sorted(current):
        marks = [int(row.get("marks") or 0) for row in questions
                 if row.get("status") == "approved"
                 and str(row.get("source_paper") or "") == paper]
        by_paper[paper] = marks
    papers = sorted(by_paper)
    total = 0
    for chosen_papers in itertools.combinations(papers, QUESTION_COUNT):
        counts: dict[int, int] = {0: 1}
        for paper in chosen_papers:
            next_counts: dict[int, int] = defaultdict(int)
            for subtotal, ways in counts.items():
                for mark in by_paper[paper]:
                    new_subtotal = subtotal + mark
                    if new_subtotal <= TOTAL_MARKS:
                        next_counts[new_subtotal] += ways
            counts = next_counts
        total += counts.get(TOTAL_MARKS, 0)
    return total


def _tie(seed: int, slot: str, qid: str) -> str:
    return hashlib.sha1(f"{seed}:{slot}:{qid}".encode("utf-8")).hexdigest()


def _cluster(question: dict) -> str:
    return str(question.get("duplicate_cluster")
               or question.get("content_hash") or question["id"])


def _topic_rank(question: dict) -> tuple[int, int, str]:
    tags = [str(tag) for tag in (question.get("topic_tags") or ["general"])]
    ranks = [TOPIC_ORDER.get(tag, 90) for tag in tags]
    return (min(ranks) if ranks else 90, -len(tags), str(question["id"]))


def _paper_order(question: dict) -> tuple[int, str]:
    tags = question.get("topic_tags") or []
    ranks = [TOPIC_ORDER.get(str(tag), 90) for tag in tags]
    return (min(ranks) if ranks else 90, str(question["id"]))


def build_plans(seed_count: int = 20, questions: list[dict] | None = None,
                *, require_usable_answers: bool = False,
                force_no_reuse: bool = False) -> list[dict]:
    """Build deterministic approved-only plans for MAT423 seeds.

    Each seed has five structured questions from five distinct current-format
    source papers whose printed marks sum exactly to 100.  Seeds 1-3 use
    questions never used in an earlier seed when feasible; later seeds respect
    the reuse cap of 4 across the generated plan set.
    """
    questions = questions if questions is not None else approved_questions()
    by_id = {str(q["id"]): q for q in questions
             if q.get("status") == "approved"}
    if require_usable_answers:
        by_id = {qid: q for qid, q in by_id.items()
                 if (q.get("_answer") or {}).get("usable")}
    pool = structured_pool(list(by_id.values()))
    if len(pool) < QUESTION_COUNT:
        return []
    papers_present = {str(q.get("source_paper") or "") for q in pool}
    if len(papers_present) < QUESTION_COUNT:
        return []

    uses: Counter[str] = Counter()
    last_used: dict[str, int] = {}
    used_any: set[str] = set()
    used_clusters_any: set[str] = set()
    plans: list[dict] = []
    max_skips = len(papers_present) - QUESTION_COUNT

    for seed in range(1, int(seed_count) + 1):
        strict_new = force_no_reuse or seed <= 3
        eligible: dict[str, list[dict]] = defaultdict(list)
        for question in pool:
            qid = str(question["id"])
            cluster = _cluster(question)
            if uses[qid] >= (1 if force_no_reuse else REUSE_CAP):
                continue
            if strict_new and (qid in used_any
                               or cluster in used_clusters_any):
                continue
            eligible[str(question.get("source_paper") or "")].append(question)
        eligible = {
            paper: sorted(rows, key=lambda q: str(q["id"]))
            for paper, rows in eligible.items() if rows
        }
        if len(eligible) < QUESTION_COUNT:
            break

        papers = sorted(eligible)
        # Suffix min/max marks for pruning based on the fixed paper order.
        suffix_min: dict[int, int] = {}
        suffix_max: dict[int, int] = {}
        for index in range(len(papers), -1, -1):
            if index == len(papers):
                suffix_min[index] = suffix_max[index] = 0
            else:
                marks = [int(q.get("marks") or 0)
                         for q in eligible[papers[index]]]
                suffix_min[index] = suffix_min[index + 1] + min(marks)
                suffix_max[index] = suffix_max[index + 1] + max(marks)

        solutions: list[tuple[dict, ...]] = []
        chosen: list[dict] = []
        seen_solution_ids: set[tuple[str, ...]] = set()

        def search(index: int, skipped: int, remaining: int,
                   topics: Counter[str]) -> None:
            if len(solutions) >= SEARCH_SOLUTION_LIMIT:
                return
            remaining_papers = len(papers) - index
            need = QUESTION_COUNT - (len(chosen))
            if remaining_papers < need or need < 0:
                return
            if remaining > suffix_max[index]:
                return
            if remaining_papers == need and remaining < suffix_min[index]:
                return
            if index == len(papers):
                if len(chosen) == QUESTION_COUNT and remaining == 0:
                    ids = tuple(sorted(str(q["id"]) for q in chosen))
                    if ids not in seen_solution_ids:
                        seen_solution_ids.add(ids)
                        solutions.append(tuple(chosen))
                return
            paper = papers[index]
            candidates = eligible[paper]
            # Skip at most the number of surplus current papers.
            if (skipped < max_skips
                    and (len(papers) - index) > need):
                search(index + 1, skipped + 1, remaining, topics)
                if len(solutions) >= SEARCH_SOLUTION_LIMIT:
                    return
            ordered_candidates = sorted(
                candidates,
                key=lambda q: (
                    uses[str(q["id"])],
                    1 if last_used.get(str(q["id"])) == seed - 1 else 0,
                    topics[str((q.get("topic_tags") or ["general"])[0])],
                    _tie(seed, f"Q{len(chosen) + 1}", str(q["id"])),
                    str(q["id"]),
                ))
            for question in ordered_candidates:
                mark = int(question.get("marks") or 0)
                if mark > remaining:
                    continue
                chosen.append(question)
                for tag in question.get("topic_tags") or ["general"]:
                    topics[str(tag)] += 1
                search(index + 1, skipped, remaining - mark, topics)
                for tag in question.get("topic_tags") or ["general"]:
                    topics[str(tag)] -= 1
                chosen.pop()
                if len(solutions) >= SEARCH_SOLUTION_LIMIT:
                    return

        # Try every choice of QUESTION_COUNT papers out of the current pool.
        # Sorting papers puts lower-yield papers near the end, which makes the
        # mark-sum pruning effective without affecting determinism.
        papers.sort(key=lambda paper: (
            len(eligible[paper]),
            min(int(q.get("marks") or 0) for q in eligible[paper]),
            paper,
        ))
        # Recompute suffix tables for the sorted paper order.
        suffix_min = {}
        suffix_max = {}
        for index in range(len(papers), -1, -1):
            if index == len(papers):
                suffix_min[index] = suffix_max[index] = 0
            else:
                marks = [int(q.get("marks") or 0)
                         for q in eligible[papers[index]]]
                suffix_min[index] = suffix_min[index + 1] + min(marks)
                suffix_max[index] = suffix_max[index + 1] + max(marks)
        search(0, 0, TOTAL_MARKS, Counter())
        if not solutions:
            break

        def solution_score(combo: tuple[dict, ...]):
            ids = [str(q["id"]) for q in combo]
            topics = Counter(
                str(tag) for q in combo
                for tag in (q.get("topic_tags") or ["general"]))
            return (
                sum(uses[qid] for qid in ids),
                -len(topics),
                max(topics.values()) if topics else 0,
                sum(1 for qid in ids if last_used.get(qid) == seed - 1),
                len({_cluster(q) for q in combo}) != QUESTION_COUNT,
                "|".join(sorted(ids)),
            )

        best = min(solutions, key=solution_score)
        ordered = sorted(best, key=_topic_rank)
        slots = []
        for number, question in enumerate(ordered, start=1):
            qid = str(question["id"])
            slots.append({
                "slot": f"Q{number}",
                "part": "Q",
                "question_no": number,
                "source_question_no": int(question.get("question_no") or 0),
                "question_id": qid,
                "marks": int(question.get("marks") or 0),
                "source_paper": question.get("source_paper"),
                "topic_tags": question.get("topic_tags") or [],
                "assets": question.get("assets") or [],
                "refs": question.get("refs") or [],
                "duplicate_cluster": _cluster(question),
                "content_hash": question.get("content_hash"),
            })
        for row in slots:
            qid = row["question_id"]
            uses[qid] += 1
            last_used[qid] = seed
        used_any |= {row["question_id"] for row in slots}
        used_clusters_any |= {row["duplicate_cluster"] for row in slots}
        plans.append({
            "schema_version": 3,
            "subject": SUBJECT,
            "seed": seed,
            "slots": slots,
            "total_marks": sum(int(slot["marks"]) for slot in slots),
            "question_count": len(slots),
            "distinct_papers": len({slot["source_paper"] for slot in slots}),
            "topic_coverage": sorted({
                topic for slot in slots for topic in slot["topic_tags"]}),
            "reuse_cap": REUSE_CAP,
            "sources": sorted({slot["source_paper"] for slot in slots}),
        })
    return plans


def role_report() -> dict:
    questions = approved_questions()
    structured = structured_pool(questions)
    formatted = formatted_paper_marks(questions)
    combination_count = valid_combination_count(questions)
    no_reuse_plans = build_plans(20, questions, force_no_reuse=True)
    capped_plans = build_plans(20, questions)
    mark_counts = Counter(int(q.get("marks") or 0) for q in structured)
    return {
        "schema_version": 1,
        "subject": SUBJECT,
        "generated_on": "",
        "reuse_cap": REUSE_CAP,
        "library_size_policy": "min(20, feasible)",
        "current_format_papers": sorted(formatted),
        "current_format_paper_count": len(formatted),
        "formatted_paper_marks": formatted,
        "question_slots": QUESTION_COUNT,
        "total_marks": TOTAL_MARKS,
        "duration": DURATION,
        "slot_roles": {
            "Q": {
                "title": "Structured questions",
                "questions": len(structured),
                "slots_per_seed": QUESTION_COUNT,
                "marks_total_per_seed": TOTAL_MARKS,
                "marks_selection": "sum_exact",
                "marks_distribution": dict(sorted(mark_counts.items())),
                "valid_combinations_sum_100": combination_count,
                "valid_combinations_distinct_papers": combination_count,
                "question_ids": [q["id"] for q in structured],
            },
        },
        "marks_by_paper": {
            pid: row["marks"] for pid, row in formatted.items()},
        "distinct_seeds_without_reuse": len(no_reuse_plans),
        "feasible_seeds": len(capped_plans),
        "total_approved_questions": len(questions),
        "current_format_questions": len(structured),
        "notes": (
            "Current format is the ten 2021-2026 five-question papers: five "
            "structured questions with printed marks summing exactly to 100 "
            "marks; total 100 marks, 3 HOURS. Each seed selects five "
            "current-format structured questions from five distinct source "
            "papers whose printed marks sum exactly to 100 (no tolerance). "
            "Older 2004-2007 two-part and 2012-2019 seven-question papers "
            "remain approved bank questions outside the current-format pool."),
    }
