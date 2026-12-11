import pytest
from sqlalchemy.exc import OperationalError

from app.core.database import get_db
from app.main import app


@pytest.fixture
def services(monkeypatch):
    """Redis (cache) and broker both up; tests switch them off as needed."""
    state = {"redis": True, "broker": True}
    monkeypatch.setattr("app.main.cache.ping", lambda: state["redis"])
    monkeypatch.setattr("app.main.broker_ping", lambda: state["broker"])
    return state


def test_health_ok(client, services):
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "database": "ok",
        "redis": "ok",
        "broker": "ok",
    }


def test_redis_and_broker_down_is_degraded_not_failed(client, services):
    services["redis"] = services["broker"] = False

    response = client.get("/health")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "degraded"
    assert body["database"] == "ok"
    assert body["redis"] == body["broker"] == "unavailable"


class BrokenSession:
    def execute(self, *args, **kwargs):
        raise OperationalError("SELECT 1", {}, Exception("connection refused"))


def test_database_down_answers_503(client, services):
    app.dependency_overrides[get_db] = lambda: BrokenSession()

    response = client.get("/health")

    assert response.status_code == 503
    assert response.json()["status"] == "unavailable"
    assert response.json()["database"] == "unavailable"


def test_root_redirects_to_swagger_with_absolute_url(client):
    response = client.get("/", follow_redirects=False)

    assert response.status_code == 307
    assert response.headers["location"] == "http://testserver/docs"
