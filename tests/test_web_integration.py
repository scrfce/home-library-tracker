"""Интеграционные тесты: сценарии работы приложения через веб-интерфейс.

Проверяют совместную работу маршрутов, сервисов, репозиториев и базы данных.
"""

from tests.helpers import (
    OWNER,
    READER,
    add_book,
    csrf,
    due_in,
    invite_token,
    login,
    new_client_with_reader,
    register,
    register_and_login,
    submit,
)


def text(response) -> str:
    return response.get_data(as_text=True)


# --- Сценарий 1. Запуск приложения ---


def test_application_starts_and_redirects_guest_to_login(client):
    assert client.get("/health").json == {"status": "ok"}
    response = client.get("/")
    assert response.status_code == 302 and "/login" in response.headers["Location"]
    assert client.get("/login").status_code == 200


# --- Сценарий 2. Авторизация ---


def test_register_and_login_open_catalog(client):
    after_register = register(client)
    assert "Регистрация выполнена" in text(after_register)
    after_login = login(client)
    assert "Каталог книг" in text(after_login) and OWNER["name"] in text(after_login)


def test_wrong_password_is_rejected_with_message(client):
    register(client)
    response = submit(client, "/login", {"email": OWNER["email"], "password": "wrong-password"})
    assert "Неверный адрес электронной почты или пароль" in text(response)
    assert "Каталог книг" not in text(response)


def test_duplicate_registration_shows_error(client):
    register(client)
    assert "уже существует" in text(register(client))


def test_logout_closes_session(client):
    register_and_login(client)
    submit(client, "/logout")
    assert client.get("/books").status_code == 302


# --- Сценарий 3. Создание записи ---


def test_create_book_saves_data(client):
    register_and_login(client)
    response = add_book(
        client, genre="Роман", year="1967", category="Классика", tags="роман, русская"
    )
    page = text(response)
    assert "Книга добавлена" in page and "Мастер и Маргарита" in page
    assert "Классика" in page and "роман, русская" in page
    assert "Мастер и Маргарита" in text(client.get("/books"))


def test_create_book_with_invalid_data_shows_error(client):
    register_and_login(client)
    response = submit(client, "/books/new", {"title": "Без автора", "author": " "})
    assert "обязательно для заполнения" in text(response)
    assert "Без автора" not in text(client.get("/books"))


def test_non_numeric_year_is_rejected(client):
    register_and_login(client)
    response = submit(client, "/books/new", {"title": "Книга", "author": "Автор", "year": "abc"})
    assert "Год издания должен быть целым числом" in text(response)


# --- Сценарий 4. Редактирование ---


def test_edit_book_updates_data(client):
    register_and_login(client)
    add_book(client)
    response = submit(
        client,
        "/books/1/edit",
        {"title": "Мастер и Маргарита", "author": "Михаил Булгаков", "location": "Шкаф 2, полка 3"},
    )
    assert "Изменения сохранены" in text(response) and "Шкаф 2, полка 3" in text(response)


# --- Сценарий 5. Получение данных ---


def test_catalog_search_and_filters(client):
    register_and_login(client)
    add_book(client, category="Классика", tags="роман")
    add_book(client, title="Идиот", author="Фёдор Достоевский", genre="Роман")
    by_author = text(client.get("/books?q=булгаков"))
    assert "Мастер и Маргарита" in by_author and "Идиот" not in by_author
    assert "Идиот" in text(client.get("/books?genre=роман"))
    by_category = text(client.get("/books?category=Классика"))
    assert "Мастер и Маргарита" in by_category and "Идиот" not in by_category
    assert "Книги не найдены" in text(client.get("/books?q=несуществующая"))


# --- Сценарий 6. Выдача и возврат ---


def test_issue_and_return_book(client):
    register_and_login(client)
    add_book(client)
    issued = submit(
        client, "/books/1/issue", {"borrower_name": "Иван Петров", "due_date": due_in(14)}
    )
    assert "Книга выдана" in text(issued) and "выдана" in text(issued)
    on_hands = text(client.get("/loans"))
    assert "Мастер и Маргарита" in on_hands and "Иван Петров" in on_hands
    returned = submit(client, "/loans/1/return", {"note": "Без повреждений"})
    assert "Возврат оформлен" in text(returned) and "в наличии" in text(returned)
    assert "Все книги на месте" in text(client.get("/loans"))
    assert "Иван Петров" in text(client.get("/loans/history?name=иван"))


