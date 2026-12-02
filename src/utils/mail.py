"""Отправка писем (внешний почтовый сервис, интерфейс SMTP на диаграмме компонентов)."""

import smtplib
from email.message import EmailMessage
from typing import Protocol

from config import settings
from src.utils.errors import ExternalServiceError


class MailError(ExternalServiceError):
    """Письмо не удалось отправить (внешний SMTP-сервис)."""


class MailSender(Protocol):
    """Интерфейс отправителя писем: любой объект с методом send."""

    def send(self, to: str, subject: str, body: str) -> None:
        """Отправляет письмо или выбрасывает MailError."""


class ConsoleMailSender:
    """Печатает письма в консоль; используется при разработке и в демонстрации."""

    def send(self, to: str, subject: str, body: str) -> None:
        print(f"[письмо] Кому: {to}\n[письмо] Тема: {subject}\n[письмо] {body}\n")


class SmtpMailSender:
    """Отправляет письма через SMTP-сервер с шифрованием STARTTLS (NFR-05)."""

    def __init__(
        self, host: str, port: int, user: str, password: str, sender: str, timeout: int = 10
    ) -> None:
        self._host, self._port = host, port
        self._user, self._password = user, password
        self._sender, self._timeout = sender, timeout

    def send(self, to: str, subject: str, body: str) -> None:
        message = EmailMessage()
        message["From"], message["To"], message["Subject"] = self._sender, to, subject
        message.set_content(body)
        try:
            with smtplib.SMTP(self._host, self._port, timeout=self._timeout) as server:
                server.starttls()
                if self._user:
                    server.login(self._user, self._password)
                server.send_message(message)
        except (OSError, smtplib.SMTPException) as error:
            raise MailError(
                f"Не удалось отправить письмо через SMTP {self._host}:{self._port}: {error}",
                public="Почтовый сервис временно недоступен. Письмо не отправлено.",
            ) from error


def create_mail_sender() -> MailSender:
    """Создаёт отправитель писем по настройке MAIL_BACKEND."""
    if settings.MAIL_BACKEND == "smtp":
        return SmtpMailSender(
            settings.SMTP_HOST,
            settings.SMTP_PORT,
            settings.SMTP_USER,
            settings.SMTP_PASSWORD,
            settings.MAIL_FROM,
        )
    return ConsoleMailSender()
