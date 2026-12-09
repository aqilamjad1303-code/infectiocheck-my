"""Backend service: patient validation, assessment processing and serialisation."""
from datetime import date

from .classifier import classify
from .rules import TraceNode
from .tri import Tri


def trace_to_dict(n: TraceNode) -> dict:
    return {"kind": n.kind, "value": Tri(n.value).name, "label": n.label, "key": n.key, "n": n.n,
            "children": [trace_to_dict(c) for c in n.children]}


def result_to_dict(r) -> dict:
    cat = lambda c: {"label": c.label, "rank": c.rank, "value": Tri(c.value).name, "source_text": c.source_text,
                     "source_pdf_page": c.source_pdf_page, "trace": trace_to_dict(c.trace)}
    return {"disease": r.disease, "entry_no": r.entry_no, "rule_version": r.rule_version,
            "verification_status": r.verification_status, "classification": r.classification, "status": r.status,
            "categories": [cat(c) for c in r.categories], "severity": r.severity, "severity_status": r.severity_status,
            "severity_grades": [cat(c) for c in r.severity_grades], "severity_notes": r.severity_notes,
            "pending_higher": r.pending_higher, "missing_info": r.missing_info, "criteria_by_domain": r.criteria_by_domain,
            "warnings": r.warnings, "conflicts": r.conflicts, "not_defined": r.not_defined,
            "interpretation_notes": r.interpretation_notes, "surveillance": r.surveillance,
            "references": r.references, "sources": r.sources, "disclaimer": r.disclaimer}


def format_address(p: dict) -> str:
    """One-line address from a stored patient record. Old records without address fields return ''."""
    place = " ".join(x for x in (str(p.get("postcode") or "").strip(), str(p.get("city") or "").strip()) if x)
    state = p.get("state")
    parts = [str(p.get("address") or "").strip(), place, "" if state in (None, "", "Not stated") else state]
    return ", ".join(x for x in parts if x)


def validate_patient(p: dict) -> list:
    errs = []
    postcode = str(p.get("postcode") or "").strip()
    if postcode and not (postcode.isdigit() and len(postcode) == 5):
        errs.append("Postcode must be 5 digits (e.g. 43000), or leave it blank.")
    if not str(p.get("patient_id", "")).strip():
        errs.append("Patient identifier (use a synthetic ID) is required.")
    age = p.get("age")
    if age is None or not (0 <= age <= 120):
        errs.append("Age must be between 0 and 120 years.")
    today = date.today()
    onset, adate = p.get("onset_date"), p.get("assessment_date")
    if adate and date.fromisoformat(adate) > today:
        errs.append("Assessment date cannot be in the future.")
    if onset:
        if date.fromisoformat(onset) > today:
            errs.append("Onset date cannot be in the future.")
        if adate and date.fromisoformat(onset) > date.fromisoformat(adate):
            errs.append("Onset date cannot be after the assessment date.")
    return errs


def run_assessment(disease: dict, answers: dict) -> dict:
    return result_to_dict(classify(disease, answers))
