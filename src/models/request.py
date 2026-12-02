"""Запрос Читателя на книгу (класс BookRequest диаграммы классов, FR-16)."""

import enum
from datetime import datetime

from sqlalchemy import DateTime, Enum, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.models.base import Base
from src.models.book import Book
from src.models.user import User


class RequestStatus(enum.Enum):
    """Статус запроса: открыт или закрыт."""

    OPEN = "open"
    CLOSED = "closed"


class BookRequest(Base):
    """Запрос Читателя на книгу, которая сейчас в наличии."""

    __tablename__ = "book_requests"

    id: Mapped[int] = mapped_column(primary_key=True)
    book_id: Mapped[int] = mapped_column(ForeignKey("books.id"), index=True)
    reader_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    comment: Mapped[str | None] = mapped_column(String(500))
    status: Mapped[RequestStatus] = mapped_column(Enum(RequestStatus), default=RequestStatus.OPEN)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)

    book: Mapped[Book] = relationship(back_populates="requests")
    reader: Mapped[User] = relationship()

    def close(self) -> None:
        """Закрывает запрос (книга выдана, FR-18)."""
        self.status = RequestStatus.CLOSED
