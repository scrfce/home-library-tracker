"""Проверка системы логирования (День 6): файл, формат, уровни, скрытие секретов."""

import logging
from datetime import date, timedelta
from logging.handlers import RotatingFileHandler

import pytest

from config import settings
from src.main import main
from src.services.reminder_service import ReminderService
from src.utils.logging_config import (
    SensitiveDataFilter,
    mask_email,
    mask_secrets,
    setup_logging,
    shutdown_logging,
)
from src.utils.mail import MailError
from tests.helpers import OWNER, add_book, register_and_login, submit

LINE_PATTERN = (
    r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2} (DEBUG|INFO|WARNING|ERROR|CRITICAL) src\.\S+ .+"
)


@pytest.fixture
def log_file(tmp_path):
    """Включает журнал во временный каталог (уровень DEBUG) и выключает после теста."""
    path = setup_logging(tmp_path / "journal", level="DEBUG", console=False)
    yield path
    shutdown_logging()


def read(path) -> str:
    for handler in logging.getLogger("src").handlers:
        handler.flush()
    return path.read_text(encoding="utf-8")


# --- Настройка журнала ---


def test_setup_creates_application_log_with_rotation(log_file):
    assert log_file.name == "application.log" and log_file.parent.exists()
    handlers = logging.getLogger("src").handlers
    assert any(isinstance(h, RotatingFileHandler) for h in handlers)


def test_records_have_timestamp_level_and_message(log_file):
    logging.getLogger("src.demo").info("Проверка записи журнала")
    lines = read(log_file).splitlines()
    import re

    assert re.match(
        r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2} INFO src\.demo Проверка записи журнала$", lines[-1]
    )


def test_all_five_levels_are_written(log_file):
    logger = logging.getLogger("src.demo")
    logger.debug("d")
    logger.info("i")
    logger.warning("w")
    logger.error("e")
    logger.critical("c")
    text = read(log_file)
    for level in ("DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"):
        assert f" {level} src.demo" in text


def test_level_threshold_hides_lower_levels(tmp_path):
    path = setup_logging(tmp_path, level="WARNING", console=False)
    try:
        logging.getLogger("src.demo").info("не должно попасть")
        logging.getLogger("src.demo").warning("должно попасть")
        text = read(path)
    finally:
        shutdown_logging()
    assert "не должно попасть" not in text and "должно попасть" in text


def test_unknown_level_falls_back_to_info(tmp_path):
    setup_logging(tmp_path, level="НЕТ-ТАКОГО", console=False)
    try:
        assert logging.getLogger("src").level == logging.INFO
    finally:
        shutdown_logging()


def test_repeated_setup_does_not_duplicate_lines(tmp_path):
    setup_logging(tmp_path, level="INFO", console=False)
    path = setup_logging(tmp_path, level="INFO", console=False)
    try:
        logging.getLogger("src.demo").info("одна запись")
        assert read(path).count("одна запись") == 1
    finally:
        shutdown_logging()


# --- Скрытие конфиденциальных данных ---


@pytest.mark.parametrize(
    ("text", "hidden"),
    [
        ("вход password=secret-pass-1 выполнен", "secret-pass-1"),
        ("token: abc123XYZ", "abc123XYZ"),
        ("csrf_token=deadbeef", "deadbeef"),
        ("SECRET_KEY = my-key", "my-key"),
        ("hash pbkdf2_sha256$200000$aabbcc$ddeeff в базе", "ddeeff"),
    ],
)
def test_mask_secrets_hides_values(text, hidden):
    assert hidden not in mask_secrets(text) and "[скрыто]" in mask_secrets(text)


def test_mask_secrets_keeps_ordinary_text():
    assert mask_secrets("Добавлена книга id=5") == "Добавлена книга id=5"


def test_mask_email():
    assert mask_email("maria@example.com") == "m***@example.com"
    assert mask_email("") == "[скрыто]" and mask_email(None) == "[скрыто]"


def test_filter_masks_arguments_of_record(log_file):
    logging.getLogger("src.demo").info("попытка %s", "password=hunter2-secret")
    text = read(log_file)
    assert "hunter2-secret" not in text and "[скрыто]" in text


def test_filter_object_always_lets_record_through():
    record = logging.LogRecord("src.x", logging.INFO, "f", 1, "token=abc", (), None)
    assert SensitiveDataFilter().filter(record) is True and "abc" not in record.msg


def test_registration_and_login_do_not_leak_secrets(log_file, auth):
    user = auth.register_user("Мария", "maria@example.com", "secret-pass-1")
    auth.login("maria@example.com", "secret-pass-1")
    text = read(log_file)
    assert "secret-pass-1" not in text and user.password_hash not in text
    assert "Зарегистрирован пользователь" in text and "аутентифицирован" in text


def test_failed_login_is_warning_with_masked_email(log_file, auth, owner):
    with pytest.raises(Exception, match="Неверный"):
        auth.login("maria@example.com", "wrong-password")
    text = read(log_file)
    assert " WARNING " in text and "Неудачная попытка входа" in text
    assert "maria@example.com" not in text and "m***@example.com" in text
    assert "wrong-password" not in text


# --- События работы приложения ---


def test_business_operations_are_logged(log_file, catalog, loans, owner, book):
    loan = loans.issue_book(owner.id, book.id, "Иван", date.today() + timedelta(days=5))
    loans.return_book(owner.id, loan.id)
    catalog.update_book(owner.id, book.id, location="Шкаф")
    text = read(log_file)
    assert "Добавлена книга" in text and "выдана" in text and "возвращена" in text
    assert "Изменена книга" in text and "Иван" not in text  # персональные данные не пишем


