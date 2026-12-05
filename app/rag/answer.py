"""Module C, answering: ground every answer in retrieved chunks, cite document + page, and say "not found" instead of guessing.

Contract: app.contracts.answer_policy(question, job_id=None) -> PolicyAnswer
  * job_id is None  -> HR handbook question (employees);
  * job_id given    -> a question about that one job description (candidates).
A deterministic answerability gate decides found / not found BEFORE any LLM is involved: the LLM can only say "not found" too,
it can never turn a not-found into a found. Without a real LLM the answer is the best matching sentence(s) of the handbook.
"""
import re

from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.contracts import PolicyAnswer, Source
from app.db import SessionLocal
from app.llm import LLMError, get_llm
from app.models import Job
from app.rag.index import SENTENCE_SPLIT
from app.rag.retrieve import Hit, _chunk_stems, _real_llm_configured, candidate_chunks, retrieve
from app.rag.text import analyze_query, is_arabic, stems, wants_number

MISSING_MAX = 0.34  # more than this share of the question's words unknown to the whole collection -> not found
COVERAGE_MIN = 0.5  # the best chunks must contain at least this share of the question's words
JOB_COVERAGE_MIN = 0.2
NOT_FOUND = {"en": "I could not find this in the HR handbook. Please contact HR.",
             "ar": "مش لاقي الإجابة دي في دليل الموظف. من فضلك كلّم قسم الموارد البشرية (HR)."}
JOB_NOT_FOUND = {"en": "I could not find this in the job descriptions.", "ar": "مش لاقي الإجابة دي في أوصاف الوظائف."}


class GroundedAnswer(BaseModel):
    found: bool
    answer: str = ""


def collection_stems(db: Session, doc_types: set[str] | None, job_id: str | None) -> set[str]:
    return {s for c in candidate_chunks(db, doc_types, job_id) for s in _chunk_stems(c)}


def is_answerable(groups: list[set[str]], hits: list[Hit], known: set[str], *, coverage_min: float = COVERAGE_MIN) -> bool:
    if not hits or not groups:
        return False
    missing = [g for g in groups if not (g & known)]
    if len(missing) / len(groups) > MISSING_MAX:
        return False
    return max(h.coverage for h in hits[:3]) >= coverage_min


def _best_sentences(groups: list[set[str]], hits: list[Hit], limit: int = 2, numeric: bool = False) -> list[tuple[str, Hit]]:
    """Pick the 1-2 sentences of the top chunks that match the question best.

    score = question words in the sentence + half a point per question word found in the chunk's section title,
    + a bonus for digits when the question asks "how many / when"; ties favour higher-ranked chunks."""
    scored = []
    for rank, h in enumerate(hits[:3]):
        section_stems = set(stems(h.chunk.section or "", ascii_only=True))
        for sentence in SENTENCE_SPLIT.split(h.chunk.content):
            s_stems = set(stems(sentence, ascii_only=True))
            in_sentence = sum(1 for g in groups if g & s_stems)
            in_section = sum(1 for g in groups if g & section_stems and not g & s_stems)
            bonus = 0.5 if numeric and re.search(r"\d", sentence) else 0.0
            scored.append((in_sentence + 0.5 * in_section + bonus + 0.01 * (3 - rank), sentence.strip(), h, s_stems))
    scored.sort(key=lambda t: -t[0])
    chosen, covered = [], set()
    for score, sentence, hit, s_stems in scored:
        new = {i for i, g in enumerate(groups) if g & s_stems} - covered
        if score >= 0.5 and (not chosen or new) and all(sentence != c[0] for c in chosen):
            chosen.append((sentence, hit))
            covered |= new
        if len(chosen) == limit:
            break
    return chosen


def _sources(chosen: list[tuple[str, Hit]]) -> list[Source]:
    seen, out = set(), []
    for _, h in chosen:
        key = (h.chunk.doc_name, h.chunk.page, h.chunk.section)
        if key not in seen:
            seen.add(key)
            out.append(Source(doc=h.chunk.doc_name, page=h.chunk.page, section=h.chunk.section))
    return out


