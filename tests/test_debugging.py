"""Регрессионные тесты для ошибок, найденных при отладке (День 6).

Каждый тест назван по идентификатору ошибки из отчёта, чтобы после
исправлений можно было повторно проверить проблемный сценарий.
"""

from datetime import date, timedelta

import pytest

from src.models import Role
from src.utils.errors import AccessDeniedError, NotFoundError
from tests.helpers import add_book, due_in, register_and_login, submit


def text(response) -> str:
    return response.get_data(as_text=True)


# --- BUG-001. Обход CSRF-защиты при пустой сессии ---


def test_bug_001_post_without_token_in_fresh_session_is_rejected(app):
    client = app.test_client()
    response = client.post(
        "/login", data={"email": "maria@example.com", "password": "secret-pass-1"}
    )
    assert response.status_code == 400
    assert "Форма устарела" in text(response)


# --- BUG-002. Символы % и _ работали как шаблоны SQL LIKE ---


@pytest.mark.parametrize("query", ["%", "_", "%%"])
def test_bug_002_like_wildcards_are_searched_as_text(client, query):
    register_and_login(client)
    add_book(client)
    response = client.get("/books", query_string={"q": query})
    assert "Книги не найдены" in text(response)


# --- BUG-003. Выдача книги читателю из чужой библиотеки ---


def test_bug_003_foreign_reader_cannot_be_assigned(loans, auth, catalog, owner, other_owner):
    foreign_reader = auth.register_user(
        "Чужой",
        "foreign@example.com",
        "secret-pass-3",
        Role.READER,
        library_owner_id=other_owner.id,
    )
    book = catalog.add_book(owner.id, "Книга", "Автор")
    with pytest.raises(AccessDeniedError):
        loans.issue_book(
            owner.id,
            book.id,
            "",
            date.today() + timedelta(days=7),
            reader_id=foreign_reader.id,
        )
    assert book.is_available()


# --- BUG-004. Проверка дат выполнялась раньше поиска книги ---


def test_bug_004_missing_book_is_reported_before_dates(loans, owner):
    with pytest.raises(NotFoundError):
        loans.issue_book(owner.id, 999, "Иван", date.today() - timedelta(days=3))


# --- BUG-005. Unicode-цифра в годе издания вызывала ошибку 500 ---


@pytest.mark.parametrize("year", ["²", "①", "9" * 4301])
def test_bug_005_non_decimal_year_is_rejected_without_crash(client, year):
    register_and_login(client)
    response = submit(
        client, "/books/new", {"title": "Проверка года", "author": "Автор", "year": year}
    )
    assert response.status_code == 200
    assert "Год издания должен быть целым числом" in text(response)
    assert "Проверка года" not in text(client.get("/books"))


# --- BUG-006. Открытое перенаправление через поле next ---


def test_bug_006_return_ignores_external_redirect(client):
    register_and_login(client)
    add_book(client)
    submit(client, "/books/1/issue", {"borrower_name": "Иван", "due_date": due_in(7)})
    response = submit(
        client,
        "/loans/1/return",
        {"next": "https://evil.example/phish"},
        follow=False,
    )
    assert response.status_code == 302
    assert "evil.example" not in response.headers["Location"]

    submit(client, "/books/1/issue", {"borrower_name": "Иван", "due_date": due_in(7)})
    local = submit(client, "/loans/2/return", {"next": "/loans"}, follow=False)
    assert local.headers["Location"] == "/loans"
