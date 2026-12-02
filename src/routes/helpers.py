"""Общие функции веб-слоя: сервисы запроса, проверка входа и защита форм (CSRF)."""

import hmac
import secrets
from dataclasses import dataclass
from functools import wraps
from urllib.parse import urlparse

from flask import abort, flash, g, redirect, request, session, url_for

from src.models import User
from src.services.auth_service import AuthService
from src.services.catalog_service import CatalogService
from src.services.invitation_service import InvitationService
from src.services.loan_service import LoanService
from src.services.request_service import RequestService
from src.utils.logging import get_logger

logger = get_logger(__name__)


@dataclass
class Services:
    """Набор сервисов, созданных для одного HTTP-запроса на одной сессии БД."""

    auth: AuthService
    invitations: InvitationService
    catalog: CatalogService
    loans: LoanService
    requests: RequestService


def services() -> Services:
    """Возвращает сервисы текущего запроса, создавая их при первом обращении."""
    if "services" not in g:
        db = g.db
        auth = AuthService(db)
        requests = RequestService(db)
        g.services = Services(
            auth=auth,
            invitations=InvitationService(db, auth),
            catalog=CatalogService(db),
            loans=LoanService(db, requests),
            requests=requests,
        )
    return g.services


def current_user() -> User | None:
    """Пользователь, вошедший в систему, или None."""
    return g.get("user")


def library_owner_id(user: User) -> int:
    """Идентификатор Владельца, чей каталог видит пользователь."""
    return user.id if user.is_owner() else user.library_owner_id


def login_required(view):
    """Перенаправляет на страницу входа неавторизованных пользователей."""

    @wraps(view)
    def wrapper(*args, **kwargs):
        if current_user() is None:
            flash("Войдите в систему, чтобы продолжить.", "error")
            return redirect(url_for("auth.login"))
        return view(*args, **kwargs)

    return wrapper


def owner_required(view):
    """Допускает только Владельца; остальным возвращает ответ 403 (NFR-04)."""

    @wraps(view)
    @login_required
    def wrapper(*args, **kwargs):
        if not current_user().is_owner():
            abort(403)
        return view(*args, **kwargs)

    return wrapper


def reader_required(view):
    """Допускает только Читателя; остальным возвращает ответ 403 (NFR-04)."""

    @wraps(view)
    @login_required
    def wrapper(*args, **kwargs):
        if current_user().is_owner():
            abort(403)
        return view(*args, **kwargs)

    return wrapper


def csrf_token() -> str:
    """Возвращает токен защиты форм, создавая его при первом обращении."""
    if "csrf_token" not in session:
        session["csrf_token"] = secrets.token_hex(16)
    return session["csrf_token"]


def safe_next(target: str | None, fallback: str) -> str:
    """Возвращает адрес только внутри своего сайта (защита от открытого перенаправления)."""
    if not target or not target.startswith("/") or target.startswith("//"):
        return fallback
    parsed = urlparse(target)
    if parsed.scheme or parsed.netloc:
        return fallback
    return target


def check_csrf() -> None:
    """Отклоняет изменяющие запросы без верного токена (код 400)."""
    if request.method in ("POST", "PUT", "PATCH", "DELETE"):
        sent = request.form.get("csrf_token") or ""
        expected = session.get("csrf_token") or ""
        # Пустая сессия без токена не должна считаться совпадением.
        if not sent or not expected or not hmac.compare_digest(sent, expected):
            logger.warning("Отклонён запрос без верного CSRF-токена: %s", request.path)
            abort(400, description="Форма устарела. Обновите страницу и повторите действие.")
