"""Current-format layout and feasibility for CSC435 Object-Oriented Programming.

The current CSC435 format follows the nine newest papers (2022-2026):

    PART A   20 objective questions x 2 marks = 40 marks
    PART B   QUESTION 1  15 marks
             QUESTION 2  30 marks
             QUESTION 3  15 marks
    Total    100 marks, 3 HOURS

Part A pools every approved 2-mark objective bank question (the objective
format is stable across the 2008-2026 papers).  Part B uses the current-format
papers with the printed 15/30/15 structured marks and question order.  All
counts derive from approved bank records; no question is invented.
"""
from __future__ import annotations

from collections import Counter, defaultdict

from src import config
from src.bank.store import BankStore

SUBJECT = "CSC435"
TRACKING = config.TRACKING_DIR / "csc435"
BANK = TRACKING / "bank"
REUSE_CAP = 4

PART_A_COUNT = 20
PART_A_MARKS = 2
PART_A_TOTAL = PART_A_COUNT * PART_A_MARKS
PART_B_ORDER = ("Q1", "Q2", "Q3")
PART_B_MARKS = {"Q1": 15, "Q2": 30, "Q3": 15}
PART_B_TITLES = {
    "Q1": "Class and object definitions (15 marks)",
    "Q2": "Class design, inheritance and polymorphism (30 marks)",
    "Q3": "File I/O and exception handling (15 marks)",
}
TOTAL_MARKS = PART_A_TOTAL + sum(PART_B_MARKS.values())


def approved_questions() -> list[dict]:
    store = BankStore(BANK)
    return [question for question in store.questions()
            if question.get("status") == "approved"]


def current_format_papers(questions: list[dict]) -> set[str]:
    """Papers with 20 objective questions and Part B 15/30/15 structured Q1-Q3."""
    by_paper: dict[str, list[dict]] = defaultdict(list)
    for question in questions:
        if question.get("status") != "approved":
            continue
        by_paper[str(question.get("source_paper") or "")].append(question)
    result: set[str] = set()
    for paper, rows in by_paper.items():
        part_a = [row for row in rows if row.get("part") == "A"]
        part_b = [row for row in rows if row.get("part") != "A"]
        if len(part_a) != PART_A_COUNT:
            continue
        if any(int(row.get("marks") or 0) != PART_A_MARKS for row in part_a):
            continue
        ordered = sorted(part_b, key=lambda row: int(
            row.get("question_no") or 0))
        numbers = [int(row.get("question_no") or 0) for row in ordered]
        marks = [row.get("marks") for row in ordered]
        if (len(ordered) == 3 and numbers == [1, 2, 3]
                and marks == [15, 30, 15]):
            result.add(paper)
    return result


def part_a_pool(questions: list[dict] | None = None) -> list[dict]:
    questions = questions if questions is not None else approved_questions()
    return sorted(
        [question for question in questions
         if question.get("part") == "A"
         and int(question.get("marks") or 0) == PART_A_MARKS],
        key=lambda row: str(row.get("id")))


def part_b_pools(questions: list[dict] | None = None
                 ) -> dict[str, list[dict]]:
    questions = questions if questions is not None else approved_questions()
    current = current_format_papers(questions)
    pools: dict[str, list[dict]] = {role: [] for role in PART_B_ORDER}
    for question in sorted(questions, key=lambda row: str(row.get("id"))):
        if question.get("status") != "approved":
            continue
        if str(question.get("source_paper") or "") not in current:
            continue
        number = int(question.get("question_no") or 0)
        if not 1 <= number <= 3:
            continue
        role = f"Q{number}"
        if question.get("marks") != PART_B_MARKS[role]:
            continue
        pools[role].append(question)
    return pools


def role_pools(questions: list[dict] | None = None) -> dict[str, list[dict]]:
    questions = questions if questions is not None else approved_questions()
    pools = part_b_pools(questions)
    pools["A"] = part_a_pool(questions)
    return pools


def role_report() -> dict:
    questions = approved_questions()
    part_a = part_a_pool(questions)
    part_b = part_b_pools(questions)
    current = current_format_papers(questions)
    rows = {
        "A": {
            "title": "PART A objective questions",
            "questions": len(part_a),
            "marks_per_slot": PART_A_MARKS,
            "slots_per_seed": PART_A_COUNT,
            "marks_distribution": dict(sorted(Counter(
                int(q.get("marks") or 0) for q in part_a).items())),
            "question_ids": [q["id"] for q in part_a],
        },
    }
    for role in PART_B_ORDER:
        pool = part_b[role]
        rows[role] = {
            "title": PART_B_TITLES[role],
            "marks": PART_B_MARKS[role],
            "papers": len(pool),
            "questions": len(pool),
            "question_ids": [q["id"] for q in pool],
        }
    # Distinct seeds without reuse are limited by the smallest per-role pool
    # and by the 20 objective slots available in the Part A pool.
    without_reuse = min(
        len(part_a) // PART_A_COUNT,
        min((len(part_b[role]) for role in PART_B_ORDER), default=0),
    )
    # Reuse cap 4: each Part B role can supply len(pool) * cap uses; Part A
    # can supply len(part_a) * cap uses / 20 slots per seed.
    feasible = min(
        20,
        len(part_a) * REUSE_CAP // PART_A_COUNT,
        min((len(part_b[role]) * REUSE_CAP for role in PART_B_ORDER),
            default=0),
    )
    return {
        "schema_version": 1,
        "subject": SUBJECT,
        "generated_on": "",
        "reuse_cap": REUSE_CAP,
        "library_size_policy": "min(20, feasible)",
        "current_format_papers": sorted(current),
        "current_format_paper_count": len(current),
        "part_a_slots": PART_A_COUNT,
        "part_a_marks_each": PART_A_MARKS,
        "part_a_total": PART_A_TOTAL,
        "part_b_order": list(PART_B_ORDER),
        "part_b_marks": dict(PART_B_MARKS),
        "total_marks": TOTAL_MARKS,
        "slot_roles": rows,
        "distinct_seeds_without_reuse": int(without_reuse),
        "feasible_seeds": int(feasible),
        "total_approved_questions": len(questions),
        "current_format_questions": len(current) * 23,
        "notes": (
            "Current format is the nine 2022-2026 papers: PART A 20 objective "
            "questions x 2 marks (40 marks) and PART B three structured "
            "questions Q1=15, Q2=30, Q3=15 (60 marks); total 100 marks, "
            "3 HOURS. Part A pools every approved 2-mark objective question; "
            "Part B pools the current-format 15/30/15 questions in printed "
            "question order. Older Part B questions remain approved bank "
            "questions outside the current Part B role order."),
    }
