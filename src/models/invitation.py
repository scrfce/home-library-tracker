"""Приглашение Читателя (класс Invitation диаграммы классов, FR-03)."""

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from src.models.base import Base


class Invitation(Base):
    """Персональная ссылка-приглашение в библиотеку Владельца."""

    __tablename__ = "invitations"

    id: Mapped[int] = mapped_column(primary_key=True)
    token: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    owner_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    expires_at: Mapped[datetime] = mapped_column(DateTime)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)

    def is_valid(self, now: datetime) -> bool:
        """Возвращает True, если срок действия приглашения не истёк."""
        return now <= self.expires_at
