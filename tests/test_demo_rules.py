"""Demo mode (section 6.1) and demo account rules (6.2) beyond the role matrix."""

import asyncio
from decimal import Decimal

import jwt
import pytest
from sqlalchemy import delete, select

from app.core.config import settings
from app.core.request_limits import DemoRequestLimitsMiddleware, RateLimiter
from app.features.authors.models import Author
from app.features.books.models import Book
from app.features.categories.models import Category
from app.features.demo.models import DemoEvent
from tests.conftest import PASSWORD, add_customer, auth


@pytest.fixture
def people(db):
    return {
        "demo_customer": add_customer(db, "demo.customer1@example.com", is_demo=True),
        "demo_customer2": add_customer(db, "demo.customer2@example.com", is_demo=True),
        "demo_admin": add_customer(
            db, "demo.admin@example.com", is_admin=True, is_demo=True
        ),
        "admin": add_customer(db, "owner@example.com", is_admin=True),
    }


@pytest.fixture
def shelf(db):
    """An author, a category and six books with plenty of stock."""
    author = Author(name="Jane Austen")
    category = Category(name="Classics")
    books = [
        Book(
            title=f"Book {n}",
            isbn=f"97800000001{n:02d}",
            price=Decimal("10.00"),
            stock=300,
            author=author,
            categories=[category],
        )
        for n in range(6)
    ]
    db.add_all(books)
    db.commit()
    return {"author": author, "category": category, "books": books}


def order(client, headers, *lines):
    items = [{"book_id": book_id, "quantity": qty} for book_id, qty in lines]
    return client.post("/orders", json={"items": items}, headers=headers)


def assert_demo_limit(response, text):
    assert response.status_code == 403, response.text
    body = response.json()
    assert body["code"] == "demo_limit"
    assert text in body["detail"]
    assert "resets every few hours" in body["detail"]


# --- Tokens ---------------------------------------------------------------


def decode(token):
    return jwt.decode(token, settings.SECRET_KEY, algorithms=["HS256"])


def login(client, email):
    response = client.post(
        "/auth/login", data={"username": email, "password": PASSWORD}
    )
    assert response.status_code == 200, response.text
    return response.json()


def test_demo_token_has_demo_claim_and_demo_lifetime(
    client, people, demo_mode, monkeypatch
):
    monkeypatch.setattr(settings, "DEMO_ACCESS_TOKEN_EXPIRE_MINUTES", 15)

    body = login(client, "demo.customer1@example.com")

    claims = decode(body["access_token"])
    assert claims["demo"] is True
    assert claims["exp"] - claims["iat"] == 15 * 60
    assert body["expires_in"] == 15 * 60


def test_normal_token_has_no_demo_flag_and_normal_lifetime(
    client, people, demo_mode, monkeypatch
):
    monkeypatch.setattr(settings, "ACCESS_TOKEN_EXPIRE_MINUTES", 90)

    body = login(client, "owner@example.com")

    claims = decode(body["access_token"])
    assert claims["demo"] is False
    assert claims["exp"] - claims["iat"] == 90 * 60


