"""Disease-specific classification using only the categories defined in the disease JSON."""
from dataclasses import dataclass, field
from typing import Dict, List, Optional

from .rules import Evaluator, TraceNode, missing_leaves, true_leaves
from .tri import Tri

DISCLAIMER = (
    "Prototype clinical decision-support and surveillance case-classification tool using synthetic data. "
    "It is not a diagnosis, not treatment advice and not an official notification to MOH. "
    "Output must be reviewed by a qualified healthcare professional."
)


@dataclass
class CategoryResult:
    label: str
    rank: int
    value: Tri
    trace: TraceNode
    source_text: str = ""
    source_pdf_page: Optional[int] = None


@dataclass
class AssessmentResult:
    disease: str
    entry_no: int
    rule_version: int
    verification_status: str
    classification: str
    status: str                                  # CLASSIFIED | INSUFFICIENT_INFORMATION | NOT_MET
    categories: List[CategoryResult]
    severity: Optional[str]
    severity_status: str
    severity_grades: List[CategoryResult]
    severity_notes: List[str]
    pending_higher: List[str]
    missing_info: List[Dict]
    criteria_by_domain: Dict[str, Dict[str, List[Dict]]]
    warnings: List[str]
    conflicts: List[str]
    not_defined: List[str]
    interpretation_notes: List[str]
    surveillance: Dict
    references: List[str]
    sources: List[Dict]
    disclaimer: str = DISCLAIMER


def _pick(cats: List[CategoryResult]):
    met = [c for c in cats if c.value == Tri.TRUE]
    return max(met, key=lambda c: c.rank) if met else None


def classify(disease: dict, answers: dict) -> AssessmentResult:
    ev = Evaluator(disease, answers)
    meta = ev.criteria

    def build(group):
        out = []
        for c in disease.get(group, []):
            out.append(CategoryResult(c["label"], c["rank"], (t := ev.eval(c["rule"])).value, t,
                                      c.get("source_text", ""), c.get("source_pdf_page")))
        return sorted(out, key=lambda c: c.rank)

    cats = build("classifications")
    grades = build("severity_grades")
    hier = disease.get("hierarchical", False)
    warnings = []

    met = [c for c in cats if c.value == Tri.TRUE]
    top = _pick(cats)
    pending, relevant_missing_from = [], []
    if met:
        if hier:
            classification = top.label
            pending = [c.label for c in cats if c.rank > top.rank and c.value == Tri.UNKNOWN]
            relevant_missing_from = [c for c in cats if c.rank > top.rank and c.value == Tri.UNKNOWN]
        else:
            classification = " / ".join(c.label for c in met)
            relevant_missing_from = [c for c in cats if c.value == Tri.UNKNOWN]
        status = "CLASSIFIED"
    elif any(c.value == Tri.UNKNOWN for c in cats):
        classification, status = "Cannot be determined on current information", "INSUFFICIENT_INFORMATION"
        relevant_missing_from = [c for c in cats if c.value == Tri.UNKNOWN]
    else:
        classification, status = "Does not meet any MOH case definition category defined for this disease", "NOT_MET"

    missing_keys = []
    for c in relevant_missing_from:
        for k in missing_leaves(c.trace):
            if k not in missing_keys:
                missing_keys.append(k)
    missing = [{"key": k, "label": meta[k]["label"], "domain": meta[k]["domain"],
                "source_pdf_page": meta[k]["source_pdf_page"]} for k in missing_keys]

    # Contradictions are never resolved silently.
    for k in ev.conflicts:
        warnings.append(f"Contradictory results recorded for '{meta[k]['label']}'; treated as UNKNOWN pending clarification.")

    # Qualified criteria (e.g. MOH 'highly suggestive') carrying a classification on their own.
    if top:
        support = [k for k in true_leaves(top.trace) if meta[k]["domain"] == "laboratory" and meta[k]["key"].startswith("lab_")]
        if support and all(meta[k].get("qualifier") == "highly_suggestive" for k in support):
            warnings.append("Laboratory support rests only on a criterion MOH labels 'highly suggestive': "
                            + "; ".join(meta[k]["label"] for k in support) + ". Review before relying on it.")

    sev = _pick(grades)
    if sev:
        severity, sev_status = sev.label, "GRADED"
    elif any(g.value == Tri.UNKNOWN for g in grades) and status != "NOT_MET":
        severity, sev_status = None, "UNDETERMINED"
    else:
        severity, sev_status = None, "NOT_GRADED"
    notes = [n["text"] for n in disease.get("severity_notes", []) if sev and n["when_label"] == sev.label]

    by_domain: Dict[str, Dict[str, List[Dict]]] = {}
    for k, c in meta.items():
        v = ev.resolved.get(k, Tri.UNKNOWN)
        by_domain.setdefault(c["domain"], {"TRUE": [], "FALSE": [], "UNKNOWN": []})[v.name].append(
            {"key": k, "label": c["label"], "source_pdf_page": c["source_pdf_page"], "source_text": c["source_text"]})

    sv = disease.get("surveillance", {})
    return AssessmentResult(
        disease=disease["name"], entry_no=disease["entry_no"], rule_version=disease["rule_version"],
        verification_status=disease["verification_status"], classification=classification, status=status,
        categories=cats, severity=severity, severity_status=sev_status, severity_grades=grades,
        severity_notes=notes, pending_higher=pending, missing_info=missing, criteria_by_domain=by_domain,
        warnings=warnings, conflicts=list(ev.conflicts),
        not_defined=disease.get("classifications_not_defined", []),
        interpretation_notes=disease.get("interpretation_notes", []), surveillance=sv,
        references=disease.get("references", []),
        sources=[{"what": c.label, "pdf_page": c.source_pdf_page, "text": c.source_text} for c in cats],
    )
