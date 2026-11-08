from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.audit import log_event
from app.db import get_db
from app.models import Application, Job, StatusHistory, User
from app.schemas import ApplicationCreate, ApplicationOut
from app.security import get_accessible_application, require_role

router = APIRouter(prefix="/applications", tags=["applications"])


@router.post("", response_model=ApplicationOut, status_code=201)
def create_application(body: ApplicationCreate, user: Annotated[User, Depends(require_role("candidate"))],
                       db: Annotated[Session, Depends(get_db)]):
    """Foundation version: creates the application record. CV upload/parsing is added by module A."""
    if db.get(Job, body.job_id) is None:
        raise HTTPException(404, "Job not found")
    if db.scalar(select(Application).where(Application.candidate_id == user.id, Application.job_id == body.job_id)):
        raise HTTPException(409, "You already applied to this job")
    app = Application(candidate_id=user.id, job_id=body.job_id, status="applied")
    db.add(app)
    db.flush()
    db.add(StatusHistory(application_id=app.id, status="applied", actor_id=user.id, actor_role=user.role))
    log_event(db, action="application_created", entity="application", entity_id=app.id, actor=user,
              details={"job_id": body.job_id}, commit=False)
    db.commit()
    return app


@router.get("/mine", response_model=list[ApplicationOut])
def my_applications(user: Annotated[User, Depends(require_role("candidate"))],
                    db: Annotated[Session, Depends(get_db)]):
    return db.scalars(select(Application).where(Application.candidate_id == user.id)
                      .order_by(Application.created_at.desc())).all()


@router.get("/{application_id}", response_model=ApplicationOut)
def get_application(app: Annotated[Application, Depends(get_accessible_application)]):
    return app
