import random
from datetime import date

import streamlit as st

import ui
from database.db import DATA, coded_entries, get_rules, save_assessment, get_assessment
from engine.service import run_assessment, validate_patient
import json

conn = ui.setup("Patient Assessment", "🧾")
st.title("Patient Assessment")
st.warning("Enter **synthetic** patient information only. Do not type real names, IC numbers or other identifiers.")

coded = coded_entries(conn)
if not coded:
    st.error("No disease rules are available.")
    st.stop()
total = conn.execute("SELECT COUNT(*) FROM diseases WHERE is_current=1").fetchone()[0]
choice = st.selectbox("Disease", [f"{r['entry_no']}. {r['name']}" for r in coded])
st.caption(f"{len(coded)} of {total} MOH entries are assessable. The rest are in the Disease Library but their rules are not yet coded and tested.")
entry = int(choice.split(".")[0])
D = get_rules(conn, entry)

STATES = ["Not stated", "Johor", "Kedah", "Kelantan", "Melaka", "Negeri Sembilan", "Pahang", "Perak", "Perlis",
          "Pulau Pinang", "Sabah", "Sarawak", "Selangor", "Terengganu",
          "W.P. Kuala Lumpur", "W.P. Labuan", "W.P. Putrajaya"]
YN = ["Not assessed / unknown", "Yes", "No"]
LAB = ["Pending / not done", "Positive", "Negative", "Conflicting results recorded"]
def options(c):
    return LAB if c["input_type"] == "lab" else YN
def to_answer(label):
    return {"Yes": "yes", "No": "no", "Positive": "positive", "Negative": "negative",
            "Conflicting results recorded": ["positive", "negative"]}.get(label)
def to_label(c, v):
    if isinstance(v, list):
        return LAB[3]
    return {"yes": "Yes", "no": "No", "positive": "Positive", "negative": "Negative", "pending": LAB[0]}.get(v, options(c)[0])

scen = json.loads((DATA / "demo_scenarios.json").read_text(encoding="utf-8")).get(str(entry), [])
def apply_scenario():
    name = st.session_state.get("scenario")
    sc = next((s for s in scen if s["name"] == name), None)
    for c in D["criteria"]:
        st.session_state[f"ans_{entry}_{c['key']}"] = to_label(c, sc["answers"].get(c["key"])) if sc else options(c)[0]
if scen:
    st.selectbox("Load a demonstration scenario (optional)", [""] + [s["name"] for s in scen], key="scenario", on_change=apply_scenario,
                 help="Pre-fills the form with a synthetic case. You can edit any answer before evaluating.")

if "pid" not in st.session_state:
    st.session_state["pid"] = f"SYN-{random.randint(1000, 9999)}"

with st.form("assessment"):
    tabs = st.tabs(["1. Patient information", "2. Clinical assessment", "3. Laboratory assessment", "4. Epidemiological assessment"])
    with tabs[0]:
        a, b, c3 = st.columns(3)
        pid = a.text_input("Patient identifier (synthetic)", key="pid")
        age = b.number_input("Age (years)", 0, 120, 30)
        sex = c3.selectbox("Sex", ["Not stated", "Female", "Male"])
        address = st.text_input("Address (synthetic)", key="address", placeholder="e.g. No. 1, Jalan Contoh 1/1, Taman Contoh",
                                help="Street / housing area of the patient's residence. Use a made-up address only.")
        e1, e2, e3 = st.columns(3)
        postcode = e1.text_input("Postcode", key="postcode", max_chars=5, placeholder="e.g. 43000")
        city = e2.text_input("City / District", key="city", placeholder="e.g. Kajang")
        state = e3.selectbox("State", STATES, key="state")
        d1, d2 = st.columns(2)
        onset_known = d1.checkbox("Onset date known", value=True)
        onset = d1.date_input("Date of symptom onset", value=date.today(), max_value=date.today())
        adate = d2.date_input("Assessment date", value=date.today(), max_value=date.today())
    for tab, dom in zip(tabs[1:], ("clinical", "laboratory", "epidemiological")):
        with tab:
            groups = {}
            for c in D["criteria"]:
                if c["domain"] == dom:
                    groups.setdefault(c.get("ui_group", dom.title()), []).append(c)
            if not groups:
                st.caption("No criteria of this type are defined by MOH for this disease.")
            for g, items in groups.items():
                st.markdown(f"**{g}**")
                cols = st.columns(2)
                for i, c in enumerate(items):
                    with cols[i % 2]:
                        st.radio(c["label"], options(c), key=f"ans_{entry}_{c['key']}", horizontal=True,
                                 help=f"MOH p.{c['source_pdf_page']}: {c['source_text']}")
    submitted = st.form_submit_button("Evaluate against MOH criteria", type="primary")

if submitted:
    patient = {"patient_id": pid.strip(), "age": int(age), "sex": sex, "onset_date": onset.isoformat() if onset_known else None,
               "assessment_date": adate.isoformat(), "address": address.strip(), "postcode": postcode.strip(),
               "city": city.strip(), "state": state, "synthetic": True}
    errs = validate_patient(patient)
    if errs:
        for e in errs:
            st.error(e)
    else:
        answers = {}
        for c in D["criteria"]:
            v = to_answer(st.session_state.get(f"ans_{entry}_{c['key']}", options(c)[0]))
            if v is not None:
                answers[c["key"]] = v
        result = run_assessment(D, answers)
        code = save_assessment(conn, entry, patient, answers, result, synthetic=True)
        st.session_state["last_code"] = code
        st.switch_page("pages/3_Assessment_Results.py")