def test_server_trusts_the_database_not_the_demo_claim(client, people, demo_mode):
    """A validly signed token without the demo claim is still a demo account."""
    payload = decode(auth(people["demo_customer"])["Authorization"].split()[1])
    payload["demo"] = False
    token = jwt.encode(payload, settings.SECRET_KEY, algorithm="HS256")

    response = client.patch(
        "/customers/me",
        json={"password": "another-password-1"},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 403
    assert response.json()["code"] == "demo_denied"


# Signing HS512 with our (HS256-sized) key is the point of the test.
@pytest.mark.filterwarnings("ignore:The HMAC key is")
@pytest.mark.parametrize("algorithm", ["none", "HS512"])
def test_tokens_with_another_algorithm_are_rejected(client, people, algorithm):
    payload = decode(auth(people["admin"])["Authorization"].split()[1])
    key = None if algorithm == "none" else settings.SECRET_KEY
    token = jwt.encode(payload, key, algorithm=algorithm)

    response = client.get("/customers", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 401


def test_demo_accounts_are_restricted_even_with_demo_mode_off(client, people):
    response = client.patch(
        "/customers/me",
        json={"password": "another-password-1"},
        headers=auth(people["demo_customer"]),
    )

    assert response.status_code == 403


def test_registration_works_with_demo_mode_off(client):
    payload = {"email": "new@example.com", "full_name": "New", "password": PASSWORD}

    assert client.post("/auth/register", json=payload).status_code == 201


# --- Text rules -----------------------------------------------------------


@pytest.mark.parametrize(
    "path, field, value",
    [
        ("/authors", "name", "Visit https://spam.example"),
        ("/authors", "bio", "Write to me: someone@example.com"),
        ("/authors", "name", "Call +381 64 123 4567"),
        ("/categories", "name", "<script>alert(1)</script>"),
        ("/categories", "name", "Јебем"),
        ("/categories", "name", "sh1t"),
        ("/categories", "name", "x" * 41),
        ("/authors", "name", "x" * 81),
        ("/authors", "bio", "x" * 1001),
    ],
)
def test_text_rules_reject_bad_input(client, people, demo_mode, path, field, value):
    body = {"name": "Fine Name", field: value}

    response = client.post(path, json=body, headers=auth(people["admin"]))

    assert response.status_code == 422, response.text
    error = response.json()["detail"][0]
    assert error["loc"] == ["body", field]
    assert "demo" in error["msg"]


def test_text_rules_apply_to_book_fields(client, people, shelf, demo_mode):
    book = shelf["books"][0]
    headers = auth(people["demo_admin"])

    title = client.patch(
        f"/books/{book.id}", json={"title": "www.cheap-books.shop"}, headers=headers
    )
    description = client.patch(
        f"/books/{book.id}", json={"description": "x" * 1001}, headers=headers
    )

    assert title.status_code == 422
    assert description.status_code == 422


def test_text_rules_apply_to_profile_name(client, people, demo_mode):
    response = client.patch(
        "/customers/me",
        json={"full_name": "ana@example.com"},
        headers=auth(people["demo_customer"]),
    )

    assert response.status_code == 422


def test_text_rules_accept_normal_text(client, people, demo_mode):
    body = {
        "name": "Fyodor Dostoevsky",
        "bio": "Russian novelist (1821-1881), author of Crime and Punishment.",
    }

    response = client.post("/authors", json=body, headers=auth(people["demo_admin"]))

    assert response.status_code == 201, response.text


def test_text_rules_are_off_without_demo_mode(client, people):
    body = {"name": "See https://example.org/about", "bio": "x" * 5000}

    response = client.post("/authors", json=body, headers=auth(people["admin"]))

    assert response.status_code == 201


def test_stored_text_breaking_a_rule_can_still_be_read(client, db, people, demo_mode):
    db.add(Author(name="Old Author", bio="Imported earlier: https://example.org"))
    db.commit()

    response = client.get("/authors", headers=auth(people["demo_customer"]))

    assert response.status_code == 200
    assert response.json()[0]["bio"].endswith("example.org")


# --- Demo admin -----------------------------------------------------------


def book_body(shelf, **changes):
    body = {
        "title": "New Book",
        "isbn": "9780000000500",
        "price": "9.99",
        "stock": 20,
        "author_id": shelf["author"].id,
    }
    return body | changes


@pytest.mark.parametrize(
    "changes, reason",
    [
        ({"stock": 9}, "stock must stay between 10 and 500"),
        ({"stock": 501}, "stock must stay between 10 and 500"),
        ({"price": "0.99"}, "price must stay between 1.00 and 200.00"),
        ({"price": "200.01"}, "price must stay between 1.00 and 200.00"),
    ],
)
def test_demo_admin_keeps_stock_and_price_in_range(
    client, people, shelf, demo_mode, changes, reason
):
    headers = auth(people["demo_admin"])
    book = shelf["books"][0]

    created = client.post("/books", json=book_body(shelf, **changes), headers=headers)
    updated = client.patch(f"/books/{book.id}", json=changes, headers=headers)

    for response in (created, updated):
        assert response.status_code == 403
        assert response.json()["code"] == "demo_denied"
        assert reason in response.json()["detail"]


def test_normal_admin_may_set_any_stock(client, people, shelf, demo_mode):
    book = shelf["books"][0]

    response = client.patch(
        f"/books/{book.id}", json={"stock": 0}, headers=auth(people["admin"])
    )

    assert response.status_code == 200


def test_rows_created_by_demo_accounts_are_marked(client, people, shelf, demo_mode):
    demo = client.post(
        "/categories", json={"name": "Poetry"}, headers=auth(people["demo_admin"])
    )
    owner = client.post(
        "/categories", json={"name": "Drama"}, headers=auth(people["admin"])
    )
    book = client.post(
        "/books", json=book_body(shelf), headers=auth(people["demo_admin"])
    )

    assert demo.json()["demo_created"] is True
    assert owner.json()["demo_created"] is False
    assert book.json()["demo_created"] is True


# --- Order limits ---------------------------------------------------------


def test_quantity_per_book_is_limited(client, people, shelf, demo_mode):
    book = shelf["books"][0]
    headers = auth(people["demo_customer"])

    assert order(client, headers, (book.id, 3)).status_code == 201
    # Two lines for the same book count together.
    response = order(client, headers, (book.id, 2), (book.id, 2))

    assert_demo_limit(response, "at most 3 copies of a book per order")


def test_books_per_order_are_limited(client, people, shelf, demo_mode):
    books = shelf["books"]
    headers = auth(people["demo_customer"])

    response = order(client, headers, *((book.id, 1) for book in books))

    assert_demo_limit(response, "at most 5 different books per order")
    assert books[0].stock == 300


def test_open_orders_per_account_are_limited(
    client, people, shelf, demo_mode, monkeypatch
):
    monkeypatch.setattr(settings, "DEMO_MAX_OPEN_ORDERS_PER_ACCOUNT", 2)
    book = shelf["books"][0]
    headers = auth(people["demo_customer"])
    first = order(client, headers, (book.id, 1)).json()
    order(client, headers, (book.id, 1))

    assert_demo_limit(order(client, headers, (book.id, 1)), "open (pending or paid)")
    # Cancelling frees an open slot.
    client.post(f"/orders/{first['id']}/cancel", headers=headers)
    assert order(client, headers, (book.id, 1)).status_code == 201


def test_orders_per_account_per_window_are_limited(
    client, people, shelf, demo_mode, monkeypatch
):
    monkeypatch.setattr(settings, "DEMO_MAX_ORDERS_PER_ACCOUNT", 2)
    book = shelf["books"][0]
    headers = auth(people["demo_customer"])
    for _ in range(2):
        placed = order(client, headers, (book.id, 1)).json()
        # Cancelled orders still count for the window.
        client.post(f"/orders/{placed['id']}/cancel", headers=headers)

    response = order(client, headers, (book.id, 1))

    assert_demo_limit(response, "at most 2 orders per account")
    # Another account is not affected by this cap.
    other = auth(people["demo_customer2"])
    assert order(client, other, (book.id, 1)).status_code == 201


def test_orders_per_ip_are_limited(client, people, shelf, demo_mode, monkeypatch):
    monkeypatch.setattr(settings, "DEMO_MAX_ORDERS_PER_IP", 2)
    book = shelf["books"][0]
    order(client, auth(people["demo_customer"]), (book.id, 1))
    order(client, auth(people["demo_customer2"]), (book.id, 1))

    # Same address ("testclient"), a third account.
    response = order(client, auth(people["admin"]), (book.id, 1))

    assert_demo_limit(response, "at most 2 orders from one address")


def test_orders_in_total_are_limited(client, people, shelf, demo_mode, monkeypatch):
    monkeypatch.setattr(settings, "DEMO_MAX_ORDERS_TOTAL", 1)
    book = shelf["books"][0]
    order(client, auth(people["demo_customer"]), (book.id, 1))

    response = order(client, auth(people["demo_customer2"]), (book.id, 1))

    assert_demo_limit(response, "at most 1 orders in the demo")


def test_reset_starts_a_new_window(client, db, people, shelf, demo_mode, monkeypatch):
    monkeypatch.setattr(settings, "DEMO_MAX_ORDERS_TOTAL", 1)
    book = shelf["books"][0]
    headers = auth(people["demo_customer"])
    order(client, headers, (book.id, 1))
    assert order(client, headers, (book.id, 1)).status_code == 403

    db.execute(delete(DemoEvent))  # what the reset does
    db.commit()

    assert order(client, headers, (book.id, 1)).status_code == 201


def test_a_refused_order_is_not_counted(client, db, people, shelf, demo_mode):
    book = shelf["books"][0]

    response = order(client, auth(people["demo_customer"]), (book.id, 4))

    assert response.status_code == 403
    assert db.scalars(select(DemoEvent)).all() == []


def test_order_limits_are_off_without_demo_mode(client, people, shelf):
    books = shelf["books"]

    response = order(
        client, auth(people["demo_customer"]), *((book.id, 10) for book in books)
    )

    assert response.status_code == 201


# --- Catalog caps ---------------------------------------------------------


@pytest.mark.parametrize(
    "setting, path, bodies",
    [
        (
            "DEMO_MAX_NEW_AUTHORS",
            "/authors",
            [{"name": f"Author {n}"} for n in range(3)],
        ),
        (
            "DEMO_MAX_NEW_CATEGORIES",
            "/categories",
            [{"name": f"Category {n}"} for n in range(3)],
        ),
    ],
)
def test_catalog_caps(client, people, demo_mode, monkeypatch, setting, path, bodies):
    monkeypatch.setattr(settings, setting, 2)
    headers = auth(people["demo_admin"])
    first = client.post(path, json=bodies[0], headers=headers).json()
    # Deleting does not give the slot back.
    client.delete(f"{path}/{first['id']}", headers=headers)
    client.post(path, json=bodies[1], headers=headers)

    response = client.post(path, json=bodies[2], headers=headers)

    assert_demo_limit(response, "at most 2 new")


def test_book_cap(client, people, shelf, demo_mode, monkeypatch):
    monkeypatch.setattr(settings, "DEMO_MAX_NEW_BOOKS", 1)
    headers = auth(people["demo_admin"])
    client.post("/books", json=book_body(shelf), headers=headers)

    response = client.post(
        "/books", json=book_body(shelf, isbn="9780000000501"), headers=headers
    )

    assert_demo_limit(response, "at most 1 new books")


# --- Rate and size limits -------------------------------------------------


def test_sign_in_is_rate_limited_per_ip(client, people, demo_mode, monkeypatch):
    monkeypatch.setattr(settings, "DEMO_LOGIN_RATE_PER_MINUTE", 2)
    form = {"username": "demo.customer1@example.com", "password": PASSWORD}
    for _ in range(2):
        assert client.post("/auth/login", data=form).status_code == 200

    response = client.post(
        "/auth/login", data=form, headers={"Origin": "https://frontend.example.org"}
    )

    assert response.status_code == 429
    assert response.json()["code"] == "rate_limited"
    assert 1 <= int(response.headers["retry-after"]) <= 60
    # CORS still applies, so the frontend can read the reason.
    assert response.headers["access-control-allow-origin"] == (
        "https://frontend.example.org"
    )


def test_writes_are_rate_limited_but_reads_are_not(
    client, people, demo_mode, monkeypatch
):
    monkeypatch.setattr(settings, "DEMO_WRITE_RATE_PER_MINUTE", 2)
    headers = auth(people["demo_customer"])
    for name in ("One", "Two"):
        response = client.patch(
            "/customers/me", json={"full_name": name}, headers=headers
        )
        assert response.status_code == 200

    blocked = client.patch(
        "/customers/me", json={"full_name": "Three"}, headers=headers
    )

    assert blocked.status_code == 429
    assert client.get("/customers/me", headers=headers).status_code == 200


def test_no_rate_limits_without_demo_mode(client, people, monkeypatch):
    monkeypatch.setattr(settings, "DEMO_LOGIN_RATE_PER_MINUTE", 1)
    form = {"username": "demo.customer1@example.com", "password": PASSWORD}

    for _ in range(3):
        assert client.post("/auth/login", data=form).status_code == 200


def test_rate_limiter_windows(monkeypatch):
    clock = [1000.0]
    monkeypatch.setattr("app.core.request_limits.time.monotonic", lambda: clock[0])
    limiter = RateLimiter()

    assert limiter.hit("a", 2) is None
    assert limiter.hit("a", 2) is None
    assert limiter.hit("a", 2) == 60
    assert limiter.hit("b", 2) is None  # other keys are separate
    clock[0] += 45
    assert limiter.hit("a", 2) == 15
    clock[0] += 15
    assert limiter.hit("a", 2) is None  # a new window


def test_large_bodies_are_refused(client, people, demo_mode):
    body = {"name": "Big", "bio": "x" * 20_000}

    response = client.post("/authors", json=body, headers=auth(people["admin"]))

    assert response.status_code == 413
    assert response.json()["code"] == "body_too_large"


def test_large_streamed_bodies_are_refused(demo_mode):
    """No Content-Length: the size is counted while reading."""
    called = []

    async def app(scope, receive, send):
        called.append(True)

    chunks = [b"x" * 10_000, b"x" * 10_000]

    async def receive():
        return {
            "type": "http.request",
            "body": chunks.pop(0),
            "more_body": bool(chunks),
        }

    sent = []

    async def send(message):
        sent.append(message)

    scope = {
        "type": "http",
        "method": "POST",
        "path": "/authors",
        "headers": [],
        "client": ("203.0.113.9", 1234),
    }
    asyncio.run(DemoRequestLimitsMiddleware(app)(scope, receive, send))

    assert called == []
    assert sent[0]["status"] == 413


def test_large_bodies_are_fine_without_demo_mode(client, people):
    body = {"name": "Big", "bio": "x" * 20_000}

    response = client.post("/authors", json=body, headers=auth(people["admin"]))

    assert response.status_code == 201


# --- Masking and admin views ----------------------------------------------


def test_demo_admin_sees_customer_emails_masked(client, people, demo_mode):
    response = client.get("/customers", headers=auth(people["demo_admin"]))

    emails = {c["id"]: c["email"] for c in response.json()}
    assert emails[people["demo_customer"].id] == "d***@example.com"
    assert emails[people["admin"].id] == "o***@example.com"
    # Their own address is not hidden from them.
    assert emails[people["demo_admin"].id] == "demo.admin@example.com"
    one = client.get(
        f"/customers/{people['demo_customer'].id}", headers=auth(people["demo_admin"])
    )
    assert one.json()["email"] == "d***@example.com"


def test_owner_sees_customer_emails(client, people, demo_mode):
    response = client.get("/customers", headers=auth(people["admin"]))

    assert "demo.customer1@example.com" in {c["email"] for c in response.json()}


def test_order_views_show_the_customer(client, people, shelf, demo_mode):
    book = shelf["books"][0]
    placed = order(client, auth(people["demo_customer"]), (book.id, 1)).json()

    own = client.get(f"/orders/{placed['id']}", headers=auth(people["demo_customer"]))
    admin = client.get("/orders", headers=auth(people["admin"]))

    assert own.json()["customer"] == {
        "id": people["demo_customer"].id,
        "full_name": "demo.customer1",
        "email": "demo.customer1@example.com",
    }
    assert admin.json()[0]["customer"]["email"] == "d***@example.com"
    assert admin.json()[0]["customer"]["full_name"] == "demo.customer1"


def test_orders_can_be_filtered_by_status(client, people, shelf):
    book = shelf["books"][0]
    headers = auth(people["demo_customer"])
    first = order(client, headers, (book.id, 1)).json()
    order(client, headers, (book.id, 1))
    client.post(f"/orders/{first['id']}/cancel", headers=headers)

    cancelled = client.get("/orders?status=cancelled", headers=headers).json()
    pending = client.get("/orders?status=pending", headers=headers).json()

    assert [o["id"] for o in cancelled] == [first["id"]]
    assert len(pending) == 1 and pending[0]["status"] == "pending"
    assert client.get("/orders?status=lost", headers=headers).status_code == 422


def test_cancel_returns_stock_for_shared_demo_accounts(client, db, people, shelf):
    """Two visitors on one account: the second cancel is refused cleanly."""
    book = shelf["books"][0]
    headers = auth(people["demo_customer"])
    placed = order(client, headers, (book.id, 2)).json()

    first = client.post(f"/orders/{placed['id']}/cancel", headers=headers)
    second = client.post(f"/orders/{placed['id']}/cancel", headers=headers)

    assert first.status_code == 200
    assert second.status_code == 409
    db.refresh(book)
    assert book.stock == 300


def test_swagger_description_explains_the_demo():
    from app import main

    assert "demo.admin@example.com" in main.DEMO_DESCRIPTION
    assert "Registration is off" in main.DEMO_DESCRIPTION
    assert "password `bookstore-demo`" in main.DEMO_DESCRIPTION
