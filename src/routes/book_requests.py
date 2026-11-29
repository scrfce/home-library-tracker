"""Маршруты запросов Читателей: отправка, список Владельца, «мои книги» (FR-16–FR-18)."""

from datetime import date

from flask import Blueprint, flash, redirect, render_template, request, url_for

from src.routes.helpers import current_user, owner_required, reader_required, services

bp = Blueprint("book_requests", __name__)


@bp.route("/books/<int:book_id>/request", methods=["POST"])
@reader_required
def create(book_id: int):
    """Запрос Читателя на книгу (FR-16)."""
    services().requests.create_request(current_user().id, book_id, request.form.get("comment"))
    flash("Запрос отправлен Владельцу.", "success")
    return redirect(url_for("catalog.book", book_id=book_id))


@bp.route("/requests")
@owner_required
def requests_list():
    """Запросы Читателей к книгам Владельца (FR-18)."""
    return render_template(
        "requests.html", items=services().requests.list_requests(current_user().id)
    )


@bp.route("/my-books")
@reader_required
def my_books():
    """Книги, выданные Читателю, со сроками возврата (FR-17)."""
    loans = services().loans.list_reader_loans(current_user().id)
    return render_template("my_books.html", loans=loans, today=date.today())
