import os

# Must run before `app` is imported anywhere. TEST_DATABASE_URL=postgresql+psycopg://... runs the suite on PostgreSQL.
TEST_DB = os.environ.get("TEST_DATABASE_URL", "")
os.environ["APP_ENV"] = "test"
os.environ["DATABASE_URL"] = TEST_DB or "sqlite://"
os.environ["LLM_PROVIDER"] = "fake"
os.environ["LLM_PROVIDERS"] = ""
os.environ["FAKE_EMBEDDINGS"] = "true"
os.environ["BCRYPT_ROUNDS"] = "4"
os.environ["SEED_PASSWORD"] = "TestPass123!"
os.environ["LLM_CACHE_DIR"] = ""
os.environ["UPLOAD_DIR"] = os.path.join(__import__("tempfile").gettempdir(), "tawzeef_test_uploads")

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app import seed  # noqa: E402
from app.db import SessionLocal, engine, init_db  # noqa: E402
from app.main import app  # noqa: E402
from app.models import Base  # noqa: E402

PASSWORD = "TestPass123!"
on_postgres = engine.dialect.name == "postgresql"
needs_postgres = pytest.mark.skipif(not on_postgres, reason="needs TEST_DATABASE_URL pointing to PostgreSQL")


@pytest.fixture()
def db():
    Base.metadata.drop_all(engine)
    init_db(engine)
    with SessionLocal() as session:
        seed.seed_users(session)
        seed.seed_jobs(session)
        seed.seed_slots(session)
        yield session


@pytest.fixture()
def client(db):
    return TestClient(app)


@pytest.fixture()
def login(client):
    def _login(who: str) -> dict:
        r = client.post("/auth/login", data={"username": f"{who}@tawzeef.example.com", "password": PASSWORD})
        assert r.status_code == 200, r.text
        return {"Authorization": f"Bearer {r.json()['access_token']}"}
    return _login
