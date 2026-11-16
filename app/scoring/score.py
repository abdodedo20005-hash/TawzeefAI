"""OWNER B. Contract: app.contracts.score_candidate(MaskedCV, job: dict) -> ScoreResult.

Rubric = data/config/scoring_config.json (v2): weights 40/20/15/15/10, evidence-aware skill credit
(1.0 if the skill appears in experience/project text, 0.5 if only in the skills list, 0 if absent).
The LLM may only EXTRACT; all arithmetic is plain code, temperature 0, same input => same score.
Every EvidenceItem.quote must be a substring of cv.raw_text (verify in code; drop quotes that are not).
Hard filters add flags like 'missing_must_have:SQL' and never remove the candidate.
Also write evaluation/run_ranking.py and evaluation/run_bias.py (skeletons exist) and tune on the DEV split only.
"""
from app.contracts import MaskedCV, ScoreResult


def score_candidate(cv: MaskedCV, job: dict) -> ScoreResult:
    raise NotImplementedError("OWNER B: implement score_candidate")
