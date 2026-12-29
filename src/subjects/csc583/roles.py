"""Current-format layout, feasibility and deterministic plans for CSC583.

The current CSC583 format follows the eight newest papers (2023-2026):

    PART A   15 objective questions x 2 marks = 30 marks
    PART B   4 structured questions, printed marks totalling 70 marks
    Total    100 marks, 3 HOURS

Part A pools every approved 2-mark objective bank question (120 across the
eight current papers).  Part B pools the structured questions of the eight
current-format papers; the printed marks per structured question vary
(14/15/16/20) but each current paper's four structured questions always total
70 marks.  The assembler therefore requires four distinct-source-paper
structured questions whose printed marks sum exactly to 70 (no tolerance).

All selections derive from approved bank records; no question is invented.
"""
from __future__ import annotations

import hashlib
import itertools
from collections import Counter, defaultdict

from src import config
from src.bank.store import BankStore

SUBJECT = "CSC583"
TRACKING = config.TRACKING_DIR / "csc583"
BANK = TRACKING / "bank"
REUSE_CAP = 4

PART_A_COUNT = 15
PART_A_MARKS = 2
PART_A_TOTAL = PART_A_COUNT * PART_A_MARKS
PART_B_COUNT = 4
PART_B_TOTAL = 70
TOTAL_MARKS = PART_A_TOTAL + PART_B_TOTAL
DURATION = "3 HOURS"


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
    """Return per-paper Part A count/marks and structured marks for current
    papers (15 objective x 2 + 4 structured summing 70)."""
    result: dict[str, dict] = {}
    for paper, rows in sorted(_paper_groups(questions).items()):
        part_a = sorted(
            [row for row in rows if row.get("part") == "A"],
            key=lambda row: int(row.get("question_no") or 0))
        part_b = sorted(
            [row for row in rows if row.get("part") != "A"],
            key=lambda row: int(row.get("question_no") or 0))
        if len(part_a) != PART_A_COUNT:
            continue
        if any(int(row.get("marks") or 0) != PART_A_MARKS for row in part_a):
            continue
        b_numbers = [int(row.get("question_no") or 0) for row in part_b]
        b_marks = [int(row.get("marks") or 0) for row in part_b]
        if (len(part_b) == PART_B_COUNT and b_numbers == [1, 2, 3, 4]
                and sum(b_marks) == PART_B_TOTAL
                and all(marks > 0 for marks in b_marks)):
            result[paper] = {
                "part_a_questions": len(part_a),
                "part_a_marks": [int(row.get("marks") or 0)
                                 for row in part_a],
                "part_b_marks": b_marks,
                "part_b_total": sum(b_marks),
                "total_marks": (sum(int(row.get("marks") or 0)
                                    for row in part_a) + sum(b_marks)),
            }
    return result


def current_format_papers(questions: list[dict] | None = None) -> set[str]:
    questions = questions if questions is not None else approved_questions()
    return set(formatted_paper_marks(questions))


def part_a_pool(questions: list[dict] | None = None) -> list[dict]:
    questions = questions if questions is not None else approved_questions()
    return sorted(
        [row for row in questions
         if row.get("status") == "approved"
         and row.get("part") == "A"
         and int(row.get("marks") or 0) == PART_A_MARKS],
        key=lambda row: str(row.get("id")))


def structured_pool(questions: list[dict] | None = None) -> list[dict]:
    questions = questions if questions is not None else approved_questions()
    current = current_format_papers(questions)
    return sorted(
        [row for row in questions
         if row.get("status") == "approved"
         and row.get("part") != "A"
         and str(row.get("source_paper") or "") in current
         and int(row.get("marks") or 0) > 0],
        key=lambda row: str(row.get("id")))


def role_pools(questions: list[dict] | None = None) -> dict[str, list[dict]]:
    questions = questions if questions is not None else approved_questions()
    return {
        "A": part_a_pool(questions),
        "B": structured_pool(questions),
    }


def valid_structured_combinations(questions: list[dict] | None = None,
                                  *, distinct_papers: bool = True) -> list[
                                      tuple[dict, ...]]:
    pool = structured_pool(questions)
    combos = []
    for combo in itertools.combinations(pool, PART_B_COUNT):
        if sum(int(row.get("marks") or 0) for row in combo) != PART_B_TOTAL:
            continue
        if len({int(row.get("question_no") or 0) for row in combo}) != 4:
            continue
        if distinct_papers and len({str(row.get("source_paper") or "")
                                    for row in combo}) != PART_B_COUNT:
            continue
        combos.append(combo)
    return combos


def _tie(seed: int, slot: str, qid: str) -> str:
    return hashlib.sha1(f"{seed}:{slot}:{qid}".encode("utf-8")).hexdigest()


