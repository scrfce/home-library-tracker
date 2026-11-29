"""Проверка модуля «Запросы читателей» (FR-16, FR-18) и его связи с выдачей."""

from datetime import date, timedelta

import pytest

from src.models import RequestStatus
from src.services.invitation_service import InvitationService
from src.services.request_service import RequestService
from src.utils.errors import AccessDeniedError, BusinessRuleError, NotFoundError, ValidationError


@pytest.fixture
def requests_service(session):
    return RequestService(session)


@pytest.fixture
def library_reader(session, auth, owner):
    """Читатель, приглашённый в библиотеку Владельца."""
    invitation = InvitationService(session, auth).create_invitation(owner.id)
    return InvitationService(session, auth).register_reader(
        invitation.token, "Анна", "anna@example.com", "reader-pass-3"
    )


def test_reader_creates_request(requests_service, library_reader, book):
    request = requests_service.create_request(library_reader.id, book.id, "  Хочу прочитать ")
    assert request.status is RequestStatus.OPEN
    assert request.comment == "Хочу прочитать"


def test_owner_cannot_send_request(requests_service, owner, book):
    with pytest.raises(AccessDeniedError):
        requests_service.create_request(owner.id, book.id)


def test_reader_from_other_library_is_denied(requests_service, auth, book):
    stranger = auth.register_user("Чужой", "stranger@example.com", "stranger-pass-1")
    from src.models import Role

    foreign_reader = auth.register_user(
        "Читатель",
        "foreign@example.com",
        "foreign-pass-1",
        Role.READER,
        library_owner_id=stranger.id,
    )
    with pytest.raises(AccessDeniedError):
        requests_service.create_request(foreign_reader.id, book.id)


def test_missing_book_is_not_found(requests_service, library_reader):
    with pytest.raises(NotFoundError):
        requests_service.create_request(library_reader.id, 999)


def test_cannot_request_book_on_loan(requests_service, loans, owner, library_reader, book):
    loans.issue_book(owner.id, book.id, "Иван", date.today() + timedelta(days=5))
    with pytest.raises(BusinessRuleError):
        requests_service.create_request(library_reader.id, book.id)


def test_duplicate_open_request_is_rejected(requests_service, library_reader, book):
    requests_service.create_request(library_reader.id, book.id)
    with pytest.raises(BusinessRuleError):
        requests_service.create_request(library_reader.id, book.id)


def test_too_long_comment_is_rejected(requests_service, library_reader, book):
    with pytest.raises(ValidationError):
        requests_service.create_request(library_reader.id, book.id, "а" * 501)


def test_owner_sees_requests_newest_first(requests_service, catalog, owner, library_reader, book):
    second = catalog.add_book(owner.id, "Идиот", "Фёдор Достоевский")
    requests_service.create_request(library_reader.id, book.id)
    requests_service.create_request(library_reader.id, second.id)
    items = requests_service.list_requests(owner.id)
    assert [item.book.title for item in items] == ["Идиот", "Мастер и Маргарита"]


def test_issue_closes_open_requests(requests_service, loans, owner, library_reader, book):
    request = requests_service.create_request(library_reader.id, book.id)
    loans.issue_book(owner.id, book.id, "Анна", date.today() + timedelta(days=5))
    assert request.status is RequestStatus.CLOSED
    assert requests_service.is_open(request) is False


def test_request_allowed_again_after_return(requests_service, loans, owner, library_reader, book):
    loan = loans.issue_book(owner.id, book.id, "Иван", date.today() + timedelta(days=5))
    loans.return_book(owner.id, loan.id)
    assert requests_service.create_request(library_reader.id, book.id).id is not None
