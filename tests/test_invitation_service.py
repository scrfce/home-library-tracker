"""Проверка модуля «Приглашения» (FR-03, FR-01)."""

from datetime import datetime, timedelta

import pytest

from src.models import Role
from src.services.invitation_service import InvitationService
from src.utils.errors import (
    AccessDeniedError,
    BusinessRuleError,
    NotFoundError,
    ValidationError,
)


@pytest.fixture
def invitations(session, auth):
    return InvitationService(session, auth)


def test_owner_creates_invitation_valid_for_seven_days(invitations, owner):
    now = datetime(2026, 11, 27, 10, 0)
    invitation = invitations.create_invitation(owner.id, now=now)
    assert len(invitation.token) >= 24
    assert invitation.expires_at == now + timedelta(days=7)


def test_reader_cannot_create_invitation(invitations, reader):
    with pytest.raises(AccessDeniedError):
        invitations.create_invitation(reader.id)


def test_register_reader_joins_owner_library(invitations, owner):
    invitation = invitations.create_invitation(owner.id)
    user = invitations.register_reader(
        invitation.token, "Анна", "anna@example.com", "reader-pass-3"
    )
    assert user.role is Role.READER
    assert user.library_owner_id == owner.id


def test_expired_invitation_is_rejected(invitations, owner):
    created = datetime(2026, 11, 1, 9, 0)
    invitation = invitations.create_invitation(owner.id, now=created)
    with pytest.raises(BusinessRuleError):
        invitations.register_reader(
            invitation.token,
            "Анна",
            "anna@example.com",
            "reader-pass-3",
            now=created + timedelta(days=8),
        )


def test_unknown_token_is_rejected(invitations):
    with pytest.raises(NotFoundError):
        invitations.register_reader("нет-такого", "Анна", "anna@example.com", "reader-pass-3")


def test_register_reader_validates_data(invitations, owner):
    invitation = invitations.create_invitation(owner.id)
    with pytest.raises(ValidationError):
        invitations.register_reader(invitation.token, "Анна", "anna@example.com", "short")


def test_reader_email_must_be_unique(invitations, owner, reader):
    invitation = invitations.create_invitation(owner.id)
    with pytest.raises(BusinessRuleError):
        invitations.register_reader(invitation.token, "Другая", reader.email, "reader-pass-3")
