import pandas as pd
import plotly.express as px
import streamlit as st

import ui
from database.db import SURV_LABEL, coded_entries, list_assessments, list_diseases

conn = ui.setup("Dashboard")
st.title("Dashboard")
st.caption("Demonstration analytics. All assessments shown are generated from synthetic patients unless you add your own.")

diseases = list_diseases(conn)
ass = list_assessments(conn)
df = pd.DataFrame(ass)
lab = df["result_label"] if not df.empty else pd.Series(dtype=str)
n_coded = len(coded_entries(conn))

c = st.columns(6)
c[0].metric("MOH entries available", len(diseases), help="All 58 disease/syndrome entries are in the library.")
c[1].metric("Assessable now", n_coded, help="Entries whose rules are coded, source-checked and tested.")
c[2].metric("Total assessments", len(ass))
c[3].metric("Suspected", int((lab == "Suspected").sum()))
c[4].metric("Probable", int((lab == "Probable").sum()), help="Dengue has no Probable category in the MOH text; other diseases will populate this.")
c[5].metric("Confirmed", int((lab == "Confirmed").sum()))

left, right = st.columns([3, 2])
NAVY, TEAL = "#0B2545", "#0E9AA7"
with left:
    st.subheader("Assessment activity")
    if df.empty:
        st.info("No assessments yet. Run one from Patient Assessment.")
    else:
        d = df.copy()
        d["date"] = pd.to_datetime(d["created_at"]).dt.date
        daily = d.groupby("date").size().reset_index(name="assessments")
        fig = px.bar(daily, x="date", y="assessments", color_discrete_sequence=[TEAL])
        fig.update_layout(height=300, margin=dict(l=0, r=0, t=10, b=0), xaxis_title=None)
        st.plotly_chart(fig, width="stretch")
with right:
    st.subheader("Results by classification")
    if not df.empty:
        short = lab.where(lab.isin(["Suspected", "Probable", "Confirmed"]),
                          lab.map(lambda x: "Insufficient information" if x.startswith("Cannot") else "Does not meet definition"))
        cnt = short.value_counts().reset_index()
        cnt.columns = ["classification", "count"]
        fig = px.pie(cnt, names="classification", values="count", hole=0.55, color="classification",
                     color_discrete_map={"Confirmed": NAVY, "Suspected": TEAL, "Probable": "#3B7DD8",
                                         "Insufficient information": "#C9A227", "Does not meet definition": "#8795A3"})
        fig.update_layout(height=300, margin=dict(l=0, r=0, t=10, b=0))
        st.plotly_chart(fig, width="stretch")

a, b = st.columns([2, 3])
with a:
    st.subheader("Rule coverage")
    cov = pd.DataFrame(diseases)["verification_status"].value_counts().reset_index()
    cov.columns = ["status", "entries"]
    fig = px.bar(cov, x="entries", y="status", orientation="h", color_discrete_sequence=[NAVY])
    fig.update_layout(height=220, margin=dict(l=0, r=0, t=10, b=0), yaxis_title=None)
    st.plotly_chart(fig, width="stretch")
    st.caption("Only 'tests_passed' pathways are offered for assessment. Others are listed in the library from the MOH inventory.")
with b:
    st.subheader("Recent assessment activity")
    if not df.empty:
        recent = df.head(8)[["assessment_code", "created_at", "disease_name", "result_label"]]
        recent.columns = ["Assessment ID", "Created", "Disease", "Result"]
        st.dataframe(recent, hide_index=True, width="stretch")
