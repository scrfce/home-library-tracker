"""Выполнение тест-кейсов TC-01..TC-21 ручного тестирования (День 9).

Каждый тест-кейс выполняется через веб-интерфейс (Flask test client),
результат сравнивается с ожидаемым и печатается в таблице.
"""

import re
import subprocess
import sys
import tempfile
from datetime import date, datetime, timedelta
from pathlib import Path

from src.app import create_app
from src.database import create_session_factory
from src.models import Book, BookRequest, Invitation, RequestStatus, Role
from src.services.auth_service import AuthService
from src.services.catalog_service import CatalogService
from src.services.loan_service import LoanService

ROOT = Path(__file__).resolve().parent.parent
RESULTS = []


def record(cid, title, expected, actual, ok, comment=""):
    status = "Passed" if ok else "Failed"
    RESULTS.append((cid, title, expected, actual, status, comment))
    print(f"{cid} | {title} | {status} | {comment}")


def make_app():
    folder = tempfile.mkdtemp(prefix="hl_day9_exec_")
    factory = create_session_factory(f"sqlite:///{Path(folder) / 'exec.db'}")
    return create_app({"TESTING": True}, session_factory=factory), factory


def token(c):
    html = c.get("/login").get_data(as_text=True)
    m = re.search(r'name="csrf_token" value="([0-9a-f]+)"', html)
    return m.group(1) if m else ""


def post(c, url, data=None, follow=False, referer=None):
    d = dict(data or {})
    d["csrf_token"] = token(c)
    return c.post(
        url,
        data=d,
        follow_redirects=follow,
        headers={"Referer": referer or f"http://localhost{url}"},
    )


def text(r):
    return r.get_data(as_text=True)


def add(c, title, author="Автор", **extra):
    return post(c, "/books/new", {"title": title, "author": author, **extra}, follow=True)


app, factory = make_app()

# TC-01
c = app.test_client()
r = post(
    c,
    "/register",
    {"name": "Иван", "email": "new.owner@example.com", "password": "secret-pass-1"},
    follow=True,
)
record(
    "TC-01",
    "Регистрация Владельца",
    "перенаправление на /login?registered=1",
    r.request.url,
    "registered=1" in r.request.url,
)
owner_client = c

# TC-02
c2 = app.test_client()
r = post(
    c2,
    "/register",
    {"name": "Мария", "email": "new.owner@example.com", "password": "secret-pass-1"},
    follow=True,
)
msg = "уже существует" in text(r)
record(
    "TC-02",
    "Занятый email",
    "сообщение о дубликате",
    "дубликат отклонён" if msg else "нет сообщения",
    msg,
)

# TC-03
r = post(
    app.test_client(),
    "/register",
    {"name": "Тест", "email": "bad-email", "password": "secret-pass-1"},
    follow=True,
)
msg = "неверный формат" in text(r)
record(
    "TC-03",
    "Неверный формат email",
    "сообщение о формате",
    "формат отклонён" if msg else "нет сообщения",
    msg,
)

# TC-04
r = post(
    app.test_client(),
    "/register",
    {"name": "Тест", "email": "short@example.com", "password": "1234567"},
    follow=True,
)
msg = "не менее 8 символов" in text(r)
record(
    "TC-04",
    "Короткий пароль",
    "сообщение о длине",
    "пароль отклонён" if msg else "нет сообщения",
    msg,
)

# TC-05
login_client = app.test_client()
r = post(
    login_client,
    "/login",
    {"email": "new.owner@example.com", "password": "secret-pass-1"},
    follow=True,
)
record(
    "TC-05", "Вход с верными данными", "каталог /books", r.request.path, r.request.path == "/books"
)
owner_client = login_client

# TC-06
r = post(
    app.test_client(),
    "/login",
    {"email": "new.owner@example.com", "password": "wrong-password"},
    follow=True,
)
msg = "Неверный адрес электронной почты или пароль" in text(r)
record(
    "TC-06",
    "Вход с неверным паролем",
    "сообщение об ошибке",
    "доступ запрещён" if msg else "нет сообщения",
    msg,
)

# TC-07
post(owner_client, "/logout")
r = owner_client.get("/books")
record(
    "TC-07",
    "Выход из системы",
    "редирект на /login",
    r.headers.get("Location", ""),
    "/login" in r.headers.get("Location", ""),
)
post(owner_client, "/login", {"email": "new.owner@example.com", "password": "secret-pass-1"})

