"""Subject plugin for STA416 Applied Probability and Statistics (Type D recycle).

The Library prebuilder calls :func:`build_seed`; all questions come from the
approved bank through the STA416 role-ordered recycle assembler.
"""
from __future__ import annotations

import json
import time
from functools import lru_cache
from pathlib import Path

from src import config
from src.app.filenames import utc_year
from src.subjects.sta416 import roles

SUBJECT = "STA416"


def generator_labels() -> dict:
    return {}


def topic_labels() -> dict:
    return {
        "continuous_distributions": "CONT",
        "correlation_regression": "REG",
        "descriptive_statistics": "DESC",
        "discrete_distributions": "DISC",
        "hypothesis_testing": "HYP",
        "nonparametric": "NONPAR",
        "probability": "PROB",
        "quality_control": "QC",
        "sampling_estimation": "SAMP",
        "time_series_index": "TS",
    }


@lru_cache(maxsize=1)
def seed_cap() -> int:
    """Feasible seed count under the reuse cap (min(20, feasible))."""
    return int(roles.role_report().get("feasible_seeds") or 0)


def library_seeds() -> list[int]:
    return list(range(1, seed_cap() + 1))


def _seed_dir(seed: int) -> Path:
    return config.WEB_CACHE_DIR / SUBJECT / f"seed_{int(seed):02d}"


def library_metadata(seed: int) -> dict:
    path = _seed_dir(seed) / "meta.json"
    if not path.is_file():
        return {}
    try:
        return dict(json.loads(path.read_text(encoding="utf-8")))
    except (OSError, ValueError):
        return {}


def build_seed(seed: int, out_dir: Path | None = None,
               force: bool = True, scheme_only: bool = False) -> dict:
    """Build one STA416 seed into the Library cache."""
    from src.subjects.sta416.assemble_v5 import build_seed as _build_seed

    seed = int(seed)
    cap = seed_cap()
    if seed < 1 or seed > cap:
        raise ValueError(f"STA416 seed must be between 1 and {cap}")
    target = (Path(out_dir) if out_dir is not None else _seed_dir(seed))
    target.mkdir(parents=True, exist_ok=True)
    if not force and (target / "meta.json").is_file():
        return {"seed": seed, "path": str(target), "cached": True}

    result = _build_seed(seed, out_dir=target)
    qa = result["qa"]
    if qa.get("problems"):
        raise RuntimeError(f"STA416 seed {seed} QA failed: {qa['problems']}")

    meta_path = target / "meta.json"
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    plan = json.loads((target / "plan.json").read_text(encoding="utf-8"))
    created = time.time()
    topics: dict[str, int] = {}
    for slot in plan.get("slots") or []:
        for topic in slot.get("topic_tags") or ["general"]:
            topics[topic] = topics.get(topic, 0) + int(
                slot.get("marks") or 0)
    files = {
        "paper_docx": str(target / "paper.docx"),
        "paper_pdf": str(target / "paper.pdf"),
        "scheme_docx": str(target / "scheme.docx"),
        "scheme_pdf": str(target / "scheme.pdf"),
    }
    meta.update({
        "subject": SUBJECT,
        "seed": seed,
        "mode": "recycle",
        "model": "sta416-v2-role-recycle",
        "cost_usd": 0.0,
        "accepted": len(plan.get("slots") or []),
        "placeholders": 0,
        "total_slots": len(plan.get("slots") or []),
        "total_marks": plan.get("total_marks", 0),
        "paper_pages": result.get("paper_pages", 0),
        "scheme_pages": result.get("scheme_pages", 0),
        "has_practice_mode": False,
        "has_placeholders": False,
        "created": created,
        "year": utc_year(created),
        "topic_marks": dict(sorted(topics.items())),
        "summary": {"total_marks": plan.get("total_marks", 0)},
        "files": files,
        "progress": [{
            "question": slot["question_id"],
            "slot": slot["slot"],
            "status": "accepted",
            "message": ", ".join(slot.get("topic_tags") or []),
            "cost_usd": 0,
            "calls": 0,
            "accepted": 1,
            "placeholders": 0,
        } for slot in plan.get("slots") or []],
        "document_versions": {
            "2": {
                "label": "v2",
                "playbook_version": "3.0",
                "built": created,
                "files": files,
            }
        },
    })
    meta_path.write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
    return {"seed": seed, "path": str(target), "cached": False,
            "files": files, "qa": qa}
