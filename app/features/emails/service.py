from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.email import send_smtp
from app.core.exceptions import NotFoundError
from app.core.masking import mask_email
from app.features.customers.models import Customer
from app.features.emails.models import SentEmail
from app.features.emails.schemas import SentEmailRead


def send_email(
    db: Session,
    customer: Customer,
    subject: str,
    text: str,
    html: str | None = None,
    order_id: int | None = None,
) -> None:
    """Send an e-mail to a customer.

    In demo mode nothing leaves the server: the message is recorded in
    `sent_emails`, where the customer (and, masked, an admin) can read it.
    Otherwise it goes out over SMTP (Mailpit in development).
    """
    if not settings.DEMO_MODE:
        send_smtp(customer.email, subject, text, html)
        return
    db.add(
        SentEmail(
            customer_id=customer.id,
            order_id=order_id,
            recipient=customer.email,
            subject=subject,
            body=text,
            html_body=html,
        )
    )
    db.commit()


def _read(email: SentEmail, reader: Customer) -> SentEmailRead:
    """Customers read their own mail; admins see every address masked."""
    data = SentEmailRead.model_validate(email)
    if reader.is_admin:
        data.recipient = mask_email(data.recipient)
    return data


def list_emails(
    db: Session, reader: Customer, skip: int, limit: int
) -> list[SentEmailRead]:
    """Admins see all e-mails, customers only those sent to them."""
    stmt = select(SentEmail).order_by(SentEmail.id.desc())
    if not reader.is_admin:
        stmt = stmt.where(SentEmail.customer_id == reader.id)
    return [
        _read(email, reader) for email in db.scalars(stmt.offset(skip).limit(limit))
    ]


def get_email(db: Session, email_id: int, reader: Customer) -> SentEmailRead:
    email = db.get(SentEmail, email_id)
    # Other customers' e-mails are reported as "not found" to avoid leaking ids.
    if email is None or (not reader.is_admin and email.customer_id != reader.id):
        raise NotFoundError(f"E-mail {email_id} not found")
    return _read(email, reader)
