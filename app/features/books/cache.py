"""Cached book details (`GET /books/{id}`), and clearing them.

A cached book includes its author's name and its categories, so renaming or
deleting an author or a category must clear the books that show it.
"""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import cache
from app.features.books.models import Book, book_categories


def cache_key(book_id: int) -> str:
    return f"books:{book_id}"


def forget(*book_ids: int) -> None:
    cache.delete(*(cache_key(book_id) for book_id in book_ids))


def forget_author_books(db: Session, author_id: int) -> None:
    forget(*db.scalars(select(Book.id).where(Book.author_id == author_id)))


def category_book_ids(db: Session, category_id: int) -> list[int]:
    stmt = select(book_categories.c.book_id).where(
        book_categories.c.category_id == category_id
    )
    return list(db.scalars(stmt))
