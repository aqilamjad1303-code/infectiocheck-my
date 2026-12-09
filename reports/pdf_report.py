"""ReportLab PDF assessment report built from a stored assessment record."""
from io import BytesIO
from xml.sax.saxutils import escape

from engine.service import format_address
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle, KeepTogether

NAVY, TEAL, GREY = colors.HexColor("#0B2545"), colors.HexColor("#0E9AA7"), colors.HexColor("#F2F5F8")
STATE = {"TRUE": "Met / present", "FALSE": "Not met / absent", "UNKNOWN": "Unknown / pending"}


def _styles():
    ss = getSampleStyleSheet()
    return {
        "title": ParagraphStyle("t", parent=ss["Title"], textColor=NAVY, fontSize=18, alignment=0, spaceAfter=2),
        "h": ParagraphStyle("h", parent=ss["Heading2"], textColor=NAVY, fontSize=12, spaceBefore=10, spaceAfter=4),
        "b": ParagraphStyle("b", parent=ss["BodyText"], fontSize=9, leading=12),
        "s": ParagraphStyle("s", parent=ss["BodyText"], fontSize=8, leading=10, textColor=colors.HexColor("#444444")),
        "box": ParagraphStyle("box", parent=ss["BodyText"], fontSize=9, leading=12, textColor=colors.HexColor("#7A1F1F")),
    }


def _p(t, st):
    return Paragraph(escape(str(t)), st)


def _table(rows, widths, header=True, extra=None):
    t = Table(rows, colWidths=widths, repeatRows=1 if header else 0)
    style = [("FONTSIZE", (0, 0), (-1, -1), 8), ("VALIGN", (0, 0), (-1, -1), "TOP"),
             ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#C9D3DC")),
             ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, GREY])]
    if header:
        style += [("BACKGROUND", (0, 0), (-1, 0), NAVY), ("TEXTCOLOR", (0, 0), (-1, 0), colors.white)]
    t.setStyle(TableStyle(style + (extra or [])))
    return t


def build_pdf(rec: dict) -> bytes:
    st = _styles()
    r, pt = rec["result"], rec["patient"]
    buf = BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=16 * mm, rightMargin=16 * mm, topMargin=16 * mm, bottomMargin=16 * mm,
                            title=f"InfectioCheck MY {rec['assessment_code']}", author="InfectioCheck MY prototype")
    W = A4[0] - 32 * mm
    el = [_p("InfectioCheck MY - Case Assessment Report", st["title"]),
          _p("Malaysian Infectious Disease Case Classification System (prototype)", st["s"]), Spacer(1, 4)]
    el.append(Table([[_p("PROTOTYPE - SYNTHETIC DATA. Clinical decision support and surveillance classification only. "
                         "Not a diagnosis, not treatment advice and NOT an official notification to MOH. "
                         "Qualified healthcare professionals must review this output.", st["box"])]],
                    colWidths=[W], style=[("BOX", (0, 0), (-1, -1), 0.8, colors.HexColor("#B94A48")),
                                          ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#FBEDED"))]))
    el.append(_p("1. Assessment", st["h"]))
    el.append(_table([
        ["Assessment ID", rec["assessment_code"], "Created", rec["created_at"]],
        ["Disease", f"{r['disease']} (MOH entry {r['entry_no']})", "Rule version", f"{r['rule_version']} ({r['verification_status']})"],
        ["Patient ID", pt.get("patient_id", ""), "Age / Sex", f"{pt.get('age', '')} / {pt.get('sex', '')}"],
        ["Onset date", pt.get("onset_date") or "Unknown", "Assessment date", pt.get("assessment_date", "")],
        ["Address", _p(format_address(pt) or "Not stated", st["b"]), "", ""],
    ], [28 * mm, 60 * mm, 28 * mm, W - 116 * mm], header=False, extra=[("SPAN", (1, 4), (3, 4))]))
    el.append(_p("2. Case classification", st["h"]))
    el.append(_p(f"Suggested classification: {r['classification']}", st["b"]))
    if r["severity"] or r["severity_status"] == "UNDETERMINED":
        el.append(_p(f"Clinical severity grade (MOH Section 1.2, separate from classification): {r['severity'] or 'Undetermined - not enough information'}", st["b"]))
    if r["pending_higher"]:
        el.append(_p("Higher category pending further information: " + ", ".join(r["pending_higher"]), st["b"]))
    if r["not_defined"]:
        el.append(_p("Categories not defined by MOH for this disease: " + ", ".join(r["not_defined"]), st["s"]))
    el.append(_p("3. Explanation", st["h"]))
    rows = [["Category", "Result", "MOH rule (quoted)", "PDF p."]]
    for c in r["categories"]:
        rows.append([_p(c["label"], st["b"]), _p(STATE[c["value"]], st["b"]), _p(c["source_text"], st["s"]), str(c["source_pdf_page"])])
    el.append(_table(rows, [24 * mm, 30 * mm, W - 68 * mm, 14 * mm]))
    for w in r["warnings"]:
        el.append(_p("Warning: " + w, st["b"]))
    for sec, dom in (("4. Clinical findings", "clinical"), ("5. Laboratory findings", "laboratory"), ("6. Epidemiological findings", "epidemiological")):
        el.append(_p(sec, st["h"]))
        d = r["criteria_by_domain"].get(dom)
        if not d:
            el.append(_p("No criteria of this type recorded for this disease.", st["s"]))
            continue
        rows = [["Criterion", "Status", "PDF p."]]
        for state in ("TRUE", "FALSE", "UNKNOWN"):
            for c in d[state]:
                rows.append([_p(c["label"], st["s"]), STATE[state], str(c["source_pdf_page"])])
        el.append(_table(rows, [W - 56 * mm, 40 * mm, 16 * mm]))
    el.append(_p("7. Missing information", st["h"]))
    if r["missing_info"]:
        for m in r["missing_info"]:
            el.append(_p(f"- {m['label']} ({m['domain']}, MOH p.{m['source_pdf_page']})", st["s"]))
    else:
        el.append(_p("No missing information affecting this result.", st["b"]))
    sv = r["surveillance"]
    el.append(_p("8. Surveillance and notification guidance (per MOH text)", st["h"]))
    for line in [sv.get("type_text", sv.get("type", "")), sv.get("notify_within", "")] + sv.get("notes", []) + sv.get("special_aspects", []) + r["severity_notes"]:
        if line:
            el.append(_p("- " + line, st["b"]))
    el.append(_p("This tool does not submit any notification. Notification is made by the responsible clinician through official MOH channels.", st["s"]))
    el.append(_p("9. Interpretation notes", st["h"]))
    for n in r["interpretation_notes"]:
        el.append(_p("- " + n, st["s"]))
    el.append(_p("10. Source references", st["h"]))
    el.append(_p("Ministry of Health Malaysia. Case Definitions for Infectious Diseases in Malaysia, 4th Edition 2026. "
                 f"Disease section: PDF pages {rec.get('pdf_page_start', '')}-{rec.get('pdf_page_end', '')}.", st["b"]))
    for ref in r["references"]:
        el.append(_p("- " + ref, st["s"]))
    el.append(_p("Disclaimer", st["h"]))
    el.append(_p(r["disclaimer"] + " Real-world use would require clinical validation, a security assessment and applicable regulatory approval.", st["s"]))
    doc.build(el)
    return buf.getvalue()
