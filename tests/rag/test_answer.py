"""Executable spec for OWNER C (app/rag/answer.py)."""
import pytest

from app.contracts import answer_policy

NOT_YET = pytest.mark.xfail(raises=NotImplementedError, strict=True, reason="OWNER C: implement app/rag/answer.py, then remove this marker")


@NOT_YET
def test_empty_index_never_invents_an_answer(db):
    answer = answer_policy("How many days of annual leave do I get?")
    assert answer.found is False and answer.sources == []
