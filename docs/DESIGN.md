# InfectioCheck MY — Architecture and Engine Design (Phase 1)

Authoritative source: MOH Malaysia, *Case Definitions for Infectious Diseases in Malaysia*, 4th Ed. 2026.
No disease criteria appear in this document; they are extracted in Phase 2 and verified before use.

## Architecture
| Layer | Folder | Responsibility |
|---|---|---|
| Frontend | `app.py`, `pages/` | Dashboard, Disease Library, Assessment, Results, Reference Library, History |
| Backend | `engine/service.py` | Input validation, disease selection, orchestration, session saving |
| Rules engine | `engine/` | Kleene three-valued logic, rule evaluator, classifier, explanation, missing-info |
| Database | `database/` | SQLite schema, loader from JSON, repositories |
| Data | `disease_data/` | One JSON per disease + `inventory.json`; the single source for the DB loader |
| Reports | `reports/` | ReportLab PDF builder |
| Tests | `tests/` | Engine unit tests, per-disease cases, traceability checks |

Flow: JSON rules → loader → SQLite → service → engine → result object → UI / PDF.

## Rule engine
Values: `TRUE`, `FALSE`, `UNKNOWN` (Kleene strong logic).
- `AND`: any FALSE → FALSE; else any UNKNOWN → UNKNOWN; else TRUE.
- `OR`: any TRUE → TRUE; else any UNKNOWN → UNKNOWN; else FALSE.
- `NOT`: swaps TRUE/FALSE, UNKNOWN stays.
- `AT_LEAST(n, [...])`: TRUE if ≥n TRUE; FALSE if even all UNKNOWN turning TRUE cannot reach n; else UNKNOWN.
- `IF(cond, then)`: conditional requirement, only binding when `cond` is TRUE.
- `REF(key)`: leaf bound to a user answer, with source text and page.

Rule node shape (illustrative structure only, not MOH content):
```json
{"op":"AND","args":[{"ref":"<criterion_key>"},{"op":"AT_LEAST","n":2,"args":[{"ref":"<a>"},{"ref":"<b>"},{"ref":"<c>"}]}]}
```

Classification: each disease JSON lists only the categories the MOH text defines (e.g. confirmed-only, or suspected/probable/confirmed, or Acute/Chronic tracks, or TB by diagnosis method). The engine evaluates each category rule and reports:
- **Met** (rule TRUE), **Not met** (FALSE), **Cannot determine** (UNKNOWN, with the exact missing criteria listed).
- Highest met category is reported only if the disease JSON sets `"hierarchical": true` after source check.
- Contradictions (e.g. a test recorded both positive and negative for the same criterion) are flagged and never resolved silently.

## Verification gates (per disease)
`unverified → coded → source_checked → tests_passed`. The UI shows this status; only `tests_passed` pathways are labelled complete. Each rule stores `source_pdf_page` for the traceability matrix.

## Entries needing special handling (from Phase 1 scan)
- Confirmed-only: AIDS, Tetanus ×2, TB (classified by method of diagnosis and drug resistance).
- AFP uses discard criteria; Polio, Measles, Rubella, CRS have compatible/epi-linked/vaccine-associated categories.
- Q Fever has separate Acute and Chronic pathways; Malaria and Lymphatic Filariasis have confirmed sub-types.
- Syphilis has multiple stages with separate clinical and laboratory definitions.
- Life Threatening Microorganisms has no ICD-11 code and includes an Excluded category.
- Food Poisoning, Gonococcal, HIV, Leprosy, Mumps and others have no standard classification headings and need manual reading.
- Surveillance types are not all Act 342: 10 administrative, 3 laboratory-based, 2 sentinel, 2 event-based/outbreak-only (auto-detected, to be verified).

## Plan
Phase 2 JSON extraction (batches of ~5 entries, each reviewed against the page) → 3 engine + tests → 4 Dengue (PDF pp. 40–42) → 5 UI → 6 DB integration → 7 remaining 57 → 8 PDF/dashboard → 9 tests + traceability → 10 demo + README.

## Safety
Decision support and surveillance classification only. Not a diagnosis, not an official notification to MOH. Output must be reviewed by qualified healthcare professionals; deployment would need clinical validation, security assessment and regulatory review. Synthetic data only.
