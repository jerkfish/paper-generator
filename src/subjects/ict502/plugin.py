"""Subject plugin for ICT502 (Type D recycle)."""
from __future__ import annotations


def generator_labels() -> dict:
    return {}


def topic_labels() -> dict:
    return {
        "database_concepts": "CON",
        "relational_model": "REL",
        "sql": "SQL",
        "transaction": "TXN",
        "database_development": "DEV",
        "data_warehouse": "DW",
        "recovery": "REC",
        "erd": "ERD",
        "distributed_db": "DDB",
        "query_processing": "QP",
        "normalization": "NOR",
        "file_system": "FS",
        "concurrency_control": "CC",
        "security": "SEC",
    }
