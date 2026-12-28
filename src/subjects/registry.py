"""Subject registry discovered from ``subjects/<CODE>/subject.json``.

The registry is the only place the app learns which subjects exist.  A subject
with status ``available`` may generate and browse papers; ``coming_soon``
subjects are shown on the home page but have no data or generators;
``not_available`` subjects are shown as unavailable and will not be built.

No subject code is special-cased in application code.  Behaviour comes from
the subject's ``type`` (A/B/C), ``capabilities`` block and the optional
``plugins`` entry points.  Subject-specific code lives in
``src/subjects/<code>/`` and is loaded by dotted path from the registry.

Type summary (see ``docs/SUBJECT_PLAYBOOK.md``):
  A - lecture slides + LLM theory pipeline
  B - deterministic computed papers (no LLM)
  C - hybrid: deterministic generators plus LLM theory where appropriate
  D - asset-first assembly from approved real questions and source assets
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

from src import config

VALID_STATUSES = {"available", "coming_soon", "not_available"}
VALID_TYPES = {"A", "B", "C", "D"}

PUBLIC_CAPABILITY_KEYS = (
    "subject_type", "generation", "prebuild", "public_documents",
    "needs_llm", "uses_slides", "uses_past_papers", "deterministic",
    "practice_mode", "placeholders", "public_scheme_requires_quote_marker",
)


class SubjectError(ValueError):
    pass


class SubjectNotFound(SubjectError):
    pass


@dataclass(frozen=True)
class Subject:
    code: str
    title: str
    status: str
    status_note: str = ""
    elective: bool = False
    elective_group: str = ""
    elective_language: str = ""
    course_codes: tuple[str, ...] = ()
    code_aliases: tuple[str, ...] = ()
    header_text: str = ""
    template_path: str = ""
    fingerprint: dict = field(default_factory=dict)
    deck_map: dict = field(default_factory=dict)
    topic_deck_allowlist: dict = field(default_factory=dict)
    enabled_computed_generators: list[str] = field(default_factory=list)
    has_practice_mode: bool = True
    has_placeholders: bool = True
    highlight_no_past_papers: bool = False
    order: int = 9999
    registry_path: Path | None = None
    subject_type: str = "C"
    capabilities: dict = field(default_factory=dict)
    permissions: dict = field(default_factory=dict)
    plugins: dict = field(default_factory=dict)
    topic_labels: dict = field(default_factory=dict)
    strategy: str = ""
    variants: dict = field(default_factory=dict)
    library: dict = field(default_factory=dict)
    answers: dict = field(default_factory=dict)
    extraction: dict = field(default_factory=dict)
    documents: dict = field(default_factory=dict)

    @property
    def available(self) -> bool:
        return self.status == "available"

    @property
    def public_document_versions(self) -> set[str]:
        """Document versions the public bundle may expose.

        Defaults to the original version only; a new document version is not
        public until the subject contract and Gate C record it.
        """
        values = (self.documents or {}).get("public_versions") or [1]
        return {str(value) for value in values}

    @property
    def route(self) -> str:
        return self.code.lower()

    @property
    def deterministic(self) -> bool:
        return self.capabilities.get("generation") == "deterministic"

    @property
    def needs_llm(self) -> bool:
        return bool(self.capabilities.get("needs_llm", not self.deterministic))

    @property
    def public_scheme_requires_quote_marker(self) -> bool:
        return bool(self.capabilities.get(
            "public_scheme_requires_quote_marker", not self.deterministic))

    @property
    def has_past_papers(self) -> bool:
        """True when the registry records a real past-paper source."""
        fingerprint = self.fingerprint or {}
        return bool(fingerprint.get("source_papers")
                    or fingerprint.get("source")
                    or fingerprint.get("paper_count"))

    def plugin_path(self, name: str) -> str:
        return str(self.plugins.get(name, "") or "")

    def public_dict(self) -> dict:
        """Fields safe to publish. Internal paths and deck maps stay private."""
        capabilities = {
            key: self.capabilities[key]
            for key in PUBLIC_CAPABILITY_KEYS
            if key in self.capabilities
        }
        data = {
            "code": self.code,
            "title": self.title,
            "status": self.status,
            "status_note": self.status_note,
            "course_codes": list(self.course_codes),
            "type": self.subject_type,
            "header_text": self.header_text,
            "enabled_computed_generators": list(self.enabled_computed_generators),
            "has_practice_mode": self.has_practice_mode,
            "has_placeholders": self.has_placeholders,
            "order": self.order,
            "has_past_papers": self.has_past_papers,
            "highlight_no_past_papers": self.highlight_no_past_papers,
            "capabilities": capabilities,
            "strategy": self.strategy,
            "variants": dict(self.variants),
            "library": dict(self.library),
            "answers": dict(self.answers),
            "documents": {
                "versions": list((self.documents or {}).get("versions") or [1]),
                "public_versions": sorted(self.public_document_versions),
            },
        }
        if self.elective:
            data["elective"] = True
            data["elective_group"] = self.elective_group or "other"
            if self.elective_language:
                data["elective_language"] = self.elective_language
        if self.code_aliases:
            data["code_aliases"] = list(self.code_aliases)
        return data


def subjects_dir(root: Path | None = None) -> Path:
    return Path(root or config.PROJECT_ROOT) / "subjects"


def _infer_type(data: dict, deck_map: dict,
                enabled_generators: list[str]) -> str:
    caps = data.get("capabilities") or {}
    declared = str(data.get("type") or caps.get("subject_type") or "").upper()
    if declared in VALID_TYPES:
        return declared
    # Data-driven inference for the existing registry files, which predate the
    # explicit type field.  No subject code is referenced here.
    if deck_map:
        return "A"
    if enabled_generators:
        return "B"
    return "C"


def _default_capabilities(subject_type: str) -> dict:
    deterministic = subject_type in {"B", "D"}
    uses_slides = subject_type in {"A", "C"}
    asset_first = subject_type == "D"
    return {
        "subject_type": subject_type,
        "generation": ("deterministic" if deterministic else
                       "llm_theory" if subject_type == "A" else "hybrid"),
        "prebuild": ("plugin" if deterministic else
                     "llm_seed_set" if subject_type == "A" else "plugin"),
        "public_documents": ("copy_cached" if deterministic else
                             "rebuild_scheme"),
        "needs_llm": not deterministic,
        "uses_slides": uses_slides,
        "uses_past_papers": True,
        "deterministic": deterministic,
        "practice_mode": not deterministic,
        "placeholders": not deterministic,
        "public_scheme_requires_quote_marker": not deterministic,
        "asset_first": asset_first,
    }


def _default_permissions() -> dict:
    blank = {
        "allowed": False,
        "basis": "unsure",
        "confirmed_by": "",
        "confirmed_on": "",
        "notes": "Not recorded",
    }
    return {
        "papers": dict(blank),
        "scheme": dict(blank),
        "slides": dict(blank),
        "publication": dict(blank),
    }


def _load_one(path: Path) -> Subject:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception as e:
        raise SubjectError(f"cannot read subject registry {path}: {e}") from e
    if not isinstance(data, dict):
        raise SubjectError(f"subject registry must be a JSON object: {path}")
    code = str(data.get("code", "")).strip().upper()
    title = str(data.get("title", "")).strip()
    status = str(data.get("status", "")).strip().lower()
    if not code or not title:
        raise SubjectError(f"subject registry needs code and title: {path}")
    if status not in VALID_STATUSES:
        raise SubjectError(
            f"subject {code}: status must be one of {sorted(VALID_STATUSES)}")

    deck_map = dict(data.get("deck_map") or {})
    enabled = list(data.get("enabled_computed_generators") or [])
    subject_type = _infer_type(data, deck_map, enabled)
    raw_caps = dict(data.get("capabilities") or {})
    default_caps = _default_capabilities(subject_type)
    capabilities = {**default_caps, **raw_caps}
    capabilities["subject_type"] = subject_type
    # A subject type is a promise about the pipeline.  Keep the derived flags
    # consistent even if an old registry file only has the legacy booleans.
    deterministic = capabilities.get("generation") == "deterministic"
    if "needs_llm" not in raw_caps:
        capabilities["needs_llm"] = not deterministic
    if "deterministic" not in raw_caps:
        capabilities["deterministic"] = deterministic
    capabilities.setdefault(
        "public_scheme_requires_quote_marker", not deterministic)

    practice = bool(data.get(
        "has_practice_mode",
        capabilities.get("practice_mode", not deterministic)))
    placeholders = bool(data.get(
        "has_placeholders",
        capabilities.get("placeholders", not deterministic)))
    capabilities["practice_mode"] = practice
    capabilities["placeholders"] = placeholders

    permissions = _default_permissions()
    permissions.update(dict(data.get("permissions") or {}))

    strategy = str(data.get("strategy") or (
        "recycle" if subject_type == "D" else "generate")).lower()
    variants = {"enabled": False}
    variants.update(dict(data.get("variants") or {}))
    library = {"size_policy": "min(20, feasible)"}
    library.update(dict(data.get("library") or {}))
    answers = {"sources": []}
    answers.update(dict(data.get("answers") or {}))
    extraction = dict(data.get("extraction") or {})
    documents = {"versions": [1], "public_versions": [1]}
    documents.update(dict(data.get("documents") or {}))
    elective = bool(data.get("elective", False))
    elective_group = str(data.get("elective_group", "")).strip().lower()
    if elective and not elective_group:
        elective_group = "other"
    raw_courses = data.get("course_codes")
    if isinstance(raw_courses, str):
        raw_courses = [raw_courses]
    elif not isinstance(raw_courses, list):
        raw_courses = []
    course_codes = tuple(sorted({
        str(value).strip().upper()
        for value in raw_courses
        if str(value).strip()
    }))
    if not course_codes:
        course_codes = tuple(config.SITE_COURSE_CODES[:1])
    raw_aliases = data.get("code_aliases")
    if isinstance(raw_aliases, str):
        raw_aliases = [raw_aliases]
    elif not isinstance(raw_aliases, list):
        raw_aliases = []
    code_aliases = tuple(sorted({
        str(value).strip().upper()
        for value in raw_aliases
        if str(value).strip() and str(value).strip().upper() != code
    }))

    return Subject(
        code=code,
        title=title,
        status=status,
        status_note=str(data.get("status_note", "")),
        elective=elective,
        elective_group=elective_group,
        elective_language=str(data.get("elective_language", "")).strip(),
        course_codes=course_codes,
        code_aliases=code_aliases,
        header_text=str(data.get("header_text", "")),
        template_path=str(data.get("template_path", "")),
        fingerprint=dict(data.get("fingerprint") or {}),
        deck_map=deck_map,
        topic_deck_allowlist=dict(data.get("topic_deck_allowlist") or {}),
        enabled_computed_generators=enabled,
        has_practice_mode=practice,
        has_placeholders=placeholders,
        highlight_no_past_papers=bool(
            data.get("highlight_no_past_papers", False)),
        order=int(data.get("order", 9999)),
        registry_path=path,
        subject_type=subject_type,
        capabilities=capabilities,
        permissions=permissions,
        plugins=dict(data.get("plugins") or {}),
        topic_labels=dict(data.get("topic_labels") or {}),
        strategy=strategy,
        variants=variants,
        library=library,
        answers=answers,
        extraction=extraction,
        documents=documents,
    )


def load_subjects(root: Path | None = None) -> dict[str, Subject]:
    """Scan the registry folder. Available subjects sort before stubs."""
    base = subjects_dir(root)
    if not base.exists():
        raise SubjectError(f"subject registry folder not found: {base}")
    found: dict[str, Subject] = {}
    for path in sorted(base.glob("*/subject.json")):
        subject = _load_one(path)
        if subject.code in found:
            raise SubjectError(
                f"duplicate subject code {subject.code}: "
                f"{found[subject.code].registry_path} and {path}")
        found[subject.code] = subject
    if not found:
        raise SubjectError(f"no subjects found under {base}")
    return dict(sorted(
        found.items(),
        key=lambda item: (item[1].status != "available",
                          item[1].order, item[0])))


def get_subject(code: str, root: Path | None = None) -> Subject:
    key = str(code).strip().upper()
    subjects = load_subjects(root)
    try:
        return subjects[key]
    except KeyError:
        raise SubjectNotFound(f"unknown subject: {code}") from None


def available_subjects(root: Path | None = None) -> list[Subject]:
    return [s for s in load_subjects(root).values() if s.available]


def subjects_for_table(
        subjects: dict[str, Subject] | list[Subject]) -> list[Subject]:
    """Display order for the homepage table.

    Language electives are kept together at the end, grouped by language with
    Level I/II/III consecutive; all other subjects keep registry order.
    """
    items = list(subjects.values() if isinstance(subjects, dict)
                 else subjects)
    language = [subject for subject in items
                if subject.elective_group == "language"]
    others = [subject for subject in items
              if subject.elective_group != "language"]
    language.sort(key=lambda subject: (
        (subject.elective_language or "").lower(),
        subject.code,
    ))
    return others + language


def course_options(subjects: dict[str, Subject] | list[Subject],
                   preferred: tuple[str, ...] | list[str] = ()) -> tuple[str, ...]:
    """Course codes present in the registry, preferred order first."""
    found = {
        code
        for subject in (subjects.values() if isinstance(subjects, dict)
                        else subjects)
        for code in subject.course_codes
    }
    ordered = [
        str(code).strip().upper()
        for code in preferred
        if str(code).strip().upper() in found
    ]
    for code in sorted(found):
        if code not in ordered:
            ordered.append(code)
    return tuple(ordered)


def default_subject_code(root: Path | None = None) -> str:
    """First available subject, else the first registry entry.

    This is deliberately data-driven; no subject code is embedded in the app.
    """
    subjects = list(load_subjects(root).values())
    for subject in subjects:
        if subject.available:
            return subject.code
    return subjects[0].code


def default_generation_subject_code(root: Path | None = None) -> str:
    """First available subject that offers a generation pipeline."""
    subjects = list(load_subjects(root).values())
    for subject in subjects:
        if subject.available and subject.capabilities.get("generation"):
            return subject.code
    return default_subject_code(root)
