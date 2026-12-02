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
from src.utils.errors import AccessDeniedError, AppError, NotFoundError
from src.utils.logging import configure_logging, get_logger

logger = get_logger(__name__)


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
    if not app.config.get("TESTING"):
        configure_logging()

    _register_hooks(app)
    for module in (auth, catalog, loans, book_requests):
        app.register_blueprint(module.bp)
    _register_error_handlers(app)

    @app.get("/health")
    def health():
        """Проверка работоспособности приложения."""
        return jsonify(status="ok")

    logger.info("Приложение создано: подключены модули auth, catalog, loans, book_requests")
    return app


def _register_hooks(app: Flask) -> None:
    """Сессия БД и текущий пользователь на время запроса, защита форм."""

    @app.before_request
    def open_session() -> None:
        if request.endpoint == "static":
            return
        g.request_started = time.perf_counter()
        logger.debug("Запрос: %s %s", request.method, request.path)
        g.db = app.config["SESSION_FACTORY"]()
        g.user = None
        user_id = session.get("user_id")
        if user_id is not None:
            try:
                g.user = services().auth.get_user(user_id)
            except NotFoundError:
                logger.warning("Сессия ссылается на удалённого пользователя id=%s", user_id)
                session.clear()
        check_csrf()

    @app.after_request
    def log_request(response):
        started = g.get("request_started")
        if started is not None:
            elapsed_ms = (time.perf_counter() - started) * 1000
            level = logging.INFO
            if response.status_code >= 500:
                level = logging.ERROR
            elif response.status_code >= 400:
                level = logging.WARNING
            else:
                level = logging.DEBUG
            logger.log(
                level,
                "%s %s -> %s (%.1f мс)",
                request.method,
                request.path,
                response.status_code,
                elapsed_ms,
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


def _register_error_handlers(app: Flask) -> None:
    """Преобразует ошибки сервисов в сообщения пользователю и коды ответа."""

    @app.errorhandler(NotFoundError)
    def not_found(error):
        logger.warning("Объект не найден: %s %s — %s", request.method, request.path, error)
        return render_template("error.html", code=404, message=str(error)), 404

    @app.errorhandler(AccessDeniedError)
    def access_denied(error):
        logger.warning("Доступ запрещён: %s %s — %s", request.method, request.path, error)
        return render_template("error.html", code=403, message=str(error)), 403

    @app.errorhandler(AppError)
    def app_error(error):
        # Ошибки проверки и правил показываются сообщением на предыдущей странице.
        logger.warning(
            "Операция отклонена: %s %s — %s: %s",
            request.method,
            request.path,
            type(error).__name__,
            error,
        )
        flash(str(error), "error")
        return redirect(_back())

    @app.errorhandler(HTTPException)
    def http_error(error):
        if error.code and error.code >= 500:
            logger.error("HTTP-ошибка %s: %s %s", error.code, request.method, request.path)
        else:
            logger.warning(
                "HTTP-ошибка %s: %s %s — %s",
                error.code,
                request.method,
                request.path,
                error.description,
            )
        messages = {403: "Недостаточно прав для этого действия.", 404: "Страница не найдена."}
        message = messages.get(error.code, error.description)
        return render_template("error.html", code=error.code, message=message), error.code

    @app.errorhandler(Exception)
    def unexpected_error(error):
        if app.config.get("TESTING"):
            raise error
        logger.exception("Необработанная ошибка: %s %s", request.method, request.path)
        return (
            render_template(
                "error.html", code=500, message="Внутренняя ошибка сервера. Попробуйте позже."
            ),
            500,
        )
