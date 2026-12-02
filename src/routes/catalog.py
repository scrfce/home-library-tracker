"""Маршруты каталога: список, поиск, карточка, добавление, изменение, удаление."""

from flask import Blueprint, flash, redirect, render_template, request, url_for

from src.models import BookStatus
from src.routes.helpers import (
    current_user,
    library_owner_id,
    login_required,
    owner_required,
    services,
)

bp = Blueprint("catalog", __name__)

_BOOK_FIELDS = ("title", "author", "genre", "year", "isbn", "location", "condition")


def _form_values() -> dict:
    """Собирает значения книги из формы; год преобразуется в число."""
    values = {field: request.form.get(field) for field in _BOOK_FIELDS}
    values["category"] = request.form.get("category")
    values["tags"] = request.form.get("tags")
    year = (values["year"] or "").strip()
    if year:
        try:
            values["year"] = int(year)
        except ValueError:
            # Нечисловой год (в том числе «²» и другие Unicode-цифры) отклонит валидация.
            values["year"] = year
    else:
        values["year"] = None
    return values


@bp.route("/books")
@login_required
def books():
    """Каталог с поиском и фильтрами (FR-07, FR-08)."""
    owner_id = library_owner_id(current_user())
    status = request.args.get("status")
    found = services().catalog.search_books(
        owner_id,
        query=request.args.get("q"),
        genre=request.args.get("genre"),
        status=BookStatus(status) if status in {s.value for s in BookStatus} else None,
        category=request.args.get("category"),
        tag=request.args.get("tag"),
    )
    categories, tags = services().catalog.list_labels(owner_id)
    return render_template(
        "books.html", books=found, categories=categories, tags=tags, filters=request.args
    )


@bp.route("/books/new", methods=["GET", "POST"])
@owner_required
def new_book():
    """Добавление книги (FR-04, FR-14)."""
    if request.method == "POST":
        book = services().catalog.add_book(current_user().id, **_form_values())
        flash("Книга добавлена.", "success")
        return redirect(url_for("catalog.book", book_id=book.id))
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
    return render_template("book.html", book=found, loan=loan, history=history, readers=readers)


@bp.route("/books/<int:book_id>/edit", methods=["GET", "POST"])
@owner_required
def edit_book(book_id: int):
    """Изменение книги (FR-05, FR-14)."""
    found = services().catalog.get_book(current_user().id, book_id)
    if request.method == "POST":
        services().catalog.update_book(current_user().id, book_id, **_form_values())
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
