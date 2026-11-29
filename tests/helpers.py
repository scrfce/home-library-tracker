"""Вспомогательные функции интеграционных тестов веб-интерфейса."""

import re
from datetime import date, timedelta

OWNER = {"name": "Мария", "email": "maria@example.com", "password": "secret-pass-1"}
READER = {"name": "Анна", "email": "anna@example.com", "password": "reader-pass-3"}


def csrf(client) -> str:
    """Получает токен защиты форм со страницы входа."""
    html = client.get("/login").get_data(as_text=True)
    return re.search(r'name="csrf_token" value="([0-9a-f]+)"', html).group(1)


def submit(client, url, data=None, follow=True, referer=None):
    """Отправляет форму с токеном; Referer нужен для возврата к странице после ошибки."""
    payload = dict(data or {})
    payload["csrf_token"] = csrf(client)
    return client.post(
        url,
        data=payload,
        follow_redirects=follow,
        headers={"Referer": f"http://localhost{referer or url}"},
    )


def register(client, person=OWNER):
    return submit(client, "/register", person)


def login(client, person=OWNER):
    return submit(client, "/login", {"email": person["email"], "password": person["password"]})


def register_and_login(client, person=OWNER):
    register(client, person)
    return login(client, person)


def add_book(client, title="Мастер и Маргарита", author="Михаил Булгаков", **extra):
    data = {"title": title, "author": author, **extra}
    return submit(client, "/books/new", data)


def due_in(days: int) -> str:
    return (date.today() + timedelta(days=days)).isoformat()


def invite_token(client) -> str:
    """Создаёт приглашение от имени Владельца и возвращает токен из ссылки."""
    html = submit(client, "/invitations").get_data(as_text=True)
    return re.search(r"/join/([\w-]+)", html).group(1)


def new_client_with_reader(app, owner_client):
    """Регистрирует Читателя по приглашению и возвращает его клиент (уже вошедший)."""
    token = invite_token(owner_client)
    reader_client = app.test_client()
    submit(reader_client, f"/join/{token}", READER)
    login(reader_client, READER)
    return reader_client
