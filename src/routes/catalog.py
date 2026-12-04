"""Маршруты каталога: список, поиск, карточка, добавление, изменение, удаление."""

import logging
from datetime import date, timedelta

from flask import Blueprint, flash, redirect, render_template, request, url_for

from config import settings
from src.models import BookStatus
from src.routes.helpers import (
    current_user,
    library_owner_id,
    login_required,
    owner_required,
    services,
)
from src.utils.errors import ValidationError
from src.utils.validation import parse_int

bp = Blueprint("catalog", __name__)
logger = logging.getLogger(__name__)

_BOOK_FIELDS = ("title", "author", "genre", "year", "isbn", "location", "condition")


def _form_error(book, error: ValidationError):
    """Единая обработка ошибок валидации формы книги (Extract Method)."""
    logger.warning(
        "Некорректные данные или нарушение правил: %s (%s %s, пользователь id=%s)",
        error,
        request.method,
        request.path,
        current_user().id,
    )
    return render_template(
        "book_form.html",
        book=book,
        form_data=request.form,
        error_message=str(error),
    ), 200


def _form_values() -> dict:
    """Собирает значения книги из формы; год преобразуется в число."""
    values = {field: request.form.get(field) for field in _BOOK_FIELDS}
    values["category"] = request.form.get("category")
    values["tags"] = request.form.get("tags")
    values["year"] = parse_int(values["year"], "год издания")
    return values


@bp.route("/books")
@login_required
def books():
    """Каталог с поиском и фильтрами (FR-07, FR-08) и сводкой по библиотеке."""
    user = current_user()
    owner_id = library_owner_id(user)
    status = request.args.get("status")
    filter_names = ("q", "genre", "category", "tag", "status")
    filtered = any(request.args.get(name) for name in filter_names)
    found = services().catalog.search_books(
        owner_id,
        query=request.args.get("q"),
        genre=request.args.get("genre"),
        status=BookStatus(status) if status in {s.value for s in BookStatus} else None,
        category=request.args.get("category"),
        tag=request.args.get("tag"),
    )
    library = services().catalog.search_books(owner_id) if filtered else found
    categories, tags = services().catalog.list_labels(owner_id)
    available = sum(1 for item in library if item.is_available())
    stats = {"total": len(library), "available": available, "on_loan": len(library) - available}
    if user.is_owner():
        stats["overdue"] = len(services().loans.list_overdue_loans(owner_id))
    else:
        stats["mine"] = len(services().loans.list_reader_loans(user.id))
    return render_template(
        "books.html",
        books=found,
        categories=categories,
        tags=tags,
        filters=request.args,
        stats=stats,
    )


@bp.route("/books/new", methods=["GET", "POST"])
@owner_required
def new_book():
    """Добавление книги (FR-04, FR-14)."""
    if request.method == "POST":
        try:
            book = services().catalog.add_book(current_user().id, **_form_values())
            flash("Книга добавлена.", "success")
            return redirect(url_for("catalog.book", book_id=book.id))
        except ValidationError as e:
            return _form_error(None, e)
    return render_template("book_form.html", book=None)


@bp.route("/books/<int:book_id>")
@login_required
def book(book_id: int):
    """Карточка книги (FR-09): владельцу доступны выдача и история, читателю — запрос."""
    user = current_user()
    owner_id = library_owner_id(user)
    found = services().catalog.get_book(owner_id, book_id)
    loan = services().loans.get_current_loan(owner_id, book_id)
    history = services().loans.get_book_history(owner_id, book_id) if user.is_owner() else []
    readers = services().auth.list_readers(owner_id) if user.is_owner() else []
    suggested_due = (date.today() + timedelta(days=settings.DEFAULT_LOAN_DAYS)).isoformat()
    return render_template(
        "book.html",
        book=found,
        loan=loan,
        history=history,
        readers=readers,
        suggested_due=suggested_due,
    )


@bp.route("/books/<int:book_id>/edit", methods=["GET", "POST"])
@owner_required
def edit_book(book_id: int):
    """Изменение книги (FR-05, FR-14)."""
    found = services().catalog.get_book(current_user().id, book_id)
    if request.method == "POST":
        try:
            services().catalog.update_book(current_user().id, book_id, **_form_values())
        except ValidationError as e:
            return _form_error(found, e)
        flash("Изменения сохранены.", "success")
        return redirect(url_for("catalog.book", book_id=book_id))
    return render_template("book_form.html", book=found)


@bp.route("/books/<int:book_id>/delete", methods=["POST"])
@owner_required
def delete_book(book_id: int):
    """Удаление книги (FR-06)."""
    services().catalog.delete_book(current_user().id, book_id)
    flash("Книга удалена.", "success")
    return redirect(url_for("catalog.books"))
