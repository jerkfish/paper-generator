"""Shared five-question role layout for MAT421 Calculus I.

Current MAT421 papers have five questions in a stable role order:

    Q1  functions, limits and continuity
    Q2  differentiation, implicit differentiation and linear approximation
    Q3  applications of differentiation: curve sketching, related rates,
        optimisation
    Q4  integration, sequences/summation and the Fundamental Theorem of
        Calculus
    Q5  applications of integration: area and volumes of revolution

The 2018-2019 papers use an 11-13 short-question format; they remain in the
approved bank but do not follow the five-question role order and are not used
by the current-format assembler.  The 2014-JUN source PDF is missing printed
page 5 (4 questions, accepted by the owner); 2021-AUG totals 60 marks
(accepted by the owner).
"""
from __future__ import annotations

from collections import Counter, defaultdict
from pathlib import Path

from src import config
from src.bank.store import BankStore

SUBJECT = "MAT421"
TRACKING = config.TRACKING_DIR / "mat421"
BANK = TRACKING / "bank"
REUSE_CAP = 4

ROLE_ORDER = ("Q1", "Q2", "Q3", "Q4", "Q5")
ROLE_TITLES = {
    "Q1": "Functions, limits and continuity",
    "Q2": "Differentiation, implicit differentiation and linear approximation",
    "Q3": ("Applications of differentiation: curve sketching, rate of "
           "change and optimisation"),
    "Q4": "Integration, sequences and the Fundamental Theorem of Calculus",
    "Q5": "Applications of integration: area and volumes of revolution",
}


def five_question_papers(questions: list[dict]) -> set[str]:
    """Return paper ids that use the current five-question format."""
    by_paper: dict[str, list[dict]] = defaultdict(list)
    for question in questions:
        by_paper[str(question.get("source_paper") or "")].append(question)
    result = set()
    for paper, rows in by_paper.items():
        if not (4 <= len(rows) <= 5):
            continue
        if all(int(row.get("question_no") or 0) <= 5 for row in rows):
            result.add(paper)
    return result


def role_for_question(question: dict,
                      five_papers: set[str] | None = None) -> str | None:
    if question.get("status") != "approved":
        return None
    paper = str(question.get("source_paper") or "")
    if five_papers is None:
        store = BankStore(BANK)
        five_papers = five_question_papers(list(store.questions()))
    if paper not in five_papers:
        return None
    number = int(question.get("question_no") or 0)
    if not 1 <= number <= 5:
        return None
    return f"Q{number}"


def approved_questions() -> list[dict]:
    store = BankStore(BANK)
    return [question for question in store.questions()
            if question.get("status") == "approved"]


def role_pools(questions: list[dict] | None = None) -> dict[str, list[dict]]:
    questions = questions if questions is not None else approved_questions()
    five_papers = five_question_papers(questions)
    pools: dict[str, list[dict]] = {role: [] for role in ROLE_ORDER}
    for question in sorted(questions, key=lambda row: str(row.get("id"))):
        role = role_for_question(question, five_papers)
        if role:
            pools[role].append(question)
    return pools


def role_report() -> dict:
    questions = approved_questions()
    pools = role_pools(questions)
    five_papers = five_question_papers(questions)
    rows = {}
    for role in ROLE_ORDER:
        pool = pools[role]
        rows[role] = {
            "title": ROLE_TITLES[role],
            "papers": len(pool),
            "questions": len(pool),
            "marks_min": min((int(q.get("marks") or 0) for q in pool),
                             default=0),
            "marks_max": max((int(q.get("marks") or 0) for q in pool),
                             default=0),
            "marks_distribution": dict(sorted(Counter(
                int(q.get("marks") or 0) for q in pool).items())),
            "question_ids": [q["id"] for q in pool],
        }
    min_pool = min((len(pools[role]) for role in ROLE_ORDER), default=0)
    # Without reuse across seeds, each seed consumes one question from every
    # role; the bottleneck role is Q5 in this bank.  With reuse cap 4 and the
    # shared Library policy min(20, feasible), the role planner can reach 20
    # seeds as long as every role has at least 5 questions (20 / 4).
    feasible_with_cap = 0
    if min_pool:
        feasible_with_cap = min(
            20, min(len(pools[role]) for role in ROLE_ORDER) * REUSE_CAP)
    return {
        "schema_version": 1,
        "subject": SUBJECT,
        "generated_on": "",
        "reuse_cap": REUSE_CAP,
        "library_size_policy": "min(20, feasible)",
        "five_question_papers": sorted(five_papers),
        "five_question_paper_count": len(five_papers),
        "role_order": list(ROLE_ORDER),
        "slot_roles": rows,
        "distinct_seeds_without_reuse": min_pool,
        "feasible_seeds": int(feasible_with_cap),
        "total_approved_questions": len(questions),
        "current_format_questions": sum(len(pools[r]) for r in ROLE_ORDER),
        "notes": (
            "Role order is the printed past-paper question order Q1-Q5 of "
            "the 17 complete five-question papers plus the 4 approved "
            "questions of the incomplete-but-accepted MAT421-2014-JUN paper. "
            "Marks are printed from the source question; marks are not a "
            "selection constraint (owner accepted papers not totaling 100 "
            "marks on 2026-12-22). The 2018-2019 11-13 short-question "
            "papers remain approved bank questions but are outside the "
            "current five-question format."),
    }
