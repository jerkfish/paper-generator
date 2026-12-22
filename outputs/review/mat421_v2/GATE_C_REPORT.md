# MAT421 — Gate C publication report

Date: 2026-12-22
Status: **published (library-only)** under Gate C

## Approval

Owner approved Gate C on 2026-12-22 ("approved, git it"). Publication is
scoped to MAT421 v2 papers, schemes, manifests and subject metadata; shared
site indexes and pages were refreshed. Approval record:
`outputs/review/mat421_v2/gate_c_approval.json`.

## Bundle

| Item | Result |
|---|---|
| Public bundle | `outputs/public_bundle/library/MAT421/` |
| Seeds | 20 |
| Papers | 20 DOCX + 20 PDF = 40 files |
| Schemes | 20 DOCX + 20 PDF = 40 files |
| Manifest | `outputs/public_bundle/library/MAT421/manifest.json` |
| Version published | v2 only (`paper_v2_*` / `scheme_v2_*`); v1 not published |
| Bundle validation | passed; 0 errors |
| Subject metadata | `outputs/public_bundle/subjects/MAT421/subject.json` (`paper_count` 20) |

## R2 upload

| Item | Result |
|---|---|
| Bucket | `exampapers` |
| Changed objects uploaded | 91 (80 MAT421 documents + MAT421 manifest + 3 MAT421 pages + MAT421 subject metadata + shared index/manifest/pages/static files) |
| Unchanged objects | 924 |
| Class A operations this run | 92 |
| R2 ledger | 1015 objects; 316,890,128 bytes (302.21 MiB); Class A 424 in 2026-12 |
| Local backup | `outputs/public_bundle_backups/20261222T154038Z/` |
| Unrelated subject documents uploaded | 0 |
| Scope note | No unrelated subject documents were regenerated or uploaded; unrelated `subjects/*/subject.json` files were not changed; shared site indexes/pages were refreshed for the new MAT421 entry. |

## Worker deployment

| Item | Result |
|---|---|
| Worker | `papergen` |
| Deployed | 2026-12-22 |
| Version ID | `9e17cfa2-8967-4da9-9ed5-c39c500ced73` |
| Domain | https://uitmpapergen.download |

## Live checks

| URL | Result |
|---|---|
| `/` | 200; homepage lists MAT421 |
| `/mat421/` | 200 |
| `/mat421/library/` | 200 |
| `/mat421/generate/` | 200 (library-only; generation disabled) |
| `/library/MAT421/manifest.json` | 200; count 20; 20 papers; versions `[2]` only |
| `/subjects/MAT421/subject.json` | 200; status `available`; `paper_count` 20; title Calculus I |
| `/library/MAT421/papers/MAT421%20Seed%2001%202026%20(v2).pdf` | 200 application/pdf |
| `/library/MAT421/schemes/MAT421%20Seed%2001%202026%20-%20Marking%20Scheme%20(v2).pdf` | 200 application/pdf |
| `/library/MAT421/papers/MAT421%20Seed%2020%202026%20(v2).pdf` | 200 application/pdf |
| `/library/MAT421/schemes/MAT421%20Seed%2020%202026%20-%20Marking%20Scheme%20(v2).pdf` | 200 application/pdf |
| `/library/manifest.json` | 200; MAT421 `available`, papers 20; 44 manifest entries (11 active subjects with papers > 0) |

## V8 close-out

- Lifecycle: Pre-V0 through V8 complete; Gates A, B and C approved with
  evidence paths recorded.
- Final LLM cost: **$0.422211** (V4 only; all other stages $0.00).
- All 136 approved bank questions have `model_unofficial` answers; the
  20-seed Library is QA-clean (0 problems) with maximum reuse 2 (cap 4) and
  89 distinct questions used.
- Seeds use the new standard paper/scheme covers, 1.5 line spacing for paper
  questions and scheme body, and no scheme marking points.
- Secret scan, Python tests, Worker tests and lifecycle status pass.
