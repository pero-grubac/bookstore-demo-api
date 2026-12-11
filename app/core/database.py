from collections.abc import Iterator
from typing import Annotated, Any

from fastapi import Depends
from sqlalchemy import MetaData, create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import Settings, settings

# Predictable constraint names keep Alembic migrations stable.
NAMING_CONVENTION = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


class Base(DeclarativeBase):
    metadata = MetaData(naming_convention=NAMING_CONVENTION)


def connect_args(config: Settings) -> dict[str, Any]:
    """psycopg connection options (PostgreSQL only)."""
    if not config.is_postgres:
        return {}
    args: dict[str, Any] = {"connect_timeout": config.DATABASE_CONNECT_TIMEOUT_SECONDS}
    if config.DATABASE_SSLMODE:
        args["sslmode"] = config.DATABASE_SSLMODE
    if not config.DATABASE_PREPARED_STATEMENTS:
        args["prepare_threshold"] = None
    return args


def engine_options(config: Settings) -> dict[str, Any]:
    """Engine options for a small, pooled database that may be asleep.

    Connections are checked before use and recycled, because the database and
    the network path to it may drop idle connections.
    """
    options: dict[str, Any] = {
        "pool_pre_ping": True,
        "connect_args": connect_args(config),
    }
    if config.is_postgres:
        options |= {
            "pool_size": config.DATABASE_POOL_SIZE,
            "max_overflow": config.DATABASE_MAX_OVERFLOW,
            "pool_timeout": config.DATABASE_POOL_TIMEOUT_SECONDS,
            "pool_recycle": config.DATABASE_POOL_RECYCLE_SECONDS,
        }
    return options


engine = create_engine(settings.DATABASE_URL, **engine_options(settings))
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def get_db() -> Iterator[Session]:
    with SessionLocal() as db:
        yield db


DbSession = Annotated[Session, Depends(get_db)]
