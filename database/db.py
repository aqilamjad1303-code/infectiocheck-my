"""SQLite access: schema creation, loading MOH rule data with versioning, assessment storage."""
import hashlib
import json
import random
import sqlite3
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DB_PATH = ROOT / "database" / "infectiocheck.db"
SCHEMA = ROOT / "database" / "schema.sql"
DATA = ROOT / "disease_data"

SURV_MAP = {"Mandatory (Act 342)": "mandatory_act342", "Administrative": "administrative",
            "Sentinel surveillance": "sentinel", "Event-based/outbreak only": "event_based",
            "Laboratory-based": "laboratory_based", "UNCLEAR": "unclear"}
SURV_LABEL = {"mandatory_act342": "Mandatory notification (Act 342)", "administrative": "Administrative notification",
              "sentinel": "Sentinel surveillance", "event_based": "Event-based / outbreak only",
              "laboratory_based": "Laboratory-based surveillance", "unclear": "Not determined (needs review)"}


def connect(path=None):
    conn = sqlite3.connect(str(path or DB_PATH), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def _hash(obj) -> str:
    return hashlib.sha256(json.dumps(obj, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:16]


def init_db(conn, seed_demo=True):
    if not _has_tables(conn):
        conn.executescript(SCHEMA.read_text(encoding="utf-8"))
    sync_diseases(conn)
    if seed_demo and conn.execute("SELECT COUNT(*) FROM assessment_sessions").fetchone()[0] == 0:
        seed_demo_data(conn)
    return conn


def _has_tables(conn):
    return conn.execute("SELECT 1 FROM sqlite_master WHERE name='diseases'").fetchone() is not None


def sync_diseases(conn):
    """Load all 58 entries. Coded entries get criteria/classifications/surveillance; others stay 'unverified'.
    A changed rule document is inserted as a NEW version; earlier versions are kept, never overwritten."""
    inv = json.loads((DATA / "inventory.json").read_text(encoding="utf-8"))
    conn.execute("INSERT OR IGNORE INTO source_documents(title,edition,publisher) VALUES(?,?,?)",
                 ("Case Definitions for Infectious Diseases in Malaysia", "4th Edition 2026", "Ministry of Health Malaysia"))
    source_id = conn.execute("SELECT id FROM source_documents WHERE edition='4th Edition 2026'").fetchone()["id"]
    coded = {}
    for f in DATA.glob("*.json"):
        if f.name in ("inventory.json", "demo_scenarios.json"):
            continue
        d = json.loads(f.read_text(encoding="utf-8"))
        if "criteria" in d:
            coded[d["entry_no"]] = d
    for e in inv["entries"]:
        n = e["entry_no"]
        cur = conn.execute("SELECT * FROM diseases WHERE entry_no=? AND is_current=1", (n,)).fetchone()
        d = coded.get(n)
        h = _hash(d) if d else _hash(e)
        if cur and cur["content_hash"] == h:
            continue
        ver = (cur["rule_version"] + 1) if cur else 1
        if cur:
            conn.execute("UPDATE diseases SET is_current=0 WHERE id=?", (cur["id"],))
        status = d["verification_status"] if d else "unverified"
        cat = SURV_MAP.get(e["surveillance_type_auto"], "unclear")
        cur_id = conn.execute(
            """INSERT INTO diseases(entry_no,name,icd11,category,source_id,pdf_page_start,pdf_page_end,printed_page_start,
               rule_version,verification_status,is_current,content_hash,rules_json,inventory_json) VALUES(?,?,?,?,?,?,?,?,?,?,1,?,?,?)""",
            (n, e["disease"], e["icd11"], cat, source_id, e["source_pdf_pages"][0], e["source_pdf_pages"][1],
             e["source_printed_pages"][0], ver, status, h, json.dumps(d, ensure_ascii=False) if d else None,
             json.dumps(e, ensure_ascii=False))).lastrowid
        if d:
            for c in d["criteria"]:
                conn.execute("INSERT INTO criteria(disease_id,criterion_key,domain,label,input_type,source_text,source_pdf_page) VALUES(?,?,?,?,?,?,?)",
                             (cur_id, c["key"], c["domain"], c["label"], c["input_type"], c["source_text"], c["source_pdf_page"]))
            for c in d["classifications"]:
                conn.execute("INSERT INTO classifications(disease_id,label,rank,rule_json,source_text,source_pdf_page) VALUES(?,?,?,?,?,?)",
                             (cur_id, c["label"], c["rank"], json.dumps(c["rule"]), c["source_text"], c["source_pdf_page"]))
            sv = d["surveillance"]
            conn.execute("INSERT INTO surveillance(disease_id,surveillance_type,notify_within,notes,special_aspects,source_pdf_page) VALUES(?,?,?,?,?,?)",
                         (cur_id, sv["type"], sv["notify_within"], json.dumps(sv.get("notes", [])), json.dumps(sv.get("special_aspects", [])), sv["source_pdf_page"]))
            for r in d.get("references", []):
                conn.execute("INSERT INTO references_(disease_id,citation) VALUES(?,?)", (cur_id, r))
        else:
            conn.execute("INSERT INTO surveillance(disease_id,surveillance_type,notes,source_pdf_page) VALUES(?,?,?,?)",
                         (cur_id, cat, json.dumps(["Auto-extracted from MOH text, not yet verified: " + e["surveillance_text_excerpt"]]), e["source_pdf_pages"][0]))
    conn.commit()


# ---------------------------------------------------------------- queries
def list_diseases(conn):
    return [dict(r) for r in conn.execute("SELECT * FROM diseases WHERE is_current=1 ORDER BY entry_no")]


def get_disease_row(conn, entry_no, version=None):
    q = "SELECT * FROM diseases WHERE entry_no=? AND " + ("rule_version=?" if version else "is_current=1")
    return conn.execute(q, (entry_no, version) if version else (entry_no,)).fetchone()


def get_rules(conn, entry_no):
    r = get_disease_row(conn, entry_no)
    return json.loads(r["rules_json"]) if r and r["rules_json"] else None


def coded_entries(conn):
    return [dict(r) for r in conn.execute("SELECT * FROM diseases WHERE is_current=1 AND rules_json IS NOT NULL ORDER BY entry_no")]


def save_assessment(conn, entry_no, patient, answers, result_dict, synthetic=True, created_at=None):
    row = get_disease_row(conn, entry_no)
    cur = conn.execute(
        "INSERT INTO assessment_sessions(assessment_code,disease_id,rule_version,patient_json,result_label,result_json,is_synthetic,created_at) VALUES(?,?,?,?,?,?,?,?)",
        ("TMP", row["id"], row["rule_version"], json.dumps(patient), result_dict["classification"],
         json.dumps(result_dict, ensure_ascii=False), int(synthetic), created_at or datetime.now().strftime("%Y-%m-%d %H:%M:%S")))
    sid = cur.lastrowid
    code = f"IC-{(created_at or datetime.now().strftime('%Y-%m-%d'))[:10].replace('-', '')}-{sid:04d}"
    conn.execute("UPDATE assessment_sessions SET assessment_code=? WHERE id=?", (code, sid))
    for k, v in answers.items():
        vals = v if isinstance(v, (list, tuple)) else [v]
        names = ["TRUE" if str(x).upper() in ("YES", "POSITIVE", "TRUE") else "FALSE" if str(x).upper() in ("NO", "NEGATIVE", "FALSE") else "UNKNOWN" for x in vals]
        agg = "UNKNOWN" if ("TRUE" in names and "FALSE" in names) else ("TRUE" if "TRUE" in names else "FALSE" if "FALSE" in names else "UNKNOWN")
        conn.execute("INSERT INTO assessment_answers(session_id,criterion_key,value,detail) VALUES(?,?,?,?)",
                     (sid, k, agg, json.dumps(v) if isinstance(v, (list, tuple)) else None))
    conn.commit()
    return code


def list_assessments(conn, limit=None):
    q = """SELECT s.*, d.name AS disease_name, d.entry_no FROM assessment_sessions s
           JOIN diseases d ON d.id=s.disease_id ORDER BY s.created_at DESC, s.id DESC"""
    if limit:
        q += f" LIMIT {int(limit)}"
    return [dict(r) for r in conn.execute(q)]


def get_assessment(conn, code):
    r = conn.execute("""SELECT s.*, d.name AS disease_name, d.entry_no FROM assessment_sessions s
                        JOIN diseases d ON d.id=s.disease_id WHERE s.assessment_code=?""", (code,)).fetchone()
    if not r:
        return None
    out = dict(r)
    out["patient"] = json.loads(out.pop("patient_json") or "{}")
    out["result"] = json.loads(out.pop("result_json"))
    return out


def delete_assessment(conn, code):
    conn.execute("DELETE FROM assessment_sessions WHERE assessment_code=?", (code,))
    conn.commit()


# ---------------------------------------------------------------- synthetic demonstration data
def seed_demo_data(conn, n=48, seed=2026):
    from engine.classifier import classify
    from engine.service import result_to_dict
    rng = random.Random(seed)
    d = get_rules(conn, 13)
    if not d:
        return
    keys = {c["key"]: c for c in d["criteria"]}
    base = datetime.now()
    for i in range(n):
        ans = {}
        p_feat = rng.choice([0.2, 0.5, 0.8])
        ans["fever_high_grade"] = "yes" if rng.random() < 0.9 else "unknown"
        for k in ["sym_headache", "sym_retro_orbital_pain", "sym_myalgia", "sym_arthralgia", "sym_rash", "sym_mild_haemorrhagic"]:
            ans[k] = "yes" if rng.random() < p_feat else "no"
        ans["fever_any"] = ans["fever_high_grade"]
        for k in ["nausea_vomiting", "aches_pains", "leukopenia", "tourniquet_positive"]:
            ans[k] = "yes" if rng.random() < p_feat * 0.7 else "no"
        if rng.random() < 0.25:
            ans[rng.choice([k for k in keys if k.startswith("ws_")])] = "yes"
        if rng.random() < 0.06:
            ans[rng.choice([k for k in keys if k.startswith("sev_")])] = "yes"
        lab_roll = rng.random()
        if lab_roll < 0.45:
            ans[rng.choice(["lab_ns1", "lab_igm_seroconversion", "lab_pcr"])] = "positive"
        elif lab_roll < 0.7:
            ans["lab_ns1"] = "negative"
        ans = {k: v for k, v in ans.items() if v != "unknown"}
        res = result_to_dict(classify(d, ans))
        when = base - timedelta(days=rng.randint(0, 60), hours=rng.randint(0, 23))
        patient = {"patient_id": f"SYN-{i + 1:04d}", "age": rng.randint(2, 78), "sex": rng.choice(["Female", "Male"]), "onset_date": (when - timedelta(days=rng.randint(1, 5))).date().isoformat(), "assessment_date": when.date().isoformat(), "synthetic": True}
        save_assessment(conn, 13, patient, ans, res, synthetic=True, created_at=when.strftime("%Y-%m-%d %H:%M:%S"))
