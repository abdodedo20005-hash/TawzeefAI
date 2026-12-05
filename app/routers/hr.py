from datetime import datetime, timezone
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.contracts import MaskedCV, score_candidate
from app.models import Application, AuditLog, CandidateProfile, Job, Score, StatusHistory, User
from app.schemas import ApplicationOut, AuditOut
from app.security import require_role
from app.audit import log_event
from app.status import can_transition
from pydantic import BaseModel, Field, field_validator

router = APIRouter(prefix="/hr", tags=["hr"])
HRUser = Annotated[User, Depends(require_role("hr", "admin"))]


class RejectIn(BaseModel):
    reason: str = Field(min_length=1)

    @field_validator("reason")
    @classmethod
    def reason_must_not_be_blank(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("A rejection reason is required")
        return value


@router.get("/ping")
def ping(user: HRUser):
    return {"ok": True, "role": user.role}


@router.get("/applications", response_model=list[ApplicationOut])
def all_applications(user: HRUser, db: Annotated[Session, Depends(get_db)], job_id: str | None = None,
                     limit: int = Query(100, le=500)):
    q = select(Application).order_by(Application.created_at.desc()).limit(limit)
    if job_id:
        q = q.where(Application.job_id == job_id)
    return db.scalars(q).all()


def _load_job(job_id: str, db: Session) -> dict:
    job = db.get(Job, job_id)
    if job is None:
        raise HTTPException(404, "Job not found")
    return job.spec


@router.post("/applications/{application_id}/score")
def score_application(application_id: int, user: HRUser, db: Annotated[Session, Depends(get_db)]):
    application = db.get(Application, application_id)
    profile = db.get(CandidateProfile, application_id)
    if application is None or profile is None or profile.masked_json is None:
        raise HTTPException(404, "Application or masked profile not found")
    result = score_candidate(MaskedCV.model_validate(profile.masked_json), _load_job(application.job_id, db))
    db.add(Score(application_id=application_id, total=result.total, breakdown=result.breakdown,
                evidence=[item.model_dump(mode="json") for item in result.evidence],
                flags=result.flags, config_version=result.config_version))
    db.commit()
    return result.model_dump(mode="json")


@router.get("/jobs/{job_id}/ranking")
def ranking_by_job(job_id: str, user: HRUser, db: Annotated[Session, Depends(get_db)]):
    job = _load_job(job_id, db)
    applications = db.scalars(select(Application).where(Application.job_id == job_id)).all()
    ranked = []
    for application in applications:
        profile = db.get(CandidateProfile, application.id)
        if profile is None or profile.masked_json is None:
            continue
        result = score_candidate(MaskedCV.model_validate(profile.masked_json), job)
        ranked.append({"application_id": application.id, "candidate_id": application.candidate_id,
                       "status": application.status, **result.model_dump(mode="json")})
    ranked.sort(key=lambda row: (-row["total"], row["application_id"]))
    return ranked


@router.get("/applications/compare")
def compare_applications(application_id: int, other_application_id: int, user: HRUser,
                         db: Annotated[Session, Depends(get_db)]):
    rows = []
    for app_id in (application_id, other_application_id):
        application = db.get(Application, app_id)
        profile = db.get(CandidateProfile, app_id)
        if application is None or profile is None or profile.masked_json is None:
            raise HTTPException(404, f"Application {app_id} or masked profile not found")
        result = score_candidate(MaskedCV.model_validate(profile.masked_json),
                                 _load_job(application.job_id, db))
        rows.append({"application_id": app_id, **result.model_dump(mode="json")})
    return {"candidates": rows}


@router.post("/applications/{application_id}/approve")
def approve_application(application_id: int, user: HRUser, db: Annotated[Session, Depends(get_db)]):
    application = db.get(Application, application_id)
    if application is None:
        raise HTTPException(404, "Application not found")
    if application.status == "shortlisted":  # already shortlisted by the screening pipeline: HR confirms it
        application.hr_decision = "approved"
        application.hr_decision_by = user.id
        application.hr_decision_at = datetime.now(timezone.utc)
        log_event(db, action="application_approved", entity="application", entity_id=application_id,
                  actor=user, details={"already_shortlisted": True}, commit=False)
        db.commit()
        return {"application_id": application_id, "status": application.status}
    allowed, message = can_transition(application.status, "shortlisted", user.role)
    if not allowed:
        raise HTTPException(409, message)
    application.status = "shortlisted"
    application.hr_decision = "approved"
    application.hr_decision_by = user.id
    application.hr_decision_at = datetime.now(timezone.utc)
    db.add(StatusHistory(application_id=application_id, status="shortlisted",
                         actor_id=user.id, actor_role=user.role, note="approved by HR"))
    log_event(db, action="application_approved", entity="application", entity_id=application_id,
              actor=user, details={}, commit=False)
    db.commit()
    return {"application_id": application_id, "status": application.status}


@router.post("/applications/{application_id}/reject")
def reject_application(application_id: int, body: RejectIn, user: HRUser,
                       db: Annotated[Session, Depends(get_db)]):
    application = db.get(Application, application_id)
    if application is None:
        raise HTTPException(404, "Application not found")
    allowed, message = can_transition(application.status, "rejected", user.role, body.reason)
    if not allowed:
        raise HTTPException(409, message)
    application.status = "rejected"
    application.hr_decision = "rejected"
    application.hr_decision_by = user.id
    application.hr_decision_reason = body.reason
    application.hr_decision_at = datetime.now(timezone.utc)
    db.add(StatusHistory(application_id=application_id, status="rejected",
                         actor_id=user.id, actor_role=user.role, note="HR rejection"))
    log_event(db, action="application_rejected", entity="application", entity_id=application_id,
              actor=user, details={"has_reason": True}, commit=False)
    db.commit()
    return {"application_id": application_id, "status": application.status}


@router.get("/audit", response_model=list[AuditOut])
def audit_log(user: HRUser, db: Annotated[Session, Depends(get_db)], action: str | None = None,
              limit: int = Query(100, le=500)):
    q = select(AuditLog).order_by(AuditLog.id.desc()).limit(limit)
    if action:
        q = q.where(AuditLog.action == action)
    return db.scalars(q).all()
