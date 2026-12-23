"""Four-question role layout for STA416 Applied Probability and Statistics.

The current STA416 format follows the seven newest four-question papers
(2023-2026).  Each paper prints four questions with fixed marks and a stable
role order:

    Q1  15 marks  descriptive statistics
    Q2  13 marks  correlation and regression
    Q3  16 marks  discrete probability distributions
    Q4  16 marks  continuous probability distributions

The older 2013-2016 five-question 100-mark papers and the 2016-2019 four-
question 15-mark papers (plus the transition 2022-FEB paper with 12/16/16/16
marks) remain approved bank questions, but their role order/marks differ and
they are outside the current-format pool.  All counts derive from the
approved bank records; no question is invented.
"""
from __future__ import annotations

from collections import Counter, defaultdict

from src import config
from src.bank.store import BankStore

SUBJECT = "STA416"
TRACKING = config.TRACKING_DIR / "sta416"
BANK = TRACKING / "bank"
REUSE_CAP = 4

ROLE_ORDER = ("Q1", "Q2", "Q3", "Q4")
ROLE_MARKS = {"Q1": 15, "Q2": 13, "Q3": 16, "Q4": 16}
ROLE_TITLES = {
    "Q1": "Descriptive statistics",
    "Q2": "Correlation and regression",
    "Q3": "Discrete probability distributions",
    "Q4": "Continuous probability distributions",
}


def current_format_papers(questions: list[dict]) -> set[str]:
    """Return paper ids with four questions carrying marks 15/13/16/16."""
    by_paper: dict[str, list[dict]] = defaultdict(list)
    for question in questions:
        if question.get("status") != "approved":
            continue
        by_paper[str(question.get("source_paper") or "")].append(question)
    result: set[str] = set()
    for paper, rows in by_paper.items():
        ordered = sorted(rows, key=lambda row: int(row.get("question_no") or 0))
        numbers = [int(row.get("question_no") or 0) for row in ordered]
        marks = [int(row.get("marks") or 0) for row in ordered]
        if (len(ordered) == 4 and numbers == [1, 2, 3, 4]
                and marks == [ROLE_MARKS[role] for role in ROLE_ORDER]):
            result.add(paper)
    return result


def role_for_question(question: dict,
                      current_papers: set[str] | None = None) -> str | None:
    if question.get("status") != "approved":
        return None
    store = BankStore(BANK)
    if current_papers is None:
        current_papers = current_format_papers(list(store.questions()))
    paper = str(question.get("source_paper") or "")
    if paper not in current_papers:
        return None
    number = int(question.get("question_no") or 0)
    if not 1 <= number <= 4:
        return None
    role = f"Q{number}"
    if int(question.get("marks") or 0) != ROLE_MARKS[role]:
        return None
    return role


def approved_questions() -> list[dict]:
    store = BankStore(BANK)
    return [question for question in store.questions()
            if question.get("status") == "approved"]


def role_pools(questions: list[dict] | None = None) -> dict[str, list[dict]]:
    questions = questions if questions is not None else approved_questions()
    current_papers = current_format_papers(questions)
    pools: dict[str, list[dict]] = {role: [] for role in ROLE_ORDER}
    for question in sorted(questions, key=lambda row: str(row.get("id"))):
        role = role_for_question(question, current_papers)
        if role:
            pools[role].append(question)
    return pools


def role_report() -> dict:
    questions = approved_questions()
    pools = role_pools(questions)
    current_papers = current_format_papers(questions)
    rows = {}
    for role in ROLE_ORDER:
        pool = pools[role]
        rows[role] = {
            "title": ROLE_TITLES[role],
            "marks": ROLE_MARKS[role],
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
        "current_format_papers": sorted(current_papers),
        "current_format_paper_count": len(current_papers),
        "role_order": list(ROLE_ORDER),
        "slot_roles": rows,
        "distinct_seeds_without_reuse": min_pool,
        "feasible_seeds": int(feasible_with_cap),
        "total_approved_questions": len(questions),
        "current_format_questions": sum(len(pools[r]) for r in ROLE_ORDER),
        "notes": (
            "Current format is the seven four-question papers 2023-FEB to "
            "2026-FEB with printed marks Q1=15, Q2=13, Q3=16, Q4=16 (60 "
            "marks, 2 HOURS). Role order follows the printed question order. "
            "The 2013-2016 five-question 100-mark papers and the 2016-2022 "
            "four-question eras remain approved bank questions outside the "
            "current-format pool."),
    }
