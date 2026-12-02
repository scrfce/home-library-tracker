"""Воспроизведение ошибок, найденных при отладке (День 6).

Запуск из корня проекта: ``python -m scripts.reproduce_bugs``.
Скрипт работает с базой в памяти и печатает, воспроизводится ли каждая ошибка.
Часть сценариев создаёт контролируемые ошибочные ситуации (помечены «искусственно»).
"""

import re
import time
from datetime import date, timedelta

from sqlalchemy import event, select, text

from src.app import create_app
from src.database import create_session_factory
from src.models import Book, User
from src.services.reminder_service import ReminderService

OWNER = {"name": "Мария", "email": "maria@example.com", "password": "secret-pass-1"}
READER = {"name": "Анна", "email": "anna@example.com", "password": "reader-pass-3"}


def new_app():
    factory = create_session_factory("sqlite:///:memory:")
    return create_app(session_factory=factory), factory


def token(client):
    html = client.get("/login").get_data(as_text=True)
    return re.search(r'name="csrf_token" value="([0-9a-f]+)"', html).group(1)


def post(client, url, data=None, follow=False):
    payload = dict(data or {}, csrf_token=token(client))
    return client.post(url, data=payload, follow_redirects=follow)


def owner_client(app):
    client = app.test_client()
    post(client, "/register", OWNER)
    post(client, "/login", {"email": OWNER["email"], "password": OWNER["password"]})
    return client


def report(bug_id, title, reproduced, details):
    status = "ВОСПРОИЗВОДИТСЯ" if reproduced else "не воспроизводится"
    print(f"{bug_id} {title}: {status}\n    {details}")


def bug_001_csrf_without_session():
    app, factory = new_app()
    client = app.test_client()  # новый посетитель без сессии и без токена
    response = client.post("/register", data=OWNER)
    with factory() as session:
        created = session.scalar(select(User).where(User.email == OWNER["email"])) is not None
    report(
        "BUG-001",
        "POST без CSRF-токена от посетителя без сессии",
        response.status_code != 400,
        f"код ответа {response.status_code}, пользователь создан: {created}",
    )


def bug_002_unicode_digit_year():
    app, _ = new_app()
    client = owner_client(app)
    response = post(client, "/books/new", {"title": "Книга", "author": "Автор", "year": "²"})
    report(
        "BUG-002",
        "Год издания «²» в форме книги",
        response.status_code == 500,
        f"код ответа {response.status_code}",
    )


def bug_003_open_redirect():
    app, _ = new_app()
    client = owner_client(app)
    post(client, "/books/new", {"title": "Книга", "author": "Автор"})
    due = (date.today() + timedelta(days=7)).isoformat()
    post(client, "/books/1/issue", {"borrower_name": "Иван", "due_date": due})
    response = post(client, "/loans/1/return", {"next": "https://evil.example/phish"})
    location = response.headers.get("Location", "")
    report(
        "BUG-003",
        "Перенаправление на внешний адрес через параметр next",
        location.startswith("https://evil.example"),
        f"заголовок Location: {location}",
    )


def bug_004_orphans_after_delete():
    app, factory = new_app()
    owner = owner_client(app)
    post(owner, "/books/new", {"title": "Книга 1", "author": "Автор"})
    post(owner, "/books/new", {"title": "Книга 2", "author": "Автор"})
    invite = post(owner, "/invitations", follow=True).get_data(as_text=True)
    join_token = re.search(r"/join/([\w-]+)", invite).group(1)
    reader = app.test_client()
    post(reader, f"/join/{join_token}", READER)
    post(reader, "/login", {"email": READER["email"], "password": READER["password"]})
    post(reader, "/books/1/request", {"comment": "хочу"})
    # Напоминание для книги 2: выдача на 1 день, письмо, возврат, удаление.
    due = date.today() + timedelta(days=1)
    post(owner, "/books/2/issue", {"borrower_name": "Иван", "due_date": due.isoformat()})
    with factory() as session:
        sent = ReminderService(session, type("M", (), {"send": lambda *a, **k: None})())
        sent.send_due_reminders(date.today())
    post(owner, "/loans/1/return")
    post(owner, "/books/1/delete")
    post(owner, "/books/2/delete")
    with factory() as session:
        orphan_requests = session.scalar(
            text("SELECT COUNT(*) FROM book_requests WHERE book_id NOT IN (SELECT id FROM books)")
        )
        orphan_reminders = session.scalar(
            text("SELECT COUNT(*) FROM reminders WHERE loan_id NOT IN (SELECT id FROM loans)")
        )
    report(
        "BUG-004",
        "Записи-сироты после удаления книги",
        orphan_requests + orphan_reminders > 0,
        f"запросов без книги: {orphan_requests}, напоминаний без выдачи: {orphan_reminders}",
    )


def bug_005_like_wildcards():
    app, _ = new_app()
    client = owner_client(app)
    post(client, "/books/new", {"title": "Python на 100%", "author": "Автор"})
    post(client, "/books/new", {"title": "Идиот", "author": "Достоевский"})
    found = {}
    for query in ("%", "_"):
        html = client.get(f"/books?q={query}").get_data(as_text=True)
        found[query] = ("Идиот" in html) + ("Python на 100%" in html)
    report(
        "BUG-005",
        "Спецсимволы % и _ в строке поиска",
        found["%"] == 2 or found["_"] == 2,
        f"поиск «%» вернул книг: {found['%']}, поиск «_» вернул книг: {found['_']} "
        "(ожидалось 1 и 0)",
    )


