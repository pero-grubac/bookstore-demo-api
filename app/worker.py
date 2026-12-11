"""Celery application (Redis as broker).

Start a worker with:
    celery -A app.worker:celery_app worker --loglevel=info
"""

import logging
import time

import redis
from celery import Celery, Task
from kombu.exceptions import OperationalError
from redis.backoff import NoBackoff
from redis.retry import Retry

from app.core.config import settings

logger = logging.getLogger(__name__)

# After the broker fails, it is skipped for this long, so requests are not
# slowed down by a timeout each time.
RETRY_AFTER_SECONDS = 30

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


_skip_until = 0.0


def enqueue(task: Task, *args) -> bool:
    """Queue a task without ever holding up the request for long.

    A quick PING (0.5 s timeout) comes first; if the broker is down, the task
    is skipped and logged, and the broker is not tried again for
    RETRY_AFTER_SECONDS. Returns whether the task was queued.
    """
    global _skip_until
    if time.monotonic() < _skip_until:
        logger.warning("Broker unavailable, %s%s not queued", task.name, args)
        return False
    if broker_ping():
        try:
            task.delay(*args)
            return True
        except OperationalError:
            logger.exception("Could not queue %s%s", task.name, args)
    else:
        logger.warning("Broker unavailable, %s%s not queued", task.name, args)
    _skip_until = time.monotonic() + RETRY_AFTER_SECONDS
    return False
