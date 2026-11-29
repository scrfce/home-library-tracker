"""Создание веб-приложения: настройка, подключение модулей и обработка ошибок."""

from datetime import timedelta
from urllib.parse import urlparse

from flask import Flask, flash, g, jsonify, redirect, render_template, request, session, url_for
from werkzeug.exceptions import HTTPException

from config import settings
from src.database import create_session_factory
from src.routes import auth, book_requests, catalog, loans
from src.routes.helpers import check_csrf, csrf_token, services
from src.utils.errors import AccessDeniedError, AppError, NotFoundError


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
        g.db = app.config["SESSION_FACTORY"]()
        g.user = None
        user_id = session.get("user_id")
        if user_id is not None:
            try:
                g.user = services().auth.get_user(user_id)
            except NotFoundError:
                session.clear()
        check_csrf()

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
        return render_template("error.html", code=404, message=str(error)), 404

    @app.errorhandler(AccessDeniedError)
    def access_denied(error):
        return render_template("error.html", code=403, message=str(error)), 403

    @app.errorhandler(AppError)
    def app_error(error):
        # Ошибки проверки и правил показываются сообщением на предыдущей странице.
        flash(str(error), "error")
        return redirect(_back())

    @app.errorhandler(HTTPException)
    def http_error(error):
        messages = {403: "Недостаточно прав для этого действия.", 404: "Страница не найдена."}
        message = messages.get(error.code, error.description)
        return render_template("error.html", code=error.code, message=message), error.code
