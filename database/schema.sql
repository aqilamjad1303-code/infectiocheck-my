PRAGMA foreign_keys = ON;
CREATE TABLE source_documents(id INTEGER PRIMARY KEY, title TEXT NOT NULL, edition TEXT NOT NULL, publisher TEXT, UNIQUE(title,edition));
CREATE TABLE diseases(
  id INTEGER PRIMARY KEY, entry_no INTEGER NOT NULL, name TEXT NOT NULL, icd11 TEXT, category TEXT,
  source_id INTEGER NOT NULL REFERENCES source_documents(id),
  pdf_page_start INTEGER, pdf_page_end INTEGER, printed_page_start INTEGER,
  rule_version INTEGER NOT NULL DEFAULT 1,
  verification_status TEXT NOT NULL DEFAULT 'unverified' CHECK(verification_status IN('unverified','coded','source_checked','tests_passed')),
  is_current INTEGER NOT NULL DEFAULT 1,
  content_hash TEXT, rules_json TEXT, inventory_json TEXT,
  created_at TEXT NOT NULL DEFAULT (datetime('now')),
  UNIQUE(entry_no, rule_version));
CREATE TABLE criteria(
  id INTEGER PRIMARY KEY, disease_id INTEGER NOT NULL REFERENCES diseases(id) ON DELETE CASCADE,
  criterion_key TEXT NOT NULL, domain TEXT NOT NULL CHECK(domain IN('clinical','laboratory','epidemiological','other')),
  label TEXT NOT NULL, input_type TEXT NOT NULL, source_text TEXT, source_pdf_page INTEGER,
  UNIQUE(disease_id, criterion_key));
CREATE TABLE classifications(
  id INTEGER PRIMARY KEY, disease_id INTEGER NOT NULL REFERENCES diseases(id) ON DELETE CASCADE,
  label TEXT NOT NULL, rank INTEGER NOT NULL, rule_json TEXT NOT NULL, source_text TEXT, source_pdf_page INTEGER,
  UNIQUE(disease_id,label));
CREATE TABLE surveillance(
  id INTEGER PRIMARY KEY, disease_id INTEGER NOT NULL UNIQUE REFERENCES diseases(id) ON DELETE CASCADE,
  surveillance_type TEXT NOT NULL CHECK(surveillance_type IN('mandatory_act342','administrative','sentinel','event_based','laboratory_based','unclear')),
  notify_within TEXT, notes TEXT, special_aspects TEXT, source_pdf_page INTEGER);
CREATE TABLE references_(
  id INTEGER PRIMARY KEY, disease_id INTEGER NOT NULL REFERENCES diseases(id) ON DELETE CASCADE, citation TEXT NOT NULL);
CREATE TABLE assessment_sessions(
  id INTEGER PRIMARY KEY, assessment_code TEXT NOT NULL UNIQUE, disease_id INTEGER NOT NULL REFERENCES diseases(id),
  rule_version INTEGER NOT NULL, created_at TEXT NOT NULL DEFAULT (datetime('now')),
  patient_json TEXT, result_label TEXT, result_json TEXT, is_synthetic INTEGER NOT NULL DEFAULT 1);
CREATE TABLE assessment_answers(
  id INTEGER PRIMARY KEY, session_id INTEGER NOT NULL REFERENCES assessment_sessions(id) ON DELETE CASCADE,
  criterion_key TEXT NOT NULL, value TEXT NOT NULL CHECK(value IN('TRUE','FALSE','UNKNOWN')), detail TEXT,
  UNIQUE(session_id,criterion_key));
CREATE INDEX ix_diseases_name ON diseases(name); CREATE INDEX ix_diseases_icd ON diseases(icd11);
