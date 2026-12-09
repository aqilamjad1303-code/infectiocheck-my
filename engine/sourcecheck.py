"""Checks that every coded rule's quoted MOH snippet appears on the page it cites."""
import os
import re
import subprocess
import unicodedata
from pathlib import Path

DEFAULT_PDF = "/mnt/user-data/uploads/Case_Definitions_for_Infectious_Diseases_in_Malaysia_4th_Edition_2026.pdf"


def pdf_path():
    here = Path(__file__).resolve().parent.parent / "assets" / "MOH_Case_Definitions_4th_Ed_2026.pdf"
    for cand in (os.environ.get("INFECTIOCHECK_MOH_PDF"), here, DEFAULT_PDF):
        if cand and Path(cand).exists():
            return Path(cand)
    return None


def norm(s: str) -> str:
    """Lower-case, NFKC, and drop ALL whitespace so different PDF text extractors compare equal."""
    return re.sub(r"\s+", "", unicodedata.normalize("NFKC", s)).lower()


_cache = {}


def page_text(pdf: Path, page: int) -> str:
    key = (str(pdf), page)
    if key not in _cache:
        out = None
        if not os.environ.get("INFECTIOCHECK_FORCE_PYPDF"):
            try:   # poppler's pdftotext if installed (not available on most Windows setups)
                out = subprocess.run(["pdftotext", "-layout", "-f", str(page), "-l", str(page), str(pdf), "-"],
                                     capture_output=True, text=True, encoding="utf-8", check=True).stdout
            except (FileNotFoundError, subprocess.CalledProcessError):
                out = None
        if out is None:   # pure-Python fallback
            from pypdf import PdfReader
            out = PdfReader(str(pdf)).pages[page - 1].extract_text() or ""
        _cache[key] = norm(out)
    return _cache[key]


def trace_items(d: dict):
    """Yield (kind, id, source_text, pdf_page) for every coded rule element."""
    for c in d["criteria"]:
        yield "criterion", c["key"], c["source_text"], c["source_pdf_page"]
    for grp in ("classifications", "severity_grades"):
        for x in d.get(grp, []):
            yield grp[:-1] if grp != "classifications" else "classification", x["label"], x["source_text"], x["source_pdf_page"]
    for n in d.get("severity_notes", []):
        yield "severity_note", n["when_label"], n["source_text"], n["source_pdf_page"]
    sv = d.get("surveillance", {})
    if sv:
        yield "surveillance_type", sv["type"], sv["type_source_text"], sv["source_pdf_page"]
        yield "notification", "notify_within", sv["notify_source_text"], sv["source_pdf_page"]
        if sv.get("special_source_text"):
            yield "special_aspect", "special", sv["special_source_text"], sv["special_pdf_page"]
        for note in sv.get("notes", []):
            yield "surveillance_note", note[:40], note.rstrip("."), sv["source_pdf_page"]


def check(d: dict, pdf: Path):
    """Return list of (kind, id, page, found)."""
    res = []
    for kind, ident, snippet, page in trace_items(d):
        res.append((kind, ident, page, norm(snippet) in page_text(pdf, page), snippet))
    return res
