"""Регрессионные тесты дефектов, найденных при ручном тестировании (День 9)."""

from datetime import date, timedelta

import pytest

from src.models import Book, Invitation, User
from src.utils.errors import NotFoundError, ValidationError
from src.utils.validation import parse_date
from tests.helpers import (
    READER,
    add_book,
    due_in,
    invite_token,
    login,
    register_and_login,
    submit,
)


def page(response) -> str:
    return response.get_data(as_text=True)


# --- BUG-001: приглашение одноразовое ---


def test_invitation_cannot_be_reused_by_second_reader(app):
    owner_client = app.test_client()
    register_and_login(owner_client)
    token = invite_token(owner_client)

    first = app.test_client()
    submit(first, f"/join/{token}", READER)

    second = app.test_client()
    response = submit(
        second,
        f"/join/{token}",
        {"name": "Борис", "email": "boris@example.com", "password": "reader-pass-4"},
    )
    assert "Приглашение не найдено" in page(response)
    with app.config["SESSION_FACTORY"]() as session:
        assert session.query(Invitation).filter_by(token=token).first() is None
        assert session.query(User).filter_by(email="boris@example.com").first() is None


# --- BUG-002: запрет возврата будущей датой через веб-форму ---


def test_web_return_rejects_future_date(app):
    owner_client = app.test_client()
    register_and_login(owner_client)
    add_book(owner_client)
    submit(owner_client, "/books/1/issue", {"borrower_name": "Иван", "due_date": due_in(14)})

    future = (date.today() + timedelta(days=5)).isoformat()
    response = submit(owner_client, "/loans/1/return", {"return_date": future, "next": "/books/1"})
    assert "не может быть в будущем" in page(response)
    assert "Возврат оформлен" not in page(response)

    with app.config["SESSION_FACTORY"]() as session:
        assert session.get(Book, 1).status.value == "on_loan"


def test_web_return_still_accepts_today(app):
    owner_client = app.test_client()
    register_and_login(owner_client)
    add_book(owner_client)
    submit(owner_client, "/books/1/issue", {"borrower_name": "Иван", "due_date": due_in(14)})
    response = submit(owner_client, "/loans/1/return", {"return_date": date.today().isoformat()})
    assert "Возврат оформлен" in page(response)


# --- BUG-003: метки-сироты удаляются вместе с последней книгой ---


def test_deleting_last_book_removes_unused_labels(app):
    owner_client = app.test_client()
    register_and_login(owner_client)
    add_book(owner_client, "Книга", "Автор", category="Единственная", tags="уникальный")
    submit(owner_client, "/books/1/delete")

    with app.config["SESSION_FACTORY"]() as session:
        assert session.query(Book).count() == 0
        from src.models import Category, Tag

        assert session.query(Category).count() == 0
        assert session.query(Tag).count() == 0


def test_labels_still_used_by_other_books_are_kept(app):
    owner_client = app.test_client()
    register_and_login(owner_client)
    add_book(owner_client, "Первая", "Автор", category="Общая", tags="общий")
    add_book(owner_client, "Вторая", "Автор", category="Общая", tags="общий")
    submit(owner_client, "/books/1/delete")

    body = page(owner_client.get("/books"))
    assert "Общая" in body and "общий" in body


# --- BUG-004: сохранение введённых значений при ошибке редактирования ---


def test_edit_form_keeps_entered_values_on_validation_error(app):
    owner_client = app.test_client()
    register_and_login(owner_client)
    add_book(owner_client, "Идиот", "Достоевский")

    response = submit(
        owner_client,
        "/books/1/edit",
        {"title": "Новое название", "author": "Достоевский", "year": "abc"},
    )
    body = page(response)
    assert "целым числом" in body
    assert 'value="Новое название"' in body
    assert 'value="Достоевский"' in body


# --- BUG-005: строгий формат даты ---


@pytest.mark.parametrize("raw", ["20261204", "2026-W01-1"])
def test_parse_date_rejects_non_hyphenated_formats(raw):
    with pytest.raises(ValidationError):
        parse_date(raw, "дата возврата")


def test_parse_date_accepts_iso_date():
    assert parse_date("2026-12-04", "дата возврата") == date(2026, 12, 4)
