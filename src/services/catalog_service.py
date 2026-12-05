"""Модуль «Каталог»: ведение каталога книг и поиск (FR-04–FR-09, FR-14)."""

import logging

from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from config import settings
from src.models import Book, BookStatus, Category, Tag
from src.models.repositories import BookRepository, LabelRepository, UserRepository
from src.services.access import get_owned_book
from src.utils.errors import AccessDeniedError, BusinessRuleError, ValidationError
from src.utils.validation import (
    require_text,
    validate_isbn,
    validate_tags,
    validate_year,
)

logger = logging.getLogger(__name__)

_EDITABLE_FIELDS = {"title", "author", "genre", "year", "isbn", "location", "condition"}
_LABEL_FIELDS = {"category", "tags"}


class CatalogService:
    """Добавление, изменение, удаление и поиск книг Владельца."""

    def __init__(self, session: Session) -> None:
        self._session = session
        self._books = BookRepository(session)
        self._users = UserRepository(session)
        self._labels = LabelRepository(session)

    def add_book(
        self,
        owner_id: int,
        title: str,
        author: str,
        genre: str | None = None,
        year: int | None = None,
        isbn: str | None = None,
        location: str | None = None,
        condition: str | None = None,
        category: str | None = None,
        tags: list[str] | str | None = None,
    ) -> Book:
        """Добавляет книгу со статусом «в наличии» (FR-04, FR-14).

        Raises:
            AccessDeniedError: Пользователь не найден или не является Владельцем.
            ValidationError: Название или автор не заполнены, поля некорректны.
        """
        owner = self._users.get(owner_id)
        if owner is None or not owner.is_owner():
            raise AccessDeniedError("Добавлять книги может только Владелец библиотеки.")

        book = Book(
            owner_id=owner_id,
            title=require_text(title, "название", settings.MAX_TEXT_LENGTH),
            author=require_text(author, "автор", settings.MAX_TEXT_LENGTH),
            genre=require_text(genre, "жанр", settings.MAX_TEXT_LENGTH, required=False),
            year=validate_year(year),
            isbn=validate_isbn(isbn),
            location=require_text(
                location, "место хранения", settings.MAX_TEXT_LENGTH, required=False
            ),
            condition=require_text(
                condition, "состояние", settings.MAX_TEXT_LENGTH, required=False
            ),
            status=BookStatus.AVAILABLE,
        )
        self._apply_labels(book, owner_id, category, tags)
        self._books.add(book)
        self._session.commit()
        logger.info("Добавлена книга id=%s (владелец id=%s)", book.id, owner_id)
        return book

    def update_book(self, owner_id: int, book_id: int, **changes: object) -> Book:
        """Изменяет сведения о книге (FR-05, FR-14).

        Args:
            owner_id: Идентификатор Владельца.
            book_id: Идентификатор книги.
            **changes: Изменяемые поля: title, author, genre, year, isbn, location,
                condition, category, tags.

        Raises:
            ValidationError: Указано неизвестное поле или значение некорректно.
            NotFoundError: Книга не найдена.
            AccessDeniedError: Книга принадлежит другому Владельцу.
        """
        unknown = set(changes) - _EDITABLE_FIELDS - _LABEL_FIELDS
        if unknown:
            raise ValidationError(f"Нельзя изменить поля: {', '.join(sorted(unknown))}.")

        book = get_owned_book(self._books, owner_id, book_id)
        # Сначала проверяем все значения, и только потом меняем книгу.
        cleaned = {
            field: self._clean_field(field, value)
            for field, value in changes.items()
            if field in _EDITABLE_FIELDS
        }
        if _LABEL_FIELDS & set(changes):
            self._apply_labels(
                book,
                owner_id,
                changes.get("category", book.category.name if book.category else None),
                changes.get("tags", [tag.name for tag in book.tags]),
            )
        for field, value in cleaned.items():
            setattr(book, field, value)
        self._session.commit()
        logger.info("Изменена книга id=%s, поля: %s", book.id, ", ".join(sorted(changes)))
        return book

    def delete_book(self, owner_id: int, book_id: int) -> None:
        """Удаляет книгу вместе с историей выдач (FR-06).

        Raises:
            BusinessRuleError: Книга выдана, удалять её нельзя.
        """
        book = get_owned_book(self._books, owner_id, book_id)
        if not book.is_available():
            raise BusinessRuleError("Нельзя удалить книгу, которая сейчас выдана.")
        self._books.delete(book)
        self._session.flush()  # удаление должно быть видно запросу неиспользуемых меток
        removed = self._labels.delete_unused(owner_id)
        self._session.commit()
        logger.info(
            "Удалена книга id=%s (владелец id=%s); удалено меток: категории %s, теги %s",
            book_id,
            owner_id,
            removed[0],
            removed[1],
        )

    def get_book(self, owner_id: int, book_id: int) -> Book:
        """Возвращает карточку книги (FR-09)."""
        return get_owned_book(self._books, owner_id, book_id)

    def search_books(
        self,
        owner_id: int,
        query: str | None = None,
        genre: str | None = None,
        status: BookStatus | None = None,
        category: str | None = None,
        tag: str | None = None,
    ) -> list[Book]:
        """Возвращает список книг, при необходимости отфильтрованный (FR-07, FR-08).

        Без параметров возвращает весь каталог Владельца.
        """
        if status is not None and not isinstance(status, BookStatus):
            raise ValidationError("Неизвестный статус книги.", "status")
        limit = settings.MAX_TEXT_LENGTH
        found = self._books.search(
            owner_id,
            require_text(query, "запрос", limit, required=False),
            require_text(genre, "жанр", limit, required=False),
            status,
            require_text(category, "категория", limit, required=False),
            require_text(tag, "тег", limit, required=False),
        )
        logger.debug("Поиск книг: владелец id=%s, найдено %s", owner_id, len(found))
        return found

    def catalog_stats(self, owner_id: int) -> dict:
        """Возвращает сводку каталога одним агрегирующим запросом.

        Ранее для сводки загружались все книги Владельца вторым запросом;
        агрегат считается на стороне БД и не зависит от размера каталога.
        """
        total, available = self._session.execute(
            select(
                func.count(Book.id),
                func.coalesce(
                    func.sum(case((Book.status == BookStatus.AVAILABLE, 1), else_=0)), 0
                ),
            ).where(Book.owner_id == owner_id)
        ).one()
        return {
            "total": total,
            "available": int(available),
            "on_loan": int(total) - int(available),
        }

    def list_labels(self, owner_id: int) -> tuple[list[Category], list[Tag]]:
        """Возвращает категории и теги библиотеки (для форм и фильтров)."""
        return self._labels.list_categories(owner_id), self._labels.list_tags(owner_id)

    # --- внутренние методы ---

    def _apply_labels(self, book: Book, owner_id: int, category: object, tags: object) -> None:
        """Назначает книге категорию и теги (FR-14), создавая отсутствующие."""
        category_name = require_text(
            category, "категория", settings.MAX_NAME_LENGTH, required=False
        )
        tag_names = validate_tags(tags)
        book.category = (
            self._labels.get_or_create_category(owner_id, category_name) if category_name else None
        )
        book.tags = [self._labels.get_or_create_tag(owner_id, name) for name in tag_names]

    @staticmethod
    def _clean_field(field: str, value: object) -> object:
        """Проверяет значение одного изменяемого поля."""
        if field in ("title", "author"):
            return require_text(value, field, settings.MAX_TEXT_LENGTH)
        if field == "year":
            return validate_year(value)
        if field == "isbn":
            return validate_isbn(value)
        return require_text(value, field, settings.MAX_TEXT_LENGTH, required=False)
