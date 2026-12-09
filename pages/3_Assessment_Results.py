import streamlit as st

import ui
from database.db import get_assessment, get_disease_row, list_assessments
from engine.service import format_address
from reports.pdf_report import build_pdf

conn = ui.setup("Assessment Results", "✅")
st.title("Assessment Results")

recent = list_assessments(conn, 30)
codes = [a["assessment_code"] for a in recent]
code = st.session_state.get("last_code")
if code not in codes and codes:
    code = codes[0]
if not codes:
    st.info("No assessments yet. Start one in Patient Assessment.")
    st.stop()
code = st.selectbox("Assessment", codes, index=codes.index(code), format_func=lambda c: next(f"{c} - {a['disease_name']} - {a['result_label']}" for a in recent if a["assessment_code"] == c))
st.session_state["last_code"] = code
rec = get_assessment(conn, code)
row = get_disease_row(conn, rec["entry_no"], rec["rule_version"])
rec["pdf_page_start"], rec["pdf_page_end"] = row["pdf_page_start"], row["pdf_page_end"]
pt = rec["patient"]
st.caption(f"Patient {pt.get('patient_id')} - {pt.get('age')} y - {pt.get('sex')} - onset {pt.get('onset_date') or 'unknown'} - {'synthetic' if rec['is_synthetic'] else 'user entered'}")
if format_address(pt):
    st.caption(f"Address: {format_address(pt)}")
ui.render_result(rec)
st.download_button("Download PDF report", data=build_pdf(rec), file_name=f"{code}.pdf", mime="application/pdf", type="primary")
