"""Orchestrator agent (LangGraph): takes a parsed application through scoring and decides what happens next.

Workflow (the AI recommends, HR decides):
    load -> score -> screened -> route -+-> shortlist  (score >= threshold and nothing suspicious)
                                        +-> hr_review  (low score, suspicious CV, duplicate CV, or empty profile)

Hard rules enforced here AND by tests:
  * the orchestrator NEVER rejects: the only terminal statuses it can reach are `shortlisted` and `hr_review`;
  * every transition goes through app.status.can_transition and is written to status_history and to the audit log;
  * a suspicious CV (hidden text / prompt injection) or a duplicate CV is never shortlisted automatically;
  * everything is stored in one database transaction: either the whole step happens or nothing does.

LangGraph builds the graph when it is installed; otherwise the same node functions run in a plain loop (same result).
Memory across sessions = the database: applications, status_history, scores (a candidate can come back and see where they stand).
"""
import logging
from typing import Literal, TypedDict

from sqlalchemy.orm import Session

from app.audit import log_event
from app.contracts import MaskedCV, score_candidate
from app.models import Application, CandidateProfile, Job, Score, StatusHistory
from app.scoring.score import CONFIG
from app.status import can_transition

log = logging.getLogger("tawzeef.agents")

SUSPICIOUS_FLAGS = {"possible_injection", "hidden_text"}
REVIEW_FLAGS = SUSPICIOUS_FLAGS | {"duplicate_cv"}


class PipelineError(ValueError):
    """The application cannot go through the pipeline (missing, wrong status, no masked profile...)."""


class PipelineState(TypedDict, total=False):
    application_id: int
    masked: dict
    job: dict
    profile_flags: list[str]
    score: dict
    route: Literal["shortlisted", "hr_review"]
    reasons: list[str]


def _langgraph_available() -> bool:
    try:
        import langgraph.graph  # noqa: F401
        return True
    except ImportError:
        return False


def _move(db: Session, application: Application, new_status: str, note: str) -> None:
    ok, message = can_transition(application.status, new_status, "system")
    if not ok:
        raise PipelineError(message)
    application.status = new_status
    db.add(StatusHistory(application_id=application.id, status=new_status, actor_id=None, actor_role="system", note=note))


def _make_nodes(db: Session):
    """The node functions close over the database session; each takes the state and returns the keys it changes."""

    def load(state: PipelineState) -> PipelineState:
        application = db.get(Application, state["application_id"])
        profile = db.get(CandidateProfile, state["application_id"])
        if application is None:
            raise PipelineError("application not found")
        if application.status != "parsed":
            raise PipelineError(f"the pipeline starts from 'parsed', not '{application.status}'")
        if profile is None or profile.masked_json is None:
            raise PipelineError("no masked profile: the CV must be parsed first")
        job = db.get(Job, application.job_id)
        if job is None:
            raise PipelineError("job not found")
        return {"masked": profile.masked_json, "job": job.spec, "profile_flags": list(profile.flags or []), "reasons": []}

    def score(state: PipelineState) -> PipelineState:
        result = score_candidate(MaskedCV.model_validate(state["masked"]), state["job"])
        db.add(Score(application_id=state["application_id"], total=result.total, breakdown=result.breakdown,
                     evidence=[item.model_dump(mode="json") for item in result.evidence], flags=result.flags,
                     config_version=result.config_version))
        return {"score": result.model_dump(mode="json")}

    def screened(state: PipelineState) -> PipelineState:
        _move(db, db.get(Application, state["application_id"]), "screened", f"scored {state['score']['total']}")
        return {}

    def route(state: PipelineState) -> PipelineState:
        masked, reasons = state["masked"], []
        threshold = CONFIG["shortlist_threshold"]
        total = state["score"]["total"]
        bad = sorted(REVIEW_FLAGS & set(state["profile_flags"]))
        if bad:
            reasons.append("needs a human look at the CV: " + ", ".join(bad))
        if not masked.get("skills") and not masked.get("experience"):
            reasons.append("the profile is empty (nothing could be read from the CV)")
        if total < threshold:
            reasons.append(f"score {total} is below the shortlist threshold {threshold}")
        return {"route": "hr_review" if reasons else "shortlisted", "reasons": reasons}

    def finish(state: PipelineState) -> PipelineState:
        application = db.get(Application, state["application_id"])
        target = state["route"]
        note = "; ".join(state["reasons"]) or f"score {state['score']['total']} >= threshold {CONFIG['shortlist_threshold']}"
        _move(db, application, target, note)
        log_event(db, action="application_screened", entity="application", entity_id=application.id, actor_role="system",
                  details={"route": target, "total": state["score"]["total"], "threshold": CONFIG["shortlist_threshold"],
                           "config_version": state["score"]["config_version"], "reasons": state["reasons"],
                           "flags": state["score"]["flags"]}, commit=False)
        return {}

    return load, score, screened, route, finish


def _run_with_langgraph(db: Session, application_id: int) -> PipelineState:
    from langgraph.graph import END, START, StateGraph

    load, score, screened, route, finish = _make_nodes(db)
    graph = StateGraph(PipelineState)
    for name, fn in (("load", load), ("score", score), ("screened", screened), ("route", route),
                     ("shortlist", finish), ("hr_review", finish)):
        graph.add_node(name, fn)
    graph.add_edge(START, "load")
    graph.add_edge("load", "score")
    graph.add_edge("score", "screened")
    graph.add_edge("screened", "route")
    graph.add_conditional_edges("route", lambda state: "shortlist" if state["route"] == "shortlisted" else "hr_review",
                                {"shortlist": "shortlist", "hr_review": "hr_review"})
    graph.add_edge("shortlist", END)
    graph.add_edge("hr_review", END)
    return graph.compile().invoke({"application_id": application_id})


def _run_sequential(db: Session, application_id: int) -> PipelineState:
    state: PipelineState = {"application_id": application_id}
    for node in _make_nodes(db):
        state.update(node(state))
    return state


def run_application_pipeline(db: Session, application_id: int, engine: str | None = None) -> str:
    """Run the screening pipeline for one PARSED application and return its new status ('shortlisted' or 'hr_review').

    engine: 'langgraph' | 'sequential' | None (None = LangGraph when installed). Raises PipelineError when the application
    cannot be processed; nothing is saved in that case.
    """
    use_graph = (engine or ("langgraph" if _langgraph_available() else "sequential")) == "langgraph"
    try:
        state = (_run_with_langgraph if use_graph else _run_sequential)(db, application_id)
        db.commit()
    except Exception:
        db.rollback()
        raise
    return state["route"]
