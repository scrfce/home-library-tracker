"""Регрессионные тесты для ошибок, найденных при отладке (День 6, BUG-001–BUG-008)."""

from datetime import date, timedelta

import pytest
from sqlalchemy import event, text

from src.models.repositories import UserRepository
from src.routes.helpers import safe_redirect_target
from src.utils.errors import BusinessRuleError, NotFoundError, ValidationError
from src.utils.validation import parse_int
from tests.helpers import (
    OWNER,
    add_book,
    due_in,
    new_client_with_reader,
    register,
    register_and_login,
    submit,
)


def page(response) -> str:
    return response.get_data(as_text=True)


# --- BUG-001: проверка CSRF-токена для посетителя без сессии ---


def test_bug001_post_without_token_and_without_session_is_rejected(client):
    response = client.post("/register", data=OWNER)
    assert response.status_code == 400
    assert "Каталог" not in page(client.get("/login"))
    assert "Неверный" not in page(response)


def test_bug001_user_is_not_created_by_forged_post(app, client):
    client.post("/register", data=OWNER)
    with app.config["SESSION_FACTORY"]() as session:
        assert UserRepository(session).get_by_email(OWNER["email"]) is None


def test_bug001_empty_token_is_rejected_even_with_session(client):
    register(client)
    response = client.post("/login", data={"email": OWNER["email"], "csrf_token": ""})
    assert response.status_code == 400


# --- BUG-002: нестандартные цифры в поле «год» ---


@pytest.mark.parametrize("value", ["²", "①", "١٩٦٧", "12a", "-5", "1.5", True])
def test_bug002_parse_int_rejects_non_ascii_digits_and_text(value):
    with pytest.raises(ValidationError):
        parse_int(value, "год")


def test_bug002_parse_int_accepts_numbers_and_empty():
    assert parse_int("1967", "год") == 1967
    assert parse_int(" 1967 ", "год") == 1967
    assert parse_int("", "год") is None
    assert parse_int(None, "год") is None
    assert parse_int(1967, "год") == 1967


def test_bug002_form_with_superscript_year_shows_message_not_500(client):
    register_and_login(client)
    response = submit(client, "/books/new", {"title": "Книга", "author": "Автор", "year": "²"})
    assert response.status_code == 200
    assert "должно быть целым числом" in page(response)


# --- BUG-003: открытое перенаправление ---


@pytest.mark.parametrize(
    "target",
    ["https://evil.example/phish", "//evil.example", "/\\evil.example", "javascript:alert(1)"],
)
def test_bug003_external_targets_are_replaced_by_default(app, target):
    with app.test_request_context("/"):
        assert safe_redirect_target(target, "/books/1") == "/books/1"


def test_bug003_internal_target_is_kept(app):
    with app.test_request_context("/"):
        assert safe_redirect_target("/loans", "/books/1") == "/loans"
        assert safe_redirect_target(None, "/books/1") == "/books/1"


def test_bug003_return_does_not_redirect_to_external_site(client):
    register_and_login(client)
    add_book(client)
    submit(client, "/books/1/issue", {"borrower_name": "Иван", "due_date": due_in(7)})
    response = submit(
        client, "/loans/1/return", {"next": "https://evil.example/phish"}, follow=False
    )
    assert response.status_code == 302
    assert "evil.example" not in response.headers["Location"]


# --- BUG-004: записи-сироты после удаления книги ---


def test_bug004_delete_book_removes_requests_and_reminders(app, client):
    register_and_login(client)
    add_book(client)
    add_book(client, title="Идиот", author="Достоевский")
    reader_client = new_client_with_reader(app, client)
    submit(reader_client, "/books/1/request", {"comment": "хочу"}, referer="/books/1")

    from src.services.reminder_service import ReminderService

    submit(client, "/books/2/issue", {"borrower_name": "Иван", "due_date": due_in(1)})
    with app.config["SESSION_FACTORY"]() as session:
        mail = type("Mail", (), {"send": lambda self, *a, **k: None})()
        ReminderService(session, mail).send_due_reminders(date.today())
    submit(client, "/loans/1/return")
    submit(client, "/books/1/delete", referer="/books/1")
    submit(client, "/books/2/delete", referer="/books/2")

    with app.config["SESSION_FACTORY"]() as session:
        for table in ("book_requests", "reminders", "loans"):
            assert session.scalar(text(f"SELECT COUNT(*) FROM {table}")) == 0


