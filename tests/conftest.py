import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import app.models  # noqa: F401 ensures all models are registered on Base.metadata
from app.database import Base, get_db
from app.main import app

SQLALCHEMY_TEST_URL = "sqlite:///:memory:"

engine = None
TestingSessionLocal = None


@pytest.fixture(scope="function", autouse=True)
def setup_db():
    """Fresh in-memory SQLite engine per test -- avoids leftover
    tables/indexes leaking between tests (a single shared in-memory engine
    can leave stale index metadata behind after drop_all)."""
    global engine, TestingSessionLocal
    engine = create_engine(
        SQLALCHEMY_TEST_URL,
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base.metadata.create_all(bind=engine)
    yield
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


def override_get_db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


app.dependency_overrides[get_db] = override_get_db


@pytest.fixture
def client():
    return TestClient(app)


@pytest.fixture
def registered_user(client):
    payload = {"name": "Jane Doe", "email": "jane@example.com", "password": "Secret123!"}
    resp = client.post("/api/v1/auth/register", json=payload)
    assert resp.status_code == 201
    return payload


@pytest.fixture
def auth_headers(client, registered_user):
    resp = client.post(
        "/api/v1/auth/login",
        data={"username": registered_user["email"], "password": registered_user["password"]},
    )
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def admin_headers(client):
    from app.models.user import User, UserRole

    payload = {"name": "Admin", "email": "admin@example.com", "password": "AdminPass1!"}
    client.post("/api/v1/auth/register", json=payload)

    db = TestingSessionLocal()
    user = db.query(User).filter(User.email == payload["email"]).first()
    user.role = UserRole.admin
    db.commit()
    db.close()

    resp = client.post(
        "/api/v1/auth/login",
        data={"username": payload["email"], "password": payload["password"]},
    )
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}
