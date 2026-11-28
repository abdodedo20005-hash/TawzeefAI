"""Atomic interview-slot booking."""
from datetime import datetime

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.audit import log_event
from app.models import Application, InterviewSlot, StatusHistory, User
from app.status import can_transition
from app.scheduling.email import EmailSender


class SlotUnavailable(Exception):
    pass


def list_free_slots(db: Session, after: datetime | None = None, limit: int = 50) -> list[InterviewSlot]:
    query = select(InterviewSlot).where(InterviewSlot.booked_application_id.is_(None))
    if after is not None:
        query = query.where(InterviewSlot.start_at >= after)
    query = query.order_by(InterviewSlot.start_at.asc()).limit(limit)
    return db.scalars(query).all()


def book_slot(db: Session, application_id: int, slot_id: int,
              email_sender: EmailSender | None = None) -> InterviewSlot:
    application = db.get(Application, application_id)
    slot = db.get(InterviewSlot, slot_id)
    if application is None or slot is None or slot.booked_application_id is not None:
        raise SlotUnavailable("slot is unavailable")
    existing = db.scalar(select(InterviewSlot.id).where(
        InterviewSlot.booked_application_id == application_id).limit(1))
    if existing is not None:
        raise SlotUnavailable("application already has a slot")
    allowed, message = can_transition(application.status, "interview", "system")
    if not allowed:
        raise SlotUnavailable(message)

    result = db.execute(update(InterviewSlot).where(
        InterviewSlot.id == slot_id,
        InterviewSlot.booked_application_id.is_(None),
    ).values(booked_application_id=application_id))
    if result.rowcount != 1:
        db.rollback()
        raise SlotUnavailable("slot was taken")

    application.status = "interview"
    db.add(StatusHistory(application_id=application_id, status="interview",
                         actor_id=None, actor_role="system", note="interview slot booked"))
    user = db.get(User, application.candidate_id)
    if user is not None:
        log_event(db, action="interview_booked", entity="application", entity_id=application_id,
                  actor=user, details={"slot_id": slot_id}, commit=False)
    db.commit()
    db.refresh(slot)
    if email_sender is not None and user is not None:
        try:
            email_sender.send_booking(user.email, slot.start_at.isoformat(), slot.end_at.isoformat())
        except Exception:
            log_event(db, action="interview_email_failed", entity="application",
                      entity_id=application_id, actor=user, details={"booking_preserved": True},
                      commit=True)
    return slot
