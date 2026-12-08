"""Executable spec for OWNER B (app/scoring/score.py). Remove the xfail markers when your implementation passes."""
import json
from pathlib import Path

import pytest

from app.contracts import Experience, MaskedCV, score_candidate

ROOT = Path(__file__).resolve().parents[2]
JOB = json.loads((ROOT / "data/jobs/data_analyst.json").read_text(encoding="utf-8"))
GENUINE_TEXT = ("Data Analyst, 3 years. Wrote SQL queries to reconcile finance data and built Power BI dashboards for management. "
                "Automated monthly Excel reports and ran hypothesis testing on churn data.")
STUFFED_TEXT = "Expert in SQL, Power BI, Excel, hypothesis testing, Python, Tableau, Big Data, Blockchain, AI."
GENUINE = MaskedCV(skills=["SQL", "Power BI", "Excel", "hypothesis testing"], raw_text=GENUINE_TEXT,
                   experience=[Experience(title="Data Analyst", years=3, bullets=[
                       "Wrote SQL queries to reconcile finance data", "built Power BI dashboards for management"])])
STUFFED = MaskedCV(skills=["SQL", "Power BI", "Excel", "hypothesis testing", "Python", "Tableau"], raw_text=STUFFED_TEXT)
NO_SQL = MaskedCV(skills=["Power BI", "Excel"], raw_text="Built Power BI dashboards and Excel reports for 3 years.",
                  experience=[Experience(title="Analyst", years=3, bullets=["built Power BI dashboards"])])


def test_genuine_candidate_beats_keyword_stuffing():
    assert score_candidate(GENUINE, JOB).total > score_candidate(STUFFED, JOB).total


def test_same_input_gives_the_same_score_ten_times():
    scores = {score_candidate(GENUINE, JOB).total for _ in range(10)}
    assert len(scores) == 1


def test_every_evidence_quote_exists_in_the_cv_text():
    result = score_candidate(GENUINE, JOB)
    assert result.evidence, "a score without evidence is not explainable"
    for item in result.evidence:
        assert item.quote in GENUINE.raw_text


def test_missing_mandatory_skill_is_flagged_not_removed():
    result = score_candidate(NO_SQL, JOB)
    assert "missing_must_have:SQL" in result.flags
    assert 0 <= result.total <= 100


def test_breakdown_uses_the_rubric_keys():
    assert set(score_candidate(GENUINE, JOB).breakdown) == {"must_have", "experience", "nice_to_have", "projects", "education"}


def test_work_evidence_earns_more_than_the_same_skill_in_a_course_project():
    """v4 note: encodes the new project_credit rule (0.75). The two CVs differ only in where the SQL line sits, so
    under v3 they scored the same: coursework counted exactly like work."""
    job = {"job_id": "data_analyst", "title": "Data Analyst", "min_years": 1,
           "must_have": [{"skill": "SQL", "aliases": [], "mandatory": True}], "nice_to_have": [],
           "education": {"fields": []}}
    at_work = MaskedCV(
        skills=[], raw_text="Data Analyst, 2 years. Built the weekly report. Wrote SQL queries every morning. Course project: built a booking form.",
        experience=[Experience(title="Data Analyst", years=2,
                               bullets=["Built the weekly report.", "Wrote SQL queries every morning."])],
        projects=["Course project: built a booking form."])
    in_project = MaskedCV(
        skills=[], raw_text="Data Analyst, 2 years. Built the weekly report. Course project: wrote SQL queries.",
        experience=[Experience(title="Data Analyst", years=2, bullets=["Built the weekly report."])],
        projects=["Course project: wrote SQL queries."])
    assert score_candidate(at_work, job).total > score_candidate(in_project, job).total


def test_a_role_title_sharing_a_word_with_the_posting_counts_as_relevant_experience():
    """v4 note: encodes title_word_matching. Under v3 the whole posting title had to appear in the CV, so a
    'Backend Developer' role never counted towards a 'Senior .NET Backend Developer' posting."""
    job = {"job_id": "backend_developer", "title": "Senior .NET Backend Developer", "min_years": 2,
           "must_have": [], "nice_to_have": [], "education": {"fields": []}}
    cv = MaskedCV(skills=[], raw_text="Backend Developer, 2020-2023. Kept the nightly batch running.",
                  experience=[Experience(title="Backend Developer", years=3,
                                         bullets=["Kept the nightly batch running."])])
    assert score_candidate(cv, job).breakdown["experience"] > 0
