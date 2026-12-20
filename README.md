<img src="design/pastpapr/refract/logo.svg" alt="PastPapr logo" width="420">

# PastPapr

> **Unofficial project:** PastPapr is an unofficial study aid. It is **not
> affiliated with, endorsed by, or connected to Universiti Teknologi MARA
> (UiTM)** or any other institution. Generated papers and marking schemes are
> unofficial study aids, not official exam materials, and are not
> lecturer-marked. See [LICENSE.md](LICENSE.md).

**Past papers, reassembled.** A local-first study tool that recycles real
past-paper questions into new mock papers and marking schemes. Generation runs
on your machine; the public site is a **library-only** deployment that serves
pre-built papers through Cloudflare.

The project follows one rule: **recycle, don’t invent.** A generated paper is
assembled from approved real past-paper questions, laid out in the current exam
format, with answers whose provenance is recorded.

## Contents

- [At a glance](#at-a-glance)
- [How it fits together](#how-it-fits-together)
- [The three layers](#the-three-layers)
- [The v3 lifecycle](#the-v3-lifecycle)
- [Subject types](#subject-types)
- [How a paper is made](#how-a-paper-is-made)
- [Quick start](#quick-start)
- [Subject status](#subject-status)
- [Repository map](#repository-map)
- [Common commands](#common-commands)
- [Public deployment](#public-deployment)
- [CI/CD](#cicd)
- [License and disclaimer](#license-and-disclaimer)
- [Safety and contribution rules](#safety-and-contribution-rules)
- [Documentation index](#documentation-index)
- [Tests](#tests)

## At a glance

| Item | Value |
|---|---|
| Purpose | Recycle past papers into new mock papers and marking schemes |
| Core model | Question bank + current format profile + deterministic assembler |
| Local runtime | Python 3.12+, FastAPI, `uv` |
| Subjects | 44 registry entries: 10 `available`, 30 `coming_soon`, 4 `not_available` |
| Available locally | CSC402, CSC404, CSC413, CSC429, ICT450, ICT502, ITT400, MAT406, CSC662, MAT133 |
| Published | CSC402, CSC404, CSC413, CSC429, ICT450, ICT502, ITT400, MAT406, CSC662, MAT133 |
| Public site | <https://uitmpapergen.download> |
| Public runtime | Cloudflare Worker + R2 + D1; no Python and no LLM |
| CI/CD | GitHub Actions: tests on `main`, deploy from `live` |
| Local UI | <http://127.0.0.1:8000> |
| Worker | `cloudflare/worker/` |
| Contact | jerkfish123@gmail.com |
| Repository | <https://github.com/jerkfish/paper-generator> |

**Current status:** v3 is the active playbook. It adds **Pre-V0 paper
acquisition** (PERMATA scraper) before V0 intake. The shared `src/bank/` and
`src/assemble/recycle.py` code is in use; CSC429 remains the reference
implementation. CSC404 is the newest completed Type D recycle subject: 20
seeds, Gate A/B/C approved and published on 2026-11-22. ICT502 is the first
v3 pilot: Pre-V0 through V8 are complete. Gate A was approved on 2026-11-28
after two review rounds and 23 owner recreations. Gate B was approved on
2026-11-29 after the schemes were rebuilt with GFM tables and coloured Mermaid
diagrams; Gate C was approved on 2026-12-15. The 20-seed v2 Library is
published at <https://uitmpapergen.download/ict502/>. ITT400 is the newest v3
Type D recycle subject: Pre-V0 through V8 complete, Gates A/B/C approved,
16-seed v2 Library (427 approved questions, all `model_unofficial` answers),
published library-only on 2026-12-20 at
<https://uitmpapergen.download/itt400/>.
ICT450 v1 remains archived. v1 documents are legacy only; new subjects
publish v2. See
`docs/SUBJECT_PLAYBOOK.md`, `docs/CSC404.md`, `docs/ICT502.md` and
`docs/ITT400.md`.

## How it fits together

The project has two deliberately separate environments.

- **Local generator** — reads past papers, builds a question bank, assembles
  approved questions into the current format, optionally uses MinerU or an LLM,
  and writes a private cache under `outputs/web_cache/<CODE>/`.
- **Public site** — serves a pre-built bundle from Cloudflare R2. It never runs
  Python, never makes an LLM call, and cannot generate new questions.

```mermaid
flowchart LR
  subgraph LOCAL["Local machine — Python 3.12 / uv"]
    UI["FastAPI study UI"]
    REG["Subject registry<br/>subjects/*/subject.json"]
    EXTRACT["V1 extract<br/>MinerU / legacy OCR"]
    BANK[("Question bank<br/>approved real questions")]
    FORMAT["Format profile<br/>current era"]
    ASSEMBLE["Deterministic assembler<br/>seeded, reuse-capped"]
    BUILD["DOCX/PDF builder + QA"]
    CACHE[("outputs/web_cache")]
  end

  PAPERS[("data/papers")] --> EXTRACT
  DECKS[("data/lecturedecks")] --> VARIANTS["Optional variants<br/>A/B/C only"]
  MINERU[["MinerU Cloud<br/>optional"]] --> EXTRACT
  EXTRACT --> BANK
  BANK --> ASSEMBLE
  FORMAT --> ASSEMBLE
  VARIANTS --> ASSEMBLE
  REG --> UI
  ASSEMBLE --> BUILD --> CACHE
  CACHE --> BUNDLE["Public bundle<br/>outputs/public_bundle"]
  BUNDLE --> R2[("Cloudflare R2")]
  R2 --> WORKER["Cloudflare Worker"]
  WORKER --> D1[("D1 gallery")]
  WORKER --> BROWSER["Browser"]
```

### Component map

| Layer | Key paths | Responsibility |
|---|---|---|
| Local UI | `src/app/` | Subject pages, generation jobs, Library, health and safety checks |
| Subject contract | `subjects/<CODE>/subject.json`, `src/subjects/registry.py`, `src/subjects/plugins.py` | Registry-driven metadata, strategy, capabilities and plugins |
| Bank | `src/bank/` (shared v2 bank; CSC429 `pure_*` reference) | Bank schema, store, validators, duplicate clusters, quality and review |
| Assembler | `src/assemble/recycle.py` (shared v2 assembler; CSC429 `pure_assembly.py` reference) | Approved-only selection, feasibility, reuse cap, reference renumbering |
| Subject implementations | `src/subjects/<code>/` | Subject-specific extraction, format profile and templates |
| Preprocessing | `src/subjects/preprocess.py`, `src/ingest/`, `src/subjects/parsers/` | Paper register, OCR, MinerU extraction and normalization |
| Theory / variants | `src/theory/` | Optional grounded theory for existing A/C subjects |
| Shared assembly | `src/assemble/`, `src/subjects/templates.py`, `src/subjects/forbidden.py` | DOCX assembly, PDF export, templates and forbidden-token checks |
| Public bundle | `scripts/build_public_bundle.py` | Builds the static public site from the private cache |
| Public Worker | `cloudflare/worker/` | R2 document serving, generated routes and D1-backed gallery |

The registry is the single source of truth for subject routes, cache folders,
Library manifests and public pages. A hard-coded subject list in application
code is treated as a bug.

## The three layers

### 1. Question bank — era-independent

One record per real question: id, source paper, marks and sub-part marks,
native text, native tables, assets, topic tags, duplicate cluster, status
(`extracted | needs_fix | approved | rejected`), quality score and answer
objects. The bank is the source of truth; re-extraction never overwrites
corrections or approvals.

### 2. Format profile — current era

The format profile records sections, questions per section, marks per slot,
total marks, duration, numbering style and cover/scheme templates. “Current”
means the newest papers that define the format the subject uses now. A question
is not tied to the section it originally appeared in.

### 3. Assembler — seeded and deterministic

The assembler fills the current format profile from **approved** questions only.
It enforces mark fit, no repeats inside a paper, a configurable reuse cap across
papers, topic coverage, figure/table reference renumbering and rejected-item
exclusion. It reports **“N distinct papers possible”** and the feasible Library
size.

## The v3 lifecycle

Every new Type D subject moves through **Pre-V0 → V0–V8**. Pre-V0 is the
automated PERMATA paper downloader; it feeds V0 intake. There are exactly
**three human gates**: Gate A (bank approved), Gate B (first seeds approved),
Gate C (publish).

```mermaid
flowchart TD
  P0["Pre-V0 · Paper acquisition<br/>PERMATA scraper + manifest"] --> V0["V0 · Intake and permissions"]
  V0 --> V1["V1 · Extract<br/>MinerU-first dossier"]
  V1 --> V2["V2 · Bank build<br/>assets, topics, duplicates"]
  V2 --> GA{"GATE A<br/>bank approved"}
  GA --> V3["V3 · Format profile and templates"]
  V3 --> V4["V4 · Answers<br/>provenance and verification"]
  V4 --> V5["V5 · Assemble seeds 1–3 + QA"]
  V5 --> GB{"GATE B<br/>first seeds approved"}
  GB --> V6["V6 · Remaining seeds<br/>feasibility-sized Library"]
  V6 --> V7["V7 · Publish"]
  V7 --> GC{"GATE C<br/>publish hard stop"}
  GC --> V8["V8 · Close-out"]
```

### Stage reference

| Stage | Purpose | Main evidence |
|---|---|---|
| **Pre-V0 · Paper acquisition** | Download PERMATA papers, name from covers, checksum and reconcile duplicates | `papers_manifest.csv`, `pre_v0_summary.json`, `pre_v0_report.md` |
| **V0 · Intake** | Confirm identity, type, strategy, permissions and inputs; register the Pre-V0 set | `subject.json`, `lifecycle_state.json`, `papers_register.json` |
| **V1 · Extract** | Deduplicate papers and build a full page/block/asset dossier | `papers_summary.json`, MinerU cache, `EXTRACTION_REPORT.md` |
| **V2 · Bank build** | Segment questions, link assets, tag topics, cluster duplicates, review sheet | `bank/questions/`, `bank/assets/`, `bank/review/` |
| **Gate A** | Owner approves the bank | Gate A record in `lifecycle_state.json` |
| **V3 · Format** | Define current sections, marks, numbering and templates | `format_profile.json`, `template_check.json` |
| **V4 · Answers** | Attach answers with provenance and verification | `bank/answers.json`, `answers_report.json` |
| **V5 · Seeds 1–3** | Assemble first seeds, render and QA | seed `plan.json`, `qa.json`, PDFs |
| **Gate B** | Owner approves the first seeds | Gate B record |
| **V6 · Library** | Build `min(20, feasible)` seeds with automated QA | Library manifest, reuse-cap report |
| **V7 · Publish** | Build and validate the public bundle | Bundle validation, R2 ledger, deployment |
| **Gate C** | Owner approves upload/deploy | Gate C record |
| **V8 · Close-out** | Record evidence, gates, bank counts and cost | Strict lifecycle status, `docs/<CODE>.md` |

A stage is complete only when its evidence exists, its gate (if any) is
recorded, and no blocking `unsure` item remains. A chat message such as
“continue” is not a gate approval.

## Subject types

Type **D** is the default for every new subject. Types A/B/C remain valid for
existing subjects and for optional variants where a solver can verify answers.

| Type | Meaning | Default strategy | Example |
|---|---|---|---|
| **A** | Slides + LLM theory | Generate + verify | CSC662 |
| **B** | Deterministic computed | Generate | CSC402, CSC413, MAT133 |
| **C** | Hybrid | Generate and/or recycle | Existing hybrid subjects only |
| **D** | Asset-first recycle | Recycle approved real questions | CSC429, MAT406 |

A subject contract records `strategy` (`recycle` or `generate`),
`variants.enabled` (default `false`), `library.size_policy`
(`min(20, feasible)`), `answers.sources` and `extraction.method`.

### Answers and provenance

Every answer is labelled `official`, `solver_verified`, `model_unofficial` or
`human_checked`. Numeric answers are verified by code where possible. The
scheme shows the provenance; a model answer is never presented as an official
UTM marking scheme.

### Assets

Pictures use the original crop. A table may become a native Word table only
when it matches the original; otherwise the crop is kept. Figures and diagrams
are crops unless simple, verified and approved. Equations are LaTeX or crops.
No diagram is redrawn.

## How a paper is made

```mermaid
flowchart LR
  A["Past papers<br/>data/papers/<CODE>"] --> B["V1 extract<br/>MinerU / legacy OCR"]
  B --> C["V2 bank<br/>approved real questions"]
  C --> D["V3 format profile"]
  C --> E["V4 answers + provenance"]
  D --> F["V5 assembler<br/>seeds 1–3"]
  E --> F
  F --> G{"Gate B"}
  G --> H["V6 Library<br/>min(20, feasible)"]
  H --> I["V7 public bundle<br/>Gate C"]
```

The important properties are:

- **Traceability** — every question has a source paper, page and content hash.
- **Determinism** — the same seed produces the same paper; cached builds cost $0.
- **No repeats** — inside a paper, and within a measured reuse cap across papers.
- **No invented questions** — a shortage reduces the Library, never pads it.
- **Human review** — Gate A checks the bank, Gate B checks the first seeds,
  Gate C checks publication.

## Quick start

```bash
uv sync
uv run python -m src.app.main
# open http://127.0.0.1:8000
```

Type-B and Type-D subjects (CSC402, CSC404, CSC413, CSC429, ICT450, ICT502,
MAT133, MAT406) work without an API key. CSC662 live generation needs a key in
`.env`; the file is gitignored. Keys are read from the environment only:

```text
DEEPSEEK_API_KEY=...
GEMINI_API_KEY=...
```

`GEMINI_API_KEY=REPLACE_WITH_GEMINI_API_KEY` in `.env.example` is a placeholder.
Public builds fail closed if the real key is missing.

### Local routes

| Route | Purpose |
|---|---|
| `/` | Subject table |
| `/<code>` | Subject hub |
| `/<code>/library` | Pre-built Library for that subject |
| `/<code>/generate` | Generate a paper from a seed |
| `/gallery` | Public gallery API preview |
| `/paused` | Daily-cap fallback notice |

## Subject status

| Subject | Title | Type | Local | Public | v3 state |
|---|---|---|---|---|---|
| CSC402 | Programming I | B | Available | Published | Stages 0–8 done; 20-seed v1 Library live |
| CSC404 | Programming II | D | Available | Published | **Pre-V0 skipped (owner papers); V0–V8 complete; Gate C 2026-11-22; 20 seeds** |
| CSC413 | Introduction to Interactive Multimedia | B | Available | Published | Complete; open MinerU owner-choice `unsure` |
| CSC429 | Computer Organization and Architecture | D | Available | Published | **Reference recycle implementation** |
| CSC662 | Computer Security | A | Available | Published | Stage 10 cost backfill in progress |
| MAT133 | Pre-Calculus | B | Available | Published | Complete |
| MAT406 | Foundation Mathematics | D | Available | Published | **Complete V0–V8; Gate C 2026-11-22; 12 seeds** |
| ICT450 | Database Design and Development | D | Available | Published | **v2 complete; Gate A/B/C approved (C 2026-11-14); 20 seeds** |
| ICT502 | Database Engineering | D | Available | Published | **v3 pilot complete: Pre-V0–V8 done; Gate A/B/C approved; 20 seeds, v2 only; published 2026-12-15** |
| ITT400 | Introduction to Data Communication and Networking | D | Available | Published | **v3 complete: Pre-V0–V8 done; Gate A/B/C approved; 16 seeds, 1.5 question spacing, v2 only; published 2026-12-20** |

The remaining 34 registry entries are empty `coming_soon` or `not_available`
stubs. Under v3 they
default to recycle (type D) with Pre-V0 paper acquisition when onboarding
starts. CTU552, CTU554, HBU111 and
HBU121 are `not_available` and will not be built; CTU554 has too few past
papers for a Library.

## Repository map

```text
subjects/<CODE>/subject.json       Subject contract: type, strategy, permissions
subjects/<CODE>/lifecycle_state.json Stage/gate status, evidence, unsure, cost
src/bank/                          Shared v2 bank
src/assemble/recycle.py            Shared v2 assembler
src/subjects/<code>/               Subject extraction, format profile and templates
src/subjects/registry.py           Registry loader
src/subjects/preprocess.py         Shared paper register/corpus stage
src/subjects/parsers/              MinerU client and normalizer
src/subjects/templates.py          Template install/check
src/subjects/forbidden.py          Forbidden-token and private-path checks
src/theory/                        Optional lecture retrieval and grounded theory
src/assemble/                      Shared DOCX/PDF assembly
src/app/                           FastAPI local UI and job runner
scripts/                           Onboarding, bundle, R2 and lifecycle tools
.github/workflows/                 CI validation and live-branch deployment
cloudflare/worker/                 Library-only Worker and gallery
data/papers/<CODE>/                Read-only working copies of past papers
data/reference/<CODE>/             Templates, crests and cover assets
data/lecturedecks/<CODE>/          Lecture decks, where used
data/tracking/<code>/              Extraction, bank, answers and planner artifacts
outputs/web_cache/<CODE>/          Private pre-built Library
outputs/public_bundle/             Public static bundle
docs/                              Playbook, audit and per-subject reports
design/pastpapr/refract/           PastPapr selected on-light logo, icon and banner
```

## Common commands

| Task | Command |
|---|---|
| Run the local UI | `uv run python -m src.app.main` |
| Run all Python tests | `uv run pytest -q` |
| Run Worker tests | `cd cloudflare/worker && bun test` |
| Check for leaked secrets | `uv run python -m src.app.safety --check` |
| Show subject progress | `uv run python -m scripts.lifecycle_status <CODE>` |
| Scaffold a subject | `uv run python -m scripts.new_subject <CODE> --type D --dry-run` |
| Download papers (Pre-V0) | `uv run python -m scripts.permata_downloader <CODE> --out data/papers --manifest data/tracking/<code>/papers_manifest.csv --env .env` |
| Register papers | `uv run python -m src.subjects.preprocess --subject <CODE> --register --corpus` |
| Check a template | `uv run python -m src.subjects.templates --subject <CODE> --check` |
| Build review seeds | `uv run python -m src.app.prebuild_library --seeds 1-3 --subject <CODE>` |
| Build the Library | `uv run python -m src.app.prebuild_library --seeds 1-20 --subject <CODE>` |
| Build the public bundle | `uv run python -m scripts.build_public_bundle --out outputs/public_bundle` |
| Validate the bundle (per-subject seeds) | `uv run python -m scripts.ci_bundle_check --out outputs/public_bundle` |
| R2 dry run | `uv run python -m scripts.r2_sync --bundle outputs/public_bundle` |

The v2 bank/assembler CLI is `uv run python -m src.bank.cli status|review|plans`.
Gate C is a hard stop: never upload or deploy without explicit publication
approval, and keep publication scoped to the subject under work.

## Public deployment

| Item | Current value |
|---|---|
| Public site | <https://uitmpapergen.download> |
| `www` | <https://www.uitmpapergen.download> → 301 → apex |
| Worker fallback | <https://papergen.jerkfish123.workers.dev> |
| Public subjects | CSC402, CSC404, CSC413, CSC429, ICT450, ICT502, ITT400, MAT406, CSC662, MAT133 |
| R2 snapshot | 931 objects, 292,101,916 bytes (278.57 MiB) |
| R2 quota used | 332 Class A, 0 Class B (December 2026 sync ledger; 10,000 / 100,000 limits) |
| D1 database | `papergen` |
| R2 bucket | `exampapers` |
| Worker version | `cea523dc-e948-4987-8930-8a6f22db9907` |
| Worker source | `cloudflare/worker/` |

The Worker serves static pages and documents from R2, resolves subject routes
from the generated `subjects.json`, and exposes a D1-backed gallery with 7-day
share expiry. It has no Python runtime, no API key and no live generation.

The public bundle is built locally or by the `Deploy live` workflow, validated
on forbidden paths and missing manifests, then uploaded only after Gate C
approval. Gate C publication is scoped to the subject under work:
`--subject <CODE>` must not rebuild or re-upload unrelated subjects. v1
documents are legacy only; new subjects publish v2 only. The live container mode
is scaffolded in `cloudflare/container-worker/` but **not deployed**; it
requires Cloudflare Workers Paid and Docker. See `docs/DEPLOY_LIVE.md` and
`docs/CI_CD.md`.

## CI/CD

Two GitHub Actions workflows automate testing and deployment:

| Workflow | Trigger | What it does |
|---|---|---|
| `CI` (`.github/workflows/ci.yml`) | Push or PR to `main` or `live` | Secret scan, Python tests, Worker tests, public bundle validation |
| `Deploy live` (`.github/workflows/deploy.yml`) | Push to `live`, or manual dispatch on `live` | Secret scan, Python tests, Worker tests, bundle validation, R2 sync, Worker deploy and live smoke test |

`main` is the integration branch. `live` is the deployment pointer and moves
only by fast-forwarding a green `main` into it:

```bash
git checkout main && git pull --ff-only
git checkout live && git merge --ff-only main
git push origin live
```

The bundle validation command reads each published subject's manifest and
rebuilds with its own seed count (`scripts/ci_bundle_check.py`), so subjects
with different Library sizes such as MAT406 (12 seeds) and ICT502 (20 seeds)
validate without a hard-coded subject list.

The deploy workflow runs the test suite before touching Cloudflare, uploads only
changed objects to R2 with the quota guard, deploys `cloudflare/worker/`, and
smoke-tests the homepage and `/library/manifest.json`. Required repository
secrets are `CLOUDFLARE_API_TOKEN`, `CLOUDFLARE_ACCOUNT_ID`, `R2_ACCOUNT_ID`,
`R2_BUCKET`, `R2_ACCESS_KEY_ID` and `R2_SECRET_ACCESS_KEY`. Protect `live` and
require approval on the `production` environment as described in
`docs/CI_CD.md`.

## License and disclaimer

PastPapr is an unofficial study aid and is not affiliated with, endorsed by, or
connected to Universiti Teknologi MARA (UiTM) or any other institution.
Generated papers and marking schemes are unofficial, not official exam
materials, and are not lecturer-marked.

The original source code, templates, styles, scripts, and original
documentation are licensed under the MIT License. Third-party examination
papers, questions, marking schemes, lecture materials, university names,
crests, logos, and trademarks remain the property of their respective owners
and are not covered by that licence. The original project logo is the Refract
glass-prism mark at `design/pastpapr/refract/logo.svg` (site icon:
`src/app/static/logo.svg`).

Read [LICENSE.md](LICENSE.md) for the full license, scope, third-party content
notice, and takedown information.

## Safety and contribution rules

These rules apply to every contributor and every automated agent.

- **Originals are read-only.** Never edit, rename, move or delete supplied
  papers in `CSC662/`, `data/papers/<CODE>/` source files,
  `data/reference/<CODE>/` or `data/lecturedecks/<CODE>/`.
- **Recycle, don’t invent.** Do not add generated prose to a recycle paper or
  pad a Library with invented questions.
- **Never publish without Gate C.** Building a local bundle is not publishing.
- **No secrets in the repository.** Read keys from the environment; never print,
  log or commit key values.
- **Record uncertainty.** Noisy covers, missing assets, unconfirmed permissions
  and unvalidated answers go into `unsure` in `lifecycle_state.json`.
- **Only three gates.** Do not invent per-stage human approvals; Gate A, Gate B
  and Gate C are the review points.
- **No hard-coded subject lists.** Application code reads the registry or the
  generated `subjects.json`.
- **New subject, new branch.** Create `<CODE>` from `main` before Pre-V0;
  keep all subject work on that branch. Merge into `main` only after the
  subject is complete (V8 close-out + Gate C). Use
  `<CODE>/exp-<topic>` or `<CODE>/backup-<date>` for
  experiments and backups; sub-branches never merge directly into `main`.
- **Git commits follow the repository identity.** Commit as
  `konata1998 <jerkfish123@gmail.com>`. Remote operations and promotion from
  `main` to `live` remain owner actions unless explicitly requested. Commit
  messages must not add `Co-Authored-By`, `Generated with`, or any
  agent/tool attribution.

### Gate checklist

```bash
uv run python -m src.app.safety --check
uv run pytest -q
cd cloudflare/worker && bun test
uv run python -m scripts.lifecycle_status <CODE>
```

Stop at Gate A, Gate B or Gate C and report the evidence, `unsure` items and
actual LLM cost so far.

## Documentation index

| Document | Read it for |
|---|---|
| `docs/SUBJECT_PLAYBOOK.md` | **Authoritative v3 stages Pre-V0–V8, gates A/B/C, bank/format/assembler rules** |
| `docs/ICT502.md` | First v3 pilot: Pre-V0 through V8, 20-seed v2 Library published 2026-12-15 |
| `docs/ITT400.md` | Newest v3 recycle subject: Pre-V0 through V8, 16-seed v2 Library published 2026-12-20 |
| `docs/V2_AUDIT.md` | Phase 0 read-only audit of every subject, code reuse map and open decisions |
| `docs/V2_REPORT.md` | Phase 2 shared bank/assembler/gate reports, CSC429 regression and test evidence |
| `docs/archive/SUBJECT_PLAYBOOK_v1.md` | Archived v1 playbook, verbatim |
| `docs/LIFECYCLE.md` | Local generation, public bundle, R2 and Worker operations |
| `docs/CI_CD.md` | GitHub Actions: CI on `main`, deploy from protected `live` |
| `docs/<CODE>.md` | Per-subject decisions, commands, deviations and caveats |
| `docs/CSC429.md` | Reference Type-D recycle implementation |
| `docs/archive/ict450_v1/ICT450.md` | Archived v1 type-C report; not approved |
| `docs/MAT133.md`, `docs/MAT133_TAXONOMY.md` | Deterministic paper-derived generator example |
| `docs/MAT406.md`, `docs/MAT406_PUBLICATION_REPORT.md` | MAT406 Type-D recycle completion, Gate C and live publication |
| `docs/DEPLOY_LIVE.md` | Optional live container mode, cost and secrets |
| `AGENTS.md` | Repository rules for automated agents |
| `LICENSE.md` | MIT license scope, unofficial/non-affiliation disclaimer, third-party content notice and takedown |
| `design/pastpapr/README.md` | Selected PastPapr Refract identity kit: on-light logo, icon, banner, palette and typography |
| `design/` | Public page design and public-bundle allowlist |

## Tests

```bash
uv run pytest -q
cd cloudflare/worker && bun test
```

Baseline recorded for the v2 audit:

```text
Python:  453 passed, 0 failed, 12 skipped
Worker:  7 passed, 0 failed
```

Coverage includes the planner/verifier, job lifecycle, cost-cap abort, cache
hits, subject discovery, Library rendering, public-bundle validation, secret
scanning, private-path guards, R2 quota guards, MinerU normalization, the
deterministic MAT133 generators, the ICT450 builders and the Worker API.

The public GitHub Actions checkout omits private `data/` inputs; tests that
require them skip automatically. CI and `Deploy live` run the public-safe test
suite on Linux and validate the complete public bundle before deployment.
