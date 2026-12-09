"""Kleene strong three-valued logic: FALSE < UNKNOWN < TRUE."""
from enum import IntEnum


class Tri(IntEnum):
    FALSE = 0
    UNKNOWN = 1
    TRUE = 2

    def __str__(self):
        return self.name


def and_(values):
    vals = list(values)
    return Tri(min(vals)) if vals else Tri.TRUE


def or_(values):
    vals = list(values)
    return Tri(max(vals)) if vals else Tri.FALSE


def not_(v):
    return Tri(2 - int(v))


def at_least(n, values):
    """TRUE if >= n TRUE; FALSE if n can no longer be reached; else UNKNOWN."""
    vals = list(values)
    t = sum(v == Tri.TRUE for v in vals)
    u = sum(v == Tri.UNKNOWN for v in vals)
    if t >= n:
        return Tri.TRUE
    if t + u < n:
        return Tri.FALSE
    return Tri.UNKNOWN


def implies(cond, then):
    """Conditional requirement: binding only when cond is TRUE."""
    return or_([not_(cond), then])
