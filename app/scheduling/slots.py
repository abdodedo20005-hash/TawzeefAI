"""OWNER D. Interview slots: list free slots and book one ATOMICALLY (no double booking, ever).

Hint: a single `UPDATE interview_slots SET booked_application_id = :app WHERE id = :slot AND booked_application_id IS NULL`
and check rowcount == 1; the UNIQUE constraint on booked_application_id stops one application taking two slots.
After booking: status shortlisted -> interview (use app.status.can_transition), write StatusHistory + audit_log,
then send the confirmation email through an EmailSender interface (local/console first, Gmail later);
an email failure must NOT undo the booking (record it as an audit event instead).
"""
from datetime import datetime

from sqlalchemy.orm import Session

from app.models import InterviewSlot


class SlotUnavailable(Exception):
    pass


def list_free_slots(db: Session, after: datetime | None = None, limit: int = 50) -> list[InterviewSlot]:
    raise NotImplementedError("OWNER D: implement list_free_slots")


def book_slot(db: Session, application_id: int, slot_id: int) -> InterviewSlot:
    """Return the booked slot or raise SlotUnavailable (taken, missing, or the application already has a slot)."""
    raise NotImplementedError("OWNER D: implement book_slot")
