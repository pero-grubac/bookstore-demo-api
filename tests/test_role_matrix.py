"""Role matrix: every endpoint, called by every kind of caller, in demo mode.

Each cell is its own test on a fresh database. A 403 also says *why*: a demo
rule (code "demo_denied") or a missing role ("Admin access required").
Run `python -m tests.test_role_matrix` to print the matrix as a table.
"""

from datetime import UTC, datetime, timedelta
from decimal import Decimal

import jwt
import pytest

from app.core.config import settings
from app.features.authors.models import Author
from app.features.books.models import Book
from app.features.categories.models import Category
from app.features.emails.models import SentEmail
from app.features.orders.models import Order, OrderItem
from tests.conftest import PASSWORD, add_customer, auth

ROLES = [
    "anonymous",
    "demo_customer",
    "demo_admin",
    "customer",
    "admin",
    "forged_token",
    "expired_token",
]

DEMO = "403 demo"  # 403, code "demo_denied"
ROLE = "403 role"  # 403, "Admin access required"


def expect(
    authed,
    *,
    demo_customer=None,
    demo_admin=None,
    customer=None,
    admin=None,
    anonymous=401,
):
    """Expected answer per role. `authed` is the default for signed-in roles;
    a bad or missing token always gets 401 unless the endpoint is public."""
    cells = {
        "demo_customer": demo_customer or authed,
        "demo_admin": demo_admin or authed,
        "customer": customer or authed,
        "admin": admin or authed,
        "anonymous": anonymous,
    }
    # A forged or expired token is treated like no token at all.
    cells["forged_token"] = cells["expired_token"] = anonymous
    return cells


def admin_only(ok):
    return expect(ok, demo_customer=ROLE, customer=ROLE)


# name, method, path (formatted with the world's ids), JSON body, expectations
ROWS = [
    ("register", "POST", "/auth/register", "register", expect(DEMO, anonymous=DEMO)),
    ("login", "POST", "/auth/login", "login", expect(200, anonymous=200)),
    ("list authors", "GET", "/authors", None, expect(200)),
    ("get author", "GET", "/authors/{author}", None, expect(200)),
    ("create author", "POST", "/authors", {"name": "New Author"}, admin_only(201)),
    (
        "update author",
        "PATCH",
        "/authors/{author}",
        {"bio": "Updated bio."},
        admin_only(200),
    ),
    (
        "delete seeded author",
        "DELETE",
        "/authors/{free_author}",
        None,
        expect(204, demo_customer=ROLE, customer=ROLE, demo_admin=DEMO),
    ),
    (
        "delete demo-created author",
        "DELETE",
        "/authors/{demo_author}",
        None,
        admin_only(204),
    ),
    ("list books", "GET", "/books", None, expect(200)),
    ("get book", "GET", "/books/{book}", None, expect(200)),
    ("create book", "POST", "/books", "new_book", admin_only(201)),
    (
        "update book",
        "PATCH",
        "/books/{book}",
        {"price": "12.50", "stock": 40},
        admin_only(200),
    ),
    (
        "delete seeded book",
        "DELETE",
        "/books/{free_book}",
        None,
        expect(204, demo_customer=ROLE, customer=ROLE, demo_admin=DEMO),
    ),
    ("delete demo-created book", "DELETE", "/books/{demo_book}", None, admin_only(204)),
    ("list categories", "GET", "/categories", None, expect(200)),
    ("get category", "GET", "/categories/{category}", None, expect(200)),
    (
        "create category",
        "POST",
        "/categories",
        {"name": "New Category"},
        admin_only(201),
    ),
    (
        "update category",
        "PATCH",
        "/categories/{category}",
        {"name": "Renamed"},
        admin_only(200),
    ),
    (
        "delete seeded category",
        "DELETE",
        "/categories/{free_category}",
        None,
        expect(204, demo_customer=ROLE, customer=ROLE, demo_admin=DEMO),
    ),
    (
        "delete demo-created category",
        "DELETE",
        "/categories/{demo_category}",
        None,
        admin_only(204),
    ),
    ("get my profile", "GET", "/customers/me", None, expect(200)),
    (
        "change my name",
        "PATCH",
        "/customers/me",
        {"full_name": "New Name"},
        expect(200),
    ),
    (
        "change my password",
        "PATCH",
        "/customers/me",
        {"password": "another-password-1"},
        expect(200, demo_customer=DEMO, demo_admin=DEMO),
    ),
    ("list customers", "GET", "/customers", None, admin_only(200)),
    ("get customer", "GET", "/customers/{demo_customer}", None, admin_only(200)),
    ("list orders", "GET", "/orders", None, expect(200)),
    (
        "get a demo customer's order",
        "GET",
        "/orders/{order}",
        None,
        expect(200, customer=404),
    ),
    ("place order", "POST", "/orders", "new_order", expect(201)),
    (
        "cancel a demo customer's order",
        "POST",
        "/orders/{order}/cancel",
        None,
        expect(200, customer=404),
    ),
    (
        "change order status",
        "PATCH",
        "/orders/{order}/status",
        {"status": "paid"},
        admin_only(200),
    ),
    ("list e-mails", "GET", "/emails", None, expect(200)),
    (
        "get a demo customer's e-mail",
        "GET",
        "/emails/{email}",
        None,
        expect(200, customer=404),
    ),
    ("health", "GET", "/health", None, expect(200, anonymous=200)),
]


