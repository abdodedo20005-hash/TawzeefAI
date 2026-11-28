from tests.ingest.conftest import cv_bytes, load_meta
from app.models import Application
from app.llm import FakeLLM, set_llm
from app.ingest.fake_parser import fake_extraction


def test_complete_candidate_journey_on_sqlite(client, login, db):
    meta = load_meta(5)
    set_llm(FakeLLM({"CVExtraction": fake_extraction}))
    candidate = login("candidate1")

    application = client.post("/applications", json={"job_id": "data_analyst"},
                              headers=candidate)
    assert application.status_code == 201
    application_id = application.json()["id"]

    uploaded = client.post(f"/applications/{application_id}/cv", headers=candidate,
                           files={"file": (meta["file"], cv_bytes(meta), "application/pdf")})
    assert uploaded.status_code == 200
    assert uploaded.json()["status"] == "parsed"

    stored = db.get(Application, application_id)
    stored.status = "screened"
    db.commit()
    hr = login("hr")

    scored = client.post(f"/hr/applications/{application_id}/score", headers=hr)
    assert scored.status_code == 200
    approved = client.post(f"/hr/applications/{application_id}/approve", headers=hr)
    assert approved.status_code == 200

    slots = client.get("/slots", headers=candidate)
    assert slots.status_code == 200 and slots.json()
    booked = client.post(f"/applications/{application_id}/book",
                         json={"slot_id": slots.json()[0]["id"]}, headers=candidate)
    assert booked.status_code == 200
    assert booked.json()["status"] == "interview"
