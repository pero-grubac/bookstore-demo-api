from decimal import Decimal

from pydantic import ValidationError
from sqlalchemy import exists, select
from sqlalchemy.orm import Session

from app.core import cache
from app.core.config import settings
from app.core.exceptions import ConflictError, NotFoundError
from app.features.authors.service import get_author
from app.features.books.cache import cache_key, forget
from app.features.books.models import Book
from app.features.books.schemas import BookCreate, BookRead, BookUpdate
from app.features.categories.models import Category
from app.features.categories.service import get_categories_by_ids
from app.features.demo.service import (
    Actor,
    DemoAction,
    deny_demo_account,
    track_creation,
)
from app.features.orders.models import OrderItem


def list_books(
    db: Session,
    skip: int,
    limit: int,
    author_id: int | None = None,
    category_id: int | None = None,
    search: str | None = None,
) -> list[Book]:
    stmt = select(Book).order_by(Book.id)
    if author_id is not None:
        stmt = stmt.where(Book.author_id == author_id)
    if category_id is not None:
        stmt = stmt.where(Book.categories.any(Category.id == category_id))
    if search:
        stmt = stmt.where(Book.title.ilike(f"%{search}%"))
    return list(db.scalars(stmt.offset(skip).limit(limit)))


def get_book(db: Session, book_id: int) -> Book:
    book = db.get(Book, book_id)
    if book is None:
        raise NotFoundError(f"Book {book_id} not found")
    return book


def get_book_details(db: Session, book_id: int) -> BookRead:
    """Read-through cache for a single book (served from Redis when possible)."""
    if cached := cache.get(cache_key(book_id)):
        try:
            return BookRead.model_validate(cached)
        except ValidationError:
            pass  # cached by an older version of the app: treat as a miss
    book = BookRead.model_validate(get_book(db, book_id))
    cache.set(cache_key(book_id), book.model_dump(mode="json"))
    return book


def _ensure_isbn_is_free(db: Session, isbn: str) -> None:
    if db.scalar(select(Book.id).where(Book.isbn == isbn)):
        raise ConflictError(f"Book with ISBN {isbn} already exists")


def _check_demo_values(
    actor: Actor | None, price: Decimal | None, stock: int | None
) -> None:
    """Demo accounts keep prices and stock sensible, so the shop stays usable
    for other visitors until the next reset."""
    if actor is None:
        return
    if stock is not None and not (
        settings.DEMO_MIN_STOCK <= stock <= settings.DEMO_MAX_STOCK
    ):
        deny_demo_account(
            actor.customer,
            f"stock must stay between {settings.DEMO_MIN_STOCK} and "
            f"{settings.DEMO_MAX_STOCK}",
        )
    if price is not None and not (
        settings.DEMO_MIN_PRICE <= price <= settings.DEMO_MAX_PRICE
    ):
        deny_demo_account(
            actor.customer,
            f"price must stay between {settings.DEMO_MIN_PRICE} and "
            f"{settings.DEMO_MAX_PRICE}",
        )


def create_book(db: Session, data: BookCreate, actor: Actor | None = None) -> Book:
    _check_demo_values(actor, data.price, data.stock)
    get_author(db, data.author_id)
    _ensure_isbn_is_free(db, data.isbn)
    book = Book(
        **data.model_dump(exclude={"category_ids"}),
        categories=get_categories_by_ids(db, data.category_ids),
        demo_created=bool(actor and actor.customer.is_demo),
    )
    track_creation(db, DemoAction.BOOK, actor)
    db.add(book)
    db.commit()
    db.refresh(book)
    return book


def update_book(
    db: Session, book_id: int, data: BookUpdate, actor: Actor | None = None
) -> Book:
    book = get_book(db, book_id)
    changes = data.model_dump(exclude_unset=True)
    _check_demo_values(actor, changes.get("price"), changes.get("stock"))

    if "author_id" in changes:
        get_author(db, changes["author_id"])
    if "isbn" in changes and changes["isbn"] != book.isbn:
        _ensure_isbn_is_free(db, changes["isbn"])
    if "category_ids" in changes:
        book.categories = get_categories_by_ids(db, changes.pop("category_ids"))

    for field, value in changes.items():
        setattr(book, field, value)
    db.commit()
    db.refresh(book)
    forget(book_id)
    return book


def delete_book(db: Session, book_id: int, actor: Actor | None = None) -> None:
    book = get_book(db, book_id)
    if actor and not book.demo_created:
        deny_demo_account(
            actor.customer, "demo accounts can only delete books they created"
        )
    if db.scalar(select(exists().where(OrderItem.book_id == book_id))):
        raise ConflictError("Book is part of existing orders and cannot be deleted")
    db.delete(book)
    db.commit()
    forget(book_id)
