import os
from unittest.mock import MagicMock

# Configure the app for tests before it is imported: in-memory DB, no Redis,
# demo mode off (tests that need it switch it on), development CORS.
os.environ["DATABASE_URL"] = "sqlite://"
os.environ["REDIS_URL"] = ""
os.environ["DEMO_MODE"] = "false"
os.environ["ENVIRONMENT"] = "development"
os.environ["CORS_ORIGINS"] = "https://frontend.example.org"
# A test-only key, long enough for HS256 (no .env is needed to run the tests).
os.environ["SECRET_KEY"] = "test-only-secret-key-for-the-unit-tests-0123456789"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from sqlalchemy.pool import StaticPool  # noqa: E402

from app.core.config import settings  # noqa: E402
from app.core.database import Base, get_db  # noqa: E402
from app.core.request_limits import limiter  # noqa: E402
from app.core.security import create_access_token, hash_password  # noqa: E402
from app.features.customers.models import Customer  # noqa: E402
from app.features.customers.schemas import CustomerCreate  # noqa: E402
from app.features.customers.service import create_customer  # noqa: E402
from app.main import app  # noqa: E402

PASSWORD = "secret123"

engine = create_engine(
    "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
)
TestingSession = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def override_get_db():
    with TestingSession() as session:
        yield session


@pytest.fixture
def db():
    Base.metadata.create_all(engine)
    with TestingSession() as session:
        yield session
    Base.metadata.drop_all(engine)


@pytest.fixture(autouse=True)
def queued_emails(monkeypatch):
    """Replace the Celery queue: tests need no broker; tasks are recorded."""
    task = MagicMock()
    monkeypatch.setattr("app.features.orders.router.send_order_confirmation", task)
    monkeypatch.setattr("app.worker.broker_ping", lambda: True)
    monkeypatch.setattr("app.worker._skip_until", 0.0)
    return task.delay


@pytest.fixture(autouse=True)
def fresh_rate_limits():
    limiter.reset()
    yield
    limiter.reset()


@pytest.fixture
def demo_mode(monkeypatch):
    """The live demo deployment (DEMO_MODE=true)."""
    monkeypatch.setattr(settings, "DEMO_MODE", True)


# Hashing is slow on purpose (Argon2); accounts made with add_customer share
# one hash of PASSWORD.
PASSWORD_HASH = hash_password(PASSWORD)


def add_customer(
    db, email: str, *, is_admin: bool = False, is_demo: bool = False
) -> Customer:
    customer = Customer(
        email=email,
        full_name=email.split("@")[0],
        hashed_password=PASSWORD_HASH,
        is_admin=is_admin,
        is_demo=is_demo,
    )
    db.add(customer)
    db.commit()
    return customer


def auth(customer: Customer) -> dict:
    """Headers with a valid token for `customer`, without logging in."""
    token = create_access_token(str(customer.id), demo=customer.is_demo)
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def client(db):
    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def login(client: TestClient, email: str, password: str = PASSWORD) -> dict:
    response = client.post(
        "/auth/login", data={"username": email, "password": password}
    )
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def register(client: TestClient, email: str) -> dict:
    payload = {"email": email, "full_name": "Test User", "password": PASSWORD}
    response = client.post("/auth/register", json=payload)
    assert response.status_code == 201, response.text
    return login(client, email)


@pytest.fixture
def customer_headers(client):
    return register(client, "customer@example.com")


@pytest.fixture
def admin_headers(client, db):
    data = CustomerCreate(
        email="admin@example.com", full_name="Admin", password=PASSWORD
    )
    create_customer(db, data, is_admin=True)
    return login(client, data.email)


@pytest.fixture
def book(client, admin_headers):
    author = client.post(
        "/authors", json={"name": "Ivo Andrić"}, headers=admin_headers
    ).json()
    category = client.post(
        "/categories", json={"name": "Classics"}, headers=admin_headers
    ).json()
    response = client.post(
        "/books",
        json={
            "title": "Na Drini ćuprija",
            "isbn": "9788652139601",
            "price": "14.90",
            "stock": 5,
            "author_id": author["id"],
            "category_ids": [category["id"]],
        },
        headers=admin_headers,
    )
    assert response.status_code == 201, response.text
    return response.json()
