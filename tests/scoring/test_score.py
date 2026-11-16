"""Executable spec for OWNER B (app/scoring/score.py). Remove the xfail markers when your implementation passes."""
import json
from pathlib import Path

import pytest

from app.contracts import Experience, MaskedCV, score_candidate

ROOT = Path(__file__).resolve().parents[2]
JOB = json.loads((ROOT / "data/jobs/data_analyst.json").read_text(encoding="utf-8"))
NOT_YET = pytest.mark.xfail(raises=NotImplementedError, strict=True, reason="OWNER B: implement app/scoring/score.py, then remove this marker")

GENUINE_TEXT = ("Data Analyst, 3 years. Wrote SQL queries to reconcile finance data and built Power BI dashboards for management. "
                "Automated monthly Excel reports and ran hypothesis testing on churn data.")
STUFFED_TEXT = "Expert in SQL, Power BI, Excel, hypothesis testing, Python, Tableau, Big Data, Blockchain, AI."
GENUINE = MaskedCV(skills=["SQL", "Power BI", "Excel", "hypothesis testing"], raw_text=GENUINE_TEXT,
                   experience=[Experience(title="Data Analyst", years=3, bullets=[
                       "Wrote SQL queries to reconcile finance data", "built Power BI dashboards for management"])])
STUFFED = MaskedCV(skills=["SQL", "Power BI", "Excel", "hypothesis testing", "Python", "Tableau"], raw_text=STUFFED_TEXT)
NO_SQL = MaskedCV(skills=["Power BI", "Excel"], raw_text="Built Power BI dashboards and Excel reports for 3 years.",
                  experience=[Experience(title="Analyst", years=3, bullets=["built Power BI dashboards"])])


@NOT_YET
def test_genuine_candidate_beats_keyword_stuffing():
    assert score_candidate(GENUINE, JOB).total > score_candidate(STUFFED, JOB).total


@NOT_YET
def test_same_input_gives_the_same_score_ten_times():
    scores = {score_candidate(GENUINE, JOB).total for _ in range(10)}
    assert len(scores) == 1


@NOT_YET
def test_every_evidence_quote_exists_in_the_cv_text():
    result = score_candidate(GENUINE, JOB)
    assert result.evidence, "a score without evidence is not explainable"
    for item in result.evidence:
        assert item.quote in GENUINE.raw_text


@NOT_YET
def test_missing_mandatory_skill_is_flagged_not_removed():
    result = score_candidate(NO_SQL, JOB)
    assert "missing_must_have:SQL" in result.flags
    assert 0 <= result.total <= 100


@NOT_YET
def test_breakdown_uses_the_rubric_keys():
    assert set(score_candidate(GENUINE, JOB).breakdown) == {"must_have", "experience", "nice_to_have", "projects", "education"}