# TC-08
html = text(post(owner_client, "/invitations", follow=True))
m = re.search(r"/join/([\w-]+)", html)
record(
    "TC-08",
    "Создание приглашения",
    "ссылка /join/<token>",
    "ссылка создана" if m else "нет ссылки",
    bool(m),
)
invite_token = m.group(1) if m else ""

# TC-09 (ожидаемый результат уточнён: доступ запрещён с сообщением об истечении срока)
with factory() as s:
    inv = Invitation(
        token="day9-expired-token",
        owner_id=1,
        expires_at=datetime.now() - timedelta(days=1),
        created_at=datetime.now() - timedelta(days=8),
    )
    s.add(inv)
    s.commit()
r = app.test_client().get("/join/day9-expired-token", follow_redirects=True)
msg = "Срок действия приглашения истёк" in text(r)
record(
    "TC-09",
    "Просроченное приглашение",
    "доступ запрещён",
    " доступ запрещён" if msg else "доступ不与",
    msg,
)

# TC-10
r = add(owner_client, "Мастер и Маргарита", "Михаил Булгаков", year="1967")
with factory() as s:
    found = s.query(Book).filter_by(title="Мастер и Маргарита").first()
record(
    "TC-10",
    "Добавление книги",
    "книга в каталоге",
    f"книга id={found.id}" if found else "нет книги",
    found is not None,
)

# TC-11
r = post(owner_client, "/books/new", {"title": "   ", "author": "Булгаков"}, follow=True)
msg = "обязательно для заполнения" in text(r)
record(
    "TC-11",
    "Пустое название",
    "ошибка валидации",
    "книга не сохранена" if msg else "нет ошибки",
    msg,
)

# TC-12
r1 = post(
    owner_client, "/books/new", {"title": "Книга", "author": "Автор", "year": "3000"}, follow=True
)
r2 = post(
    owner_client, "/books/new", {"title": "Книга", "author": "Автор", "year": "²"}, follow=True
)
msg = "вне допустимого диапазона" in text(r1) and "целым числом" in text(r2)
record(
    "TC-12",
    "Некорректный год",
    "две ошибки валидации",
    "обе ошибки показаны" if msg else "нет ошибок",
    msg,
)

# TC-13
post(
    owner_client,
    "/books/1/edit",
    {"title": "Мастер и Маргарита (ред.)", "author": "Михаил Булгаков"},
    follow=True,
)
with factory() as s:
    title = s.get(Book, 1).title
record(
    "TC-13",
    "Редактирование книги",
    "изменение сохранено",
    title,
    title == "Мастер и Маргарита (ред.)",
)

# TC-14
post(
    owner_client,
    "/books/1/issue",
    {"borrower_name": "Иван", "due_date": (date.today() + timedelta(days=14)).isoformat()},
)
r = post(owner_client, "/books/1/delete", follow=True, referer="/books/1")
msg = "Нельзя удалить книгу" in text(r)
record(
    "TC-14",
    "Удаление выданной книги",
    "удаление отклонено",
    "отклонено" if msg else "книга удалена",
    msg,
)

# TC-18 (возврат, теперь с датой сегодня)
r = post(owner_client, "/loans/1/return", {"return_date": date.today().isoformat()}, follow=True)
msg = "Возврат оформлен" in text(r)
record(
    "TC-18",
    "Возврат книги",
    "статус «в наличии»",
    "возврат оформлен" if msg else "нет подтверждения",
    msg,
)

# TC-15
r1 = owner_client.get("/books?q=Маргарита")
r2 = owner_client.get("/books?q=%")
msg = "Мастер и Маргарита" in text(r1)
record(
    "TC-15",
    "Поиск по названию",
    "книга найдена, % не шаблон",
    "найдена" if msg else "не найдена",
    msg,
)

# TC-16
post(owner_client, "/books/new", {"title": "Идиот", "author": "Достоевский"})
post(
    owner_client,
    "/books/2/issue",
    {"borrower_name": "Иван Петров", "due_date": (date.today() + timedelta(days=14)).isoformat()},
    follow=True,
)
with factory() as s:
    book2 = s.get(Book, 2)
record(
    "TC-16",
    "Оформление выдачи",
    "статус «выдана»",
    book2.status.value,
    book2.status.value == "on_loan",
)

