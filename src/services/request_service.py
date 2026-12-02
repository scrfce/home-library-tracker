"""Модуль «Запросы читателей»: запросы на книги (FR-16, FR-18)."""

from sqlalchemy.orm import Session

from config import settings
from src.models import BookRequest, RequestStatus
from src.models.repositories import BookRepository, RequestRepository, UserRepository
from src.utils.errors import AccessDeniedError, BusinessRuleError, NotFoundError
from src.utils.logging import get_logger
from src.utils.validation import require_text

logger = get_logger(__name__)


class RequestService:
    """Создание запросов Читателями и просмотр их Владельцем."""

    def __init__(self, session: Session) -> None:
        self._session = session
        self._requests = RequestRepository(session)
        self._books = BookRepository(session)
        self._users = UserRepository(session)

    def create_request(
        self, reader_id: int, book_id: int, comment: str | None = None
    ) -> BookRequest:
        """Создаёт запрос Читателя на книгу, которая сейчас в наличии (FR-16).

        Raises:
            AccessDeniedError: Пользователь не Читатель или книга из чужой библиотеки.
            NotFoundError: Книга не найдена.
            BusinessRuleError: Книга выдана или такой запрос уже отправлен.
            ValidationError: Комментарий слишком длинный.
        """
        reader = self._users.get(reader_id)
        if reader is None or reader.is_owner():
            raise AccessDeniedError("Отправлять запросы могут только Читатели.")
        book = self._books.get(book_id)
        if book is None:
            raise NotFoundError("Книга не найдена.")
        if book.owner_id != reader.library_owner_id:
            raise AccessDeniedError("Эта книга принадлежит другой библиотеке.")
        if not book.is_available():
            raise BusinessRuleError("Книга сейчас выдана, запрос невозможен.")
        if self._requests.find_open(book_id, reader_id) is not None:
            raise BusinessRuleError("Вы уже отправили запрос на эту книгу.")

        request = BookRequest(
            book_id=book_id,
            reader_id=reader_id,
            comment=require_text(comment, "комментарий", settings.MAX_NOTE_LENGTH, required=False),
        )
        self._requests.add(request)
        self._session.commit()
        logger.info(
            "Создан запрос читателя: id=%s, book_id=%s, reader_id=%s",
            request.id,
            book_id,
            reader_id,
        )
        return request

    def list_requests(self, owner_id: int) -> list[BookRequest]:
        """Возвращает запросы к книгам Владельца, новые первыми (FR-18)."""
        return self._requests.list_for_owner(owner_id)

    def close_open_requests(self, book_id: int) -> int:
        """Закрывает открытые запросы на книгу и возвращает их число (FR-18).

        Изменения не фиксируются: вызывающий сервис (LoanService) делает commit
        одной транзакцией вместе с выдачей книги.
        """
        open_requests = self._requests.list_open_for_book(book_id)
        for request in open_requests:
            request.close()
        if open_requests:
            logger.info("Закрыто запросов на книгу book_id=%s: %s", book_id, len(open_requests))
        return len(open_requests)

    @staticmethod
    def is_open(request: BookRequest) -> bool:
        """Возвращает True, если запрос ещё не закрыт."""
        return request.status is RequestStatus.OPEN
