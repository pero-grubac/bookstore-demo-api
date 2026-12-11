"""The demo data, the reset and the check (`python -m app.seed`)."""

from collections import Counter
from datetime import UTC, datetime
from decimal import Decimal
from unittest.mock import MagicMock

import pytest
import redis
from sqlalchemy import select, text
from sqlalchemy.exc import OperationalError

import app.seed.__main__ as cli
from app import seed
from app.core import cache
from app.core.config import settings
from app.core.security import verify_password
from app.features.authors.schemas import AuthorCreate
from app.features.books.schemas import BookCreate
from app.features.categories.schemas import CategoryCreate
from app.features.customers.schemas import CustomerUpdate
from app.features.demo.accounts import DEMO_ADMIN, DEMO_CUSTOMERS, DEMO_PASSWORD
from app.features.demo.models import DemoEvent
from app.models import Author, Book, Category, Customer, Order, SentEmail
from app.seed import data
from tests.conftest import TestingSession, add_customer, login

OWNER = ("owner@example.org", "owner-password-for-tests")


@pytest.fixture
def migrated(db):
    """The test schema (create_all), stamped with Alembic's head revision."""
    db.execute(text("CREATE TABLE alembic_version (version_num VARCHAR(32))"))
    db.execute(
        text("INSERT INTO alembic_version VALUES (:head)"),
        {"head": seed.head_revision()},
    )
    db.commit()
    yield db
    db.execute(text("DROP TABLE alembic_version"))
    db.commit()


@pytest.fixture
def seeded(migrated):
    assert seed.load(migrated)
    return migrated


@pytest.fixture
def owner(monkeypatch):
    monkeypatch.setattr(settings, "OWNER_EMAIL", OWNER[0])
    monkeypatch.setattr(settings, "OWNER_PASSWORD", OWNER[1])
    return OWNER


def snapshot(db) -> dict:
    """Everything a visitor can see, without timestamps and password hashes."""
    db.expire_all()
    return {
        "customers": db.execute(
            select(
                Customer.id,
                Customer.email,
                Customer.full_name,
                Customer.is_admin,
                Customer.is_demo,
            ).order_by(Customer.id)
        ).all(),
        "authors": db.execute(
            select(Author.id, Author.name, Author.bio).order_by(Author.id)
        ).all(),
        "categories": db.execute(
            select(Category.id, Category.name).order_by(Category.id)
        ).all(),
        "books": [
            (b.id, b.title, b.isbn, b.price, b.stock, b.author_id)
            + tuple(c.id for c in b.categories)
            for b in db.scalars(select(Book).order_by(Book.id))
        ],
        "orders": [
            (o.id, o.customer_id, o.status, o.total)
            + tuple((i.book_id, i.quantity, i.unit_price) for i in o.items)
            for o in db.scalars(select(Order).order_by(Order.id))
        ],
        "emails": db.execute(
            select(
                SentEmail.id,
                SentEmail.customer_id,
                SentEmail.order_id,
                SentEmail.recipient,
                SentEmail.subject,
            ).order_by(SentEmail.id)
        ).all(),
    }


# --- Loading ----------------------------------------------------------------


def test_load_seeds_an_empty_database(seeded):
    assert seed.check(seeded) == []
    counts = seed.expected_counts()
    assert counts["books"] == len(data.BOOKS) >= 30
    assert counts["authors"] == 14
    assert counts["categories"] == 10
    assert counts["customers"] == 6


def test_load_leaves_a_database_with_data_alone(migrated):
    add_customer(migrated, "someone@example.com")
    assert seed.load(migrated) is False
    assert migrated.scalar(select(Customer.email)) == "someone@example.com"
    assert migrated.scalar(select(Book.id)) is None


def test_refuses_a_database_without_migrations(db):
    with pytest.raises(seed.SeedError, match="revision none"):
        seed.load(db)
    with pytest.raises(seed.SeedError, match="Run the migrations"):
        seed.reset(db)


def test_refuses_a_database_at_another_revision(migrated):
    migrated.execute(text("UPDATE alembic_version SET version_num = '0001'"))
    migrated.commit()
    with pytest.raises(seed.SeedError, match="revision 0001"):
        seed.load(migrated)
    assert seed.check(migrated)[0].startswith("revision 0001")


# --- Accounts ---------------------------------------------------------------


def test_demo_accounts_and_predictable_ids(seeded):
    rows = seeded.execute(
        select(Customer.id, Customer.email, Customer.is_admin, Customer.is_demo)
    ).all()
    emails = [email for email, _ in DEMO_CUSTOMERS]
    assert [(r.id, r.email, r.is_admin, r.is_demo) for r in rows] == [
        *[(i + 1, email, False, True) for i, email in enumerate(emails)],
        (6, DEMO_ADMIN[0], True, True),
    ]


