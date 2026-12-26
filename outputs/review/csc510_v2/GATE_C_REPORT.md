# CSC510 — Gate C publication report

Date: 2026-12-26
Status: **published (library-only)** under Gate C

## Approval

Owner approved Gate C on 2026-12-26 ("approved continue git it"). Publication
is scoped to CSC510 v2 papers, schemes, manifests and subject metadata;
shared site indexes and pages were refreshed. Approval record:
`outputs/review/csc510_v2/gate_c_approval.json`.

## Bundle

| Item | Result |
|---|---|
| Public bundle | `outputs/public_bundle/library/CSC510/` |
| Seeds | 20 |
| Papers | 20 DOCX + 20 PDF = 40 files |
| Schemes | 20 DOCX + 20 PDF = 40 files |
| Manifest | `outputs/public_bundle/library/CSC510/manifest.json` |
| Version published | v2 only (`paper_v2_*` / `scheme_v2_*`); v1 not published |
| Bundle validation | passed; 0 errors |
| Subject metadata | `outputs/public_bundle/subjects/CSC510/subject.json` (`paper_count` 20) |

## R2 upload

| Item | Result |
|---|---|
| Bucket | `exampapers` |
| Changed objects uploaded | 91 (80 CSC510 documents + CSC510 manifest + CSC510 subject metadata + 3 CSC510 pages + 5 shared index/page/static files) |
| Unchanged objects | 1092 -> 1176 local bundle objects |
| Class A operations this run | 93 (2 list pages + 91 PUT) |
| R2 ledger | 1267 objects; 373,902,040 bytes (356.58 MiB); Class A 703 in 2026-12 |
| Local backup | `outputs/public_bundle_backups/20261226T154251Z/` |
| Unrelated subject documents uploaded | 0 |
| Scope note | No unrelated subject documents were regenerated or uploaded; unrelated `subjects/*/subject.json` files were not changed; shared site indexes/pages were refreshed for the new CSC510 entry. |

## Worker deployment

| Item | Result |
|---|---|
| Worker | `papergen` |
| Deployed | 2026-12-26 |
| Version ID | `eb82ac1e-a716-4f71-8626-d16a2972753e` |
| Domain | https://uitmpapergen.download |

## Live checks

| URL | Result |
|---|---|
| `/` | 200; homepage lists CSC510 |
| `/csc510/` | 200 |
| `/csc510/library/` | 200 |
| `/csc510/generate/` | 200 (library-only; generation disabled) |
| `/library/CSC510/manifest.json` | 200; count 20; 20 papers; versions `[2]` only |
| `/subjects/CSC510/subject.json` | 200; status `available`; `paper_count` 20; title Discrete Structures |
| `/library/CSC510/papers/CSC510%20Seed%2001%202026%20%28v2%29.pdf` | 200 application/pdf |
| `/library/CSC510/schemes/CSC510%20Seed%2001%202026%20-%20Marking%20Scheme%20%28v2%29.pdf` | 200 application/pdf |
| `/library/CSC510/papers/CSC510%20Seed%2020%202026%20%28v2%29.pdf` | 200 application/pdf |
| `/library/CSC510/schemes/CSC510%20Seed%2020%202026%20-%20Marking%20Scheme%20%28v2%29.pdf` | 200 application/pdf |
| `/library/manifest.json` | 200; CSC510 `available`, papers 20; 44 registry entries |

All 14 live checks passed; details are in
`data/tracking/csc510/live_checks.json`.

## V8 close-out

- Lifecycle: Pre-V0 through V8 complete; Gates A, B and C approved with
  evidence paths recorded.
- Final LLM cost: **$0.618938** (V4 only; all other stages $0.00).
- All 267 approved bank questions have `model_unofficial` notes-grounded
  answers: 193 answers cite MinerU lecture-note chunks; 74 use the
  owner-approved notes-fallback disclosure for grammars/automata and program
  correctness; 0 missing citations.
- Seeds use the current 2023–2026 format (PART A 15 objective × 2 = 30;
  PART B 4 structured questions from four distinct current-format papers
  summing exactly to 70; 100 marks; 3 HOURS), 8 distinct source papers per
  seed, the new uniform HTML paper/scheme covers mirrored into DOCX with
  11.5pt course meta, formatted syntax-coloured paper code blocks
  (103 blocks / 507 lines / 4,582 syntax runs), separate scheme PART A
  ANSWER KEY and ANSWER EXPLANATIONS, no marking points, and notes grounding
  lines on every scheme item.
- 20-seed Library is QA-clean (0 problems) with maximum reuse 3 (cap 4) and
  149 distinct questions / 149 distinct clusters across 380 slots (2,000
  marks total).
- Secret scan, Python tests, Worker tests and lifecycle status pass.
