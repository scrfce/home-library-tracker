"""Репозитории: единственное место, где выполняются запросы к базе данных.

Сервисы работают с данными только через эти классы (интерфейс IRepository
на диаграмме компонентов).
"""

from datetime import datetime

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, joinedload

from src.models.book import Book, BookStatus
from src.models.invitation import Invitation
from src.models.label import Category, Tag, book_tags
from src.models.loan import Borrower, Loan
from src.models.reminder import Reminder, ReminderKind
from src.models.request import BookRequest, RequestStatus
from src.models.user import Role, User


def _contains(column, text: str):
    """Регистронезависимый поиск подстроки.

    Символы ``%`` и ``_`` в тексте экранируются, иначе они работали бы как
    шаблоны LIKE (поиск «%» находил бы все книги). Функция lower() подменена
    в database.py на Unicode-версию, поэтому кириллица обрабатывается верно.
    """
    escaped = text.lower().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return func.lower(column).like(f"%{escaped}%", escape="\\")


# Связанные объекты выдачи загружаются одним запросом (иначе на каждую строку списка
# выполнялось бы по два дополнительных запроса).
_LOAN_LOAD = (joinedload(Loan.book), joinedload(Loan.borrower))


class UserRepository:
    """Доступ к пользователям."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def add(self, user: User) -> User:
        self._session.add(user)
        self._session.flush()
        return user

    def get(self, user_id: int) -> User | None:
        return self._session.get(User, user_id)

    def get_by_email(self, email: str) -> User | None:
        return self._session.scalar(select(User).where(User.email == email))

    def list_readers(self, owner_id: int) -> list[User]:
        """Читатели, приглашённые в библиотеку Владельца."""
        stmt = select(User).where(User.role == Role.READER, User.library_owner_id == owner_id)
        return list(self._session.scalars(stmt.order_by(User.name)))


class BookRepository:
    """Доступ к книгам."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def add(self, book: Book) -> Book:
        self._session.add(book)
        self._session.flush()
        return book

    def get(self, book_id: int) -> Book | None:
        return self._session.get(Book, book_id)

    def delete(self, book: Book) -> None:
        self._session.delete(book)

    def search(
        self,
        owner_id: int,
        query: str | None = None,
        genre: str | None = None,
        status: BookStatus | None = None,
        category: str | None = None,
        tag: str | None = None,
    ) -> list[Book]:
        """Ищет книги Владельца по названию или автору и фильтрует по остальным признакам."""
        stmt = select(Book).where(Book.owner_id == owner_id)
        if query:
            stmt = stmt.where(or_(_contains(Book.title, query), _contains(Book.author, query)))
        if genre:
            stmt = stmt.where(_contains(Book.genre, genre))
        if status is not None:
            stmt = stmt.where(Book.status == status)
        if category:
            stmt = stmt.where(Book.category.has(func.lower(Category.name) == category.lower()))
        if tag:
            stmt = stmt.where(Book.tags.any(func.lower(Tag.name) == tag.lower()))
        stmt = stmt.options(joinedload(Book.category)).order_by(Book.title, Book.id)
        return list(self._session.scalars(stmt))