def build_plans(seed_count: int = 20, questions: list[dict] | None = None,
                *, require_usable_answers: bool = False,
                force_no_reuse: bool = False) -> list[dict]:
    """Build deterministic approved-only plans for CSC583 seeds.

    Each seed has 15 PART A objective questions (2 marks each) and four
    PART B structured questions from four distinct current-format source
    papers whose printed marks sum exactly to 70.  Seeds 1-3 use questions
    never used in an earlier seed when feasible; later seeds respect the
    reuse cap of 4 across the generated plan set.
    """
    questions = questions if questions is not None else approved_questions()
    by_id = {str(q["id"]): q for q in questions
             if q.get("status") == "approved"}
    if require_usable_answers:
        by_id = {qid: q for qid, q in by_id.items()
                 if (q.get("_answer") or {}).get("usable")}
    part_a = [q for q in part_a_pool(list(by_id.values()))
              if str(q["id"]) in by_id]
    structured = [q for q in structured_pool(list(by_id.values()))
                  if str(q["id"]) in by_id]
    if len(part_a) < PART_A_COUNT:
        return []
    if len(structured) < PART_B_COUNT:
        return []
    combos = []
    for combo in itertools.combinations(structured, PART_B_COUNT):
        if sum(int(row.get("marks") or 0) for row in combo) != PART_B_TOTAL:
            continue
        if len({int(row.get("question_no") or 0) for row in combo}) != 4:
            continue
        if len({str(row.get("source_paper") or "")
                for row in combo}) != PART_B_COUNT:
            continue
        combos.append(combo)
    if not combos:
        return []

    uses: Counter[str] = Counter()
    last_used: dict[str, int] = {}
    used_any: set[str] = set()
    used_clusters_any: set[str] = set()
    plans: list[dict] = []
    for seed in range(1, int(seed_count) + 1):
        strict_new = force_no_reuse or seed <= 3
        # Eligible structured questions honoring reuse rules.
        eligible_structured = []
        for q in structured:
            qid = str(q["id"])
            cluster = str(q.get("duplicate_cluster")
                          or q.get("content_hash") or qid)
            if uses[qid] >= (1 if force_no_reuse else REUSE_CAP):
                continue
            if strict_new and (qid in used_any or cluster in used_clusters_any):
                continue
            eligible_structured.append(q)
        eligible_ids = {str(q["id"]) for q in eligible_structured}
        seed_combos = []
        for combo in combos:
            if not all(str(q["id"]) in eligible_ids for q in combo):
                continue
            clusters = {str(q.get("duplicate_cluster")
                            or q.get("content_hash") or q["id"])
                        for q in combo}
            if len(clusters) != PART_B_COUNT:
                continue
            if strict_new and clusters & used_clusters_any:
                continue
            seed_combos.append(combo)
        if not seed_combos:
            break

        def combo_score(combo):
            ids = [str(q["id"]) for q in combo]
            topics = Counter(
                topic for q in combo
                for topic in (q.get("topic_tags") or ["general"]))
            tags = [str(tag) for q in combo
                    for tag in (q.get("topic_tags") or ["general"])]
            return (
                sum(uses[qid] for qid in ids),
                sum(1 for qid in ids if last_used.get(qid) == seed - 1),
                -len(topics),
                sum(topic_counts[tag] for tag in tags),
                "|".join(sorted(ids)),
            )

        # Choose Part A slots greedily first to score combo topics against
        # the objective coverage?  Select structured combo with its own
        # diversity score first, then fill Part A around it.
        topic_counts: Counter[str] = Counter()
        chosen: list[dict] = []
        chosen_ids: set[str] = set()
        chosen_clusters: set[str] = set()
        paper_counts: Counter[str] = Counter()

        def pick_part_a(slot_label: str) -> dict | None:
            candidates = []
            for q in part_a:
                qid = str(q["id"])
                cluster = str(q.get("duplicate_cluster")
                              or q.get("content_hash") or qid)
                if qid in chosen_ids or cluster in chosen_clusters:
                    continue
                if uses[qid] >= (1 if force_no_reuse else REUSE_CAP):
                    continue
                if strict_new and (qid in used_any
                                   or cluster in used_clusters_any):
                    continue
                candidates.append(q)
            if not candidates:
                return None

            def score(q):
                qid = str(q["id"])
                tags = q.get("topic_tags") or ["general"]
                primary = str(tags[0] if tags else "general")
                return (
                    paper_counts[str(q.get("source_paper") or "")],
                    1 if last_used.get(qid) == seed - 1 else 0,
                    uses[qid],
                    topic_counts[primary],
                    -len(tags),
                    _tie(seed, slot_label, qid),
                )

            return min(candidates, key=score)

        best_combo = min(seed_combos, key=combo_score)
        for index, question in enumerate(
                sorted(best_combo, key=lambda q: str(q["id"])), start=1):
            qid = str(question["id"])
            cluster = str(question.get("duplicate_cluster")
                          or question.get("content_hash") or qid)
            chosen_ids.add(qid)
            chosen_clusters.add(cluster)
            paper_counts[str(question.get("source_paper") or "")] += 1
            for tag in question.get("topic_tags") or ["general"]:
                topic_counts[str(tag)] += 1
            chosen.append({
                "slot": f"B{index}",
                "part": "B",
                "question_no": int(question.get("question_no") or 0),
                "question_id": qid,
                "marks": int(question.get("marks") or 0),
                "source_paper": question.get("source_paper"),
                "topic_tags": question.get("topic_tags") or [],
                "assets": question.get("assets") or [],
                "refs": question.get("refs") or [],
                "duplicate_cluster": cluster,
                "content_hash": question.get("content_hash"),
            })
        infeasible = False
        for number in range(1, PART_A_COUNT + 1):
            slot_label = f"A{number}"
            question = pick_part_a(slot_label)
            if question is None:
                infeasible = True
                break
            qid = str(question["id"])
            cluster = str(question.get("duplicate_cluster")
                          or question.get("content_hash") or qid)
            chosen_ids.add(qid)
            chosen_clusters.add(cluster)
            paper_counts[str(question.get("source_paper") or "")] += 1
            for tag in question.get("topic_tags") or ["general"]:
                topic_counts[str(tag)] += 1
            chosen.append({
                "slot": slot_label,
                "part": "A",
                "question_no": int(question.get("question_no") or 0),
                "question_id": qid,
                "marks": int(question.get("marks") or 0),
                "source_paper": question.get("source_paper"),
                "topic_tags": question.get("topic_tags") or [],
                "assets": question.get("assets") or [],
                "refs": question.get("refs") or [],
                "duplicate_cluster": cluster,
                "content_hash": question.get("content_hash"),
            })
        if infeasible:
            break
        order = {"A" + str(i): i for i in range(1, PART_A_COUNT + 1)}
        order.update({f"B{i}": 100 + i for i in range(1, PART_B_COUNT + 1)})
        chosen.sort(key=lambda row: order[row["slot"]])
        for row in chosen:
            qid = row["question_id"]
            uses[qid] += 1
            last_used[qid] = seed
        used_any |= {row["question_id"] for row in chosen}
        used_clusters_any |= {row["duplicate_cluster"] for row in chosen}
        plans.append({
            "schema_version": 3,
            "subject": SUBJECT,
            "seed": seed,
            "slots": chosen,
            "total_marks": sum(int(slot["marks"]) for slot in chosen),
            "part_a_marks": sum(int(slot["marks"]) for slot in chosen
                                if slot["part"] == "A"),
            "part_b_marks": sum(int(slot["marks"]) for slot in chosen
                                if slot["part"] == "B"),
            "distinct_papers": len({slot["source_paper"] for slot in chosen}),
            "topic_coverage": sorted({
                topic for slot in chosen for topic in slot["topic_tags"]}),
            "reuse_cap": REUSE_CAP,
            "sources": sorted({slot["source_paper"] for slot in chosen}),
        })
    return plans


