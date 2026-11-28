from collections import Counter
from statistics import median
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import Application, AuditLog, StatusHistory, User
from app.schemas import ApplicationOut, AuditOut
from app.security import require_role

router = APIRouter(prefix="/hr", tags=["hr"])
HRUser = Annotated[User, Depends(require_role("hr", "admin"))]


@router.get("/ping")
def ping(user: HRUser):
    return {"ok": True, "role": user.role}


@router.get("/metrics")
def hr_metrics(user: HRUser, db: Annotated[Session, Depends(get_db)]):
    applications = db.scalars(select(Application)).all()
    funnel = dict(Counter(app.status for app in applications))

    screened = db.scalars(select(StatusHistory).where(StatusHistory.status == "screened")).all()
    screening_volume: dict[str, int] = {}
    for history in screened:
        day = history.created_at.date().isoformat()
        screening_volume[day] = screening_volume.get(day, 0) + 1

    history_by_application: dict[int, list[StatusHistory]] = {}
    for history in db.scalars(select(StatusHistory).order_by(StatusHistory.created_at.asc())).all():
        history_by_application.setdefault(history.application_id, []).append(history)

    durations: list[float] = []
    for entries in history_by_application.values():
        start = next((h.created_at for h in entries if h.status == "applied"), None)
        terminal = next((h.created_at for h in entries if h.status in ("offer", "rejected")), None)
        if start is not None and terminal is not None:
            duration = (terminal - start).total_seconds() / 3600
            if duration >= 0:
                durations.append(duration)

    median_hours = median(durations) if durations else None
    return {
        "funnel": funnel,
        "funnel_by_status": funnel,
        "screening_volume": dict(sorted(screening_volume.items())),
        "screening_volume_per_day": dict(sorted(screening_volume.items())),
        "median_time_to_hire_hours": median_hours,
        "median_time_to_hire_days": round(median_hours / 24, 2) if median_hours is not None else None,
    }


@router.get("/applications", response_model=list[ApplicationOut])
def all_applications(user: HRUser, db: Annotated[Session, Depends(get_db)], job_id: str | None = None,
                     limit: int = Query(100, le=500)):
    q = select(Application).order_by(Application.created_at.desc()).limit(limit)
    if job_id:
        q = q.where(Application.job_id == job_id)
    return db.scalars(q).all()


@router.get("/audit", response_model=list[AuditOut])
def audit_log(user: HRUser, db: Annotated[Session, Depends(get_db)], action: str | None = None,
              limit: int = Query(100, le=500)):
    q = select(AuditLog).order_by(AuditLog.id.desc()).limit(limit)
    if action:
        q = q.where(AuditLog.action == action)
    return db.scalars(q).all()
