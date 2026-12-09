import pytest
from engine.loader import load_disease
from engine.sourcecheck import pdf_path, check, page_text, norm, trace_items

D = load_disease("dengue_fever")
PDF = pdf_path()
needs_pdf = pytest.mark.skipif(PDF is None, reason="MOH PDF not found; set INFECTIOCHECK_MOH_PDF")


def test_every_rule_element_has_a_page_inside_the_disease_range():
    lo, hi = D["source_pdf_pages"]
    for kind, ident, snippet, page in trace_items(D):
        assert snippet and lo <= page <= hi, (kind, ident)


def test_printed_page_offset_is_14():
    for c in D["criteria"]:
        assert c["printed_page"] == c["source_pdf_page"] - 14


@needs_pdf
def test_every_quoted_snippet_appears_on_its_cited_pdf_page():
    bad = [(k, i, p, s) for k, i, p, ok, s in check(D, PDF) if not ok]
    assert not bad, bad


@needs_pdf
def test_icd_codes_and_title_match_source():
    txt = page_text(PDF, D["source_pdf_pages"][0])
    assert norm("ICD-11: " + D["icd11"]) in txt
    assert norm("dengue fever") in txt


@needs_pdf
def test_notification_deadline_and_act342_present():
    p41 = page_text(PDF, 41)
    assert norm("within 24 hours of diagnosis") in p41 and norm("act 342") in p41


def test_all_python_files_read_and_write_text_with_explicit_utf8():
    """Windows defaults to cp1252; unspecified encodings break on non-ASCII MOH text."""
    import re
    from pathlib import Path
    root = Path(__file__).resolve().parent.parent
    bad = []
    for f in root.rglob("*.py"):
        if ".venv" in f.parts or f.name == "InfectioCheck_Installer.py":
            continue
        for i, line in enumerate(f.read_text(encoding="utf-8").splitlines(), 1):
            if re.search(r"\.read_text\(\)|\.write_text\([^,()]*(\([^)]*\))?[^,()]*\)", line) and "encoding" not in line:
                bad.append(f"{f.name}:{i}")
    assert not bad, bad
