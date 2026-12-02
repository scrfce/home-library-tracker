"""Учебный сценарий для отладчика: регистрация, добавление книги, поиск, выдача.

Запуск под отладчиком pdb: ``python -m pdb scripts/debug_demo.py``.
Сценарий проходит через все слои проекта: сервисы, репозитории и модели.
"""

from datetime import date, timedelta

from src.database import create_session_factory
from src.services.auth_service import AuthService
from src.services.catalog_service import CatalogService
from src.services.loan_service import LoanService


def run() -> None:
    session = create_session_factory("sqlite:///:memory:")()
    auth, catalog, loans = AuthService(session), CatalogService(session), LoanService(session)

    owner = auth.register_user("Мария", "maria@example.com", "secret-pass-1")
    book = catalog.add_book(owner.id, "Мастер и Маргарита", "Михаил Булгаков", genre="Роман")
    found = catalog.search_books(owner.id, query="булгаков")
    loan = loans.issue_book(owner.id, book.id, "Иван Петров", date.today() + timedelta(days=14))
    print(f"Найдено книг: {len(found)}; выдача id={loan.id}; статус книги: {book.status.value}")


if __name__ == "__main__":
    run()