def test_demo_accounts_sign_in_with_the_public_password(client, seeded):
    headers = login(client, "demo.customer1@example.com", DEMO_PASSWORD)
    orders = client.get("/orders", headers=headers).json()
    expected = sum(1 for order in data.ORDERS if order[0] == 1)
    assert len(orders) == expected
    emails = client.get("/emails", headers=headers).json()
    assert len(emails) == expected

    admin = login(client, DEMO_ADMIN[0], DEMO_PASSWORD)
    assert len(client.get("/orders", headers=admin).json()) == len(data.ORDERS)


def test_no_owner_without_both_settings(monkeypatch, migrated):
    monkeypatch.setattr(settings, "OWNER_EMAIL", OWNER[0])
    monkeypatch.setattr(settings, "OWNER_PASSWORD", "")
    seed.load(migrated)
    assert migrated.scalar(select(Customer).where(Customer.is_demo.is_(False))) is None


def test_owner_account_from_settings(owner, client, seeded):
    account = seeded.scalar(select(Customer).where(Customer.email == owner[0]))
    assert (account.id, account.is_admin, account.is_demo) == (7, True, False)
    assert verify_password(owner[1], account.hashed_password)
    assert seed.check(seeded) == []
    login(client, owner[0], owner[1])


def test_owner_email_is_normalised(monkeypatch, migrated):
    monkeypatch.setattr(settings, "OWNER_EMAIL", "  Owner@Example.ORG ")
    monkeypatch.setattr(settings, "OWNER_PASSWORD", OWNER[1])
    seed.load(migrated)
    assert migrated.scalar(select(Customer.id).where(Customer.email == OWNER[0]))


def test_owner_cannot_be_a_demo_account(monkeypatch, migrated):
    monkeypatch.setattr(settings, "OWNER_EMAIL", DEMO_ADMIN[0])
    monkeypatch.setattr(settings, "OWNER_PASSWORD", OWNER[1])
    with pytest.raises(seed.SeedError, match="demo accounts"):
        seed.load(migrated)


# --- Reset ------------------------------------------------------------------


def test_reset_restores_the_seed_and_is_repeatable(seeded):
    before = snapshot(seeded)
    book = seeded.get(Book, 1)
    book.stock = 11
    seeded.add_all(
        [
            Author(name="Visitor's author", demo_created=True),
            Category(name="Visitor's category", demo_created=True),
            DemoEvent(action="order", client_ip="203.0.113.9"),
        ]
    )
    seeded.delete(seeded.get(Order, 1))
    seeded.commit()
    assert seed.check(seeded) != []

    seed.reset(seeded)
    assert seed.check(seeded) == []
    assert snapshot(seeded) == before

    seed.reset(seeded)
    assert snapshot(seeded) == before


def test_reset_seeds_an_empty_database(migrated):
    seed.reset(migrated)
    assert seed.check(migrated) == []


def test_reset_is_all_or_nothing(monkeypatch, seeded):
    before = snapshot(seeded)
    broken = [*data.ORDERS, (1, (0, 1), "pending", [("No such book", 1)])]
    monkeypatch.setattr(data, "ORDERS", broken)
    with pytest.raises(KeyError):
        seed.reset(seeded)
    monkeypatch.undo()
    assert snapshot(seeded) == before
    assert seed.check(seeded) == []


def test_reset_only_in_demo_mode_or_development(monkeypatch, seeded):
    monkeypatch.setattr(settings, "ENVIRONMENT", "production")
    with pytest.raises(seed.SeedError, match="Refusing to reset"):
        seed.reset(seeded)
    assert seed.check(seeded) == []

    monkeypatch.setattr(settings, "DEMO_MODE", True)
    seed.reset(seeded)


def test_reset_can_require_the_owner(seeded):
    with pytest.raises(seed.SeedError, match="OWNER_EMAIL and OWNER_PASSWORD"):
        seed.reset(seeded, require_owner=True)
    assert seed.check(seeded) == []


def test_reset_with_the_owner(owner, seeded):
    seed.reset(seeded, require_owner=True)
    assert seed.check(seeded) == []


# --- The data ---------------------------------------------------------------


def test_seed_text_passes_the_demo_rules(demo_mode):
    for name in data.CATEGORIES:
        CategoryCreate(name=name)
    for name, bio in data.AUTHORS.items():
        AuthorCreate(name=name, bio=bio)
    for index, (title, _, year, price, _, description) in enumerate(data.BOOKS):
        BookCreate(
            title=title,
            isbn=seed.isbn(index + 1),
            description=description,
            price=Decimal(price),
            stock=seed.initial_stock(index),
            published_year=year,
            author_id=1,
        )
    for _, full_name in [*DEMO_CUSTOMERS, DEMO_ADMIN]:
        CustomerUpdate(full_name=full_name)


