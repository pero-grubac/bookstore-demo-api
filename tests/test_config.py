import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.core.config import DEFAULT_SECRET_KEY, Settings
from app.core.database import connect_args, engine_options
from app.main import add_cors

STRONG_SECRET = "x" * 40
POSTGRES_URL = "postgresql+psycopg://user:pass@db.example.org/app"


def make_settings(**values) -> Settings:
    return Settings(_env_file=None, **values)


@pytest.mark.parametrize(
    "url",
    [
        "postgres://user:pass@host/db?sslmode=require",
        "postgresql://user:pass@host/db?sslmode=require",
    ],
)
def test_plain_postgres_urls_use_psycopg(url):
    config = make_settings(DATABASE_URL=url)

    assert config.DATABASE_URL == (
        "postgresql+psycopg://user:pass@host/db?sslmode=require"
    )


def test_cors_origins_are_split_and_trimmed():
    config = make_settings(
        CORS_ORIGINS=" https://a.example.org/ , https://b.example.org,"
    )

    assert config.CORS_ORIGINS == ["https://a.example.org", "https://b.example.org"]


@pytest.mark.parametrize("secret", [DEFAULT_SECRET_KEY, "too-short"])
def test_production_requires_a_real_secret_key(secret):
    with pytest.raises(ValidationError, match="SECRET_KEY"):
        make_settings(
            ENVIRONMENT="production", SECRET_KEY=secret, DATABASE_SSLMODE="require"
        )


def test_production_requires_ssl_to_the_database():
    with pytest.raises(ValidationError, match="DATABASE_SSLMODE"):
        make_settings(ENVIRONMENT="production", SECRET_KEY=STRONG_SECRET)


def test_valid_production_settings():
    config = make_settings(
        ENVIRONMENT="production",
        SECRET_KEY=STRONG_SECRET,
        DATABASE_SSLMODE="require",
    )

    assert config.ENVIRONMENT == "production"


def test_engine_options_for_a_pooled_postgres():
    config = make_settings(
        DATABASE_URL=POSTGRES_URL,
        DATABASE_SSLMODE="require",
        DATABASE_PREPARED_STATEMENTS=False,
        DATABASE_POOL_SIZE=3,
        DATABASE_MAX_OVERFLOW=2,
    )

    options = engine_options(config)

    assert options["pool_pre_ping"] is True
    assert options["pool_size"] == 3
    assert options["max_overflow"] == 2
    assert options["pool_recycle"] == config.DATABASE_POOL_RECYCLE_SECONDS
    assert options["connect_args"] == {
        "connect_timeout": config.DATABASE_CONNECT_TIMEOUT_SECONDS,
        "sslmode": "require",
        "prepare_threshold": None,
    }


def test_engine_options_leave_prepared_statements_on_by_default():
    assert "prepare_threshold" not in connect_args(
        make_settings(DATABASE_URL=POSTGRES_URL)
    )


def test_sqlite_gets_no_postgres_options():
    options = engine_options(make_settings(DATABASE_URL="sqlite://"))

    assert options == {"pool_pre_ping": True, "connect_args": {}}


def cors_client(**values) -> TestClient:
    app = FastAPI()
    add_cors(app, make_settings(**values))

    @app.get("/ping")
    def ping():
        return {"ok": True}

    return TestClient(app)


def preflight(client: TestClient, origin: str):
    return client.options(
        "/ping",
        headers={
            "Origin": origin,
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "authorization,content-type",
        },
    )


def test_cors_allows_the_configured_origin():
    client = cors_client(
        ENVIRONMENT="production",
        SECRET_KEY=STRONG_SECRET,
        DATABASE_SSLMODE="require",
        CORS_ORIGINS="https://frontend.example.org",
    )

    response = preflight(client, "https://frontend.example.org")

    assert response.status_code == 200
    allowed = response.headers["access-control-allow-origin"]
    assert allowed == "https://frontend.example.org"
    assert "access-control-allow-credentials" not in response.headers


@pytest.mark.parametrize(
    "origin",
    [
        "https://evil.example.org",
        "https://frontend.example.org.evil.example",
        "http://localhost:5173",
    ],
)
def test_cors_rejects_other_origins_in_production(origin):
    client = cors_client(
        ENVIRONMENT="production",
        SECRET_KEY=STRONG_SECRET,
        DATABASE_SSLMODE="require",
        CORS_ORIGINS="https://frontend.example.org",
    )

    response = preflight(client, origin)

    assert response.status_code == 400
    assert "access-control-allow-origin" not in response.headers


@pytest.mark.parametrize(
    "origin", ["http://localhost:5173", "http://127.0.0.1:4173", "http://localhost"]
)
def test_cors_allows_localhost_in_development(origin):
    client = cors_client(ENVIRONMENT="development")

    response = preflight(client, origin)

    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == origin


def test_cors_rejects_lookalike_localhost_in_development():
    client = cors_client(ENVIRONMENT="development")

    response = preflight(client, "http://localhost.evil.example")

    assert response.status_code == 400
