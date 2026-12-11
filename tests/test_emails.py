"""The e-mail outbox: in demo mode nothing goes over SMTP; messages are
recorded in `sent_emails` and read through /emails."""

from unittest.mock import MagicMock

import pytest
from sqlalchemy import func, select

from app.core.config import settings
from app.core.email import SmtpDisabledError, send_smtp
from app.core.masking import mask_email
from app.features.emails.models import SentEmail
from app.features.orders import tasks
from tests.conftest import TestingSession, register


@pytest.fixture(autouse=True)
def task_uses_test_db(monkeypatch):
    monkeypatch.setattr(tasks, "SessionLocal", TestingSession)


@pytest.fixture
def smtp_class(monkeypatch):
    smtp_class = MagicMock()
    monkeypatch.setattr("app.core.email.smtplib.SMTP", smtp_class)
    return smtp_class


@pytest.fixture
def demo_mode(monkeypatch):
    monkeypatch.setattr(settings, "DEMO_MODE", True)


def order_and_send(client, headers, book_id) -> dict:
    response = client.post(
        "/orders",
        json={"items": [{"book_id": book_id, "quantity": 2}]},
        headers=headers,
    )
    assert response.status_code == 201, response.text
    order = response.json()
    # Run the task eagerly, the same way the worker would.
    assert tasks.send_order_confirmation.apply(args=[order["id"]]).successful()
    return order


def count_sent(db) -> int:
    return db.scalar(select(func.count()).select_from(SentEmail))


def test_demo_mode_records_instead_of_smtp(
    client, db, customer_headers, book, smtp_class, demo_mode
):
    order = order_and_send(client, customer_headers, book["id"])

    smtp_class.assert_not_called()
    email = db.scalar(select(SentEmail))
    assert email.recipient == "customer@example.com"
    assert email.order_id == order["id"]
    assert email.subject == f"Order #{order['id']} confirmed"
    assert "2 x Na Drini ćuprija" in email.body
    assert "Total: 29.80" in email.body
    assert "<table" in email.html_body
    assert email.sent_at is not None


def test_outside_demo_mode_smtp_is_used_and_nothing_recorded(
    client, db, customer_headers, book, smtp_class
):
    order_and_send(client, customer_headers, book["id"])

    smtp_class.assert_called_once()
    assert count_sent(db) == 0


def test_smtp_refuses_to_send_in_demo_mode(smtp_class, demo_mode):
    with pytest.raises(SmtpDisabledError):
        send_smtp("someone@example.com", "Hi", "text")

    smtp_class.assert_not_called()


def test_customer_reads_own_emails(client, customer_headers, book, demo_mode):
    order = order_and_send(client, customer_headers, book["id"])

    response = client.get("/emails", headers=customer_headers)

    assert response.status_code == 200
    [email] = response.json()
    assert email["recipient"] == "customer@example.com"
    assert email["order_id"] == order["id"]
    detail = client.get(f"/emails/{email['id']}", headers=customer_headers)
    assert detail.status_code == 200
    assert detail.json()["body"] == email["body"]


def test_customer_cannot_read_other_customers_emails(
    client, customer_headers, book, demo_mode
):
    order_and_send(client, customer_headers, book["id"])
    [email] = client.get("/emails", headers=customer_headers).json()
    other = register(client, "other@example.com")

    assert client.get("/emails", headers=other).json() == []
    assert client.get(f"/emails/{email['id']}", headers=other).status_code == 404


def test_admin_reads_all_emails_with_addresses_masked(
    client, customer_headers, admin_headers, book, demo_mode
):
    order_and_send(client, customer_headers, book["id"])
    order_and_send(client, register(client, "other@example.com"), book["id"])

    response = client.get("/emails", headers=admin_headers)

    assert response.status_code == 200
    emails = response.json()
    assert [e["recipient"] for e in emails] == ["o***@example.com", "c***@example.com"]
    detail = client.get(f"/emails/{emails[0]['id']}", headers=admin_headers).json()
    assert detail["recipient"] == "o***@example.com"


def test_emails_require_a_token(client):
    assert client.get("/emails").status_code == 401
    assert client.get("/emails/1").status_code == 401


def test_unknown_email_is_404(client, customer_headers):
    assert client.get("/emails/999", headers=customer_headers).status_code == 404


@pytest.mark.parametrize(
    "address, masked",
    [
        ("ana.petrovic@example.com", "a***@example.com"),
        ("a@example.com", "a***@example.com"),
        ("not-an-address", "***"),
    ],
)
def test_mask_email(address, masked):
    assert mask_email(address) == masked
