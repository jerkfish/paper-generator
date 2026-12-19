"""Shared pytest configuration.

Some subject tests exercise private working data under ``data/`` that is not
committed to the public repository.  Skip those files when the private data is
absent so CI can run the public test suite without false failures.
"""
from __future__ import annotations

from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]

# Test modules that require private inputs (past papers, templates, tracking
# caches) which are intentionally excluded from the public repository.
PRIVATE_DATA_FILES = {
    "test_csc402_builder.py",
    "test_csc402_generators.py",
    "test_csc413_builder.py",
    "test_csc429_pure_pipeline.py",
    "test_csc429_seed_pilot.py",
    "test_csc429_taxonomy.py",
    "test_ict450_rejected_registry.py",
    "test_mat133_builder.py",
    "test_mat133_generators.py",
    "test_mat133_taxonomy.py",
    "test_mat133_v5.py",
    "test_mat406_gate_b.py",
    "test_mat406_v5.py",
    "test_register_papers.py",
    "test_theory.py",
}


def pytest_collection_modifyitems(config, items):
    if (ROOT / "data" / "tracking" / "ict502").is_dir():
        return
    marker = pytest.mark.skip(
        reason="requires private data/ inputs not present in public checkout")
    for item in items:
        if Path(str(item.path)).name in PRIVATE_DATA_FILES:
            item.add_marker(marker)
