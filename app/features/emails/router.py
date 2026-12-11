from fastapi import APIRouter

from app.core.database import DbSession
from app.core.pagination import Limit, Skip
from app.features.auth.dependencies import CurrentCustomer
from app.features.emails import service
from app.features.emails.schemas import SentEmailRead

router = APIRouter(prefix="/emails", tags=["E-mails"])


@router.get("", response_model=list[SentEmailRead])
def list_emails(
    db: DbSession, customer: CurrentCustomer, skip: Skip = 0, limit: Limit = 20
):
    """E-mails sent to you, newest first (admins see all, addresses masked).

    In the live demo no real e-mail is sent: the worker records each message
    here instead.
    """
    return service.list_emails(db, customer, skip, limit)


@router.get("/{email_id}", response_model=SentEmailRead)
def get_email(email_id: int, db: DbSession, customer: CurrentCustomer):
    return service.get_email(db, email_id, customer)
