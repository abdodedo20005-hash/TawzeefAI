"""Hybrid retrieval over the `chunks` table: metadata filter + vector search + BM25 keyword search, merged with RRF, then re-ranked.

Modes (they exist so the evaluation can show what each ingredient adds):
  vector                 cosine similarity only, searching ALL collections
  hybrid                 vector + BM25 merged with Reciprocal Rank Fusion, ALL collections
  hybrid_filter          the same, restricted by metadata (doc_type / job_id)
  hybrid_filter_rerank   + a lightweight re-ranker (query-term coverage and section-title match)   <- production default
Vector search is plain cosine in Python (a few hundred chunks); the embeddings live in a pgvector column on PostgreSQL.
"""
import logging
import math
from dataclasses import dataclass, field

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings
from app.embeddings import embed
from app.llm import LLMError, get_llm
from app.models import Chunk
from app.rag.text import analyze_query, is_arabic, stems

log = logging.getLogger("tawzeef.rag")
MODES = ("vector", "hybrid", "hybrid_filter", "hybrid_filter_rerank")
RRF_K = 60
_REWRITES: dict[str, str] = {}


@dataclass
class Hit:
    chunk: Chunk
    score: float
    vector: float = 0.0
    bm25: float = 0.0
    coverage: float = 0.0
    stems: set[str] = field(default_factory=set)


def _real_llm_configured() -> bool:
    return bool(settings.llm_providers) or settings.llm_provider != "fake"


def rewrite_query(question: str) -> str:
    """Optional: an Arabic question is translated to English keywords by the LLM (only when a real LLM is configured)."""
    if not (is_arabic(question) and _real_llm_configured()):
        return ""
    if question not in _REWRITES:
        try:
            _REWRITES[question] = get_llm().complete_text(
                "Translate the user's HR question into short English search keywords (max 12 words). Output only the keywords.",
                question, max_tokens=60).strip()
        except LLMError as exc:
            log.warning("query rewrite skipped: %s", str(exc)[:100])
            _REWRITES[question] = ""
    return _REWRITES[question]


def _cosine(a, b) -> float:
    a, b = list(map(float, a)), list(map(float, b))
    na, nb = math.sqrt(sum(x * x for x in a)) or 1.0, math.sqrt(sum(y * y for y in b)) or 1.0
    return sum(x * y for x, y in zip(a, b)) / (na * nb)


def _chunk_stems(c: Chunk) -> list[str]:
    return stems(f"{c.section or ''} {c.content}", ascii_only=True)


def _bm25(query: list[str], docs: list[list[str]], k1: float = 1.5, b: float = 0.75) -> list[float]:
    n = len(docs) or 1
    avg = (sum(len(d) for d in docs) / n) or 1.0
    df: dict[str, int] = {}
    for d in docs:
        for t in set(d):
            df[t] = df.get(t, 0) + 1
    scores = []
    for d in docs:
        tf: dict[str, int] = {}
        for t in d:
            tf[t] = tf.get(t, 0) + 1
        s = 0.0
        for t in query:
            if t in tf:
                idf = math.log(1 + (n - df[t] + 0.5) / (df[t] + 0.5))
                s += idf * tf[t] * (k1 + 1) / (tf[t] + k1 * (1 - b + b * len(d) / avg))
        scores.append(s)
    return scores


def candidate_chunks(db: Session, doc_types: set[str] | None, job_id: str | None) -> list[Chunk]:
    q = select(Chunk)
    if doc_types:
        q = q.where(Chunk.doc_type.in_(sorted(doc_types)))
    if job_id:
        q = q.where(Chunk.job_id == job_id)
    return list(db.scalars(q.order_by(Chunk.id)).all())


def retrieve(db: Session, query: str, *, doc_types: set[str] | None = None, job_id: str | None = None,
             mode: str = "hybrid_filter_rerank", k: int = 5) -> list[Hit]:
    if mode not in MODES:
        raise ValueError(f"unknown retrieval mode '{mode}' (use one of {MODES})")
    filtered = mode in ("hybrid_filter", "hybrid_filter_rerank")
    chunks = candidate_chunks(db, doc_types if filtered else None, job_id if filtered else None)
    if not chunks:
        return []
    expanded, groups = analyze_query(query)
    extra = rewrite_query(query)
    if extra:
        expanded = f"{expanded} {extra}"
        groups = groups + [{s} for s in stems(extra, ascii_only=True)]
    q_stems = list(dict.fromkeys(s for g in groups for s in sorted(g)))
    q_vec = embed([expanded])[0]
    chunk_stems = [_chunk_stems(c) for c in chunks]
    vec = [_cosine(q_vec, c.embedding) if c.embedding is not None else 0.0 for c in chunks]
    bm = _bm25(q_stems, chunk_stems)
    n = len(chunks)
    vec_rank = sorted(range(n), key=lambda i: (-vec[i], i))
    bm_rank = sorted((i for i in range(n) if bm[i] > 0), key=lambda i: (-bm[i], i))
    rrf = [0.0] * n
    for rank, i in enumerate(vec_rank[:30]):
        rrf[i] += 1 / (RRF_K + rank + 1)
    for rank, i in enumerate(bm_rank[:30]):
        rrf[i] += 1 / (RRF_K + rank + 1)
    hits = []
    for i, c in enumerate(chunks):
        s = set(chunk_stems[i])
        section_stems = set(stems(c.section or "", ascii_only=True))
        coverage = (sum(1 for g in groups if g & s) / len(groups)) if groups else 0.0
        title = (sum(1 for g in groups if g & section_stems) / len(groups)) if groups else 0.0
        if mode == "vector":
            score = vec[i]
        elif mode == "hybrid_filter_rerank":
            score = rrf[i] + 0.04 * coverage + 0.03 * title
        else:
            score = rrf[i]
        hits.append(Hit(c, score, vec[i], bm[i], coverage, s))
    hits.sort(key=lambda h: (-h.score, h.chunk.id))
    return hits[:k]
