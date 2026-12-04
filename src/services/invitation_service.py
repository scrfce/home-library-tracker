"""Модуль «Приглашения»: ссылки для регистрации Читателей (FR-03, FR-01)."""

import logging
import secrets
from datetime import datetime, timedelta

from sqlalchemy.orm import Session

from config import settings
from src.models import Invitation, Role, User
from src.models.repositories import InvitationRepository, UserRepository
from src.services.auth_service import AuthService
from src.utils.errors import AccessDeniedError, BusinessRuleError, NotFoundError

logger = logging.getLogger(__name__)


class InvitationService:
    """Создание приглашений и регистрация Читателей по приглашению."""

    def __init__(self, session: Session, auth: AuthService | None = None) -> None:
        self._session = session
        self._invitations = InvitationRepository(session)
        self._users = UserRepository(session)
        self._auth = auth or AuthService(session)

    def create_invitation(self, owner_id: int, now: datetime | None = None) -> Invitation:
        """Создаёт ссылку-приглашение со сроком действия INVITATION_DAYS (FR-03).

        Raises:
            AccessDeniedError: Приглашать может только Владелец.
        """
        owner = self._users.get(owner_id)
        if owner is None or not owner.is_owner():
            raise AccessDeniedError("Приглашать читателей может только Владелец библиотеки.")
        created = now or datetime.now()
        invitation = Invitation(
            token=secrets.token_urlsafe(24),
            owner_id=owner_id,
            expires_at=created + timedelta(days=settings.INVITATION_DAYS),
            created_at=created,
        )
        self._invitations.add(invitation)
        self._session.commit()
        logger.info("Создано приглашение id=%s (владелец id=%s)", invitation.id, owner_id)
        return invitation

    def get_valid_invitation(self, token: str, now: datetime | None = None) -> Invitation:
        """Возвращает действующее приглашение.

        Raises:
            NotFoundError: Приглашение не найдено.
            BusinessRuleError: Срок действия приглашения истёк.
        """
        invitation = self._invitations.get_by_token(token)
        if invitation is None:
            raise NotFoundError("Приглашение не найдено.")
        if not invitation.is_valid(now or datetime.now()):
            logger.warning("Использовано просроченное приглашение id=%s", invitation.id)
            raise BusinessRuleError("Срок действия приглашения истёк.")
        return invitation

    def register_reader(
        self, token: str, name: str, email: str, password: str, now: datetime | None = None
    ) -> User:
        """Регистрирует Читателя в библиотеке Владельца, создавшего приглашение (FR-01).

        Ссылка персональная (FR-03): после успешной регистрации она удаляется,
        поэтому второй Читатель не может присоединиться по тому же токену.
        """
        invitation = self.get_valid_invitation(token, now)
        user = self._auth.register_user(
            name, email, password, role=Role.READER, library_owner_id=invitation.owner_id
        )
        self._invitations.delete(invitation)
        self._session.commit()
        logger.info("Приглашение id=%s использовано и удалено", invitation.id)
        return user