class LabelRepository:
    """Доступ к категориям и тегам."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def get_or_create_category(self, owner_id: int, name: str) -> Category:
        found = self._session.scalar(
            select(Category).where(
                Category.owner_id == owner_id, func.lower(Category.name) == name.lower()
            )
        )
        if found is None:
            found = Category(owner_id=owner_id, name=name)
            self._session.add(found)
            self._session.flush()
        return found

    def get_or_create_tag(self, owner_id: int, name: str) -> Tag:
        found = self._session.scalar(
            select(Tag).where(Tag.owner_id == owner_id, func.lower(Tag.name) == name.lower())
        )
        if found is None:
            found = Tag(owner_id=owner_id, name=name)
            self._session.add(found)
            self._session.flush()
        return found

    def list_categories(self, owner_id: int) -> list[Category]:
        stmt = select(Category).where(Category.owner_id == owner_id).order_by(Category.name)
        return list(self._session.scalars(stmt))

    def list_tags(self, owner_id: int) -> list[Tag]:
        stmt = select(Tag).where(Tag.owner_id == owner_id).order_by(Tag.name)
        return list(self._session.scalars(stmt))

    def delete_unused(self, owner_id: int) -> tuple[int, int]:
        """Удаляет категории и теги, не привязанные ни к одной книге Владельца.

        Вызывается после удаления книги, чтобы в фильтрах не оставались метки-сироты.
        """
        from src.models.book import Book

        categories = list(
            self._session.scalars(
                select(Category).where(
                    Category.owner_id == owner_id,
                    ~select(Book.id).where(Book.category_id == Category.id).exists(),
                )
            )
        )
        tags = list(
            self._session.scalars(
                select(Tag).where(
                    Tag.owner_id == owner_id,
                    ~select(book_tags.c.book_id).where(book_tags.c.tag_id == Tag.id).exists(),
                )
            )
        )
        for item in categories + tags:
            self._session.delete(item)
        return len(categories), len(tags)


class LoanRepository:
    """Доступ к выдачам и получателям."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def add_borrower(self, borrower: Borrower) -> Borrower:
        self._session.add(borrower)
        self._session.flush()
        return borrower

    def add(self, loan: Loan) -> Loan:
        self._session.add(loan)
        self._session.flush()
        return loan

    def get(self, loan_id: int) -> Loan | None:
        return self._session.get(Loan, loan_id)

    def get_open_for_book(self, book_id: int) -> Loan | None:
        """Текущая (невозвращённая) выдача книги."""
        stmt = select(Loan).where(Loan.book_id == book_id, Loan.return_date.is_(None))
        return self._session.scalar(stmt)

    def list_open(self, owner_id: int) -> list[Loan]:
        """Невозвращённые выдачи книг Владельца, ближайший срок возврата первым."""
        stmt = (
            select(Loan)
            .join(Book, Loan.book_id == Book.id)
            .where(Book.owner_id == owner_id, Loan.return_date.is_(None))
            .options(*_LOAN_LOAD)
            .order_by(Loan.due_date, Loan.id)
        )
        return list(self._session.scalars(stmt))

    def list_all_open(self) -> list[Loan]:
        """Все невозвращённые выдачи (для ежедневной проверки сроков)."""
        stmt = (
            select(Loan)
            .where(Loan.return_date.is_(None))
            .options(*_LOAN_LOAD)
            .order_by(Loan.due_date, Loan.id)
        )
        return list(self._session.scalars(stmt))

    def list_open_for_reader(self, reader_id: int) -> list[Loan]:
        """Невозвращённые выдачи, оформленные на Читателя (FR-17)."""
        stmt = (
            select(Loan)
            .join(Borrower, Loan.borrower_id == Borrower.id)
            .where(Borrower.reader_id == reader_id, Loan.return_date.is_(None))
            .options(*_LOAN_LOAD)
            .order_by(Loan.due_date, Loan.id)
        )
        return list(self._session.scalars(stmt))

    def list_by_book(self, book_id: int) -> list[Loan]:
        """Вся история выдач книги, новые записи первыми."""
        stmt = (
            select(Loan)
            .where(Loan.book_id == book_id)
            .options(*_LOAN_LOAD)
            .order_by(Loan.id.desc())
        )
        return list(self._session.scalars(stmt))

    def list_history(self, owner_id: int, borrower_name: str | None = None) -> list[Loan]:
        """История выдач Владельца, при необходимости только одного получателя (FR-13)."""
        stmt = (
            select(Loan)
            .join(Book, Loan.book_id == Book.id)
            .join(Borrower, Loan.borrower_id == Borrower.id)
            .where(Book.owner_id == owner_id)
        )
        if borrower_name:
            stmt = stmt.where(_contains(Borrower.name, borrower_name))
        return list(self._session.scalars(stmt.options(*_LOAN_LOAD).order_by(Loan.id.desc())))


class RequestRepository:
    """Доступ к запросам Читателей."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def add(self, request: BookRequest) -> BookRequest:
        self._session.add(request)
        self._session.flush()
        return request

    def find_open(self, book_id: int, reader_id: int) -> BookRequest | None:
        stmt = select(BookRequest).where(
            BookRequest.book_id == book_id,
            BookRequest.reader_id == reader_id,
            BookRequest.status == RequestStatus.OPEN,
        )
        return self._session.scalar(stmt)

    def list_open_for_book(self, book_id: int) -> list[BookRequest]:
        stmt = select(BookRequest).where(
            BookRequest.book_id == book_id, BookRequest.status == RequestStatus.OPEN
        )
        return list(self._session.scalars(stmt))

    def list_for_owner(self, owner_id: int) -> list[BookRequest]:
        """Все запросы к книгам Владельца, новые первыми."""
        stmt = (
            select(BookRequest)
            .join(Book, BookRequest.book_id == Book.id)
            .where(Book.owner_id == owner_id)
            .options(joinedload(BookRequest.book), joinedload(BookRequest.reader))
            .order_by(BookRequest.id.desc())
        )
        return list(self._session.scalars(stmt))


class InvitationRepository:
    """Доступ к приглашениям."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def add(self, invitation: Invitation) -> Invitation:
        self._session.add(invitation)
        self._session.flush()
        return invitation

    def get_by_token(self, token: str) -> Invitation | None:
        return self._session.scalar(select(Invitation).where(Invitation.token == token))

    def delete(self, invitation: Invitation) -> None:
        """Удаляет использованное приглашение (ссылка одноразовая)."""
        self._session.delete(invitation)


class ReminderRepository:
    """Доступ к журналу отправленных напоминаний."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def exists(self, loan_id: int, kind: ReminderKind) -> bool:
        stmt = select(Reminder.id).where(Reminder.loan_id == loan_id, Reminder.kind == kind)
        return self._session.scalar(stmt) is not None

    def add(self, loan_id: int, kind: ReminderKind, sent_at: datetime) -> Reminder:
        reminder = Reminder(loan_id=loan_id, kind=kind, sent_at=sent_at)
        self._session.add(reminder)
        self._session.flush()
        return reminder
