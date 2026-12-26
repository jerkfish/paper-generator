"""Subject plugin for CSC510 Discrete Structures (Type D recycle + notes).

Questions are recycled from approved past-paper questions in the shared bank.
Answers must be grounded in the owner-supplied CSC510 lecture notes parsed
through MinerU; notes and source citations accompany the model_unofficial /
solver_verified answers.
"""
from __future__ import annotations

SUBJECT = "CSC510"


def generator_labels() -> dict:
    return {}


def topic_labels() -> dict:
    return {
        "sets": "SET",
        "relations": "REL",
        "functions": "FUNC",
        "propositional_logic": "PROP",
        "predicate_logic": "PRED",
        "logical_equivalences": "LOGIC",
        "rules_of_inference": "INF",
        "general": "GEN",
    }
