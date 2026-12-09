import itertools
import pytest
from engine.tri import Tri, and_, or_, not_, at_least, implies
from engine.rules import normalize_answer, Evaluator, missing_leaves

T, F, U = Tri.TRUE, Tri.FALSE, Tri.UNKNOWN


def test_and_or_not_truth_tables():
    assert and_([T, T]) == T and and_([T, U]) == U and and_([U, F]) == F
    assert or_([F, F]) == F and or_([F, U]) == U and or_([U, T]) == T
    assert not_(T) == F and not_(F) == T and not_(U) == U


def test_de_morgan_holds_for_all_combinations():
    for a, b in itertools.product([T, F, U], repeat=2):
        assert not_(and_([a, b])) == or_([not_(a), not_(b)])


def test_at_least_minimum_qualifying_count():
    assert at_least(2, [T, T, F]) == T
    assert at_least(2, [T, F, F]) == F
    assert at_least(2, [T, U, F]) == U          # could still reach 2
    assert at_least(2, [F, F, U]) == F          # cannot reach 2
    assert at_least(2, [U, U, U]) == U


def test_conditional_requirement_only_binds_when_condition_true():
    assert implies(F, F) == T
    assert implies(T, F) == F
    assert implies(U, F) == U
    assert implies(T, T) == T


def test_answer_normalisation_and_contradiction():
    assert normalize_answer("positive") == (T, False)
    assert normalize_answer("pending") == (U, False)
    assert normalize_answer(None) == (U, False)
    assert normalize_answer(["positive", "negative"]) == (U, True)
    assert normalize_answer(["positive", "pending"]) == (T, False)
    with pytest.raises(ValueError):
        normalize_answer("maybe")


MINI = {"criteria": [{"key": k, "label": k, "domain": "clinical", "source_text": "x", "source_pdf_page": 1}
                     for k in "abc"], "defs": {}}


def test_nested_rule_and_missing_leaves_only_where_they_matter():
    ev = Evaluator(MINI, {"a": "no"})
    tr = ev.eval({"op": "AND", "args": [{"ref": "a"}, {"ref": "b"}]})
    assert tr.value == F and missing_leaves(tr) == []      # b is irrelevant: result already FALSE
    ev = Evaluator(MINI, {"a": "yes"})
    tr = ev.eval({"op": "AND", "args": [{"ref": "a"}, {"op": "OR", "args": [{"ref": "b"}, {"ref": "c"}]}]})
    assert tr.value == U and missing_leaves(tr) == ["b", "c"]


def test_undefined_answer_key_is_rejected():
    with pytest.raises(ValueError):
        Evaluator(MINI, {"zzz": "yes"})
