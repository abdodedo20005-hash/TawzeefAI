"""Regression floors for the RAG answers (set a little below the measured numbers; the real report is evaluation/run_rag.py)."""
import json
from pathlib import Path

import pytest

from app.contracts import answer_policy
from app.db import SessionLocal
from app.rag.answer import answer_handbook, answer_job_question, rank_jobs

ROOT = Path(__file__).resolve().parents[2]
QA = json.loads((ROOT / "evaluation/data/qa.json").read_text(encoding="utf-8"))


def _rate(flags):
    return sum(flags) / len(flags)


def test_answers_cite_the_right_page_and_contain_the_gold_facts(indexed):
    items = [q for q in QA if q["type"] == "policy" and q["answerable"]]
    answers = [(q, answer_handbook(q["question"])) for q in items]
    assert _rate([a.found for _, a in answers]) >= 0.9
    assert _rate([a.found and a.sources[0].page == q["source_page"] for q, a in answers]) >= 0.9
    assert _rate([a.found and all(f.lower() in a.answer.lower() for f in q["key_facts"]) for q, a in answers]) >= 0.7


def test_unanswerable_questions_say_not_found_instead_of_guessing(indexed):
    items = [q for q in QA if q["type"] == "policy" and not q["answerable"]]
    results = [answer_handbook(q["question"]) for q in items]
    assert _rate([not a.found and a.sources == [] for a in results]) >= 0.75


def test_not_found_message_follows_the_language_of_the_question(indexed):
    assert "contact HR" in answer_handbook("Does the company offer stock options?").answer
    assert "كلّم" in answer_handbook("فيه بدل حضانة؟").answer


def test_similar_roles_are_told_apart(indexed):
    items = [q for q in QA if q["type"] == "job"]
    with SessionLocal() as db:
        ranked = [[j for j, _ in rank_jobs(db, q["question"], k=3)] for q in items]
    assert _rate([r[:1] == [q["expected_job_id"]] for r, q in zip(ranked, items)]) >= 0.6
    assert _rate([q["expected_job_id"] in r for r, q in zip(ranked, items)]) >= 0.9


def test_a_question_about_one_named_job_is_answered_from_that_job_only(indexed):
    answer = answer_policy("What skills are required?", job_id="data_analyst")
    assert answer.found and {s.doc for s in answer.sources} == {"data_analyst.json"}


def test_asking_about_jobs_without_naming_one_names_the_best_match(indexed):
    answer = answer_job_question("Which role needs OpenCV and object detection models such as YOLO?")
    assert answer.found and "Computer Vision" in answer.answer


@pytest.mark.parametrize("question", ["", "؟؟؟", "asdf qwer zxcv"])
def test_nonsense_never_produces_a_made_up_answer(indexed, question):
    assert answer_policy(question).found is False
