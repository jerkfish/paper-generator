# CSC435 — Gate C publication report

Date: 2026-12-25
Status: **published (library-only)** under Gate C

## Approval

Owner approved Gate C on 2026-12-25 ("approved continue"). Publication is
scoped to CSC435 v2 papers, schemes, manifests and subject metadata; shared
site indexes and pages were refreshed. Approval record:
`outputs/review/csc435_v2/gate_c_approval.json`.

## Bundle

| Item | Result |
|---|---|
| Public bundle | `outputs/public_bundle/library/CSC435/` |
| Seeds | 20 |
| Papers | 20 DOCX + 20 PDF = 40 files |
| Schemes | 20 DOCX + 20 PDF = 40 files |
| Manifest | `outputs/public_bundle/library/CSC435/manifest.json` |
| Version published | v2 only (`paper_v2_*` / `scheme_v2_*`); v1 not published |
| Bundle validation | passed; 0 errors |
| Subject metadata | `outputs/public_bundle/subjects/CSC435/subject.json` (`paper_count` 20) |

## R2 upload

| Item | Result |
|---|---|
| Bucket | `exampapers` |
| Changed objects uploaded | 91 (80 CSC435 documents + CSC435 manifest + CSC435 subject metadata + 3 CSC435 pages + 6 shared index/page/static files) |
| Unchanged objects | 1092 |
| Class A operations this run | 93 (2 list pages + 91 PUT) |
| R2 ledger | 1183 objects; 352,356,049 bytes (336.03 MiB); Class A 610 in 2026-12 |
| Local backup | `outputs/public_bundle_backups/20261224T162414Z/` |
| Unrelated subject documents uploaded | 0 |
| Scope note | No unrelated subject documents were regenerated or uploaded; unrelated `subjects/*/subject.json` files were not changed; shared site indexes/pages were refreshed for the new CSC435 entry. |

## Worker deployment

| Item | Result |
|---|---|
| Worker | `papergen` |
| Deployed | 2026-12-25 |
| Version ID | `bc897173-7317-4ea4-aecf-2b9ae7785290` |
| Domain | https://uitmpapergen.download |

## Live checks

| URL | Result |
|---|---|
| `/` | 200; homepage lists CSC435 |
| `/csc435/` | 200 |
| `/csc435/library/` | 200 |
| `/csc435/generate/` | 200 (library-only; generation disabled) |
| `/library/CSC435/manifest.json` | 200; count 20; 20 papers; versions `[2]` only |
| `/subjects/CSC435/subject.json` | 200; status `available`; `paper_count` 20; title Object-Oriented Programming |
| `/library/CSC435/papers/CSC435%20Seed%2001%202026%20%28v2%29.pdf` | 200 application/pdf |
| `/library/CSC435/schemes/CSC435%20Seed%2001%202026%20-%20Marking%20Scheme%20%28v2%29.pdf` | 200 application/pdf |
| `/library/CSC435/papers/CSC435%20Seed%2020%202026%20%28v2%29.pdf` | 200 application/pdf |
| `/library/CSC435/schemes/CSC435%20Seed%2020%202026%20-%20Marking%20Scheme%20%28v2%29.pdf` | 200 application/pdf |
| `/library/manifest.json` | 200; CSC435 `available`, papers 20; 44 registry entries |

All 14 live checks passed; details are in
`data/tracking/csc435/live_checks.json`.

## V8 close-out

- Lifecycle: Pre-V0 through V8 complete; Gates A, B and C approved with
  evidence paths recorded.
- Final LLM cost: **$0.420612** (V4 only; all other stages $0.00).
- All 542 approved bank questions have `model_unofficial` answers; the
  20-seed Library is QA-clean (0 problems) with maximum reuse 3 (cap 4) and
  397 distinct questions used (396 clusters, 2,000 marks).
- Seeds use the current 2022–2026 format (PART A 20 × 2 marks; PART B Q1 15,
  Q2 30, Q3 15; 100 marks; 3 HOURS), the owner-approved standard covers,
  and the reworked Gate B formatting: VS Code Light+ paper question code
  blocks, plain indented Part A code options and scheme code answers, Roman
  statements as prose, native Word tables (56 recreated; 0 table images),
  Notepad-window `.txt` samples, console blocks for CLI output, scheme
  Part A answer key then reasons summary, and 1.5 line spacing throughout.
- Secret scan, Python tests, Worker tests and lifecycle status pass.