def test_bug004_foreign_keys_are_enforced(session):
    assert session.scalar(text("PRAGMA foreign_keys")) == 1


# --- BUG-005: спецсимволы LIKE в поиске ---


@pytest.fixture
def percent_books(catalog, owner):
    catalog.add_book(owner.id, "Python на 100%", "Автор")
    catalog.add_book(owner.id, "Идиот", "Достоевский")
    catalog.add_book(owner.id, "snake_case", "Автор")
    return owner


def test_bug005_percent_matches_only_literal_percent(catalog, percent_books):
    assert [b.title for b in catalog.search_books(percent_books.id, query="%")] == [
        "Python на 100%"
    ]


def test_bug005_underscore_matches_only_literal_underscore(catalog, percent_books):
    assert [b.title for b in catalog.search_books(percent_books.id, query="_")] == ["snake_case"]


def test_bug005_backslash_is_safe(catalog, percent_books):
    assert catalog.search_books(percent_books.id, query="\\") == []


def test_bug005_normal_search_still_works(catalog, percent_books):
    assert [b.title for b in catalog.search_books(percent_books.id, query="ИДИОТ")] == ["Идиот"]


# --- BUG-006: выдача на пользователя из чужой библиотеки ---


def test_bug006_cannot_issue_to_foreign_user(loans, owner, other_owner, book):
    with pytest.raises(NotFoundError):
        loans.issue_book(
            owner.id,
            book.id,
            "Любое имя",
            date.today() + timedelta(days=5),
            reader_id=other_owner.id,
        )
    assert book.is_available()


def test_bug006_cannot_issue_to_unknown_user(loans, owner, book):
    with pytest.raises(NotFoundError):
        loans.issue_book(owner.id, book.id, "Имя", date.today() + timedelta(days=5), reader_id=999)


def test_bug006_reader_name_is_used_when_name_not_given(loans, owner, reader, book):
    loan = loans.issue_book(
        owner.id, book.id, None, date.today() + timedelta(days=5), reader_id=reader.id
    )
    assert loan.borrower.name == reader.name and loan.borrower.reader_id == reader.id


def test_bug006_web_foreign_reader_id_is_rejected(app, client):
    register_and_login(client)
    other = app.test_client()
    register_and_login(
        other, {"name": "Пётр Чужой", "email": "petr@example.com", "password": "secret-pass-2"}
    )
    add_book(client)
    response = submit(
        client, "/books/1/issue", {"reader_id": "2", "due_date": due_in(7)}, referer="/books/1"
    )
    assert "Читатель не найден в вашей библиотеке" in page(response)
    assert "Пётр Чужой" not in page(response)


# --- BUG-007: одновременная регистрация с одним email ---


def test_bug007_integrity_error_becomes_business_error(auth, owner, monkeypatch):
    monkeypatch.setattr(UserRepository, "get_by_email", lambda self, email: None)
    with pytest.raises(BusinessRuleError):
        auth.register_user("Другая", owner.email, "another-pass-9")


def test_bug007_session_is_usable_after_rejected_registration(auth, owner, monkeypatch):
    original = UserRepository.get_by_email
    monkeypatch.setattr(UserRepository, "get_by_email", lambda self, email: None)
    with pytest.raises(BusinessRuleError):
        auth.register_user("Другая", owner.email, "another-pass-9")
    monkeypatch.setattr(UserRepository, "get_by_email", original)
    assert auth.register_user("Новая", "new@example.com", "new-pass-123").id is not None


# --- BUG-008: лишние SQL-запросы на страницах выдач ---


def count_statements(app, run):
    statements = []
    engine = app.config["SESSION_FACTORY"].kw["bind"]

    def listener(*_args):
        statements.append(1)

    event.listen(engine, "before_cursor_execute", listener)
    try:
        run()
    finally:
        event.remove(engine, "before_cursor_execute", listener)
    return len(statements)


@pytest.mark.parametrize("url", ["/loans", "/loans/history", "/requests"])
def test_bug008_list_pages_use_constant_number_of_queries(app, client, url):
    register_and_login(client)
    for index in range(15):
        add_book(client, title=f"Книга {index}", author="Автор")
        submit(
            client,
            f"/books/{index + 1}/issue",
            {"borrower_name": f"Человек {index}", "due_date": due_in(9)},
        )
    assert count_statements(app, lambda: client.get(url)) <= 6
