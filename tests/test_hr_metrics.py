from datetime import datetime, timedelta

from app.models import Application, StatusHistory


def test_hr_metrics_funnel_volume_and_time_to_hire(client, login, db):
    candidate = login("candidate1")
    app_id = client.post("/applications", json={"job_id": "data_analyst"}, headers=candidate).json()["id"]

    application = db.get(Application, app_id)
    application.status = "offer"
    start = datetime(2026, 11, 1, 9, 0)
    rows = [
        StatusHistory(application_id=app_id, status="applied", actor_role="candidate", created_at=start),
        StatusHistory(application_id=app_id, status="screened", actor_role="system",
                      created_at=start + timedelta(hours=24)),
        StatusHistory(application_id=app_id, status="offer", actor_role="hr",
                      created_at=start + timedelta(hours=72)),
    ]
    db.add_all(rows)
    db.commit()

    result = client.get("/hr/metrics", headers=login("hr"))
    assert result.status_code == 200
    metrics = result.json()
    assert metrics["funnel"]["offer"] == 1
    assert metrics["screening_volume"]["2026-11-02"] == 1
    assert metrics["median_time_to_hire_hours"] == 72


def test_hr_metrics_requires_hr_or_admin(client, login):
    assert client.get("/hr/metrics", headers=login("candidate1")).status_code == 403
