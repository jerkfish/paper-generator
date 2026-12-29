# CSC583 — Gate C publication report

Date: 2026-12-30
Status: **published (library-only)** under Gate C

## Approval

Owner approved Gate C on 2026-12-30 ("approved continue , git it").
Publication is scoped to CSC583 v2 papers, schemes, manifests and subject
metadata; shared site indexes and pages were refreshed. Approval record:
`outputs/review/csc583_v2/gate_c_approval.json`.

## Bundle

| Item | Result |
|---|---|
| Public bundle | `outputs/public_bundle/library/CSC583/` |
| Seeds | 20 |
| Papers | 20 DOCX + 20 PDF = 40 files |
| Schemes | 20 DOCX + 20 PDF = 40 files |
| Manifest | `outputs/public_bundle/library/CSC583/manifest.json` |
| Version published | v2 only (`paper_v2_*` / `scheme_v2_*`); v1 not published |
| Bundle validation | passed; 0 errors |
| Subject metadata | `outputs/public_bundle/subjects/CSC583/subject.json` (`paper_count` 20) |

## R2 upload

| Item | Result |
|---|---|
| Bucket | `exampapers` |
| Changed objects uploaded | 91 (80 CSC583 documents + CSC583 manifest + CSC583 subject metadata + 3 CSC583 pages + 6 shared index/page/static files) |
| Unchanged objects | 1398 -> 1489 local bundle objects |
| Class A operations this run | 93 (2 list pages + 91 PUT) |
| R2 ledger | 1489 objects; 431224791 bytes (411.25 MiB); Class A 1105 in 2026-12 |
| Local backup | `outputs/public_bundle_backups/20261229T170423Z/` |
| Unrelated subject documents uploaded | 0 |
| Scope note | No unrelated subject documents were regenerated or uploaded; unrelated `subjects/*/subject.json` files were not changed; shared site indexes/pages were refreshed for the new CSC583 entry. |

## Worker deployment

| Item | Result |
|---|---|
| Worker | `papergen` |
| Deployed | 2026-12-30 |
| Version ID | `1ea1de76-aa82-4bca-80b2-265c29cc36a1` |
| Domain | https://uitmpapergen.download |

## Live checks

| URL | Result |
|---|---|
| `/` | 200; homepage lists CSC583 |
| `/csc583/` | 200 |
| `/csc583/library/` | 200 |
| `/csc583/generate/` | 200 (library-only; generation disabled) |
| `/library/CSC583/manifest.json` | 200; count 20; 20 papers; versions `[2]` only |
| `/subjects/CSC583/subject.json` | 200; status `available`; `paper_count` 20; title Artificial Intelligence Algorithms |
| `/library/CSC583/papers/CSC583%20Seed%2001%202026%20%28v2%29.pdf` | 200 application/pdf |
| `/library/CSC583/schemes/CSC583%20Seed%2001%202026%20-%20Marking%20Scheme%20%28v2%29.pdf` | 200 application/pdf |
| `/library/CSC583/papers/CSC583%20Seed%2020%202026%20%28v2%29.pdf` | 200 application/pdf |
| `/library/CSC583/schemes/CSC583%20Seed%2020%202026%20-%20Marking%20Scheme%20%28v2%29.pdf` | 200 application/pdf |
| `/library/manifest.json` | 200; CSC583 `available`, papers 20 |

All 14 live checks passed; details are in
`data/tracking/csc583/live_checks.json`.

## V8 close-out

- Lifecycle: Pre-V0 through V8 complete; Gates A, B and C approved with
  evidence paths recorded.
- Final LLM cost: **$0.190924** (V4 actual accounted; all other stages $0.00).
- Bank: 174/174 approved questions, 51 approved assets, 1,200 marks; all 174
  answers `model_unofficial` (120 objective + 54 structured; 31 diagram/mixed
  questions; all 46 Mermaid sources render).
- Seeds use the current 2023-2026 format: PART A 15 objective questions x 2
  marks (30) + PART B 4 structured questions from four distinct current-format
  source papers whose printed marks sum exactly to 70 (70), total 100 marks,
  3 HOURS, 8 distinct source papers per seed; 20-seed Library is QA-clean
  (0 problems) with maximum reuse 3 (cap 4) and 152 distinct
  questions/clusters across 380 slots (2,000 marks total).
- Public deployment is library-only; generation remains disabled; all answers
  are clearly unofficial `model_unofficial`.
- Secret scan, Python tests, Worker tests and lifecycle status pass.
