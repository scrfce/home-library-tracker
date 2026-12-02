"""Модуль «Напоминания»: письма о приближающемся и истёкшем сроке возврата (FR-15)."""

from dataclasses import dataclass, field
from datetime import date, datetime

from sqlalchemy.orm import Session

from src.models import Loan, ReminderKind
from src.models.repositories import LoanRepository, ReminderRepository, UserRepository
from src.utils.errors import AppError
from src.utils.logging import get_logger, mask_email
from src.utils.mail import MailSender

logger = get_logger(__name__)


@dataclass
class ReminderReport:
    """Итог одного запуска проверки сроков."""

    sent: list[str] = field(default_factory=list)
    failed: list[str] = field(default_factory=list)
    skipped: int = 0


class ReminderService:
    """Ежедневная проверка сроков возврата и отправка писем Владельцам."""

    def __init__(self, session: Session, mail: MailSender) -> None:
        self._session = session
        self._mail = mail
        self._loans = LoanRepository(session)
        self._reminders = ReminderRepository(session)
        self._users = UserRepository(session)

    def send_due_reminders(self, today: date | None = None) -> ReminderReport:
        """Отправляет напоминания за 1 день до срока и в первый день просрочки (FR-15).

        Каждое напоминание отправляется один раз: факт отправки хранится в базе.
        Ошибка отправки одного письма не мешает остальным.
        """
        current = today or date.today()
        report = ReminderReport()
        logger.info("Проверка сроков возврата на %s", current.isoformat())
        for loan in self._loans.list_all_open():
            kind = self._kind_for(loan, current)
            if kind is None or self._reminders.exists(loan.id, kind):
                report.skipped += 1
                continue
            owner = self._users.get(loan.book.owner_id)
            if owner is None:
                logger.error("Владелец книги не найден: loan_id=%s", loan.id)
                report.failed.append(f"loan_id={loan.id}: владелец не найден")
                continue
            subject, body = self._compose(loan, kind)
            try:
                self._mail.send(owner.email, subject, body)
            except AppError as error:
                logger.error(
                    "Не удалось отправить напоминание: loan_id=%s, email=%s — %s",
                    loan.id,
                    mask_email(owner.email),
                    error,
                )
                report.failed.append(f"{owner.email}: {error}")
                continue
            self._reminders.add(loan.id, kind, datetime.now())
            report.sent.append(owner.email)
            logger.info(
                "Отправлено напоминание: loan_id=%s, вид=%s, email=%s",
                loan.id,
                kind.value,
                mask_email(owner.email),
            )
        self._session.commit()
        logger.info(
            "Проверка сроков завершена: отправлено %s, ошибок %s, пропущено %s",
            len(report.sent),
            len(report.failed),
            report.skipped,
        )
        return report

    @staticmethod
    def _kind_for(loan: Loan, today: date) -> ReminderKind | None:
        """Определяет, нужно ли напоминание сегодня."""
        days_left = (loan.due_date - today).days
        if days_left == 1:
            return ReminderKind.BEFORE_DUE
        if days_left == -1:
            return ReminderKind.OVERDUE
        return None

    @staticmethod
    def _compose(loan: Loan, kind: ReminderKind) -> tuple[str, str]:
        """Формирует тему и текст письма."""
        book, who, due = loan.book.title, loan.borrower.name, loan.due_date.strftime("%d.%m.%Y")
        if kind is ReminderKind.BEFORE_DUE:
            return (
                f"Завтра срок возврата книги «{book}»",
                f"Книгу «{book}» нужно вернуть завтра ({due}). Получатель: {who}.",
            )
        return (
            f"Просрочен возврат книги «{book}»",
            f"Срок возврата книги «{book}» истёк {due}. Получатель: {who}.",
        )
