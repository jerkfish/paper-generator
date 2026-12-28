"""Subject plugin for CSC520 Principles of Operating Systems (Type D recycle)."""
from __future__ import annotations

from pathlib import Path

SUBJECT = "CSC520"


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


def build_seed(seed: int, out_dir: Path | None = None,
               force: bool = True, scheme_only: bool = False) -> dict:
    raise NotImplementedError("CSC520 Library prebuild is not implemented yet")