def test_books_fit_the_demo_ranges():
    titles = [book[0] for book in data.BOOKS]
    assert len(set(titles)) == len(titles)
    for index, (_, author, _, price, categories, _) in enumerate(data.BOOKS):
        assert author in data.AUTHORS
        assert set(categories) <= set(data.CATEGORIES)
        assert settings.DEMO_MIN_PRICE <= Decimal(price) <= settings.DEMO_MAX_PRICE
        stock = seed.initial_stock(index)
        assert 280 <= stock <= 320
        assert settings.DEMO_MIN_STOCK <= stock <= settings.DEMO_MAX_STOCK
    used = {name for book in data.BOOKS for name in book[4]}
    assert used == set(data.CATEGORIES)


def test_isbns_are_valid_and_unique():
    isbns = [seed.isbn(n) for n in range(1, len(data.BOOKS) + 1)]
    assert len(set(isbns)) == len(isbns)
    for value in isbns:
        assert len(value) == 13 and value.isdigit()
        weights = [1, 3] * 6 + [1]
        assert sum(int(d) * w for d, w in zip(value, weights, strict=True)) % 10 == 0


def test_orders_follow_the_demo_limits():
    statuses = Counter(order[2] for order in data.ORDERS)
    assert set(statuses) == {"pending", "paid", "shipped", "cancelled"}
    for number, _, _, lines in data.ORDERS:
        assert 1 <= number <= len(DEMO_CUSTOMERS)
        assert len(lines) <= settings.DEMO_MAX_ITEMS_PER_ORDER
        assert all(q <= settings.DEMO_MAX_QUANTITY_PER_ITEM for _, q in lines)
    ages = [days * 24 + hours for _, (days, hours), _, _ in data.ORDERS]
    assert ages == sorted(ages, reverse=True), "oldest first, so ids follow time"


def test_orders_stock_and_emails_are_consistent(seeded):
    now = datetime.now(UTC)
    ordered = Counter()
    orders = seeded.scalars(select(Order).order_by(Order.id)).all()
    assert len(orders) == len(data.ORDERS)
    for order, (number, _, status, lines) in zip(orders, data.ORDERS, strict=True):
        assert (order.customer_id, order.status) == (number, status)
        assert order.total == sum(i.unit_price * i.quantity for i in order.items)
        assert [(i.book.title, i.quantity) for i in order.items] == lines
        assert order.created_at.replace(tzinfo=UTC) < now
        if status != "cancelled":
            ordered.update({i.book_id: i.quantity for i in order.items})

        (email,) = seeded.scalars(
            select(SentEmail).where(SentEmail.order_id == order.id)
        ).all()
        assert email.customer_id == order.customer_id
        assert email.recipient == order.customer.email
        assert email.subject == f"Order #{order.id} confirmed"
        assert "Status: pending" in email.body
        assert email.sent_at > order.created_at

    for index, book in enumerate(seeded.scalars(select(Book).order_by(Book.id))):
        assert book.stock == seed.initial_stock(index) - ordered[book.id]


# --- Cache and command line -------------------------------------------------


def test_clearing_the_cache_never_fails(monkeypatch):
    monkeypatch.setattr(cache, "_skip_until", 0.0)
    monkeypatch.setattr(cache, "client", None)
    assert "not configured" in seed.clear_book_cache()

    working = MagicMock()
    working.scan_iter.return_value = iter(["books:1", "books:2"])
    monkeypatch.setattr(cache, "client", working)
    assert seed.clear_book_cache() == "Cache: cleared 2 book entries"
    working.scan_iter.assert_called_once_with(match="books:*", count=500)
    working.delete.assert_called_once_with("books:1", "books:2")

    broken = MagicMock()
    broken.scan_iter.side_effect = redis.ConnectionError("down")
    monkeypatch.setattr(cache, "client", broken)
    assert "not reachable" in seed.clear_book_cache()


def test_command_line(monkeypatch, capsys, migrated):
    monkeypatch.setattr(cli, "SessionLocal", TestingSession)

    assert cli.main(["check"]) == 1
    assert cli.main([]) == 0
    assert "Seeded" in capsys.readouterr().out
    assert cli.main(["load"]) == 0
    assert "nothing changed" in capsys.readouterr().out
    assert cli.main(["check"]) == 0

    assert cli.main(["reset"]) == 2
    assert "--yes" in capsys.readouterr().err
    assert cli.main(["reset", "--yes", "--require-owner"]) == 1
    assert "OWNER_EMAIL" in capsys.readouterr().err
    assert cli.main(["reset", "--yes"]) == 0
    assert "Cache: not configured" in capsys.readouterr().out
    assert cli.main(["check"]) == 0


def test_command_line_reports_database_errors(monkeypatch, capsys, migrated):
    monkeypatch.setattr(cli, "SessionLocal", TestingSession)

    def locked(db, **_):
        raise OperationalError("TRUNCATE", {}, Exception("lock timeout"))

    monkeypatch.setattr(cli, "reset", locked)
    assert cli.main(["reset", "--yes"]) == 1
    assert capsys.readouterr().err.strip() == (
        "Database error, nothing changed: lock timeout"
    )
