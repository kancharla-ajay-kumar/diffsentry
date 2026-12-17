import os
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

os.environ["APP_ENV"] = "test"
os.environ["CELERY_TASK_ALWAYS_EAGER"] = "true"
os.environ["GITHUB_WEBHOOK_SECRET"] = "test-webhook-secret-12345"

from app.config.settings import get_settings  # noqa: E402
get_settings.cache_clear()
from app.core.database import Base, get_db  # noqa: E402
from app.main import app as fastapi_app  # noqa: E402
import app.models  # noqa: F401, E402


@pytest.fixture()
def db_session(tmp_path):
    db_file = tmp_path / "test_diffsentry.db"
    engine = create_engine(
        f"sqlite+pysqlite:///{db_file}",
        connect_args={"check_same_thread": False},
    )
    Base.metadata.create_all(bind=engine)
    TestingSession = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    session = TestingSession()
    try:
        yield session
    finally:
        session.close()
        engine.dispose()


@pytest.fixture()
def client(db_session):
    def _override_db():
        try:
            yield db_session
        finally:
            pass

    fastapi_app.dependency_overrides[get_db] = _override_db
    with TestClient(fastapi_app) as c:
        yield c
    fastapi_app.dependency_overrides.clear()


def register_and_auth(client: TestClient, email: str, name: str = "Test Engineer", org: str = "Acme Corp"):
    resp = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "StrongPassword!123",
            "full_name": name,
            "organization_name": org,
        },
    )
    assert resp.status_code == 201, resp.text
    data = resp.json()
    headers = {
        "Authorization": f"Bearer {data['access_token']}",
        "X-Organization-ID": data["organizations"][0]["id"],
    }
    return data, headers