def _llm_answer(question: str, hits: list[Hit]) -> GroundedAnswer | None:
    context = "\n".join(f"[{i + 1}] ({h.chunk.section}, page {h.chunk.page}) {h.chunk.content}" for i, h in enumerate(hits[:4]))
    system = ("You answer HR questions using ONLY the numbered context. Answer in the language of the question, briefly. "
              "If the context does not contain the answer, return found=false. Never use outside knowledge.")
    try:
        return get_llm().complete_json(system, f"Context:\n{context}\n\nQuestion: {question}", GroundedAnswer, max_tokens=300)
    except LLMError:
        return None


def answer_from_hits(question: str, hits: list[Hit], known: set[str], *, coverage_min: float = COVERAGE_MIN,
                     not_found: dict | None = None, use_llm: bool = True) -> PolicyAnswer:
    lang = "ar" if is_arabic(question) else "en"
    _, groups = analyze_query(question)
    if not is_answerable(groups, hits, known, coverage_min=coverage_min):
        return PolicyAnswer(answer=(not_found or NOT_FOUND)[lang], sources=[], found=False)
    chosen = _best_sentences(groups, hits, numeric=wants_number(question))
    if not chosen:
        return PolicyAnswer(answer=(not_found or NOT_FOUND)[lang], sources=[], found=False)
    text = " ".join(s for s, _ in chosen)
    if use_llm and _real_llm_configured():
        generated = _llm_answer(question, hits)
        if generated is not None:
            if not generated.found:
                return PolicyAnswer(answer=(not_found or NOT_FOUND)[lang], sources=[], found=False)
            text = generated.answer or text
    return PolicyAnswer(answer=text, sources=_sources(chosen), found=True)


def answer_policy(question: str, job_id: str | None = None) -> PolicyAnswer:
    doc_types = {"job_description"} if job_id else {"handbook"}
    with SessionLocal() as db:
        hits = retrieve(db, question, doc_types=doc_types, job_id=job_id, k=5)
        known = collection_stems(db, doc_types, job_id)
    return answer_from_hits(question, hits, known, coverage_min=JOB_COVERAGE_MIN if job_id else COVERAGE_MIN,
                            not_found=JOB_NOT_FOUND if job_id else None)


def rank_jobs(db: Session, question: str, k: int = 3, mode: str = "hybrid_filter_rerank") -> list[tuple[str, float]]:
    """Which job descriptions match the question best? Sum of each job's two best chunk scores."""
    hits = retrieve(db, question, doc_types={"job_description"}, mode=mode, k=60)
    per_job: dict[str, list[float]] = {}
    for h in hits:
        if h.chunk.job_id:
            per_job.setdefault(h.chunk.job_id, []).append(h.score)
    ranked = sorted(((j, sum(sorted(s, reverse=True)[:2])) for j, s in per_job.items()), key=lambda t: (-t[1], t[0]))
    return ranked[:k]


def answer_job_question(question: str) -> PolicyAnswer:
    """A candidate asks about jobs without naming one ("which role needs OpenCV?"): answer with the best matching job."""
    with SessionLocal() as db:
        ranked = rank_jobs(db, question, k=3)
        if not ranked:
            return PolicyAnswer(answer=JOB_NOT_FOUND["ar" if is_arabic(question) else "en"], sources=[], found=False)
        best = ranked[0][0]
        title = db.get(Job, best).title
        hits = retrieve(db, question, doc_types={"job_description"}, job_id=best, k=3)
        known = collection_stems(db, {"job_description"}, best)
    answer = answer_from_hits(question, hits, known, coverage_min=JOB_COVERAGE_MIN, not_found=JOB_NOT_FOUND, use_llm=False)
    if not answer.found:
        return answer
    others = ", ".join(j for j, _ in ranked[1:])
    prefix = f"Best match: {title} ({best})." + (f" Also consider: {others}." if others else "")
    return PolicyAnswer(answer=f"{prefix} {answer.answer}", sources=answer.sources, found=True)
