"""Подготовка тестовых данных для ручного тестирования (День 9).

Запуск из корня проекта::

    python scripts/seed_day9.py [sqlite:///test-day9.db]

Скрипт создаёт Владельца, Читателя и восемь книг. Пароли:
Владелец — ``secret-pass-1``, Читатель — ``reader-pass-3``.
"""

import sys
from datetime import date, timedelta
from pathlib import Path

from src.database import create_session_factory
from src.models import Role
from src.services.auth_service import AuthService
from src.services.catalog_service import CatalogService
from src.services.loan_service import LoanService

DEFAULT_URL = f"sqlite:///{Path(__file__).resolve().parent.parent / 'test-day9.db'}"

OWNER = ("Мария", "maria@example.com", "secret-pass-1")
READER = ("Анна", "anna@example.com", "reader-pass-3")

BOOKS = [
    {
        "title": "Мастер и Маргарита",
        "author": "Михаил Булгаков",
        "genre": "Роман",
        "year": 1967,
        "isbn": "978-5-389-01686-6",
        "location": "Шкаф 1, полка 2",
        "condition": "хорошее",
        "category": "Классика",
        "tags": "роман, мистика",
    },
    {
        "title": "Идиот",
        "author": "Фёдор Достоевский",
        "genre": "Роман",
        "year": 1869,
        "location": "Шкаф 1, полка 2",
        "category": "Классика",
        "tags": "роман, русская проза",
    },
    {
        "title": "1984",
        "author": "Джордж Оруэлл",
        "genre": "Антиутопия",
        "year": 1949,
        "location": "Шкаф 2, полка 1",
        "category": "Фантастика",
        "tags": "антиутопия, классика жанра",
    },
    {
        "title": "Гарри Поттер и философский камень",
        "author": "Джоан Роулинг",
        "genre": "Фэнтези",
        "year": 1997,
        "location": "Шкаф 3, полка 1",
        "category": "Фэнтези",
        "tags": "фэнтези, приключения",
    },
    {
        "title": "Тихий Дон",
        "author": "Михаил Шолохов",
        "genre": "Роман-эпопея",
        "year": 1940,
        "location": "Шкаф 1, полка 3",
        "category": "Классика",
        "tags": "роман, казачество",
    },
    {
        "title": "Солярис",
        "author": "Станислав Лем",
        "genre": "Фантастика",
        "year": 1961,
        "location": "Шкаф 2, полка 1",
        "category": "Фантастика",
        "tags": "фантастика, философия",
    },
    {
        "title": "Понедельник начинается в субботу",
        "author": "Аркадий и Борис Стругацкие",
        "genre": "Фантастика",
        "year": 1965,
        "location": "Шкаф 2, полка 2",
        "category": "Фантастика",
        "tags": "фантастика, юмор",
    },
    {
        "title": "Преступление и наказание",
        "author": "Фёдор Достоевский",
        "genre": "Роман",
        "year": 1866,
        "location": "Шкаф 1, полка 2",
        "category": "Классика",
        "tags": "роман, русская проза",
    },
]


def seed(url: str) -> None:
    """Создаёт тестовые данные в указанной базе."""
    factory = create_session_factory(url)
    with factory() as session:
        auth = AuthService(session)
        catalog = CatalogService(session)
        loans = LoanService(session)

        owner = auth.register_user(*OWNER)
        reader = auth.register_user(
            *READER, role=Role.READER, library_owner_id=owner.id
        )
        created = [catalog.add_book(owner.id, **data) for data in BOOKS]

        # Одна книга уже на руках у Читателя: проверяем «Мои книги» и историю.
        loans.issue_book(
            owner.id,
            created[2].id,
            reader.name,
            date.today() + timedelta(days=5),
            reader_id=reader.id,
        )

    print(f"База подготовлена: {url}")
    print(f"Владелец: {OWNER[1]} / {OWNER[2]}")
    print(f"Читатель: {READER[1]} / {READER[2]}")
    print(f"Книг: {len(created)}; одна выдана Читателю")


if __name__ == "__main__":
    seed(sys.argv[1] if len(sys.argv) > 1 else DEFAULT_URL)
