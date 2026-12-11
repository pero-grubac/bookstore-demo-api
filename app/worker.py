"""Celery application (Redis as broker).

Start a worker with:
    celery -A app.worker:celery_app worker --loglevel=info
"""

import redis
from celery import Celery
from redis.backoff import NoBackoff
from redis.retry import Retry

from app.core.config import settings

celery_app = Celery(
    "bookstore",
    broker=settings.CELERY_BROKER_URL,
    include=["app.features.orders.tasks"],
)
celery_app.conf.update(
    task_ignore_result=True,  # tasks only have side effects, no result backend
    broker_connection_retry_on_startup=True,
    # If Redis is down, fail fast instead of blocking the HTTP request.
    task_publish_retry=False,
    broker_connection_timeout=2,
    broker_transport_options={"socket_connect_timeout": 2, "socket_timeout": 2},
)


_broker_client: redis.Redis | None = None


def broker_ping() -> bool:
    """Whether the broker (Redis) answers; used by /health, never raises."""
    global _broker_client
    try:
        if _broker_client is None:
            _broker_client = redis.Redis.from_url(
                settings.CELERY_BROKER_URL,
                socket_connect_timeout=0.5,
                socket_timeout=0.5,
                retry=Retry(NoBackoff(), 0),
            )
        return bool(_broker_client.ping())
    except (redis.RedisError, ValueError):
        return False
