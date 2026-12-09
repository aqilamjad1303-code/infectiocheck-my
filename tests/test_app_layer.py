import json
import tempfile
from datetime import date, timedelta
from pathlib import Path

import pytest

from database import db as dbm
from engine.loader import load_disease
from engine.service import run_assessment, validate_patient
from reports.pdf_report import build_pdf

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture()
def conn():
    c = dbm.connect(tempfile.mktemp(suffix=".db"))
    dbm.init_db(c, seed_demo=False)
    return c


def test_all_58_entries_loaded_and_only_dengue_coded(conn):
    rows = dbm.list_diseases(conn)
    assert len(rows) == 58
    coded = dbm.coded_entries(conn)
    assert [r["name"] for r in coded] == ["Dengue Fever"]
    assert all(r["verification_status"] == "unverified" for r in rows if r["entry_no"] != 13)


def test_foreign_keys_enforced(conn):
    with pytest.raises(Exception):
        conn.execute("INSERT INTO criteria(disease_id,criterion_key,domain,label,input_type) VALUES(9999,'x','clinical','x','yesno')")


def test_sync_is_idempotent_and_versions_changed_rules(conn, monkeypatch, tmp_path):
    dbm.sync_diseases(conn)
    assert conn.execute("SELECT COUNT(*) FROM diseases").fetchone()[0] == 58 + 0  # no duplicate rows
    d = json.loads((dbm.DATA / "dengue_fever.json").read_text(encoding="utf-8"))
    d["interpretation_notes"].append("test change")
    fake = tmp_path / "data"
    fake.mkdir()
    for f in dbm.DATA.glob("*.json"):
        (fake / f.name).write_text(f.read_text(encoding="utf-8"), encoding="utf-8")
    (fake / "dengue_fever.json").write_text(json.dumps(d), encoding="utf-8")
    monkeypatch.setattr(dbm, "DATA", fake)
    dbm.sync_diseases(conn)
    versions = conn.execute("SELECT rule_version,is_current FROM diseases WHERE entry_no=13 ORDER BY rule_version").fetchall()
    assert [(v[0], v[1]) for v in versions] == [(1, 0), (2, 1)]          # old version kept, not overwritten


def test_assessment_roundtrip_and_pdf(conn):
    D = dbm.get_rules(conn, 13)
    ans = {"fever_high_grade": "yes", "sym_headache": "yes", "sym_myalgia": "yes", "lab_ns1": "positive"}
    res = run_assessment(D, ans)
    code = dbm.save_assessment(conn, 13, {"patient_id": "SYN-1", "age": 30, "sex": "Female", "assessment_date": date.today().isoformat()}, ans, res)
    rec = dbm.get_assessment(conn, code)
    assert rec["result_label"] == "Confirmed" and rec["is_synthetic"] == 1
    assert conn.execute("SELECT COUNT(*) FROM assessment_answers WHERE session_id=?", (rec["id"],)).fetchone()[0] == 4
    rec["pdf_page_start"], rec["pdf_page_end"] = 40, 42
    pdf = build_pdf(rec)
    assert pdf.startswith(b"%PDF") and len(pdf) > 3000


def test_contradictory_answer_stored_as_unknown(conn):
    D = dbm.get_rules(conn, 13)
    ans = {"fever_high_grade": "yes", "sym_headache": "yes", "sym_myalgia": "yes", "lab_ns1": ["positive", "negative"]}
    code = dbm.save_assessment(conn, 13, {"patient_id": "SYN-2"}, ans, run_assessment(D, ans))
    row = conn.execute("SELECT value FROM assessment_answers a JOIN assessment_sessions s ON s.id=a.session_id WHERE s.assessment_code=? AND criterion_key='lab_ns1'", (code,)).fetchone()
    assert row["value"] == "UNKNOWN"


def test_seed_demo_is_synthetic_and_covers_outcomes():
    c = dbm.connect(tempfile.mktemp(suffix=".db"))
    dbm.init_db(c)
    rows = dbm.list_assessments(c)
    assert len(rows) == 48 and all(r["is_synthetic"] == 1 for r in rows)
    assert {"Suspected", "Confirmed"} <= {r["result_label"] for r in rows}


def test_patient_validation():
    ok = {"patient_id": "SYN-1", "age": 30, "assessment_date": date.today().isoformat(), "onset_date": date.today().isoformat()}
    assert validate_patient(ok) == []
    assert validate_patient({**ok, "patient_id": " "})
    assert validate_patient({**ok, "age": 200})
    assert validate_patient({**ok, "onset_date": (date.today() + timedelta(days=1)).isoformat()})
    assert validate_patient({**ok, "onset_date": date.today().isoformat(), "assessment_date": (date.today() - timedelta(days=2)).isoformat()})


def test_every_demo_scenario_gives_its_expected_result():
    D = load_disease("dengue_fever")
    sc = json.loads((ROOT / "disease_data" / "demo_scenarios.json").read_text(encoding="utf-8"))["13"]
    expect = ["Suspected", "Confirmed", "Confirmed", "Confirmed", "Cannot be determined on current information",
              "Suspected", "Confirmed", "Does not meet any MOH case definition category defined for this disease"]
    assert [run_assessment(D, s["answers"])["classification"] for s in sc] == expect


def test_streamlit_pages_render_without_exceptions():
    st_testing = pytest.importorskip("streamlit.testing.v1")
    for f in ["app.py", "pages/1_Disease_Library.py", "pages/2_Patient_Assessment.py", "pages/3_Assessment_Results.py",
              "pages/4_Reference_Library.py", "pages/5_Assessment_History.py"]:
        at = st_testing.AppTest.from_file(str(ROOT / f), default_timeout=60).run()
        assert not at.exception, (f, [e.value for e in at.exception])


def test_address_validation_and_format():
    from engine.service import format_address
    ok = {"patient_id": "SYN-1", "age": 30, "assessment_date": date.today().isoformat()}
    assert validate_patient({**ok, "postcode": "43000"}) == []
    assert validate_patient({**ok, "postcode": ""}) == []
    assert validate_patient({**ok, "postcode": "4300"})
    assert validate_patient({**ok, "postcode": "ABCDE"})
    full = {"address": "No. 1, Jalan Contoh 1/1", "postcode": "43000", "city": "Kajang", "state": "Selangor"}
    assert format_address(full) == "No. 1, Jalan Contoh 1/1, 43000 Kajang, Selangor"
    assert format_address({"state": "Not stated"}) == ""
    assert format_address({}) == ""          # records saved before the address field existed


def test_address_saved_and_in_pdf(conn):
    D = dbm.get_rules(conn, 13)
    ans = {"fever_high_grade": "yes"}
    pt = {"patient_id": "SYN-9", "age": 30, "sex": "Female", "assessment_date": date.today().isoformat(),
          "address": "No. 1, Jalan Contoh", "postcode": "43000", "city": "Kajang", "state": "Selangor"}
    code = dbm.save_assessment(conn, 13, pt, ans, run_assessment(D, ans))
    rec = dbm.get_assessment(conn, code)
    assert rec["patient"]["city"] == "Kajang" and rec["patient"]["state"] == "Selangor"
    assert build_pdf(rec)[:4] == b"%PDF"
