# Проверка соответствия реализации архитектуре (День 5)

Реализованная система сравнена с диаграммами компонентов, классов, развёртывания и Use Case, а также с требованиями FR и NFR.

## 1. Модули и диаграмма компонентов

| Компонент диаграммы | Реализация | Соответствие |
| --- | --- | --- |
| Веб-интерфейс | `src/templates`, `src/static` | Соответствует |
| HTTP-маршруты | `src/routes` (auth, catalog, loans, book_requests), `src/app.py` | Соответствует |
| AuthService | `src/services/auth_service.py` | Соответствует |
| InvitationService | `src/services/invitation_service.py` | Добавлен на диаграмму (в версии дня 3 отсутствовал) |
| CatalogService | `src/services/catalog_service.py` | Соответствует |
| LoanService | `src/services/loan_service.py` | Соответствует; зависимость от RequestService реализована |
| RequestService | `src/services/request_service.py` | Соответствует |
| ReminderService | `src/services/reminder_service.py` | Соответствует; запуск `python -m src.main --send-reminders` |
| Модели и репозитории | `src/models` | Соответствует |
| Утилиты | `src/utils` | Соответствует; добавлен модуль почты `mail.py` |
| Точка входа | `src/main.py` | Добавлена на диаграмму |
| SQLite, почтовый сервис | `library.db`, интерфейс `MailSender` | Соответствует |

## 2. Классы и диаграмма классов

| Элемент диаграммы дня 3 | Реализация | Решение |
| --- | --- | --- |
| User, Owner, Reader | Один класс `User` с полем `role` | Диаграмма обновлена: Владелец и Читатель — роли, различия поведения вынесены в сервисы |
| Library | Нет отдельного класса: библиотека — книги Владельца (`Book.owner_id`), Читатель связан через `User.library_owner_id` | Диаграмма обновлена |
| Book, Category, Tag | Реализованы | Соответствует |
| Borrower, Loan | Реализованы | Соответствует; добавлены `isOpen()`, `daysOverdue()` |
| BookRequest, Invitation, Reminder | Реализованы | Соответствует; у Reminder пара (выдача, вид) уникальна |
| Методы `Owner.addBook()`, `Reader.requestBook()` и др. | Методы сервисов `CatalogService.add_book()`, `RequestService.create_request()` | Операции перенесены в слой сервисов (принцип единственной ответственности) |

## 3. Функции и требования

| Требование | Реализация (маршрут → метод сервиса) | Проверка |
| --- | --- | --- |
| FR-01 Регистрация | `/register`, `/join/<token>` → `AuthService.register_user`, `InvitationService.register_reader` | тесты auth, invitation, web |
| FR-02 Авторизация | `/login` → `AuthService.login` | тесты auth, web |
| FR-03 Приглашение | `/invitations` → `InvitationService.create_invitation` | тесты invitation, web |
| FR-04 Добавление книги | `/books/new` → `CatalogService.add_book` | тесты catalog, web |
| FR-05 Редактирование | `/books/<id>/edit` → `CatalogService.update_book` | тесты catalog, web |
| FR-06 Удаление | `/books/<id>/delete` → `CatalogService.delete_book` | тесты catalog, web |
| FR-07 Каталог | `/books` → `CatalogService.search_books` | тесты catalog, web |
| FR-08 Поиск и фильтры | `/books?q=…` → `CatalogService.search_books` | тесты catalog, labels, web |
| FR-09 Карточка книги | `/books/<id>` → `get_book`, `get_current_loan` | тесты web |
| FR-10 Выдача | `/books/<id>/issue` → `LoanService.issue_book` | тесты loan, web |
| FR-11 Возврат | `/loans/<id>/return` → `LoanService.return_book` | тесты loan, web |
| FR-12 Книги на руках | `/loans` → `list_active_loans`, `list_overdue_loans` | тесты loan, web |
| FR-13 История | `/loans/history`, карточка книги → `get_history`, `get_book_history` | тесты loan, web |
| FR-14 Категории и теги | формы книги → `CatalogService` (`_apply_labels`) | тесты labels, web |
| FR-15 Напоминания | `--send-reminders` → `ReminderService.send_due_reminders` | тесты reminder, main |
| FR-16 Запрос книги | `/books/<id>/request` → `RequestService.create_request` | тесты request, web |
| FR-17 Мои книги | `/my-books` → `LoanService.list_reader_loans` | тесты loan, web |
| FR-18 Просмотр запросов | `/requests` → `RequestService.list_requests`, закрытие при выдаче | тесты request, web |

Все 18 функциональных требований реализованы.

## 4. Нефункциональные требования

| Требование | Состояние |
| --- | --- |
| NFR-03 Хэширование паролей | Выполнено (PBKDF2-HMAC-SHA256 с солью) |
| NFR-04 Проверка прав на сервере | Выполнено (ответ 403, проверка принадлежности книги) |
| NFR-05 Сессия 30 минут, HTTPS | Сессия 30 минут выполнена; HTTPS настраивается при развёртывании |
| NFR-06 Обработка некорректных данных | Выполнено (проверка в сервисах, сообщения об ошибках) |
| NFR-08 Адаптивный интерфейс | Реализован (мета-тег viewport, адаптивные стили); замеры на 360 px — на следующем этапе |
| NFR-10, NFR-12 Слой данных, среда | Выполнено (репозитории, SQLite, Python 3.12) |
| NFR-11 Сопровождаемость | Выполнено (слои, PEP 8 через ruff, покрытие тестами 98 %) |
| NFR-01, NFR-02 Скорость | Замеры не проводились — этап отладки |
| NFR-07 Резервные копии | Не реализовано, запланировано |
| NFR-09 Совместимость браузеров | Ручная проверка запланирована |

## 5. Структура проекта

Структура каталогов соответствует слоям архитектуры: `routes` → `services` → `models` и общие `utils`; настройки в `config`, тесты в `tests`, документация в `docs`.

## 6. Внесённые изменения в документацию

- Обновлены диаграммы классов и компонентов (`docs/diagrams/class.png`, `component.png` и исходники).
- Обновлён план модулей `docs/modules.md`.
- Диаграммы Use Case, деятельности, состояний, кооперации, развёртывания, IDEF0 и DFD остаются актуальными.
