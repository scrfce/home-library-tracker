"""Маршруты выдачи и возврата: оформление, список «на руках», история (FR-10–FR-13)."""

from datetime import date

from flask import Blueprint, flash, redirect, render_template, request, url_for

from src.routes.helpers import current_user, owner_required, safe_redirect_target, services
from src.utils.errors import AccessDeniedError, BusinessRuleError, NotFoundError, ValidationError
from src.utils.validation import parse_date

bp = Blueprint("loans", __name__)


def _redirect_back(default: str) -> str:
    """Возвращает безопасный адрес из формы или страницу по умолчанию."""
    return safe_redirect_target(request.form.get("next"), default)


def _return_date_from_form() -> date | None:
    """Читает дату возврата и отклоняет будущую дату (Extract Method)."""
    value = parse_date(request.form.get("return_date"), "дата возврата", required=False)
    if value is not None and value > date.today():
        raise ValidationError("Дата возврата не может быть в будущем.", "return_date")
    return value


@bp.route("/books/<int:book_id>/issue", methods=["POST"])
@owner_required
def issue(book_id: int):
    """Оформление выдачи книги (FR-10)."""
    owner = current_user()
    try:
        services().loans.issue_book(
            owner.id,
            book_id,
            request.form.get("borrower_name"),
            parse_date(request.form.get("due_date"), "срок возврата"),
            borrower_contact=request.form.get("borrower_contact"),
            reader_id=request.form.get("reader_id", type=int),
        )
        flash("Книга выдана.", "success")
    except (BusinessRuleError, AccessDeniedError, NotFoundError, ValidationError) as e:
        flash(str(e), "error")

    return redirect(url_for("catalog.book", book_id=book_id))


@bp.route("/loans/<int:loan_id>/return", methods=["POST"])
@owner_required
def return_loan(loan_id: int):
    """Оформление возврата книги (FR-11)."""
    try:
        return_date = _return_date_from_form()
    except ValidationError as e:
        flash(str(e), "error")
        return redirect(_redirect_back(url_for("loans.active")))
    loan = services().loans.return_book(
        current_user().id,
        loan_id,
        return_date=return_date,
        note=request.form.get("note"),
    )
    flash("Возврат оформлен.", "success")
    return redirect(_redirect_back(url_for("catalog.book", book_id=loan.book_id)))


@bp.route("/loans")
@owner_required
def active():
    """Книги «на руках» с выделением просроченных (FR-12)."""
    loans = services().loans.list_active_loans(current_user().id)
    return render_template("loans.html", loans=loans, today=date.today())


@bp.route("/loans/history")
@owner_required
def history():
    """История выдач, при необходимости по получателю (FR-13)."""
    name = request.args.get("name")
    loans = services().loans.get_history(current_user().id, name)
    return render_template("history.html", loans=loans, name=name or "", today=date.today())