@pytest.fixture
def world(db, demo_mode, monkeypatch):
    """Accounts, seeded and demo-created rows, an order and its e-mail."""
    monkeypatch.setattr("app.main.cache.ping", lambda: True)
    monkeypatch.setattr("app.main.broker_ping", lambda: True)
    accounts = {
        "demo_customer": add_customer(db, "demo.customer1@example.com", is_demo=True),
        "demo_admin": add_customer(
            db, "demo.admin@example.com", is_admin=True, is_demo=True
        ),
        "customer": add_customer(db, "customer@example.com"),
        "admin": add_customer(db, "admin@example.com", is_admin=True),
    }
    author = Author(name="Seeded Author")
    category = Category(name="Seeded Category")
    book = Book(
        title="Seeded Book",
        isbn="9780000000001",
        price=Decimal("10.00"),
        stock=50,
        author=author,
        categories=[category],
    )
    free_author = Author(name="Author Without Books")
    free_book = Book(
        title="Book Without Orders",
        isbn="9780000000002",
        price=Decimal("10.00"),
        stock=50,
        author=author,
    )
    free_category = Category(name="Unused Category")
    demo_author = Author(name="Demo Author", demo_created=True)
    demo_book = Book(
        title="Demo Book",
        isbn="9780000000003",
        price=Decimal("10.00"),
        stock=50,
        author=author,
        demo_created=True,
    )
    demo_category = Category(name="Demo Category", demo_created=True)
    order = Order(
        customer_id=accounts["demo_customer"].id,
        total=Decimal("10.00"),
        items=[OrderItem(book=book, quantity=1, unit_price=Decimal("10.00"))],
    )
    db.add_all(
        [book, free_author, free_book, free_category, demo_author, demo_book]
        + [demo_category, order]
    )
    db.commit()
    email = SentEmail(
        customer_id=accounts["demo_customer"].id,
        order_id=order.id,
        recipient="demo.customer1@example.com",
        subject=f"Order #{order.id} confirmed",
        body="Thank you",
    )
    db.add(email)
    db.commit()
    ids = {
        "author": author.id,
        "free_author": free_author.id,
        "demo_author": demo_author.id,
        "book": book.id,
        "free_book": free_book.id,
        "demo_book": demo_book.id,
        "category": category.id,
        "free_category": free_category.id,
        "demo_category": demo_category.id,
        "order": order.id,
        "email": email.id,
        "demo_customer": accounts["demo_customer"].id,
    }
    return accounts, ids


def headers_for(role: str, accounts) -> dict:
    if role == "anonymous":
        return {}
    if role in accounts:
        return auth(accounts[role])
    now = datetime.now(UTC)
    admin_id = str(accounts["admin"].id)
    if role == "forged_token":
        # Claims of a real admin, signed with another key.
        payload = {"sub": admin_id, "iat": now, "exp": now + timedelta(hours=1)}
        token = jwt.encode(payload, "not-the-server-key-" * 3, algorithm="HS256")
    else:  # expired_token
        payload = {"sub": admin_id, "iat": now - timedelta(hours=2)}
        payload["exp"] = now - timedelta(minutes=1)
        token = jwt.encode(payload, settings.SECRET_KEY, algorithm="HS256")
    return {"Authorization": f"Bearer {token}"}


def body_for(kind, role, accounts, ids):
    if kind == "register":
        return {
            "email": "visitor@example.com",
            "full_name": "Visitor",
            "password": PASSWORD,
        }
    if kind == "new_book":
        return {
            "title": "A New Book",
            "isbn": "9780000000099",
            "price": "9.99",
            "stock": 20,
            "author_id": ids["author"],
            "category_ids": [ids["category"]],
        }
    if kind == "new_order":
        return {"items": [{"book_id": ids["book"], "quantity": 1}]}
    return kind


CELLS = [
    pytest.param(row, role, id=f"{row[0]} | {role}") for row in ROWS for role in ROLES
]


@pytest.mark.parametrize("row, role", CELLS)
def test_role_matrix(client, world, row, role):
    accounts, ids = world
    name, method, path, body, expectations = row
    expected = expectations[role]

    if body == "login":
        account = accounts.get(role, accounts["demo_customer"])
        response = client.post(
            path, data={"username": account.email, "password": PASSWORD}
        )
    else:
        response = client.request(
            method,
            path.format(**ids),
            json=body_for(body, role, accounts, ids),
            headers=headers_for(role, accounts),
        )

    if expected == DEMO:
        assert response.status_code == 403, response.text
        assert response.json()["code"] == "demo_denied"
        assert response.json()["detail"].startswith("Not available in the demo")
    elif expected == ROLE:
        assert response.status_code == 403, response.text
        assert response.json() == {"detail": "Admin access required"}
    else:
        assert response.status_code == expected, response.text


def matrix_markdown() -> str:
    header = "| Endpoint | " + " | ".join(ROLES) + " |"
    lines = [header, "|" + "---|" * (len(ROLES) + 1)]
    for name, method, path, _, expectations in ROWS:
        cells = " | ".join(str(expectations[role]) for role in ROLES)
        lines.append(f"| {name} (`{method} {path}`) | {cells} |")
    return "\n".join(lines)


if __name__ == "__main__":
    print(matrix_markdown())
