"""Rule evaluation with full explanation trace.

Rule node forms (JSON):
  {"ref": "<criterion_key>"}                      leaf bound to a user answer
  {"def": "<name>"}                               reference to a named sub-rule
  {"op": "AND"|"OR", "args": [...]}
  {"op": "NOT", "args": [x]}
  {"op": "AT_LEAST", "n": 2, "args": [...]}
  {"op": "IF", "args": [condition, requirement]}  requirement binds only if condition TRUE
"""
from dataclasses import dataclass, field
from typing import List, Optional

from .tri import Tri, and_, or_, not_, at_least, implies

_TRUE = {"TRUE", "YES", "Y", "POSITIVE", "PRESENT", "1"}
_FALSE = {"FALSE", "NO", "N", "NEGATIVE", "ABSENT", "0"}
_UNKNOWN = {"UNKNOWN", "PENDING", "NOT_DONE", "NOT DONE", "MISSING", "", "NONE"}


def normalize_one(raw) -> Tri:
    if isinstance(raw, Tri):
        return raw
    if raw is None:
        return Tri.UNKNOWN
    if isinstance(raw, bool):
        return Tri.TRUE if raw else Tri.FALSE
    s = str(raw).strip().upper()
    if s in _TRUE:
        return Tri.TRUE
    if s in _FALSE:
        return Tri.FALSE
    if s in _UNKNOWN:
        return Tri.UNKNOWN
    raise ValueError(f"Unrecognised answer value: {raw!r}")


def normalize_answer(raw):
    """Return (Tri, conflict). A list of values models repeat results for one criterion;
    TRUE and FALSE together is a contradiction and resolves to UNKNOWN (never silently)."""
    if isinstance(raw, (list, tuple, set)):
        vals = {normalize_one(v) for v in raw}
        if Tri.TRUE in vals and Tri.FALSE in vals:
            return Tri.UNKNOWN, True
        if Tri.TRUE in vals:
            return Tri.TRUE, False
        if Tri.FALSE in vals:
            return Tri.FALSE, False
        return Tri.UNKNOWN, False
    return normalize_one(raw), False


@dataclass
class TraceNode:
    kind: str                    # ref | def | AND | OR | NOT | AT_LEAST | IF
    value: Tri
    label: str = ""
    key: Optional[str] = None
    n: Optional[int] = None
    children: List["TraceNode"] = field(default_factory=list)

    def walk(self):
        yield self
        for c in self.children:
            yield from c.walk()


class Evaluator:
    def __init__(self, disease: dict, answers: dict):
        self.disease = disease
        self.criteria = {c["key"]: c for c in disease["criteria"]}
        self.defs = disease.get("defs", {})
        unknown_keys = set(answers) - set(self.criteria)
        if unknown_keys:
            raise ValueError(f"Answers for undefined criteria: {sorted(unknown_keys)}")
        self.resolved = {}
        self.conflicts = []
        for k, raw in answers.items():
            v, conflict = normalize_answer(raw)
            self.resolved[k] = v
            if conflict:
                self.conflicts.append(k)
        self._def_cache = {}
        self._stack = []

    def eval(self, node: dict) -> TraceNode:
        if "ref" in node:
            key = node["ref"]
            meta = self.criteria[key]
            return TraceNode("ref", self.resolved.get(key, Tri.UNKNOWN), meta["label"], key=key)
        if "def" in node:
            name = node["def"]
            if name in self._stack:
                raise ValueError(f"Cyclic definition: {name}")
            if name not in self._def_cache:
                self._stack.append(name)
                d = self.defs[name]
                child = self.eval(d["rule"])
                self._stack.pop()
                self._def_cache[name] = TraceNode("def", child.value, d.get("label", name), key=name, children=[child])
            return self._def_cache[name]
        op = node["op"].upper()
        kids = [self.eval(a) for a in node["args"]]
        vals = [k.value for k in kids]
        if op == "AND":
            v = and_(vals)
        elif op == "OR":
            v = or_(vals)
        elif op == "NOT":
            v = not_(vals[0])
        elif op == "AT_LEAST":
            v = at_least(node["n"], vals)
        elif op == "IF":
            v = implies(vals[0], vals[1])
        else:
            raise ValueError(f"Unknown operator {op}")
        return TraceNode(op, v, node.get("label", ""), n=node.get("n"), children=kids)


def missing_leaves(trace: TraceNode) -> List[str]:
    """Unknown criteria that still matter: only descend into nodes whose value is UNKNOWN."""
    out = []

    def rec(n):
        if n.value != Tri.UNKNOWN:
            return
        if n.kind == "ref":
            if n.key not in out:
                out.append(n.key)
            return
        for c in n.children:
            rec(c)

    rec(trace)
    return out


def true_leaves(trace: TraceNode) -> List[str]:
    out = []

    def rec(n):
        if n.value != Tri.TRUE:
            return
        if n.kind == "ref":
            if n.key not in out:
                out.append(n.key)
            return
        for c in n.children:
            rec(c)

    rec(trace)
    return out
