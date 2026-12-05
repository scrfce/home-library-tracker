"""Автоматические модульные тесты для Дня 10 (аналог Vitest для Python — pytest).

Покрывают реальные функции проекта: валидацию, безопасность и защиту перенаправлений.
Каждая функция проверяется на корректных и некорректных данных, границах и исключениях.
"""

from datetime import date

import pytest

from src.routes.helpers import safe_redirect_target
from src.utils.errors import ValidationError
from src.utils.security import hash_password, verify_password
from src.utils.validation import (
    parse_date,
    parse_int,
    validate_email,
    validate_isbn,
    validate_loan_dates,
    validate_password,
    validate_tags,
    validate_year,
)
from tests.helpers import register_and_login

# --- UT-01: validate_email ---


@pytest.mark.parametrize(
    "value,expected",
    [
        ("user@example.com", "user@example.com"),
        ("User.Name+tag@Example.COM", "user.name+tag@example.com"),
    ],
)
def test_ut01_validate_email_accepts_valid_addresses(value, expected):
    assert validate_email(value) == expected


@pytest.mark.parametrize("value", ["bad-email", "user@", "@example.com", "a@b.c"])
def test_ut01_validate_email_rejects_invalid_format(value):
    with pytest.raises(ValidationError, match="неверный формат"):
        validate_email(value)


def test_ut01_validate_email_rejects_too_long_value():
    with pytest.raises(ValidationError, match="длиннее"):
        validate_email("a" * 250 + "@example.com")


# --- UT-02: validate_password ---


def test_ut02_validate_password_accepts_valid_value():
    assert validate_password("secret-pass-1") == "secret-pass-1"


@pytest.mark.parametrize("value", ["1234567", ""])
def test_ut02_validate_password_rejects_short_value(value):
    with pytest.raises(ValidationError):
        validate_password(value)


def test_ut02_validate_password_rejects_blank_value():
    with pytest.raises(ValidationError, match="обязателен"):
        validate_password("        ")


def test_ut02_validate_password_rejects_too_long_value():
    with pytest.raises(ValidationError, match="длиннее"):
        validate_password("a" * 129)


# --- UT-03: validate_year ---


@pytest.mark.parametrize("value,expected", [(None, None), ("", None), (1967, 1967)])
def test_ut03_validate_year_accepts_valid_values(value, expected):
    assert validate_year(value) == expected


@pytest.mark.parametrize("value", [999, 3000])
def test_ut03_validate_year_rejects_out_of_range(value):
    with pytest.raises(ValidationError, match="диапазона"):
        validate_year(value)


def test_ut03_validate_year_rejects_text():
    with pytest.raises(ValidationError, match="целым числом"):
        validate_year("1967")


# --- UT-04: parse_int ---


@pytest.mark.parametrize("value,expected", [("1967", 1967), (" 1967 ", 1967), (None, None)])
def test_ut04_parse_int_accepts_numbers(value, expected):
    assert parse_int(value, "год") == expected


@pytest.mark.parametrize("value", ["²", "١٩٦٧", "-5", "1.5", True])
def test_ut04_parse_int_rejects_invalid_values(value):
    with pytest.raises(ValidationError):
        parse_int(value, "год")


# --- UT-05: parse_date ---


def test_ut05_parse_date_accepts_iso_date():
    assert parse_date("2026-12-04", "дата") == date(2026, 12, 4)


@pytest.mark.parametrize("value", ["20261204", "2026-W01-1", "не дата"])
def test_ut05_parse_date_rejects_wrong_format(value):
    with pytest.raises(ValidationError, match="формате ГГГГ-ММ-ДД"):
        parse_date(value, "дата")


def test_ut05_parse_date_empty_optional_value():
    assert parse_date("", "дата", required=False) is None


def test_ut05_parse_date_accepts_date_object():
    value = date(2026, 12, 4)
    assert parse_date(value, "дата") is value


def test_ut05_parse_date_rejects_impossible_calendar_date():
    with pytest.raises(ValidationError, match="формате ГГГГ-ММ-ДД"):
        parse_date("2026-13-45", "дата")


# --- UT-06: validate_tags ---


def test_ut06_validate_tags_deduplicates_case_insensitively():
    result = validate_tags("роман, РОМАН, мистика")
    assert result == ["роман", "мистика"]


def test_ut06_validate_tags_accepts_list():
    assert validate_tags(["фантастика", "юмор"]) == ["фантастика", "юмор"]


