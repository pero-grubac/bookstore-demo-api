"""Demo data: load it into an empty database, reset the live demo to it and
check the result. The command line is in `app/seed/__main__.py`.

Everything is built with the ORM in one transaction: a reset either replaces
all data or changes nothing.
"""

from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path

from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from alembic.config import Config
from alembic.runtime.migration import MigrationContext
from alembic.script import ScriptDirectory
from app.core import cache
from app.core.config import settings
from app.core.security import hash_password
from app.features.demo.accounts import DEMO_ADMIN, DEMO_CUSTOMERS, DEMO_PASSWORD
from app.features.orders.models import OrderStatus
from app.features.orders.tasks import render_confirmation
from app.models import (
    Author,
    Base,
    Book,
    Category,
    Customer,
    Order,
    OrderItem,
    SentEmail,
)
from app.seed import data

ALEMBIC_INI = Path(__file__).resolve().parents[2] / "alembic.ini"
# Seeded stock is 280-320 per book (before the seeded orders take theirs).
BASE_STOCK = 280
# A reset waits at most this long for other transactions to release the
# tables, then fails (and is retried at the next scheduled run).
LOCK_TIMEOUT = "15s"


class SeedError(Exception):
    """The seed or reset refused to run, or the check failed."""


# --- Database state ---------------------------------------------------------


def head_revision() -> str:
    return ScriptDirectory.from_config(Config(str(ALEMBIC_INI))).get_current_head()


def current_revision(db: Session) -> str | None:
    return MigrationContext.configure(db.connection()).get_current_revision()


def require_head(db: Session) -> None:
    """Refuse to touch a database that is not migrated to this code's schema."""
    current, head = current_revision(db), head_revision()
    if current != head:
        raise SeedError(
            f"The database is at revision {current or 'none'}, this code expects "
            f"{head}. Run the migrations first."
        )


def is_empty(db: Session) -> bool:
    return all(
        db.scalar(select(func.count()).select_from(model)) == 0
        for model in (Customer, Author, Category, Book, Order)
    )


# --- Building the data ------------------------------------------------------


def isbn(number: int) -> str:
    """A made-up ISBN-13 with a valid check digit."""
    digits = f"97800000{number:04d}"
    total = sum(int(d) * (3 if i % 2 else 1) for i, d in enumerate(digits))
    return digits + str((10 - total % 10) % 10)


def initial_stock(index: int) -> int:
    return BASE_STOCK + (index * 13) % 41


def owner_configured() -> bool:
    return bool(settings.OWNER_EMAIL and settings.OWNER_PASSWORD)


def _owner(created_at: datetime) -> Customer | None:
    if not owner_configured():
        return None
    email = settings.OWNER_EMAIL.strip().lower()
    demo_emails = {e for e, _ in DEMO_CUSTOMERS} | {DEMO_ADMIN[0]}
    if email in demo_emails:
        raise SeedError("OWNER_EMAIL must not be one of the demo accounts")
    return Customer(
        email=email,
        full_name="Store Owner",
        hashed_password=hash_password(settings.OWNER_PASSWORD),
        is_admin=True,
        is_demo=False,
        created_at=created_at,
    )


