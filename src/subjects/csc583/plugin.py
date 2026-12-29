"""Subject plugin scaffold for CSC583 Artificial Intelligence Algorithms.

Type D recycle: questions come from the shared approved past-paper bank.
"""
from __future__ import annotations

SUBJECT = "CSC583"


def generator_labels() -> dict:
    return {}


def topic_labels() -> dict:
    return {"general": "GEN"}


def seed_cap() -> int:
    return 0


def library_seeds() -> list[int]:
    return []


def library_metadata(seed: int) -> dict:
    return {}


def build_seed(seed: int, out_dir=None, force: bool = True,
               scheme_only: bool = False) -> dict:
    raise NotImplementedError("CSC583 Library prebuild is not implemented yet")
