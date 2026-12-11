from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm

from app.core.config import settings
from app.core.database import DbSession
from app.core.exceptions import DemoDeniedError
from app.core.security import create_access_token, token_lifetime
from app.features.auth.schemas import Token
from app.features.customers import service as customers
from app.features.customers.schemas import CustomerCreate, CustomerRead

router = APIRouter(prefix="/auth", tags=["Auth"])


@router.post(
    "/register", response_model=CustomerRead, status_code=status.HTTP_201_CREATED
)
def register(data: CustomerCreate, db: DbSession):
    """Create a customer account (turned off in the live demo)."""
    if settings.DEMO_MODE:
        raise DemoDeniedError("registration is off, sign in with a demo account")
    return customers.create_customer(db, data)


@router.post("/login", response_model=Token)
def login(form: Annotated[OAuth2PasswordRequestForm, Depends()], db: DbSession):
    """Log in with **email** (as `username`) and password to get a JWT."""
    customer = customers.authenticate(db, form.username, form.password)
    if customer is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return Token(
        access_token=create_access_token(str(customer.id), demo=customer.is_demo),
        expires_in=int(token_lifetime(customer.is_demo).total_seconds()),
    )
