from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import Application, User
from app.scheduling.email import ConsoleEmailSender
from app.scheduling.slots import SlotUnavailable, book_slot, list_free_slots
from app.security import require_role

router = APIRouter(tags=["scheduling"])


class BookIn(BaseModel):
    slot_id: int


@router.get("/slots")
def free_slots(user: Annotated[User, Depends(require_role("candidate", "employee", "hr", "admin"))],
               db: Annotated[Session, Depends(get_db)]):
    return list_free_slots(db)


@router.post("/applications/{application_id}/book")
def book_application(application_id: int, body: BookIn,
                     user: Annotated[User, Depends(require_role("candidate"))],
                     db: Annotated[Session, Depends(get_db)]):
    application = db.get(Application, application_id)
    if application is None or application.candidate_id != user.id:
        raise HTTPException(404, "Application not found")
    if application.status != "shortlisted":
        raise HTTPException(409, "Application must be shortlisted")
    try:
        slot = book_slot(db, application_id, body.slot_id, ConsoleEmailSender())
    except SlotUnavailable as exc:
        raise HTTPException(409, str(exc)) from exc
    return {"application_id": application_id, "slot_id": slot.id,
            "status": "interview", "start_at": slot.start_at, "end_at": slot.end_at}
