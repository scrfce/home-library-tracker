"""Маршруты аутентификации: вход, выход, регистрация, приглашения (FR-01–FR-03)."""

from flask import Blueprint, redirect, render_template, request, session, url_for

from src.routes.helpers import current_user, login_required, owner_required, services
from src.utils.logging import get_logger

bp = Blueprint("auth", __name__)
logger = get_logger(__name__)


@bp.route("/login", methods=["GET", "POST"])
def login():
    """Вход в систему по email и паролю (FR-02)."""
    if request.method == "POST":
        user = services().auth.login(request.form.get("email"), request.form.get("password"))
        session.clear()
        session["user_id"] = user.id
        session.permanent = True
        return redirect(url_for("catalog.books"))
    return render_template("login.html")


@bp.route("/logout", methods=["POST"])
def logout():
    """Выход из системы."""
    user = current_user()
    session.clear()
    if user is not None:
        logger.info("Пользователь вышел из системы: id=%s", user.id)
    return redirect(url_for("auth.login"))


@bp.route("/register", methods=["GET", "POST"])
def register():
    """Регистрация нового Владельца библиотеки (FR-01)."""
    if request.method == "POST":
        services().auth.register_user(
            request.form.get("name"), request.form.get("email"), request.form.get("password")
        )
        return redirect(url_for("auth.login", registered=1))
    return render_template("register.html")


@bp.route("/join/<token>", methods=["GET", "POST"])
def join(token: str):
    """Регистрация Читателя по ссылке-приглашению (FR-01, FR-03)."""
    invitations = services().invitations
    invitations.get_valid_invitation(token)  # 404 или ошибка срока действия
    if request.method == "POST":
        invitations.register_reader(
            token, request.form.get("name"), request.form.get("email"), request.form.get("password")
        )
        return redirect(url_for("auth.login", registered=1))
    return render_template("join.html", token=token)


@bp.route("/invitations", methods=["GET", "POST"])
@owner_required
def invitations():
    """Создание ссылки-приглашения для Читателя (FR-03)."""
    link = expires = None
    if request.method == "POST":
        invitation = services().invitations.create_invitation(current_user().id)
        link = url_for("auth.join", token=invitation.token, _external=True)
        expires = invitation.expires_at
    return render_template("invitations.html", link=link, expires=expires)


@bp.route("/")
@login_required
def index():
    """Главная страница: перенаправляет к каталогу."""
    return redirect(url_for("catalog.books"))
