# InfectioCheck MY

Malaysian Infectious Disease Case Classification System: a Streamlit prototype that applies the **MOH Malaysia Case Definitions for Infectious Diseases, 4th Edition 2026** with a transparent, deterministic three-valued (TRUE / FALSE / UNKNOWN) rules engine. No AI model diagnoses anything or invents criteria.

> Prototype using synthetic data. Clinical decision support and surveillance classification only. It does not diagnose, recommend treatment or notify MOH. Qualified healthcare professionals must review all output. Real deployment needs clinical validation, a security assessment and regulatory approval.

## Current status (read this first)
| Item | Status |
|---|---|
| 58 MOH entries in library (name, ICD-11, pages, surveillance type) | Loaded from inventory; surveillance types and headings **auto-extracted, not yet verified** |
| Dengue Fever (entry 13) rules | **Complete**: coded from MOH pp. 26-28, 53 tests pass, every quoted snippet checked against its PDF page. Independent expert review still pending |
| Other 57 entries | Listed, **not yet assessable** (rules not coded or tested) |

## Install and run (one click: run_infectiocheck.bat on Windows, bash run_infectiocheck.sh on Mac/Linux)
```bash
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
streamlit run app.py
```
The SQLite database is created automatically on first run (`database/infectiocheck.db`) with 48 synthetic demo assessments. Delete that file to reset.

## User guide
1. **Dashboard**: counts, activity, classification mix, rule coverage (synthetic demo data).
2. **Disease Library**: search by name or ICD-11, filter by category and rule status, open criteria with MOH quotes and pages.
3. **Patient Assessment**: choose a disease, optionally load a demonstration scenario, fill the four tabs (patient, clinical, laboratory, epidemiological). The patient tab includes an optional synthetic address (street, postcode, city/district, state). Leave items as *Not assessed / Pending* if unknown. Click **Evaluate**.
4. **Assessment Results**: classification, severity grade, criteria matched / unmatched / unknown, step-by-step reasoning, missing information, surveillance and notification guidance, sources, PDF download.
5. **Reference Library**: original MOH page text and a rule-to-page traceability table.
6. **Assessment History**: filter, reopen, download PDF, delete.

## Demonstration scenarios (Dengue, in Patient Assessment)
Suspected with labs pending - Confirmed (NS1) - With warning signs (PCR) - Severe dengue (DSS) - Insufficient information - Contradictory NS1 results - Single-sample IgM/IgG only (flagged "highly suggestive") - Does not meet clinical description.

## How classification works
- Each disease JSON in `disease_data/` defines only the categories the MOH text defines (Dengue: Suspected, Confirmed; no Probable/Excluded).
- Engine: Kleene logic with AND, OR, NOT, AT_LEAST(n), IF; unknown answers never count as false. A positive laboratory test alone never confirms a case.
- Contradictory repeat results are flagged and treated as UNKNOWN, never silently resolved.
- Interpretation choices where MOH wording is ambiguous are listed in each disease file and shown in results.
- Rule versions: changing a disease JSON creates a new database version; earlier versions and the assessments that used them are kept.

## Structure
`app.py` + `pages/` (UI) - `ui.py` (theme, result rendering) - `engine/` (logic, rules, classifier, service, loader, source check) - `database/` (schema.sql, db.py) - `disease_data/` (inventory, rules, scenarios) - `reports/` (ReportLab PDF) - `assets/` (CSS, MOH PDF) - `tests/` - `docs/` (design, inventory, traceability matrix).

## Tests
`python -m pytest tests -q` (logic, Dengue pathways, database, PDF, UI smoke, source traceability). Source checks need `assets/MOH_Case_Definitions_4th_Ed_2026.pdf` and `pdftotext` (poppler); they skip if the PDF is absent.

## Adding the next disease
Read the MOH pages, write `disease_data/<name>.json` (criteria with quotes and pages, rules, classifications, surveillance), run the tests, and only then set `verification_status` to `tests_passed`. Restart the app and it appears in Patient Assessment.

## Source
Ministry of Health Malaysia. *Case Definitions for Infectious Diseases in Malaysia, 4th Edition 2026.* Copyright of Ministry of Health Malaysia; the PDF is bundled for educational use with acknowledgement, as its copyright page permits.
