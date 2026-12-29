# CSC520 — Gate C publication report

Date: 2026-12-29
Status: **published (library-only)** under Gate C

## Approval

Owner approved Gate C on 2026-12-29 ("approved , continue and publish.
-commit"). Publication is scoped to CSC520 v2 papers, schemes, manifests and
subject metadata; shared site indexes and pages were refreshed. Approval
record: `outputs/review/csc520_v2/gate_c_approval.json`.

## Bundle

| Item | Result |
|---|---|
| Public bundle | `outputs/public_bundle/library/CSC520/` |
| Seeds | 20 |
| Papers | 20 DOCX + 20 PDF = 40 files |
| Schemes | 20 DOCX + 20 PDF = 40 files |
| Manifest | `outputs/public_bundle/library/CSC520/manifest.json` |
| Version published | v2 only (`paper_v2_*` / `scheme_v2_*`); v1 not published |
| Bundle validation | passed; 0 errors |
| Subject metadata | `outputs/public_bundle/subjects/CSC520/subject.json` (`paper_count` 20) |

## R2 upload

| Item | Result |
|---|---|
| Bucket | `exampapers` |
| Changed objects uploaded | 91 (80 CSC520 documents + CSC520 manifest + CSC520 subject metadata + 3 CSC520 pages + 6 shared index/page/static files) |
| Unchanged objects | 1314 -> 1405 local bundle objects |
| Class A operations this run | 93 (2 list pages + 91 PUT) |
| R2 ledger | 1405 objects; 408,977,264 bytes (390.03 MiB); Class A 1012 in 2026-12 |
| Local backup | `outputs/public_bundle_backups/20261229T034420Z/` |
| Unrelated subject documents uploaded | 0 |
| Scope note | No unrelated subject documents were regenerated or uploaded; unrelated `subjects/*/subject.json` files were not changed; shared site indexes/pages were refreshed for the new CSC520 entry. |

## Worker deployment

| Item | Result |
|---|---|
| Worker | `papergen` |
| Deployed | 2026-12-29 |
| Version ID | `25a72a79-2f66-41da-b8a6-173a8b272ea7` |
| Domain | https://uitmpapergen.download |

## Live checks

| URL | Result |
|---|---|
| `/` | 200; homepage lists CSC520 |
| `/csc520/` | 200 |
| `/csc520/library/` | 200 |
| `/csc520/generate/` | 200 (library-only; generation disabled) |
| `/library/CSC520/manifest.json` | 200; count 20; 20 papers; versions `[2]` only |
| `/subjects/CSC520/subject.json` | 200; status `available`; `paper_count` 20; title Principles of Operating Systems |
| `/library/CSC520/papers/CSC520%20Seed%2001%202026%20%28v2%29.pdf` | 200 application/pdf |
| `/library/CSC520/schemes/CSC520%20Seed%2001%202026%20-%20Marking%20Scheme%20%28v2%29.pdf` | 200 application/pdf |
| `/library/CSC520/papers/CSC520%20Seed%2020%202026%20%28v2%29.pdf` | 200 application/pdf |
| `/library/CSC520/schemes/CSC520%20Seed%2020%202026%20-%20Marking%20Scheme%20%28v2%29.pdf` | 200 application/pdf |
| `/library/manifest.json` | 200; CSC520 `available`, papers 20; 98 registry entries |

All 14 live checks passed; details are in
`data/tracking/csc520/live_checks.json`.

## V8 close-out

- Lifecycle: Pre-V0 through V8 complete; Gates A, B and C approved with
  evidence paths recorded.
- Final LLM cost: **$0.403912** (V4 actual accounted; all other stages $0.00).
- Bank: 200/200 approved questions, 61 approved assets, 1,900 marks; all 200
  answers `model_unofficial` with LLM-chosen text, table or Mermaid diagram
  forms (121 diagram/mixed questions; all 161 Mermaid diagrams render).
- Seeds use the current 2014-2019 ten-question format: 10 structured questions
  from ten distinct current-format source papers whose printed marks sum
  exactly to 100; 100 marks, 3 HOURS; 20-seed Library is QA-clean (0 problems)
  with maximum reuse 3 (cap 4) and 102 distinct questions/clusters across 200
  slots (2,000 marks total).
- Public deployment is library-only; generation remains disabled; all answers
  are clearly unofficial `model_unofficial`.
- Secret scan, Python tests, Worker tests and lifecycle status pass.
