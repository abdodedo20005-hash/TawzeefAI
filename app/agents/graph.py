"""OWNER D (with the foundation owner). LangGraph orchestrator (Checkpoint 3).

Pipeline: validate -> parse -> mask -> score -> route (score >= shortlist_threshold ? shortlisted : hr_review)
-> [interrupt: HR decision] -> schedule. Persist state with a Postgres checkpointer so a candidate can come back later.
Every transition goes through app.status.can_transition and writes StatusHistory + audit_log.
Hard rule (tested): no path reaches 'rejected' without an HR/admin decision and a written reason.
"""
from sqlalchemy.orm import Session


def run_application_pipeline(db: Session, application_id: int) -> str:
    """Run the screening pipeline for one application and return its new status."""
    raise NotImplementedError("Checkpoint 3: implement the orchestrator")
