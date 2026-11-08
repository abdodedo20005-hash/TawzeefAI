from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import Application, AuditLog, User
from app.schemas import ApplicationOut, AuditOut
from app.security import require_role

router = APIRouter(prefix="/hr", tags=["hr"])
HRUser = Annotated[User, Depends(require_role("hr", "admin"))]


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


@router.get("/audit", response_model=list[AuditOut])
def audit_log(user: HRUser, db: Annotated[Session, Depends(get_db)], action: str | None = None,
              limit: int = Query(100, le=500)):
    q = select(AuditLog).order_by(AuditLog.id.desc()).limit(limit)
    if action:
        q = q.where(AuditLog.action == action)
    return db.scalars(q).all()
