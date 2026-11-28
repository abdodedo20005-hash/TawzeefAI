"""Executable spec for OWNER D (app/scheduling/slots.py): a slot can never be double-booked."""
import pytest

from app.models import Application, User
from app.scheduling.slots import SlotUnavailable, book_slot, list_free_slots
from sqlalchemy import select

NOT_YET = pytest.mark.xfail(raises=NotImplementedError, strict=True, reason="OWNER D: implement app/scheduling/slots.py, then remove this marker")


def _two_applications(db):
    users = db.scalars(select(User).where(User.role == "candidate").order_by(User.id)).all()
    apps = [Application(candidate_id=u.id, job_id="data_analyst", status="shortlisted") for u in users[:2]]
    db.add_all(apps)
    db.commit()
    return apps


@NOT_YET
def test_second_booking_of_the_same_slot_fails(db):
    a, b = _two_applications(db)
    slot = list_free_slots(db)[0]
    assert book_slot(db, a.id, slot.id).booked_application_id == a.id
    with pytest.raises(SlotUnavailable):
        book_slot(db, b.id, slot.id)


@NOT_YET
def test_one_application_cannot_hold_two_slots(db):
    a, _ = _two_applications(db)
    s1, s2 = list_free_slots(db)[:2]
    book_slot(db, a.id, s1.id)
    with pytest.raises(SlotUnavailable):
        book_slot(db, a.id, s2.id)


@NOT_YET
def test_booked_slot_leaves_the_free_list(db):
    a, _ = _two_applications(db)
    slot = list_free_slots(db)[0]
    book_slot(db, a.id, slot.id)
    assert slot.id not in {s.id for s in list_free_slots(db)}
