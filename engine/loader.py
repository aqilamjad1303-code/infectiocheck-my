import json
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent.parent / "disease_data"
STATUSES = ("unverified", "coded", "source_checked", "tests_passed")


def _refs(node, out_refs, out_defs):
    if "ref" in node:
        out_refs.add(node["ref"])
    elif "def" in node:
        out_defs.add(node["def"])
    else:
        for a in node["args"]:
            _refs(a, out_refs, out_defs)


def validate(d: dict) -> None:
    keys = [c["key"] for c in d["criteria"]]
    if len(keys) != len(set(keys)):
        raise ValueError("Duplicate criterion keys")
    for c in d["criteria"]:
        for f in ("label", "domain", "source_text", "source_pdf_page"):
            if not c.get(f):
                raise ValueError(f"Criterion {c['key']} missing {f}")
    if d.get("verification_status") not in STATUSES:
        raise ValueError("Invalid verification_status")
    refs, defs = set(), set()
    nodes = [x["rule"] for x in d.get("defs", {}).values()]
    for group in ("classifications", "severity_grades"):
        for x in d.get(group, []):
            nodes.append(x["rule"])
            if not x.get("source_pdf_page"):
                raise ValueError(f"{x['label']} missing source page")
    for n in nodes:
        _refs(n, refs, defs)
    if refs - set(keys):
        raise ValueError(f"Undefined criteria referenced: {sorted(refs - set(keys))}")
    if defs - set(d.get("defs", {})):
        raise ValueError(f"Undefined defs referenced: {sorted(defs - set(d['defs']))}")
    ranks = [x["rank"] for x in d["classifications"]]
    if len(ranks) != len(set(ranks)):
        raise ValueError("Duplicate classification ranks")


def load_disease(name_or_path) -> dict:
    p = Path(name_or_path)
    if not p.exists():
        p = DATA_DIR / (str(name_or_path) + ".json")
    d = json.loads(p.read_text(encoding="utf-8"))
    validate(d)
    return d