def bug_006_foreign_reader_id():
    app, factory = new_app()
    owner = owner_client(app)
    other = app.test_client()
    post(
        other,
        "/register",
        {"name": "Пётр Чужой", "email": "petr@example.com", "password": "secret-pass-2"},
    )
    post(owner, "/books/new", {"title": "Книга", "author": "Автор"})
    due = (date.today() + timedelta(days=7)).isoformat()
    response = post(owner, "/books/1/issue", {"reader_id": "2", "due_date": due}, follow=True)
    html = response.get_data(as_text=True)
    report(
        "BUG-006",
        "Выдача на чужого пользователя через reader_id",
        "Пётр Чужой" in html and "Книга выдана" in html,
        "имя пользователя из другой библиотеки сохранено как получатель"
        if "Пётр Чужой" in html
        else "получатель не сохранён",
    )


def bug_007_duplicate_email_race():
    """Искусственно: имитируем одновременную регистрацию с одним email."""
    from src.models.repositories import UserRepository

    app, factory = new_app()
    first = app.test_client()
    post(first, "/register", OWNER)
    original = UserRepository.get_by_email
    UserRepository.get_by_email = lambda self, email: (
        None
    )  # проверка «не видит» первого пользователя
    try:
        response = post(app.test_client(), "/register", OWNER)
    finally:
        UserRepository.get_by_email = original
    report(
        "BUG-007",
        "Гонка при регистрации с одинаковым email (искусственно)",
        response.status_code == 500,
        f"код ответа {response.status_code}",
    )


def bug_008_n_plus_one():
    """Страницы «На руках» и «История» при 300 открытых выдачах."""
    app, factory = new_app()
    client = owner_client(app)
    with factory() as session:
        owner = session.scalar(select(User))
        session.add_all(
            Book(owner_id=owner.id, title=f"Книга {i:03d}", author="А") for i in range(300)
        )
        session.commit()
    with factory() as session:
        from src.services.loan_service import LoanService

        loans = LoanService(session)
        for book_id in range(1, 301):
            loans.issue_book(1, book_id, f"Человек {book_id}", date.today() + timedelta(days=30))
    engine = factory.kw["bind"]
    counts = {}
    for url in ("/loans", "/loans/history"):
        statements = []

        def listener(*args, _s=statements):
            _s.append(1)

        event.listen(engine, "before_cursor_execute", listener)
        started = time.perf_counter()
        response = client.get(url)
        elapsed = (time.perf_counter() - started) * 1000
        event.remove(engine, "before_cursor_execute", listener)
        counts[url] = (response.status_code, len(statements), elapsed)
    details = "; ".join(
        f"{url}: код {code}, SQL-запросов {n}, {ms:.0f} мс" for url, (code, n, ms) in counts.items()
    )
    report(
        "BUG-008",
        "Лишние SQL-запросы (N+1) на страницах выдач при 300 выдачах",
        any(n > 50 for _, n, _ in counts.values()),
        details,
    )


def bug_009_no_log_file():
    """Журнал событий: после обычного запуска должен появиться application.log."""
    import tempfile
    from pathlib import Path

    from config import settings
    from src.main import main

    with tempfile.TemporaryDirectory() as folder:
        original_db, original_dir = settings.DATABASE_URL, getattr(settings, "LOG_DIR", None)
        settings.DATABASE_URL = f"sqlite:///{Path(folder) / 'run.db'}"
        settings.LOG_DIR = Path(folder) / "logs"
        try:
            main(["--send-reminders"])
        finally:
            settings.DATABASE_URL = original_db
            if original_dir is None:
                del settings.LOG_DIR
            else:
                settings.LOG_DIR = original_dir
        log_file = Path(folder) / "logs" / "application.log"
        exists = log_file.exists()
        size = log_file.stat().st_size if exists else 0
    report(
        "BUG-009",
        "Нет журнала событий приложения (application.log)",
        not exists,
        f"файл журнала создан: {exists}, размер {size} байт",
    )


def bug_010_logger_name_in_module_run():
    """Запуск «python -m src.main»: записи запуска и CRITICAL должны попасть в журнал."""
    import os
    import subprocess
    import sys
    import tempfile
    from pathlib import Path

    root = Path(__file__).resolve().parent.parent
    with tempfile.TemporaryDirectory() as folder:
        env = dict(
            os.environ,
            HOMELIBRARY_LOG_DIR=str(Path(folder) / "logs"),
            HOMELIBRARY_DATABASE_URL=f"sqlite:///{Path(folder) / 'нет' / 'x.db'}",
        )
        subprocess.run([sys.executable, "-m", "src.main"], cwd=root, env=env, capture_output=True)
        log = Path(folder) / "logs" / "application.log"
        text = log.read_text(encoding="utf-8") if log.exists() else ""
    ok = "Приложение запущено" in text and "CRITICAL" in text
    report(
        "BUG-010",
        "События запуска и CRITICAL не попадают в журнал при python -m src.main",
        not ok,
        f"запись о запуске: {'Приложение запущено' in text}, запись CRITICAL: {'CRITICAL' in text}",
    )


if __name__ == "__main__":
    for check in (
        bug_001_csrf_without_session,
        bug_002_unicode_digit_year,
        bug_003_open_redirect,
        bug_004_orphans_after_delete,
        bug_005_like_wildcards,
        bug_006_foreign_reader_id,
        bug_007_duplicate_email_race,
        bug_008_n_plus_one,
        bug_009_no_log_file,
        bug_010_logger_name_in_module_run,
    ):
        check()
