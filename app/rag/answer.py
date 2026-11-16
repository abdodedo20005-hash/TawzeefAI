"""OWNER C. Contract: app.contracts.answer_policy(question, job_id=None) -> PolicyAnswer.

Files to create in this package: index.py (chunk by headings, metadata doc_type/section/job_id/page, embed with
app.embeddings, insert into the `chunks` table), retrieve.py (metadata filter + vector (<=> operator) + full-text
(tsv @@ plainto_tsquery) merged with RRF, then re-rank), answer.py (this file: answer ONLY from retrieved chunks,
cite document + page, found=False when nothing relevant).
Done when the TEST split of evaluation/data/qa.json is measured with evaluation/run_rag.py (4 settings table).
"""
from app.contracts import PolicyAnswer


def answer_policy(question: str, job_id: str | None = None) -> PolicyAnswer:
    raise NotImplementedError("OWNER C: implement answer_policy")