def build(db: Session, now: datetime | None = None) -> None:
    """Add the demo accounts, the catalog and the orders (not committed).

    Ids are predictable in an empty database: demo.customer1-5 are 1-5, the
    demo admin 6 and the owner, if configured, 7.
    """
    now = now or datetime.now(UTC)
    joined = now - timedelta(days=35)

    password_hash = hash_password(DEMO_PASSWORD)
    customers = [
        Customer(
            email=email,
            full_name=name,
            hashed_password=password_hash,
            is_demo=True,
            created_at=joined,
        )
        for email, name in DEMO_CUSTOMERS
    ]
    admin = Customer(
        email=DEMO_ADMIN[0],
        full_name=DEMO_ADMIN[1],
        hashed_password=password_hash,
        is_admin=True,
        is_demo=True,
        created_at=joined,
    )
    db.add_all([*customers, admin])
    if owner := _owner(joined):
        db.add(owner)

    categories = {name: Category(name=name) for name in data.CATEGORIES}
    authors = {
        name: Author(name=name, bio=bio, created_at=joined)
        for name, bio in data.AUTHORS.items()
    }
    books = {
        title: Book(
            title=title,
            isbn=isbn(index + 1),
            description=description,
            price=Decimal(price),
            stock=initial_stock(index),
            published_year=year,
            author=authors[author],
            categories=[categories[name] for name in category_names],
        )
        for index, (title, author, year, price, category_names, description) in (
            enumerate(data.BOOKS)
        )
    }
    db.add_all(categories.values())
    db.add_all(authors.values())
    db.add_all(books.values())

    for number, (days, hours), status, lines in data.ORDERS:
        customer = customers[number - 1]
        created_at = now - timedelta(days=days, hours=hours)
        items = [
            OrderItem(
                book=books[title], quantity=quantity, unit_price=books[title].price
            )
            for title, quantity in lines
        ]
        order = Order(
            customer=customer,
            status=OrderStatus.PENDING,
            items=items,
            total=sum((i.unit_price * i.quantity for i in items), Decimal("0.00")),
            created_at=created_at,
        )
        db.add(order)
        db.flush()  # the e-mail shows the order's id

        # The confirmation as the worker records it, while still pending.
        subject, body, html = render_confirmation(order, customer)
        db.add(
            SentEmail(
                customer_id=customer.id,
                order_id=order.id,
                recipient=customer.email,
                subject=subject,
                body=body,
                html_body=html,
                sent_at=created_at + timedelta(seconds=5),
            )
        )
        order.status = OrderStatus(status)
        if order.status != OrderStatus.CANCELLED:
            for item in items:
                item.book.stock -= item.quantity
    db.flush()


def expected_counts() -> dict[str, int]:
    """Rows per table right after a seed or reset."""
    return {
        "customers": len(DEMO_CUSTOMERS) + 1 + owner_configured(),
        "authors": len(data.AUTHORS),
        "categories": len(data.CATEGORIES),
        "books": len(data.BOOKS),
        "book_categories": sum(len(book[4]) for book in data.BOOKS),
        "orders": len(data.ORDERS),
        "order_items": sum(len(order[3]) for order in data.ORDERS),
        "sent_emails": len(data.ORDERS),
        "demo_events": 0,
    }


# --- Commands ---------------------------------------------------------------


def load(db: Session) -> bool:
    """Seed an empty database. Returns False (and changes nothing) otherwise."""
    require_head(db)
    if not is_empty(db):
        return False
    build(db)
    db.commit()
    return True


def empty_tables(db: Session) -> None:
    tables = Base.metadata.sorted_tables
    dialect = db.get_bind().dialect
    if dialect.name == "postgresql":
        names = ", ".join(dialect.identifier_preparer.quote(t.name) for t in tables)
        db.execute(text(f"SET LOCAL lock_timeout = '{LOCK_TIMEOUT}'"))
        db.execute(text(f"TRUNCATE {names} RESTART IDENTITY CASCADE"))
    else:
        for table in reversed(tables):
            db.execute(table.delete())
    # The session may still hold rows loaded before; they are gone now.
    db.expunge_all()


def reset(db: Session, *, require_owner: bool = False) -> None:
    """Replace all data with the demo data, in one transaction.

    Only for a demo or development database. Empties every table of the
    schema (not `alembic_version`), restarts the ids and seeds again.
    """
    if not (settings.DEMO_MODE or settings.ENVIRONMENT == "development"):
        raise SeedError(
            "Refusing to reset: set DEMO_MODE=true (the live demo database) or "
            "use a development environment"
        )
    if require_owner and not owner_configured():
        raise SeedError("OWNER_EMAIL and OWNER_PASSWORD must both be set")
    require_head(db)
    try:
        empty_tables(db)
        build(db)
        db.commit()
    except Exception:
        db.rollback()
        raise


def clear_book_cache() -> str:
    """Drop cached book details. Never fails: the cache expires on its own."""
    if cache.client is None:
        return "Cache: not configured, nothing to clear"
    deleted = cache.delete_matching("books:*")
    if deleted is None:
        return (
            "Cache: Redis not reachable, not cleared "
            f"(entries expire within {settings.CACHE_TTL_SECONDS} s)"
        )
    return f"Cache: cleared {deleted} book entries"


def check(db: Session) -> list[str]:
    """What differs from a freshly seeded database (empty list: all good)."""
    current, head = current_revision(db), head_revision()
    found = (
        [f"revision {current or 'none'}, expected {head}"] if current != head else []
    )
    tables = Base.metadata.tables
    for name, expected in expected_counts().items():
        count = db.scalar(select(func.count()).select_from(tables[name]))
        if count != expected:
            found.append(f"{name}: {count} rows, expected {expected}")
    return found
