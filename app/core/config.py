from decimal import Decimal
from typing import Annotated, Literal

from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

DEFAULT_SECRET_KEY = "change-me"
SSL_MODES_WITH_ENCRYPTION = {"require", "verify-ca", "verify-full"}


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    PROJECT_NAME: str = "Bookstore API"

    # "production" turns on the startup checks below (Render sets it).
    ENVIRONMENT: Literal["development", "production"] = "development"

    # Public live demo: registration off, text rules, limits and caps, rate
    # limits, and no SMTP (e-mails are recorded in `sent_emails` instead).
    # Demo *accounts* (customers.is_demo) are restricted in any mode.
    DEMO_MODE: bool = False

    # Demo limits (DEMO_MODE only). A "window" is the time between two resets
    # of the demo data; the reset starts a new one.
    DEMO_ACCESS_TOKEN_EXPIRE_MINUTES: int = 60
    DEMO_MAX_QUANTITY_PER_ITEM: int = 3
    DEMO_MAX_ITEMS_PER_ORDER: int = 5
    DEMO_MAX_OPEN_ORDERS_PER_ACCOUNT: int = 15
    DEMO_MAX_ORDERS_PER_ACCOUNT: int = 40
    DEMO_MAX_ORDERS_PER_IP: int = 10
    DEMO_MAX_ORDERS_TOTAL: int = 200
    DEMO_MAX_NEW_AUTHORS: int = 30
    DEMO_MAX_NEW_BOOKS: int = 30
    DEMO_MAX_NEW_CATEGORIES: int = 15
    # What a demo admin may set on a book.
    DEMO_MIN_STOCK: int = 10
    DEMO_MAX_STOCK: int = 500
    DEMO_MIN_PRICE: Decimal = Decimal("1.00")
    DEMO_MAX_PRICE: Decimal = Decimal("200.00")
    # Per client IP, in memory (one process).
    DEMO_LOGIN_RATE_PER_MINUTE: int = 10
    DEMO_WRITE_RATE_PER_MINUTE: int = 30
    DEMO_MAX_BODY_BYTES: int = 16_384

    DATABASE_URL: str = (
        "postgresql+psycopg://bookstore:bookstore@localhost:5432/bookstore"
    )
    # libpq sslmode (e.g. "require"); empty keeps the URL's own setting.
    DATABASE_SSLMODE: str = ""
    # Turn off behind a transaction-mode pooler such as PgBouncer.
    DATABASE_PREPARED_STATEMENTS: bool = True
    DATABASE_POOL_SIZE: int = 5
    DATABASE_MAX_OVERFLOW: int = 5
    DATABASE_POOL_TIMEOUT_SECONDS: int = 10
    DATABASE_POOL_RECYCLE_SECONDS: int = 300
    DATABASE_CONNECT_TIMEOUT_SECONDS: int = 10

    # Leave empty to disable caching.
    REDIS_URL: str = "redis://localhost:6379/0"
    CACHE_TTL_SECONDS: int = 60

    # Locally Celery uses a separate Redis database from the cache; the live
    # demo uses one database for both (the keys never collide).
    CELERY_BROKER_URL: str = "redis://localhost:6379/1"

    # Mailpit in development (no auth / TLS). Never used in demo mode.
    SMTP_HOST: str = "localhost"
    SMTP_PORT: int = 1025
    MAIL_FROM: str = "Bookstore <orders@bookstore.dev>"

    SECRET_KEY: str = DEFAULT_SECRET_KEY
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60

    # Exact origins allowed to call the API from a browser, comma-separated
    # (e.g. the GitHub Pages origin). In development, localhost is allowed too.
    CORS_ORIGINS: Annotated[list[str], NoDecode] = []

    # The owner's admin account (not a demo account), created by the seed and
    # by every reset. From secrets only; leave empty to create no owner.
    OWNER_EMAIL: str = ""
    OWNER_PASSWORD: str = ""

    @field_validator("DATABASE_URL")
    @classmethod
    def use_psycopg_driver(cls, url: str) -> str:
        """Accept plain `postgres://` / `postgresql://` URLs as hosts show them."""
        for prefix in ("postgres://", "postgresql://"):
            if url.startswith(prefix):
                return "postgresql+psycopg://" + url.removeprefix(prefix)
        return url

    @field_validator("CORS_ORIGINS", mode="before")
    @classmethod
    def split_origins(cls, value: str | list[str]) -> list[str]:
        items = value.split(",") if isinstance(value, str) else value
        return [item.strip().rstrip("/") for item in items if item.strip()]

    @model_validator(mode="after")
    def check_production(self) -> "Settings":
        if self.ENVIRONMENT != "production":
            return self
        if self.SECRET_KEY == DEFAULT_SECRET_KEY or len(self.SECRET_KEY) < 32:
            raise ValueError("SECRET_KEY must be set to a long random value")
        if self.DATABASE_SSLMODE not in SSL_MODES_WITH_ENCRYPTION:
            raise ValueError(
                "DATABASE_SSLMODE must be one of "
                f"{sorted(SSL_MODES_WITH_ENCRYPTION)} in production"
            )
        return self

    @property
    def is_postgres(self) -> bool:
        return self.DATABASE_URL.startswith("postgresql")


settings = Settings()
