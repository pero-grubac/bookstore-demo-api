from fastapi import APIRouter

from app.core.database import DbSession
from app.core.pagination import Limit, Skip
from app.features.auth.dependencies import AdminUser, CurrentCustomer
from app.features.customers import service
from app.features.customers.schemas import CustomerRead, CustomerUpdate

router = APIRouter(prefix="/customers", tags=["Customers"])


@router.get("/me", response_model=CustomerRead)
def get_me(customer: CurrentCustomer):
    return customer


@router.patch("/me", response_model=CustomerRead)
def update_me(data: CustomerUpdate, db: DbSession, customer: CurrentCustomer):
    """Change your name or password (demo accounts: name only)."""
    return service.update_customer(db, customer, data)


@router.get("", response_model=list[CustomerRead])
def list_customers(db: DbSession, admin: AdminUser, skip: Skip = 0, limit: Limit = 20):
    """All customers (a demo admin sees their addresses masked)."""
    return service.list_customers(db, admin, skip, limit)


@router.get("/{customer_id}", response_model=CustomerRead)
def get_customer(customer_id: int, db: DbSession, admin: AdminUser):
    return service.read_as(service.get_customer(db, customer_id), admin)