def role_report() -> dict:
    questions = approved_questions()
    part_a = part_a_pool(questions)
    structured = structured_pool(questions)
    formatted = formatted_paper_marks(questions)
    combos = valid_structured_combinations(questions)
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
        "part_a_slots": PART_A_COUNT,
        "part_a_marks_each": PART_A_MARKS,
        "part_a_total": PART_A_TOTAL,
        "part_b_slots": PART_B_COUNT,
        "part_b_total": PART_B_TOTAL,
        "total_marks": TOTAL_MARKS,
        "slot_roles": {
            "A": {
                "title": "PART A objective questions",
                "questions": len(part_a),
                "marks_per_slot": PART_A_MARKS,
                "slots_per_seed": PART_A_COUNT,
                "marks_distribution": dict(sorted(Counter(
                    int(q.get("marks") or 0) for q in part_a).items())),
                "question_ids": [q["id"] for q in part_a],
            },
            "B": {
                "title": "PART B structured questions",
                "questions": len(structured),
                "slots_per_seed": PART_B_COUNT,
                "marks_total_per_seed": PART_B_TOTAL,
                "marks_selection": "sum_exact",
                "marks_distribution": dict(sorted(mark_counts.items())),
                "valid_combinations_sum_70": len(combos),
                "valid_combinations_distinct_papers": len(combos),
                "question_ids": [q["id"] for q in structured],
            },
        },
        "structured_marks_by_paper": {
            pid: row["part_b_marks"] for pid, row in formatted.items()},
        "distinct_seeds_without_reuse": len(no_reuse_plans),
        "feasible_seeds": len(capped_plans),
        "total_approved_questions": len(questions),
        "current_format_questions": len(part_a) + len(structured),
        "notes": (
            "Current format is the eight 2023-2026 papers: PART A 15 objective "
            "questions x 2 marks (30 marks) and PART B four structured "
            "questions whose printed marks total exactly 70 marks; total "
            "100 marks, 3 HOURS. Part A pools every approved 2-mark objective "
            "question; Part B selects four current-format structured "
            "questions from distinct source papers whose printed marks sum "
            "exactly to 70 (no tolerance). Older structured questions remain "
            "approved bank questions outside the current-format pool."),
    }
