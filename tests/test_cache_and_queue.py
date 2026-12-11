"""Cached books stay correct after catalog edits; orders don't wait for a
broker that is down."""

import logging
from decimal import Decimal

import pytest
from kombu.exceptions import OperationalError

from app import worker
from app.features.authors.models import Author
from app.features.books.models import Book
from app.features.categories.models import Category
from tests.conftest import add_customer, auth


@pytest.fixture
def fake_redis(monkeypatch):
    """The cache module backed by a dict, as if Redis were running."""
    store = {}
    monkeypatch.setattr("app.core.cache.get", store.get)
    monkeypatch.setattr(
        "app.core.cache.set", lambda key, value, ttl=60: store.__setitem__(key, value)
    )
    monkeypatch.setattr(
        "app.core.cache.delete", lambda *keys: [store.pop(k, None) for k in keys]
    )
    return store


@pytest.fixture
def setup(db):
    admin = add_customer(db, "admin@example.com", is_admin=True)
    author = Author(name="Lav Tolstoj")
    category = Category(name="Clasics")
    book = Book(
        title="War and Peace",
        isbn="9780000000001",
        price=Decimal("15.00"),
        stock=100,
        author=author,
        categories=[category],
    )
    db.add(book)
    db.commit()
    return auth(admin), author, category, book


def test_book_details_are_cached(client, fake_redis, setup):
    headers, _, _, book = setup

    client.get(f"/books/{book.id}", headers=headers)

    assert fake_redis[f"books:{book.id}"]["title"] == "War and Peace"


def test_renaming_an_author_refreshes_cached_books(client, fake_redis, setup):
    headers, author, _, book = setup
    client.get(f"/books/{book.id}", headers=headers)

    client.patch(f"/authors/{author.id}", json={"name": "Leo Tolstoy"}, headers=headers)

    response = client.get(f"/books/{book.id}", headers=headers)
    assert response.json()["author"]["name"] == "Leo Tolstoy"


def test_renaming_a_category_refreshes_cached_books(client, fake_redis, setup):
    headers, _, category, book = setup
    client.get(f"/books/{book.id}", headers=headers)

    client.patch(
        f"/categories/{category.id}", json={"name": "Classics"}, headers=headers
    )

    response = client.get(f"/books/{book.id}", headers=headers)
    assert [c["name"] for c in response.json()["categories"]] == ["Classics"]


def test_deleting_a_category_refreshes_cached_books(client, fake_redis, setup):
    headers, _, category, book = setup
    client.get(f"/books/{book.id}", headers=headers)

    client.delete(f"/categories/{category.id}", headers=headers)

    assert client.get(f"/books/{book.id}", headers=headers).json()["categories"] == []


def test_book_cached_by_an_older_version_is_a_cache_miss(client, fake_redis, setup):
    headers, _, _, book = setup
    fake_redis[f"books:{book.id}"] = {"id": book.id, "title": "Old shape"}

    response = client.get(f"/books/{book.id}", headers=headers)

    assert response.status_code == 200
    assert response.json()["title"] == "War and Peace"


def place_order(client, headers, book):
    return client.post(
        "/orders",
        json={"items": [{"book_id": book.id, "quantity": 1}]},
        headers=headers,
    )


def test_order_skips_the_email_when_the_broker_is_down(
    client, setup, queued_emails, monkeypatch, caplog
):
    headers, _, _, book = setup
    pings = []
    monkeypatch.setattr(worker, "broker_ping", lambda: pings.append(1) or False)

    with caplog.at_level(logging.WARNING, logger="app.worker"):
        first = place_order(client, headers, book)
        second = place_order(client, headers, book)

    assert first.status_code == second.status_code == 201
    queued_emails.assert_not_called()
    assert "Broker unavailable" in caplog.text
    # After a failure the broker is not even pinged for a while.
    assert len(pings) == 1


def test_broker_is_tried_again_after_the_pause(
    client, setup, queued_emails, monkeypatch
):
    headers, _, _, book = setup
    clock = [1000.0]
    monkeypatch.setattr("app.worker.time.monotonic", lambda: clock[0])
    up = [False]
    monkeypatch.setattr(worker, "broker_ping", lambda: up[0])
    place_order(client, headers, book)

    up[0] = True
    clock[0] += worker.RETRY_AFTER_SECONDS
    placed = place_order(client, headers, book).json()

    queued_emails.assert_called_once_with(placed["id"])


def test_publish_error_is_logged_and_pauses_the_broker(
    client, setup, queued_emails, monkeypatch, caplog
):
    headers, _, _, book = setup
    queued_emails.side_effect = OperationalError("connection lost")

    with caplog.at_level(logging.WARNING, logger="app.worker"):
        response = place_order(client, headers, book)
        place_order(client, headers, book)

    assert response.status_code == 201
    assert "Could not queue" in caplog.text
    assert queued_emails.call_count == 1