def test_web_events_are_logged_without_tokens(log_file, app, client):
    register_and_login(client)
    add_book(client)
    from tests.helpers import invite_token

    token = invite_token(client)
    client.get(f"/join/{token}")
    text = read(log_file)
    assert token not in text
    assert "GET /join/<token>" in text
    assert "Добавлена книга" in text


def test_validation_error_is_warning(log_file, client):
    register_and_login(client)
    submit(client, "/books/new", {"title": "Без автора", "author": ""})
    assert "WARNING" in read(log_file) and "Некорректные данные" in read(log_file)


def test_access_denied_is_warning(log_file, app, client):
    register_and_login(client)
    add_book(client)
    other = app.test_client()
    register_and_login(
        other, {"name": "Пётр", "email": "petr@example.com", "password": "secret-pass-2"}
    )
    assert other.get("/books/1").status_code == 403
    assert "Отказ в доступе" in read(log_file)


def test_csrf_failure_is_warning(log_file, client):
    client.post("/register", data=OWNER)
    assert "CSRF" in read(log_file)


def test_unexpected_error_gives_friendly_page_and_error_with_traceback(
    log_file, app, client, monkeypatch
):
    register_and_login(client)
    from src.services.catalog_service import CatalogService

    def broken(self, *args, **kwargs):
        raise RuntimeError("тестовая поломка")

    monkeypatch.setattr(CatalogService, "search_books", broken)
    response = client.get("/books")
    body = response.get_data(as_text=True)
    assert response.status_code == 500 and "Ошибка 500" in body
    assert "Traceback" not in body and "RuntimeError" not in body  # детали не показываем
    text = read(log_file)
    assert " ERROR " in text and "Необработанная ошибка" in text
    assert "Traceback" in text and "тестовая поломка" in text


def test_mail_failure_is_logged_as_error(log_file, session, loans, owner, book):
    loans.issue_book(owner.id, book.id, "Иван", date.today() + timedelta(days=1))

    class BrokenMail:
        def send(self, *args):
            raise MailError("сервер недоступен")

    ReminderService(session, BrokenMail()).send_due_reminders(date.today())
    text = read(log_file)
    assert " ERROR " in text and "Не удалось отправить напоминание" in text


def test_reminders_are_logged(log_file, session, loans, owner, book):
    loans.issue_book(owner.id, book.id, "Иван", date.today() + timedelta(days=1))

    class Mail:
        def send(self, *args):
            pass

    ReminderService(session, Mail()).send_due_reminders(date.today())
    assert "Отправлено напоминание" in read(log_file) and "Проверка сроков завершена" in read(
        log_file
    )


def test_secret_key_warning_when_default(tmp_path):
    from src.app import create_app
    from src.database import create_session_factory

    path = setup_logging(tmp_path, level="INFO", console=False)
    try:
        create_app(session_factory=create_session_factory("sqlite:///:memory:"))
        assert "секретный ключ по умолчанию" in read(path)
    finally:
        shutdown_logging()


# --- Запуск и завершение приложения ---


def test_startup_and_shutdown_are_logged(monkeypatch, tmp_path):
    monkeypatch.setattr(settings, "DATABASE_URL", f"sqlite:///{tmp_path / 'a.db'}")
    monkeypatch.setattr(settings, "LOG_DIR", tmp_path / "logs")
    assert main(["--send-reminders"]) == 0
    text = (tmp_path / "logs" / "application.log").read_text(encoding="utf-8")
    assert "Приложение запущено" in text and "Приложение остановлено" in text
    assert text.index("Приложение запущено") < text.index("Приложение остановлено")


def test_database_failure_is_critical_and_exit_code_is_1(monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(
        settings, "DATABASE_URL", f"sqlite:///{tmp_path / 'нет' / 'каталога' / 'x.db'}"
    )
    monkeypatch.setattr(settings, "LOG_DIR", tmp_path / "logs")
    assert main([]) == 1
    text = (tmp_path / "logs" / "application.log").read_text(encoding="utf-8")
    assert " CRITICAL " in text and "База данных недоступна" in text
    assert "Критическая ошибка" in capsys.readouterr().err
    assert all(line[:4].isdigit() for line in text.splitlines())  # каждая запись — одна строка


def test_logging_does_not_break_caplog_after_shutdown(caplog):
    with caplog.at_level(logging.INFO, logger="src"):
        logging.getLogger("src.demo").info("после остановки журнала")
    assert "после остановки журнала" in caplog.text


# --- BUG-010: запуск командой python -m src.main ---


def test_bug010_module_run_writes_startup_and_critical_to_file(tmp_path):
    """Запуск настоящей командой: имя логгера не должно быть «__main__»."""
    import os
    import subprocess
    import sys
    from pathlib import Path

    root = Path(__file__).resolve().parent.parent
    env = dict(
        os.environ,
        HOMELIBRARY_LOG_DIR=str(tmp_path / "logs"),
        HOMELIBRARY_DATABASE_URL=f"sqlite:///{tmp_path / 'нет' / 'x.db'}",
    )
    result = subprocess.run(
        [sys.executable, "-m", "src.main"],
        cwd=root,
        env=env,
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert result.returncode == 1
    text = (tmp_path / "logs" / "application.log").read_text(encoding="utf-8")
    assert " INFO src.main Приложение запущено" in text
    assert " CRITICAL src.main База данных недоступна" in text
    assert "__main__" not in text
