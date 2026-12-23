# STA416 — Gate C publication report

Date: 2026-12-23
Status: **published (library-only)** under Gate C

## Approval

Owner approved Gate C on 2026-12-23 ("approved continue, git it"). Publication
is scoped to STA416 v2 papers, schemes, manifests and subject metadata; shared
site indexes and pages were refreshed. Approval record:
`outputs/review/sta416_v2/gate_c_approval.json`.

## Bundle

| Item | Result |
|---|---|
| Public bundle | `outputs/public_bundle/library/STA416/` |
| Seeds | 20 |
| Papers | 20 DOCX + 20 PDF = 40 files |
| Schemes | 20 DOCX + 20 PDF = 40 files |
| Manifest | `outputs/public_bundle/library/STA416/manifest.json` |
| Version published | v2 only (`paper_v2_*` / `scheme_v2_*`); v1 not published |
| Bundle validation | passed; 0 errors |
| Subject metadata | `outputs/public_bundle/subjects/STA416/subject.json` (`paper_count` 20) |

## R2 upload

| Item | Result |
|---|---|
| Bucket | `exampapers` |
| Changed objects uploaded | 91 (80 STA416 documents + STA416 manifest + STA416 subject metadata + 3 STA416 pages + 6 shared index/page/static files) |
| Unchanged objects | 1008 |
| Class A operations this run | 93 |
| R2 ledger | 1099 objects; 336,434,098 bytes (320.85 MiB); Class A 517 in 2026-12 |
| Local backup | `outputs/public_bundle_backups/20261223T092319Z/` |
| Unrelated subject documents uploaded | 0 |
| Scope note | No unrelated subject documents were regenerated or uploaded; unrelated `subjects/*/subject.json` files were not changed; shared site indexes/pages were refreshed for the new STA416 entry. |

## Worker deployment

| Item | Result |
|---|---|
| Worker | `papergen` |
| Deployed | 2026-12-23 |
| Version ID | `13162b23-0e9d-49c5-851e-9028d908f040` |
| Domain | https://uitmpapergen.download |

## Live checks

| URL | Result |
|---|---|
| `/` | 200; homepage lists STA416 |
| `/sta416/` | 200 |
| `/sta416/library/` | 200 |
| `/sta416/generate/` | 200 (library-only; generation disabled) |
| `/library/STA416/manifest.json` | 200; count 20; 20 papers; versions `[2]` only |
| `/subjects/STA416/subject.json` | 200; status `available`; `paper_count` 20; title Applied Probability and Statistics |
| `/library/STA416/papers/STA416%20Seed%2001%202026%20%28v2%29.pdf` | 200 application/pdf |
| `/library/STA416/schemes/STA416%20Seed%2001%202026%20-%20Marking%20Scheme%20%28v2%29.pdf` | 200 application/pdf |
| `/library/STA416/papers/STA416%20Seed%2020%202026%20%28v2%29.pdf` | 200 application/pdf |
| `/library/STA416/schemes/STA416%20Seed%2020%202026%20-%20Marking%20Scheme%20%28v2%29.pdf` | 200 application/pdf |
| `/library/manifest.json` | 200; STA416 `available`, papers 20; 44 registry entries |

## V8 close-out

- Lifecycle: Pre-V0 through V8 complete; Gates A, B and C approved with
  evidence paths recorded.
- Final LLM cost: **$0.441965** (V4 only; all other stages $0.00).
- All 90 approved bank questions have `model_unofficial` answers; the
  20-seed Library is QA-clean (0 problems) with maximum reuse 3 (cap 4) and
  28 distinct questions used.
- Seeds use the new standard paper/scheme covers, AutoFit Window tables,
  1.5 line spacing for questions, answers and tables, and no scheme marking
  points.
- Secret scan, Python tests, Worker tests and lifecycle status pass.