def test_ut06_validate_tags_rejects_more_than_ten():
    with pytest.raises(ValidationError, match="10 тегов"):
        validate_tags([f"тег{i}" for i in range(11)])


def test_ut06_validate_tags_rejects_wrong_type():
    with pytest.raises(ValidationError):
        validate_tags(42)


# --- UT-07: validate_isbn ---


@pytest.mark.parametrize("value", ["9785389016866", "978-5-389-01686-6"])
def test_ut07_validate_isbn_accepts_thirteen_digits(value):
    assert validate_isbn(value) == value


@pytest.mark.parametrize("value", ["12345", "abcdefghijkl", "12345678901234"])
def test_ut07_validate_isbn_rejects_invalid_values(value):
    with pytest.raises(ValidationError, match="10 или 13 цифр"):
        validate_isbn(value)


# --- UT-08: validate_loan_dates ---


def test_ut08_validate_loan_dates_accepts_valid_period():
    start, end = validate_loan_dates(date(2026, 12, 1), date(2026, 12, 15))
    assert (start, end) == (date(2026, 12, 1), date(2026, 12, 15))


def test_ut08_validate_loan_dates_rejects_return_before_issue():
    with pytest.raises(ValidationError, match="раньше даты выдачи"):
        validate_loan_dates(date(2026, 12, 2), date(2026, 12, 1))


def test_ut08_validate_loan_dates_rejects_period_over_90_days():
    with pytest.raises(ValidationError, match="90 дней"):
        validate_loan_dates(date(2026, 12, 1), date(2027, 3, 15))


def test_ut08_validate_loan_dates_rejects_non_dates():
    with pytest.raises(ValidationError):
        validate_loan_dates("2026-12-01", date(2026, 12, 15))


# --- UT-09: safe_redirect_target ---


@pytest.mark.parametrize("target", ["/books", "/loans?status=open"])
def test_ut09_safe_redirect_accepts_local_paths(target):
    assert safe_redirect_target(target, "/books") == target


@pytest.mark.parametrize(
    "target", ["https://evil.example", "//evil.example", "/\\evil", "books", None]
)
def test_ut09_safe_redirect_rejects_unsafe_targets(app, target):
    # Функция пишет предупреждение в журнал приложения — нужен контекст Flask.
    with app.app_context():
        assert safe_redirect_target(target, "/books") == "/books"


# --- UT-10: hash_password / verify_password ---


def test_ut10_password_hash_is_not_stored_in_plain_text():
    stored = hash_password("secret-pass-1")
    assert "secret-pass-1" not in stored
    assert stored.startswith("pbkdf2_sha256$")


def test_ut10_verify_password_accepts_correct_password():
    assert verify_password("secret-pass-1", hash_password("secret-pass-1")) is True


def test_ut10_verify_password_rejects_wrong_password():
    assert verify_password("wrong-password", hash_password("secret-pass-1")) is False


def test_ut10_verify_password_rejects_corrupted_hash():
    assert verify_password("secret-pass-1", "pbkdf2_sha256$broken$hash") is False


# --- UT-11: reader_required (защита читательских маршрутов) ---


# --- UT-12: catalog_stats (одна агрегация вместо загрузки всех книг) ---


def test_ut12_catalog_stats_counts_available_and_on_loan(app):
    from src.database import create_session_factory
    from src.services.auth_service import AuthService
    from src.services.catalog_service import CatalogService
    from src.services.loan_service import LoanService

    factory = create_session_factory("sqlite:///:memory:")
    with factory() as session:
        auth, catalog = AuthService(session), CatalogService(session)
        owner = auth.register_user("Мария", "maria@example.com", "secret-pass-1")
        first = catalog.add_book(owner.id, "Первая", "Автор")
        catalog.add_book(owner.id, "Вторая", "Автор")
        LoanService(session).issue_book(
            owner.id, first.id, "Иван", date.today() + __import__("datetime").timedelta(days=7)
        )
        stats = catalog.catalog_stats(owner.id)
        assert stats == {"total": 2, "available": 1, "on_loan": 1}


def test_ut11_owner_cannot_open_reader_only_page(app):
    client = app.test_client()
    register_and_login(client)
    # /requests — страница Владельца, /my-books — только для Читателя.
    assert client.get("/requests").status_code == 200
    assert client.get("/my-books").status_code == 403