def test_second_issue_of_same_book_is_rejected(client):
    register_and_login(client)
    add_book(client)
    submit(client, "/books/1/issue", {"borrower_name": "Иван", "due_date": due_in(7)})
    response = submit(client, "/books/1/issue", {"borrower_name": "Анна", "due_date": due_in(7)})
    assert "Книга уже выдана" in text(response)


def test_issue_with_bad_date_is_rejected(client):
    register_and_login(client)
    add_book(client)
    response = submit(client, "/books/1/issue", {"borrower_name": "Иван", "due_date": "не дата"})
    assert "формате ГГГГ-ММ-ДД" in text(response)
    assert "в наличии" in text(client.get("/books/1"))


def test_delete_book_rules(client):
    register_and_login(client)
    add_book(client)
    submit(client, "/books/1/issue", {"borrower_name": "Иван", "due_date": due_in(7)})
    assert "Нельзя удалить книгу" in text(submit(client, "/books/1/delete", referer="/books/1"))
    submit(client, "/loans/1/return")
    assert "Книга удалена" in text(submit(client, "/books/1/delete", referer="/books/1"))


# --- Сценарий 7. Читатель: приглашение, запрос, «мои книги» ---


def test_reader_flow_from_invitation_to_my_books(app, client):
    register_and_login(client)
    add_book(client)
    reader_client = new_client_with_reader(app, client)

    assert "Мастер и Маргарита" in text(reader_client.get("/books"))
    requested = submit(
        reader_client, "/books/1/request", {"comment": "Хочу прочитать"}, referer="/books/1"
    )
    assert "Запрос отправлен" in text(requested)
    duplicate = submit(reader_client, "/books/1/request", referer="/books/1")
    assert "уже отправили запрос" in text(duplicate)

    owner_view = text(client.get("/requests"))
    assert "Анна" in owner_view and "Хочу прочитать" in owner_view and "открыт" in owner_view

    reader_id = 2
    submit(client, "/books/1/issue", {"reader_id": reader_id, "due_date": due_in(10)})
    assert "закрыт" in text(client.get("/requests"))
    my_books = text(reader_client.get("/my-books"))
    assert "Мастер и Маргарита" in my_books
    card = text(reader_client.get("/books/1"))
    assert "Срок возврата" in card and "Получатель" not in card


# --- Сценарий 8. Права доступа и защита ---


def test_guest_is_redirected_from_protected_pages(client):
    for url in ("/books", "/books/1", "/loans", "/requests", "/invitations"):
        response = client.get(url)
        assert response.status_code == 302 and "/login" in response.headers["Location"]


def test_reader_cannot_use_owner_pages(app, client):
    register_and_login(client)
    add_book(client)
    reader_client = new_client_with_reader(app, client)
    for url in ("/books/new", "/loans", "/requests", "/invitations", "/books/1/edit"):
        assert reader_client.get(url).status_code == 403
    assert submit(reader_client, "/books/1/delete", follow=False).status_code == 403
    assert submit(reader_client, "/books/1/issue", follow=False).status_code == 403


def test_owner_cannot_open_foreign_book(app, client):
    register_and_login(client)
    add_book(client)
    other = app.test_client()
    register_and_login(
        other, {"name": "Пётр", "email": "petr@example.com", "password": "secret-pass-2"}
    )
    assert other.get("/books/1").status_code == 403
    assert "Мастер и Маргарита" not in text(other.get("/books"))


def test_missing_book_returns_404(client):
    register_and_login(client)
    assert client.get("/books/999").status_code == 404


def test_post_without_csrf_token_is_rejected(client):
    register(client)
    response = client.post("/login", data={"email": OWNER["email"], "password": OWNER["password"]})
    assert response.status_code == 400
    assert csrf(client)


def test_invalid_invitation_token_is_rejected(client):
    assert client.get("/join/нет-такого").status_code == 404


def test_html_in_data_is_escaped(client):
    register_and_login(client)
    add_book(client, title="<script>alert(1)</script>", author="Автор")
    page = text(client.get("/books"))
    assert "<script>alert(1)</script>" not in page and "&lt;script&gt;" in page


def test_invitation_link_is_shown_to_owner(client):
    register_and_login(client)
    assert len(invite_token(client)) >= 24
    assert READER["name"]
