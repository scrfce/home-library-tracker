"""Проверка модуля «Напоминания» (FR-15) и отправителей писем."""

from datetime import date, timedelta

import pytest

from src.services.reminder_service import ReminderService
from src.utils.errors import AppError
from src.utils.mail import ConsoleMailSender, MailError, SmtpMailSender

TODAY = date(2026, 11, 27)


class FakeMail:
    """Запоминает письма вместо отправки."""

    def __init__(self, fail: bool = False) -> None:
        self.fail = fail
        self.sent: list[tuple[str, str, str]] = []

    def send(self, to: str, subject: str, body: str) -> None:
        if self.fail:
            raise MailError("сервер недоступен")
        self.sent.append((to, subject, body))


def issue(loans, owner, book, due: date):
    return loans.issue_book(
        owner.id, book.id, "Иван Петров", due, issue_date=TODAY - timedelta(days=5)
    )


def test_reminder_sent_one_day_before_due(session, loans, owner, book):
    issue(loans, owner, book, TODAY + timedelta(days=1))
    mail = FakeMail()
    report = ReminderService(session, mail).send_due_reminders(TODAY)
    assert report.sent == [owner.email]
    to, subject, body = mail.sent[0]
    assert to == owner.email
    assert "Завтра срок возврата" in subject and "Иван Петров" in body


def test_overdue_reminder_sent_on_first_overdue_day(session, loans, owner, book):
    issue(loans, owner, book, TODAY - timedelta(days=1))
    mail = FakeMail()
    ReminderService(session, mail).send_due_reminders(TODAY)
    assert "Просрочен возврат" in mail.sent[0][1]


def test_no_reminder_on_other_days(session, loans, owner, book):
    issue(loans, owner, book, TODAY + timedelta(days=5))
    mail = FakeMail()
    report = ReminderService(session, mail).send_due_reminders(TODAY)
    assert mail.sent == [] and report.skipped == 1


def test_reminder_is_not_sent_twice(session, loans, owner, book):
    issue(loans, owner, book, TODAY + timedelta(days=1))
    mail = FakeMail()
    service = ReminderService(session, mail)
    service.send_due_reminders(TODAY)
    second = service.send_due_reminders(TODAY)
    assert len(mail.sent) == 1 and second.sent == []


def test_returned_loan_gets_no_reminder(session, loans, owner, book):
    loan = issue(loans, owner, book, TODAY + timedelta(days=1))
    loans.return_book(owner.id, loan.id, return_date=TODAY)
    mail = FakeMail()
    ReminderService(session, mail).send_due_reminders(TODAY)
    assert mail.sent == []


def test_mail_failure_is_reported_and_retried(session, loans, owner, book):
    issue(loans, owner, book, TODAY + timedelta(days=1))
    failing = ReminderService(session, FakeMail(fail=True))
    report = failing.send_due_reminders(TODAY)
    assert report.sent == [] and len(report.failed) == 1
    retry_mail = FakeMail()
    retry = ReminderService(session, retry_mail).send_due_reminders(TODAY)
    assert retry.sent == [owner.email] and len(retry_mail.sent) == 1


def test_console_sender_prints_letter(capsys):
    ConsoleMailSender().send("a@example.com", "Тема", "Текст письма")
    output = capsys.readouterr().out
    assert "a@example.com" in output and "Тема" in output and "Текст письма" in output


def test_smtp_sender_reports_unreachable_server():
    sender = SmtpMailSender("127.0.0.1", 1, "", "", "from@example.com", timeout=1)
    with pytest.raises(MailError) as error:
        sender.send("a@example.com", "Тема", "Текст")
    assert isinstance(error.value, AppError)
