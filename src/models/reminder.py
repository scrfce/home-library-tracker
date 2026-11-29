"""Отправленное напоминание о возврате (класс Reminder диаграммы классов, FR-15)."""

import enum
from datetime import datetime

from sqlalchemy import DateTime, Enum, ForeignKey, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from src.models.base import Base


class ReminderKind(enum.Enum):
    """Вид напоминания: перед сроком или о просрочке."""

    BEFORE_DUE = "before_due"
    OVERDUE = "overdue"


class Reminder(Base):
    """Факт отправки напоминания; пара (выдача, вид) уникальна, чтобы не слать письмо дважды."""

    __tablename__ = "reminders"
    __table_args__ = (UniqueConstraint("loan_id", "kind"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    loan_id: Mapped[int] = mapped_column(ForeignKey("loans.id"), index=True)
    kind: Mapped[ReminderKind] = mapped_column(Enum(ReminderKind))
    sent_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)
