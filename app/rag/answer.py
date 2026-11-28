"""OWNER C. Contract: app.contracts.answer_policy(question, job_id=None) -> PolicyAnswer.

Files to create in this package: index.py (chunk by headings, metadata doc_type/section/job_id/page, embed with
app.embeddings, insert into the `chunks` table), retrieve.py (metadata filter + vector (<=> operator) + full-text
(tsv @@ plainto_tsquery) merged with RRF, then re-rank), answer.py (this file: answer ONLY from retrieved chunks,
cite document + page, found=False when nothing relevant).
Done when the TEST split of evaluation/data/qa.json is measured with evaluation/run_rag.py (4 settings table).
"""
import re

from sqlalchemy import select

from app.contracts import PolicyAnswer, Source
from app.db import SessionLocal
from app.models import Chunk


def answer_policy(question: str, job_id: str | None = None) -> PolicyAnswer:
    terms = [term.lower() for term in re.findall(r"[A-Za-z0-9]+", question) if len(term) >= 4]
    with SessionLocal() as db:
        chunks = db.scalars(select(Chunk).order_by(Chunk.id)).all()
        matches = []
        for chunk in chunks:
            if job_id and chunk.job_id not in (None, job_id):
                continue
            content = chunk.content.lower()
            if terms and sum(term in content for term in terms) == 0:
                continue
            matches.append(chunk)
        if not matches:
            return PolicyAnswer(answer="I could not find an answer in the available policy documents.", sources=[], found=False)
        top = matches[:3]
        answer = " ".join(chunk.content.strip() for chunk in top)
        sources = [Source(doc=chunk.doc_name, page=chunk.page, section=chunk.section) for chunk in top]
        return PolicyAnswer(answer=answer, sources=sources, found=True)
