import json
from pathlib import Path

import pandas as pd
import streamlit as st

import ui
from database.db import get_rules, list_diseases
from engine.sourcecheck import pdf_path

conn = ui.setup("Reference Library", "📖")
st.title("Reference Library")
st.caption("Inspect the original MOH source text and see which coded rule cites which page. Printed page = PDF page - 14.")

@st.cache_data(show_spinner=False)
def page_text(path, p):
    from pypdf import PdfReader
    return PdfReader(path).pages[p - 1].extract_text() or "(no text layer on this page)"

rows = list_diseases(conn)
choice = st.selectbox("Disease", [f"{r['entry_no']}. {r['name']}" for r in rows])
entry = int(choice.split(".")[0])
row = next(r for r in rows if r["entry_no"] == entry)
d = get_rules(conn, entry)
st.markdown(f"**ICD-11:** {row['icd11'] or 'not stated'} - **PDF pages {row['pdf_page_start']}-{row['pdf_page_end']}** - rule status `{row['verification_status']}`")

t1, t2 = st.tabs(["Original MOH page text", "Rule-to-source traceability"])
with t1:
    pdf = pdf_path()
    if not pdf:
        st.error("MOH PDF not found. Place it at assets/MOH_Case_Definitions_4th_Ed_2026.pdf.")
    else:
        page = st.slider("PDF page", row["pdf_page_start"], row["pdf_page_end"], row["pdf_page_start"])
        st.caption(f"PDF page {page} (printed page {page - 14}). Text extracted from the MOH PDF; layout and bullets may differ from the original.")
        st.text(page_text(str(pdf), page))
        st.caption("Source: Ministry of Health Malaysia, Case Definitions for Infectious Diseases in Malaysia, 4th Edition 2026. Copyright of Ministry of Health Malaysia; reproduced for educational use with acknowledgement.")
with t2:
    if not d:
        st.info("No rules are coded for this entry yet, so there is nothing to trace.")
    else:
        items = [("Criterion", c["label"], c["source_text"], c["source_pdf_page"]) for c in d["criteria"]]
        items += [("Classification", c["label"], c["source_text"], c["source_pdf_page"]) for c in d["classifications"]]
        items += [("Severity grade", c["label"], c["source_text"], c["source_pdf_page"]) for c in d.get("severity_grades", [])]
        sv = d["surveillance"]
        items += [("Surveillance", sv["type"], sv["type_source_text"], sv["source_pdf_page"]), ("Notification", "timing", sv["notify_source_text"], sv["source_pdf_page"])]
        df = pd.DataFrame(items, columns=["Type", "Element", "MOH text", "PDF p."])
        df["Printed p."] = df["PDF p."] - 14
        st.dataframe(df, hide_index=True, width="stretch")
        st.caption("Each quoted text is automatically checked against its cited PDF page by the test suite.")
