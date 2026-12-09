"""Shared Streamlit helpers: theme, connection, result rendering."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import streamlit as st

from database.db import SURV_LABEL, connect, init_db

BANNER = ("Prototype for demonstration with <b>synthetic data only</b>. Clinical decision support and surveillance "
          "classification - not a diagnosis and <b>not an official MOH notification</b>. Review by a qualified healthcare "
          "professional is required.")
ICON = {"TRUE": "✅", "FALSE": "❌", "UNKNOWN": "❔"}
STATE_TEXT = {"TRUE": "Met / present", "FALSE": "Not met / absent", "UNKNOWN": "Unknown / pending"}


@st.cache_resource
def get_conn():
    return init_db(connect())


def setup(title, icon="🩺"):
    st.set_page_config(page_title=f"{title} | InfectioCheck MY", page_icon=icon, layout="wide")
    st.markdown(f"<style>{(ROOT / 'assets' / 'style.css').read_text(encoding='utf-8')}</style>", unsafe_allow_html=True)
    st.logo(str(ROOT / "assets" / "logo.png"), size="large", icon_image=str(ROOT / "assets" / "logo_icon.png"))
    with st.sidebar:
        st.caption("Malaysian Infectious Disease Case Classification System\n\nSource: MOH Malaysia, Case Definitions for Infectious Diseases, 4th Ed. 2026")
    st.markdown(f"<div class='ic-banner'>{BANNER}</div>", unsafe_allow_html=True)
    return get_conn()


def badge(text, status="CLASSIFIED"):
    t = text.lower()
    cls = ("ic-confirmed" if t.startswith("confirmed") else "ic-suspected" if t.startswith("suspected") else
           "ic-probable" if t.startswith("probable") else "ic-undetermined" if t.startswith("cannot") else
           "ic-notmet" if t.startswith("does not") else "ic-other")
    return f"<span class='ic-badge {cls}'>{text}</span>"


def trace_md(n, depth=0):
    ind = "  " * depth
    ic = ICON[n["value"]]
    ops = {"AND": "ALL of", "OR": "ANY of", "NOT": "NOT", "IF": "IF ... THEN"}
    if n["kind"] == "ref":
        return f"{ind}- {ic} {n['label']}\n"
    if n["kind"] == "def":
        child = n["children"][0]
        if child["kind"] == "ref":
            return f"{ind}- {ic} **{n['label']}**\n" + trace_md(child, depth + 1)
        op = f"AT LEAST {child['n']} of" if child["kind"] == "AT_LEAST" else ops[child["kind"]]
        return f"{ind}- {ic} **{n['label']}** ({op}):\n" + "".join(trace_md(c, depth + 1) for c in child["children"])
    op = f"AT LEAST {n['n']} of" if n["kind"] == "AT_LEAST" else ops[n["kind"]]
    return f"{ind}- {ic} ({op}):\n" + "".join(trace_md(c, depth + 1) for c in n["children"])


def render_result(rec):
    r = rec["result"]
    st.markdown(f"##### Assessment {rec['assessment_code']} - {r['disease']}")
    st.markdown(badge(r["classification"], r["status"]), unsafe_allow_html=True)
    st.caption(f"Rule set v{r['rule_version']} - verification: {r['verification_status']} - {rec['created_at']}")
    if r["status"] == "INSUFFICIENT_INFORMATION":
        st.warning("No category can be assigned yet. Complete the missing information listed below.")
    elif r["status"] == "NOT_MET":
        st.info("The recorded findings do not meet any MOH category defined for this disease.")
    if r["pending_higher"]:
        st.info("Higher category possible once information is available: **" + ", ".join(r["pending_higher"]) + "**")
    if r["severity"]:
        st.markdown(f"**Clinical severity grade (MOH 1.2):** {r['severity']}")
    elif r["severity_status"] == "UNDETERMINED":
        st.markdown("**Clinical severity grade (MOH 1.2):** undetermined - warning-sign or severity criteria not fully assessed")
    for n in r["severity_notes"]:
        st.warning(n)
    for w in r["warnings"]:
        st.warning(w)
    if r["not_defined"]:
        st.caption("MOH defines no " + " or ".join(r["not_defined"]) + " category for this disease, so none is generated.")

    t1, t2, t3, t4, t5 = st.tabs(["Criteria evaluation", "Why this result", "Missing information", "Surveillance & notification", "Sources"])
    with t1:
        for dom, title in (("clinical", "Clinical"), ("laboratory", "Laboratory"), ("epidemiological", "Epidemiological")):
            d = r["criteria_by_domain"].get(dom)
            st.markdown(f"**{title} criteria**")
            if not d:
                st.caption("None defined by MOH for classification of this disease.")
                continue
            c1, c2, c3 = st.columns(3)
            for col, state, head in ((c1, "TRUE", "Matched"), (c2, "FALSE", "Not matched"), (c3, "UNKNOWN", "Unknown / pending")):
                with col:
                    st.markdown(f"{ICON[state]} *{head} ({len(d[state])})*")
                    for c in d[state]:
                        st.markdown(f"<span class='ic-small'>{c['label']} <i>(p.{c['source_pdf_page']})</i></span>", unsafe_allow_html=True)
            if dom == "epidemiological":
                st.caption("Epidemiological items here are recorded as context; the MOH text defines no epidemiological criterion for this classification.")
    with t2:
        for c in r["categories"]:
            with st.expander(f"{ICON[c['value']]} {c['label']}: {STATE_TEXT[c['value']]}", expanded=c["value"] == "TRUE"):
                st.caption(f"MOH rule (p.{c['source_pdf_page']}): \"{c['source_text']}\"")
                st.markdown(trace_md(c["trace"]))
        if r["severity_grades"]:
            st.markdown("**Severity grading (MOH Section 1.2)**")
            for c in r["severity_grades"]:
                with st.expander(f"{ICON[c['value']]} {c['label']}: {STATE_TEXT[c['value']]}"):
                    st.markdown(trace_md(c["trace"]))
        st.markdown("**Interpretation notes**")
        for n in r["interpretation_notes"]:
            st.markdown(f"- {n}")
    with t3:
        if r["missing_info"]:
            st.markdown("Providing these items could change or finalise the result:")
            for m in r["missing_info"]:
                st.markdown(f"- {m['label']} *({m['domain']}, MOH p.{m['source_pdf_page']})*")
        else:
            st.success("No missing information affects this result.")
    with t4:
        sv = r["surveillance"]
        st.markdown(f"**Type:** {sv.get('type_text', SURV_LABEL.get(sv.get('type'), ''))}")
        st.markdown(f"**Notification timing (MOH text):** {sv.get('notify_within', 'Not stated')}")
        for n in sv.get("notes", []):
            st.markdown(f"- {n}")
        for n in sv.get("special_aspects", []):
            st.markdown(f"- Special aspect: {n}")
        st.caption("This tool has not notified anyone. Official notification is made by the clinician through MOH channels. "
                   "Mandatory notification (Act 342) differs from administrative or laboratory-based surveillance.")
    with t5:
        for s in r["sources"]:
            st.markdown(f"- **{s['what']}** - PDF p.{s['pdf_page']} (printed p.{s['pdf_page'] - 14}): \"{s['text']}\"")
        for ref in r["references"]:
            st.markdown(f"- {ref}")
        st.caption(r["disclaimer"])
