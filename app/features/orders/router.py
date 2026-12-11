from fastapi import APIRouter, status

from app.core.database import DbSession
from app.core.pagination import Limit, Skip
from app.features.auth.dependencies import AdminUser, CurrentActor, CurrentCustomer
from app.features.orders import service
from app.features.orders.models import OrderStatus
from app.features.orders.schemas import OrderCreate, OrderRead, OrderStatusUpdate
from app.features.orders.tasks import send_order_confirmation
from app.worker import enqueue

router = APIRouter(prefix="/orders", tags=["Orders"])


@router.get("", response_model=list[OrderRead])
def list_orders(
    db: DbSession,
    customer: CurrentCustomer,
    skip: Skip = 0,
    limit: Limit = 20,
    status: OrderStatus | None = None,
):
    """Your orders, newest first (admins see all orders, customers' e-mail
    addresses masked). Optionally only those with one status."""
    orders = service.list_orders(db, customer, skip, limit, status)
    return [service.read_as(order, customer) for order in orders]


@router.get("/{order_id}", response_model=OrderRead)
def get_order(order_id: int, db: DbSession, customer: CurrentCustomer):
    return service.read_as(service.get_order(db, order_id, customer), customer)


@router.post("", response_model=OrderRead, status_code=status.HTTP_201_CREATED)
def create_order(data: OrderCreate, db: DbSession, actor: CurrentActor):
    """Place an order. Prices are taken from the catalog and stock is reserved.

    The confirmation email is sent in the background by the Celery worker. If
    the broker is down, the order is still placed and the e-mail is skipped.
    """
    order = service.create_order(db, actor.customer, data, actor)
    enqueue(send_order_confirmation, order.id)
    return service.read_as(order, actor.customer)


@router.post("/{order_id}/cancel", response_model=OrderRead)
def cancel_order(order_id: int, db: DbSession, customer: CurrentCustomer):
    """Cancel a pending order and return its items to stock."""
    order = service.cancel_order(db, order_id, customer)
    return service.read_as(order, customer)


@router.patch("/{order_id}/status", response_model=OrderRead)
def update_status(
    order_id: int, data: OrderStatusUpdate, db: DbSession, admin: AdminUser
):
    """Move an order through `pending → paid → shipped` (or cancel it)."""
    order = service.get_order(db, order_id, admin, for_update=True)
    return service.read_as(service.change_status(db, order, data.status), admin)
