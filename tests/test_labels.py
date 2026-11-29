"""Проверка категорий и тегов (FR-14) и расширенного поиска (FR-08)."""

import pytest

from src.utils.errors import ValidationError


def test_add_book_with_category_and_tags(catalog, owner):
    book = catalog.add_book(
        owner.id, "Идиот", "Фёдор Достоевский", category="Классика", tags="роман, русская, роман"
    )
    assert book.category.name == "Классика"
    assert [tag.name for tag in book.tags] == ["роман", "русская"]


def test_tags_are_deduplicated_ignoring_case(catalog, owner):
    book = catalog.add_book(owner.id, "Книга", "Автор", tags=["Роман", "роман", " РОМАН "])
    assert [tag.name for tag in book.tags] == ["Роман"]


def test_more_than_ten_tags_is_rejected(catalog, owner):
    with pytest.raises(ValidationError):
        catalog.add_book(owner.id, "Книга", "Автор", tags=[f"тег{i}" for i in range(11)])


def test_search_by_category_and_tag(catalog, owner):
    catalog.add_book(owner.id, "Идиот", "Достоевский", category="Классика", tags="роман")
    catalog.add_book(owner.id, "Python", "Автор", category="Программирование", tags="учебник")
    assert [b.title for b in catalog.search_books(owner.id, category="классика")] == ["Идиот"]
    assert [b.title for b in catalog.search_books(owner.id, tag="УЧЕБНИК")] == ["Python"]
    assert catalog.search_books(owner.id, category="нет", tag="роман") == []


def test_update_tags_and_category(catalog, owner, book):
    catalog.update_book(owner.id, book.id, category="Роман", tags="классика, русская")
    assert book.category.name == "Роман"
    assert [tag.name for tag in book.tags] == ["классика", "русская"]
    catalog.update_book(owner.id, book.id, tags="")
    assert book.tags == [] and book.category.name == "Роман"


def test_update_labels_with_bad_data_changes_nothing(catalog, owner, book):
    with pytest.raises(ValidationError):
        catalog.update_book(
            owner.id, book.id, title="Новое название", tags=[f"т{i}" for i in range(11)]
        )
    assert book.title == "Мастер и Маргарита"


def test_list_labels_returns_only_own(catalog, owner, other_owner):
    catalog.add_book(owner.id, "Книга", "Автор", category="Моя", tags="моё")
    catalog.add_book(other_owner.id, "Чужая", "Автор", category="Чужая", tags="чужое")
    categories, tags = catalog.list_labels(owner.id)
    assert [c.name for c in categories] == ["Моя"] and [t.name for t in tags] == ["моё"]
