import pandas as pd
import streamlit as st

import ui
from database.db import delete_assessment, get_assessment, get_disease_row, list_assessments
from reports.pdf_report import build_pdf

conn = ui.setup("Assessment History", "🗂️")
st.title("Assessment History")
ass = list_assessments(conn)
if not ass:
    st.info("No assessments saved yet.")
    st.stop()
df = pd.DataFrame(ass)
c1, c2, c3 = st.columns(3)
dis = c1.multiselect("Disease", sorted(df["disease_name"].unique()))
res = c2.multiselect("Result", sorted(df["result_label"].unique()))
src = c3.selectbox("Data source", ["All", "Synthetic demo / entered as synthetic", "Other"])
view = df
if dis: view = view[view["disease_name"].isin(dis)]
if res: view = view[view["result_label"].isin(res)]
if src == "Other": view = view[view["is_synthetic"] == 0]
out = view[["assessment_code", "created_at", "disease_name", "result_label", "rule_version"]].copy()
out.columns = ["Assessment ID", "Created", "Disease", "Result", "Rule v"]
st.dataframe(out, hide_index=True, width="stretch", height=320)
st.caption(f"{len(view)} of {len(df)} assessments")
if view.empty:
    st.stop()
code = st.selectbox("Select assessment", list(view["assessment_code"]))
rec = get_assessment(conn, code)
row = get_disease_row(conn, rec["entry_no"], rec["rule_version"])
rec["pdf_page_start"], rec["pdf_page_end"] = row["pdf_page_start"], row["pdf_page_end"]
a, b, c = st.columns(3)
if a.button("Open full results"):
    st.session_state["last_code"] = code
    st.switch_page("pages/3_Assessment_Results.py")
b.download_button("Download PDF", build_pdf(rec), file_name=f"{code}.pdf", mime="application/pdf")
if c.button("Delete this assessment"):
    delete_assessment(conn, code)
    st.rerun()
