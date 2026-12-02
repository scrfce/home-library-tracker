"""День 7: тестирование обработки исключений и валидации данных.

Каждый тест соответствует одному сценарию из таблицы результатов отчёта.
"""

from datetime import date

import pytest

from config import settings
from src.services.catalog_service import CatalogService
from src.utils.errors import (
    AccessDeniedError,
    DatabaseError,
    ExternalServiceError,
    NotFoundError,
    ValidationError,
)
from src.utils.mail import MailError
from src.utils.validation import (
    parse_int,
    require_text,
    validate_email,
    validate_loan_dates,
    validate_year,
)


def test_ex01_empty_required_field():
    """EX-01: пустое обязательное поле отклоняется."""
    with pytest.raises(ValidationError, match="обязательно"):
        require_text("   ", "название", settings.MAX_NAME_LENGTH)


def test_ex02_wrong_data_type():
    """EX-02: нечисловое значение года не превращается в число."""
    with pytest.raises(ValidationError, match="целым числом"):
        parse_int("²", "год издания")


def test_ex03_value_out_of_range():
    """EX-03: год вне допустимого диапазона отклоняется."""
    with pytest.raises(ValidationError, match="диапазона"):
        validate_year(3000)


def test_ex04_invalid_format():
    """EX-04: адрес почты неверного формата отклоняется."""
    with pytest.raises(ValidationError, match="формат"):
        validate_email("not-an-email")


def test_ex05_missing_object(session, owner):
    """EX-05: обращение к отсутствующей книге даёт NotFoundError."""
    with pytest.raises(NotFoundError):
        CatalogService(session).get_book(owner.id, 999)


def test_ex06_insufficient_rights(session, other_owner, book):
    """EX-06: чужую книгу нельзя открыть — AccessDeniedError."""
    with pytest.raises(AccessDeniedError):
        CatalogService(session).get_book(other_owner.id, book.id)


def test_ex07_external_component_error():
    """EX-07: ошибка SMTP относится к внешним сервисам."""
    error = MailError("smtp failure")
    assert isinstance(error, ExternalServiceError)
    assert error.status_code == 502
    assert "smtp failure" not in error.public


def test_ex08_artificial_exception(app, client, caplog):
    """EX-08: искусственное исключение даёт 500 без утечки деталей."""

    def boom():
        raise RuntimeError("SECRET-DETAIL-12345")

    app.add_url_rule("/_test/runtime-error", "test_runtime_error", boom)
    response = client.get("/_test/runtime-error")
    assert response.status_code == 500
    assert "SECRET-DETAIL-12345" not in response.get_data(as_text=True)
    assert "SECRET-DETAIL-12345" in caplog.text


def test_ex09_database_error_handler(app, client, caplog):
    """EX-09: ошибка базы данных даёт 503 и безопасное сообщение."""

    def boom():
        raise DatabaseError("sqlite3.OperationalError: unable to open database file")

    app.add_url_rule("/_test/db-error", "test_db_error", boom)
    response = client.get("/_test/db-error")
    assert response.status_code == 503
    assert "sqlite3" not in response.get_data(as_text=True)
    assert "База данных временно недоступна" in response.get_data(as_text=True)
    assert "sqlite3.OperationalError" in caplog.text


def test_ex10_business_dates_rule():
    """EX-10: бизнес-правило срока выдачи проверяется отдельно от типа."""
    with pytest.raises(ValidationError, match="раньше"):
        validate_loan_dates(date(2026, 5, 10), date(2026, 5, 9))
    with pytest.raises(ValidationError, match="90 дней"):
        validate_loan_dates(date(2026, 1, 1), date(2027, 1, 1))


def test_ex11_valid_data_is_cleaned():
    """Позитивный контроль: корректные данные проходят проверку."""
    assert require_text("  Книга  ", "название", 100) == "Книга"
    assert validate_email(" User@Example.COM ") == "user@example.com"
    assert parse_int("2026", "год издания") == 2026
    assert validate_year(2026) == 2026
