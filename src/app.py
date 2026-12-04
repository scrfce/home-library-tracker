"""Создание веб-приложения: настройка, подключение модулей и обработка ошибок."""

import logging
import time
from datetime import timedelta
from urllib.parse import urlparse

from flask import Flask, flash, g, jsonify, redirect, render_template, request, session, url_for
from werkzeug.exceptions import HTTPException

from config import settings
from src.database import create_session_factory
from src.routes import auth, book_requests, catalog, loans
from src.routes.helpers import check_csrf, csrf_token, services
from src.utils.errors import (
    AccessDeniedError,
    AppError,
    AuthenticationError,
    BusinessRuleError,
    DatabaseError,
    ExternalServiceError,
    NotFoundError,
    ValidationError,
)

logger = logging.getLogger(__name__)
_DEFAULT_SECRET_KEY = "dev-only-secret-change-me"


def create_app(config: dict | None = None, session_factory=None) -> Flask:
    """Собирает приложение: загружает настройки, подключает БД, сервисы и маршруты.

    Args:
        config: Значения, переопределяющие настройки Flask (используются в тестах).
        session_factory: Готовая фабрика сессий БД; по умолчанию создаётся из настроек.
    """
    app = Flask(__name__)
    app.config.update(
        SECRET_KEY=settings.SECRET_KEY,
        PERMANENT_SESSION_LIFETIME=timedelta(minutes=settings.SESSION_LIFETIME_MINUTES),
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
    )
    if config:
        app.config.update(config)
    app.config["SESSION_FACTORY"] = session_factory or create_session_factory()
    if app.config["SECRET_KEY"] == _DEFAULT_SECRET_KEY and not app.config.get("TESTING"):
        logger.warning(
            "Используется секретный ключ по умолчанию: задайте HOMELIBRARY_SECRET_KEY в окружении"
        )

    _register_hooks(app)
    for module in (auth, catalog, loans, book_requests):
        app.register_blueprint(module.bp)
    _register_error_handlers(app)

    @app.get("/health")
    def health():
        """Проверка работоспособности приложения."""
        return jsonify(status="ok")

    return app


def _register_hooks(app: Flask) -> None:
    """Сессия БД и текущий пользователь на время запроса, защита форм."""

    @app.before_request
    def open_session() -> None:
        if request.endpoint == "static":
            return
        g.started = time.perf_counter()
        g.db = app.config["SESSION_FACTORY"]()
        g.user = None
        user_id = session.get("user_id")
        if user_id is not None:
            try:
                g.user = services().auth.get_user(user_id)
            except NotFoundError:
                session.clear()
        check_csrf()

    @app.after_request
    def log_request(response):
        # Регистрируется шаблон маршрута, а не адрес: в адресе может быть токен приглашения.
        if "started" in g:
            rule = request.url_rule.rule if request.url_rule else "(нет маршрута)"
            user = g.user.id if g.get("user") else None
            logger.debug(
                "%s %s -> %s за %.1f мс, пользователь id=%s",
                request.method,
                rule,
                response.status_code,
                (time.perf_counter() - g.started) * 1000,
                user,
            )
        return response

    @app.teardown_request
    def close_session(_error) -> None:
        db = g.pop("db", None)
        if db is not None:
            db.close()

    @app.context_processor
    def template_globals() -> dict:
        return {"current_user": g.get("user"), "csrf_token": csrf_token}


def _back() -> str:
    """Адрес предыдущей страницы своего сайта или каталог по умолчанию."""
    referrer = request.referrer
    if referrer and urlparse(referrer).netloc == request.host:
        return referrer
    return url_for("catalog.books")


def _where() -> str:
    """Краткое описание запроса и пользователя для записей журнала."""
    user = g.user.id if g.get("user") else None
    rule = request.url_rule.rule if request.url_rule else request.path
    return f"{request.method} {rule}, пользователь id={user}"


def _register_error_handlers(app: Flask) -> None:
    """Преобразует ошибки сервисов в сообщения пользователю, коды ответа и записи журнала."""

    @app.errorhandler(NotFoundError)
    def not_found(error):
        logger.info("Не найдено: %s (%s)", error, _where())
        return render_template("error.html", code=404, message=str(error)), 404

    @app.errorhandler(AccessDeniedError)
    def access_denied(error):
        logger.warning("Отказ в доступе: %s (%s)", error, _where())
        return render_template("error.html", code=403, message=str(error)), 403

    @app.errorhandler(DatabaseError)
    def database_error(error):
        logger.error("Ошибка базы данных: %s (%s)", error, _where())
        return (
            render_template("error.html", code=error.status_code, message=error.public),
            error.status_code,
        )

    @app.errorhandler(ExternalServiceError)
    def external_service_error(error):
        logger.error("Ошибка внешнего сервиса: %s (%s)", error, _where())
        return (
            render_template("error.html", code=error.status_code, message=error.public),
            error.status_code,
        )

    @app.errorhandler(AppError)
    def app_error(error):
        # Неудачный вход уже записан сервисом аутентификации.
        if not isinstance(error, AuthenticationError):
            logger.warning("Некорректные данные или нарушение правил: %s (%s)", error, _where())
        # Сообщения валидации содержат только название поля и понятны пользователю.
        # Для остальных категорий показывается безопасный текст из исключения.
        message = (
            str(error) if isinstance(error, (ValidationError, BusinessRuleError)) else error.public
        )
        flash(message, "error")
        return redirect(_back())

    @app.errorhandler(HTTPException)
    def http_error(error):
        messages = {403: "Недостаточно прав для этого действия.", 404: "Страница не найдена."}
        message = messages.get(error.code, error.description)
        logger.info("HTTP %s: %s (%s)", error.code, error.name, _where())
        return render_template("error.html", code=error.code, message=message), error.code

    @app.errorhandler(Exception)
    def unexpected_error(error):
        # Подробности и стек вызовов — только в журнал, пользователю — общее сообщение.
        logger.exception("Необработанная ошибка (%s): %s", _where(), error)
        message = "Внутренняя ошибка приложения. Подробности записаны в журнал."
        return render_template("error.html", code=500, message=message), 500
