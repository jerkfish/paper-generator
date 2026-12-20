# ITT400 — Gate C publication report

Date: 2026-12-20
Status: **published (library-only)** under Gate C

## Approval

Owner approved Gate C on 2026-12-20 ("approved continue"). Publication is
scoped to ITT400 v2 papers, schemes, manifests and subject metadata; shared
site indexes and pages were refreshed. Approval record:
`outputs/review/itt400_v2/gate_c_approval.json`.

## Bundle

| Item | Result |
|---|---|
| Public bundle | `outputs/public_bundle/library/ITT400/` |
| Seeds | 16 |
| Papers | 16 DOCX + 16 PDF = 32 files |
| Schemes | 16 DOCX + 16 PDF = 32 files |
| Manifest | `outputs/public_bundle/library/ITT400/manifest.json` |
| Version published | v2 only (`paper_v2_*` / `scheme_v2_*`); v1 not published |
| Bundle validation | passed; 0 errors |
| Subject metadata | `outputs/public_bundle/subjects/ITT400/subject.json` (`paper_count` 16) |

## R2 upload

| Item | Result |
|---|---|
| Bucket | `exampapers` |
| Changed objects uploaded | 162 (64 ITT400 documents + ITT400 manifest + ITT400 pages/metadata + shared site indexes/pages/assets/static + subject metadata files) |
| Unchanged objects | 769 |
| Class A operations this run | 163 |
| R2 ledger | 931 objects; 292,101,916 bytes; Class A 332 in 2026-12 |
| Unrelated subject documents uploaded | 0 |
| Scope note | The 43 unrelated `subjects/*/subject.json` files in the local bundle that were re-PUT were byte-identical to the pre-upload backup (unchanged content); shared site pages/indexes were refreshed for the new ITT400 entry. No unrelated subject documents were regenerated or uploaded. |

## Worker deployment

| Item | Result |
|---|---|
| Worker | `papergen` |
| Deployed | 2026-12-20 |
| Version ID | `cea523dc-e948-4987-8930-8a6f22db9907` |
| Domain | https://uitmpapergen.download |

## Live checks

| URL | Result |
|---|---|
| `/` | 200; homepage lists ITT400 |
| `/itt400/` | 200 |
| `/itt400/library/` | 200 |
| `/itt400/generate/` | 200 (library-only; generation disabled) |
| `/library/ITT400/manifest.json` | 200; count 16; versions `[2]` only |
| `/subjects/ITT400/subject.json` | 200; status `available`; `paper_count` 16 |
| `/library/ITT400/papers/ITT400%20Seed%2001%202026%20(v2).pdf` | 200 application/pdf |
| `/library/ITT400/schemes/ITT400%20Seed%2001%202026%20-%20Marking%20Scheme%20(v2).pdf` | 200 application/pdf |
| `/library/ITT400/papers/ITT400%20Seed%2016%202026%20(v2).pdf` | 200 application/pdf |
| `/library/ITT400/schemes/ITT400%20Seed%2016%202026%20-%20Marking%20Scheme%20(v2).pdf` | 200 application/pdf |
| `/library/manifest.json` | 200; ITT400 `available`, papers 16; 10 active subjects all with papers > 0 |

## V8 close-out

- Lifecycle: Pre-V0 through V8 complete; Gates A, B and C approved with
  evidence paths recorded.
- Final LLM cost: **$0.273984** (V4 only; all other stages $0.00).
- All 427 approved bank questions have model_unofficial answers; the 16-seed
  Library is QA-clean with maximum reuse 4 and 386 distinct questions used.
- All 16 question papers use 1.5 line spacing for question text/options.
- Secret scan, Python tests, Worker tests and lifecycle status pass.