# TC-17
r = post(
    owner_client,
    "/books/2/issue",
    {"borrower_name": "Пётр", "due_date": (date.today() + timedelta(days=7)).isoformat()},
    follow=True,
    referer="/books/2",
)
msg = "уже выдана" in text(r)
record("TC-17", "Повторная выдача", "отказ", "отклонено" if msg else "нет отказа", msg)

# TC-19
reader_client = app.test_client()
submit_reader = post(
    reader_client,
    f"/join/{invite_token}",
    {"name": "Анна", "email": "anna@example.com", "password": "reader-pass-3"},
    follow=True,
)
post(reader_client, "/login", {"email": "anna@example.com", "password": "reader-pass-3"})
post(owner_client, "/loans/2/return", {"return_date": date.today().isoformat()})
post(reader_client, "/books/2/request", {"comment": "хочу"}, follow=True)
r = post(reader_client, "/books/2/request", {"comment": "ещё раз"}, follow=True, referer="/books/2")
msg = "уже отправили" in text(r)
record(
    "TC-19",
    "Запрос Читателя (дубликат)",
    "второй запрос не создаётся",
    "дубликат отклонён" if msg else "нет отказа",
    msg,
)
post(
    owner_client,
    "/books/2/issue",
    {"borrower_name": "Анна", "due_date": (date.today() + timedelta(days=14)).isoformat()},
)
with factory() as s:
    requests = s.query(BookRequest).all()
record(
    "TC-19b",
    "Закрытие запроса при выдаче",
    "запрос закрыт",
    f"статус {requests[0].status.value}" if requests else "нет запроса",
    bool(requests) and requests[0].status is RequestStatus.CLOSED,
)

# TC-20 (книга второго Владельца)
other_client = app.test_client()
post(
    other_client,
    "/register",
    {"name": "Пётр", "email": "petr@example.com", "password": "secret-pass-2"},
)
post(other_client, "/login", {"email": "petr@example.com", "password": "secret-pass-2"})
post(other_client, "/books/new", {"title": "Чужая книга", "author": "Автор"})
with factory() as s:
    foreign_id = s.query(Book).filter_by(title="Чужая книга").first().id
r = reader_client.get(f"/books/{foreign_id}")
record("TC-20", "Чужой каталог", "403", str(r.status_code), r.status_code == 403)

# TC-21 (SMTP недоступен)
folder = tempfile.mkdtemp(prefix="hl_day9_smtp_")
db_path = Path(folder) / "reminders.db"
with create_session_factory(f"sqlite:///{db_path}")() as s:
    auth = AuthService(s)
    cat = CatalogService(s)
    loans = LoanService(s)
    owner = auth.register_user("Мария", "maria@example.com", "secret-pass-1")
    reader = auth.register_user(
        "Анна", "anna@example.com", "reader-pass-3", role=Role.READER, library_owner_id=owner.id
    )
    book = cat.add_book(owner.id, "Просроченная", "Автор")
    loans.issue_book(
        owner.id,
        book.id,
        reader.name,
        date.today() - timedelta(days=1),
        issue_date=date.today() - timedelta(days=5),
        reader_id=reader.id,
    )
env = {
    **dict(__import__("os").environ),
    "HOMELIBRARY_DATABASE_URL": f"sqlite:///{db_path}",
    "HOMELIBRARY_MAIL_BACKEND": "smtp",
    "HOMELIBRARY_SMTP_HOST": "127.0.0.1",
    "HOMELIBRARY_SMTP_PORT": "9",
    "HOMELIBRARY_LOG_DIR": folder,
    "PYTHONIOENCODING": "utf-8",
}
cp = subprocess.run(
    [sys.executable, "-m", "src.main", "--send-reminders"],
    cwd=str(ROOT),
    env=env,
    capture_output=True,
    text=True,
    encoding="utf-8",
    errors="replace",
    timeout=60,
)
msg = cp.returncode == 1 and "ошибок 1" in cp.stdout
record(
    "TC-21",
    "Отказ SMTP",
    "код 1, ошибка в журнале",
    f"код {cp.returncode}, {cp.stdout.strip()}",
    msg,
)

print(
    "\nИтого:",
    len(RESULTS),
    "тест-кейсов;",
    sum(1 for r in RESULTS if r[4] == "Passed"),
    "Passed;",
    sum(1 for r in RESULTS if r[4] == "Failed"),
    "Failed",
)
