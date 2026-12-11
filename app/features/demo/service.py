"""Demo rules that need the database: caps per window and order limits.

Two layers, both enforced here on the server:

- the deployment's DEMO_MODE: limits and caps for everyone;
- demo accounts (`customers.is_demo`): actions they may not do at all, in any
  mode (see `deny_demo_account`).

Caps are counted in `demo_events`. Two requests racing for the last free slot
may both pass; the caps are a brake on abuse, not an exact quota.
"""

import enum
from dataclasses import dataclass

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.exceptions import DemoDeniedError, DemoLimitError
from app.features.customers.models import Customer
from app.features.demo.models import DemoEvent
from app.features.orders.models import Order, OrderStatus

OPEN_STATUSES = (OrderStatus.PENDING, OrderStatus.PAID)


class DemoAction(enum.StrEnum):
    ORDER = "order"
    AUTHOR = "author"
    BOOK = "book"
    CATEGORY = "category"


@dataclass(frozen=True)
class Actor:
    """Who makes a change, and from which address."""

    customer: Customer
    client_ip: str | None = None


def deny_demo_account(customer: Customer, reason: str) -> None:
    """Refuse an action to demo accounts (403 "Not available in the demo")."""
    if customer.is_demo:
        raise DemoDeniedError(reason)


def _count(
    db: Session,
    action: DemoAction,
    customer_id: int | None = None,
    client_ip: str | None = None,
) -> int:
    stmt = select(func.count()).select_from(DemoEvent)
    stmt = stmt.where(DemoEvent.action == action)
    if customer_id is not None:
        stmt = stmt.where(DemoEvent.customer_id == customer_id)
    if client_ip is not None:
        stmt = stmt.where(DemoEvent.client_ip == client_ip)
    return db.scalar(stmt)


def _record(db: Session, action: DemoAction, actor: Actor) -> None:
    """Count one creation; committed together with the created row."""
    db.add(
        DemoEvent(
            action=action, customer_id=actor.customer.id, client_ip=actor.client_ip
        )
    )


def _catalog_cap(action: DemoAction) -> tuple[int, str]:
    return {
        DemoAction.AUTHOR: (settings.DEMO_MAX_NEW_AUTHORS, "new authors"),
        DemoAction.BOOK: (settings.DEMO_MAX_NEW_BOOKS, "new books"),
        DemoAction.CATEGORY: (settings.DEMO_MAX_NEW_CATEGORIES, "new categories"),
    }[action]


def track_creation(db: Session, action: DemoAction, actor: Actor | None) -> None:
    """In demo mode, check the cap for a new author, book or category and
    count it. Call it before committing the new row."""
    if actor is None or not settings.DEMO_MODE:
        return
    limit, what = _catalog_cap(action)
    if _count(db, action) >= limit:
        raise DemoLimitError(f"at most {limit} {what} between resets")
    _record(db, action, actor)


def check_order(db: Session, actor: Actor | None, quantities: dict[int, int]) -> None:
    """In demo mode, check the order limits and count the order. Call it
    before committing the order."""
    if actor is None or not settings.DEMO_MODE:
        return
    customer = actor.customer

    if len(quantities) > settings.DEMO_MAX_ITEMS_PER_ORDER:
        raise DemoLimitError(
            f"at most {settings.DEMO_MAX_ITEMS_PER_ORDER} different books per order"
        )
    if max(quantities.values()) > settings.DEMO_MAX_QUANTITY_PER_ITEM:
        raise DemoLimitError(
            f"at most {settings.DEMO_MAX_QUANTITY_PER_ITEM} copies of a book "
            "per order"
        )

    open_orders = db.scalar(
        select(func.count())
        .select_from(Order)
        .where(Order.customer_id == customer.id, Order.status.in_(OPEN_STATUSES))
    )
    if open_orders >= settings.DEMO_MAX_OPEN_ORDERS_PER_ACCOUNT:
        raise DemoLimitError(
            f"at most {settings.DEMO_MAX_OPEN_ORDERS_PER_ACCOUNT} open (pending "
            "or paid) orders per account"
        )

    caps = [
        (
            {"customer_id": customer.id},
            settings.DEMO_MAX_ORDERS_PER_ACCOUNT,
            "orders per account between resets",
        ),
        ({}, settings.DEMO_MAX_ORDERS_TOTAL, "orders in the demo between resets"),
    ]
    if actor.client_ip:
        caps.insert(
            1,
            (
                {"client_ip": actor.client_ip},
                settings.DEMO_MAX_ORDERS_PER_IP,
                "orders from one address between resets",
            ),
        )
    for filters, limit, what in caps:
        if _count(db, DemoAction.ORDER, **filters) >= limit:
            raise DemoLimitError(f"at most {limit} {what}")

    _record(db, DemoAction.ORDER, actor)
