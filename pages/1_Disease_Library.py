import json

import pandas as pd
import streamlit as st

import ui
from database.db import SURV_LABEL, get_rules, list_diseases

conn = ui.setup("Disease Library", "📚")
st.title("Disease Library")
st.caption("All 58 entries of the MOH Case Definitions, 4th Edition 2026. Entries with coded rules show full criteria; others show the verified inventory only.")

rows = list_diseases(conn)
q = st.text_input("Search by disease name or ICD-11 code", placeholder="e.g. dengue, 1D20, hepatitis")
c1, c2 = st.columns(2)
cat = c1.multiselect("Category (surveillance type per MOH text)", sorted({SURV_LABEL[r["category"]] for r in rows}))
stat = c2.multiselect("Rule status", sorted({r["verification_status"] for r in rows}))
def keep(r):
    ql = q.lower().strip()
    return ((not ql or ql in r["name"].lower() or ql in (r["icd11"] or "").lower())
            and (not cat or SURV_LABEL[r["category"]] in cat) and (not stat or r["verification_status"] in stat))
rows = [r for r in rows if keep(r)]
df = pd.DataFrame([{"#": r["entry_no"], "Disease": r["name"], "ICD-11": r["icd11"] or "not stated",
                    "Category": SURV_LABEL[r["category"]], "PDF pp.": f"{r['pdf_page_start']}-{r['pdf_page_end']}",
                    "Rule status": r["verification_status"]} for r in rows])
st.dataframe(df, hide_index=True, width="stretch", height=280)
st.caption(f"{len(rows)} entries shown")
if not rows:
    st.stop()

choice = st.selectbox("Open entry", [f"{r['entry_no']}. {r['name']}" for r in rows])
entry = int(choice.split(".")[0])
row = next(r for r in rows if r["entry_no"] == entry)
d = get_rules(conn, entry)
inv = json.loads(row["inventory_json"])
st.subheader(row["name"])
st.markdown(f"**ICD-11:** {row['icd11'] or 'not stated in MOH text'} - **MOH pages:** printed {row['printed_page_start']}-{inv['source_printed_pages'][1]} (PDF {row['pdf_page_start']}-{row['pdf_page_end']}) - **Rule status:** `{row['verification_status']}`")

if not d:
    st.warning("Rules for this entry have not been coded or verified yet, so it cannot be used for assessment. "
               "Inventory data below was extracted automatically from the MOH text and is unverified.")
    st.markdown(f"**Surveillance (auto-detected):** {SURV_LABEL[row['category']]}")
    st.caption(inv["surveillance_text_excerpt"])
    st.markdown("**Classification headings found in MOH text:** " + (", ".join(dict.fromkeys(inv["classification_headings_auto"])) or "none detected - needs manual reading"))
    st.info("Read the original MOH text for this entry in the Reference Library page.")
    st.stop()

t = st.tabs(["Case definition criteria", "Classification", "Surveillance", "Notes & references"])
with t[0]:
    for dom, title in (("clinical", "Clinical criteria"), ("laboratory", "Laboratory criteria"), ("epidemiological", "Epidemiological criteria")):
        st.markdown(f"#### {title}")
        crit = [c for c in d["criteria"] if c["domain"] == dom]
        groups = {}
        for c in crit:
            groups.setdefault(c.get("ui_group", title), []).append(c)
        for g, items in groups.items():
            with st.expander(f"{g} ({len(items)})"):
                st.dataframe(pd.DataFrame([{"Criterion": c["label"], "MOH text": c["source_text"], "PDF p.": c["source_pdf_page"], "Printed p.": c["printed_page"]} for c in items]),
                             hide_index=True, width="stretch")
with t[1]:
    for c in d["classifications"]:
        st.markdown(f"**{c['label']}** - MOH (p.{c['source_pdf_page']}): \"{c['source_text']}\"")
    if d.get("classifications_not_defined"):
        st.info("Not defined by MOH for this disease: " + ", ".join(d["classifications_not_defined"]))
    if d.get("severity_grades"):
        st.markdown("**Severity grades (clinical, MOH Section 1.2):** " + " < ".join(g["label"] for g in d["severity_grades"]))
with t[2]:
    sv = d["surveillance"]
    st.markdown(f"**{sv['type_text']}**")
    st.markdown(sv["notify_within"])
    for n in sv.get("notes", []) + sv.get("special_aspects", []):
        st.markdown(f"- {n}")
with t[3]:
    for n in d["interpretation_notes"]:
        st.markdown(f"- {n}")
    st.markdown("**MOH references**")
    for r in d["references"]:
        st.markdown(f"- {r}")
