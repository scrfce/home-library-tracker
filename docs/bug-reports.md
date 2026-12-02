# Отчёт об ошибках (День 6)

Ошибки найдены при первичном анализе и повторной проверке приложения. Воспроизведение: `python -m scripts.reproduce_bugs`. Для каждой ошибки есть регрессионный тест в `tests/`.

Искусственно созданные ситуации помечены в столбце «Тип».

| ID | Название | Категория | Тип | Серьёзность | Статус |
| --- | --- | --- | --- | --- | --- |
| BUG-001 | Проверка CSRF-токена пропускает посетителя без сессии | Логическая ошибка (безопасность) | Реальная | Высокая | Исправлена |
| BUG-002 | Сбой при вводе цифры-«степени» в поле «Год издания» | Ошибка времени выполнения (обработка данных) | Реальная | Средняя | Исправлена |
| BUG-003 | Открытое перенаправление через параметр next | Логическая ошибка (безопасность) | Реальная | Высокая | Исправлена |
| BUG-004 | Записи-сироты после удаления книги | Ошибка интеграции (целостность данных) | Реальная | Средняя | Исправлена |
| BUG-005 | Спецсимволы «%» и «_» в поиске работают как шаблоны | Логическая ошибка | Реальная | Низкая | Исправлена |
| BUG-006 | Выдача книги пользователю из чужой библиотеки | Ошибка интеграции (права доступа) | Реальная | Высокая | Исправлена |
| BUG-007 | Падение при одновременной регистрации с одним email | Ошибка времени выполнения | Искусственная (имитация гонки) | Средняя | Исправлена |
| BUG-008 | Лишние SQL-запросы (N+1) на страницах выдач | Ошибка производительности | Реальная | Средняя | Исправлена |
| BUG-009 | Нет постоянного журнала событий | Ошибка эксплуатации (отсутствие логирования) | Реальная | Средняя | Исправлена |
| BUG-010 | Записи запуска и CRITICAL не попадают в журнал при запуске python -m src.main | Ошибка интеграции (логирование) | Реальная (найдена при повторной проверке) | Средняя | Исправлена |

## BUG-001. Проверка CSRF-токена пропускает посетителя без сессии

| Параметр | Описание |
| --- | --- |
| Категория | Логическая ошибка (безопасность) (Реальная) |
| Условия возникновения | Посетитель без сессии отправляет POST-форму без токена (например, подделанную форму на стороннем сайте) |
| Ожидаемое поведение | Запрос отклоняется кодом 400 |
| Фактическое поведение | Код ответа 302, пользователь создан (запрос принят) |
| Причина | Присланный токен сравнивался с токеном сессии; у посетителя без сессии оба значения пустые, и сравнение двух пустых строк считалось успешным |
| Способ исправления | Токен сессии стал обязательным: проверка `not expected` выполняется до сравнения |
| Результат | Код ответа 400, пользователь не создан |
| Файлы | `src/routes/helpers.py` |
| Тесты | `test_bug001_*` |

До исправления:

```python
def check_csrf() -> None:
    if request.method in ("POST", "PUT", "PATCH", "DELETE"):
        sent = request.form.get("csrf_token", "")
        if not hmac.compare_digest(sent, session.get("csrf_token", "")):
            current_app.logger.warning("Отклонён запрос без верного CSRF-токена: %s", request.path)
            abort(400, description="Форма устарела. Обновите страницу и повторите действие.")
```

После исправления:

```python
def check_csrf() -> None:
    if request.method in ("POST", "PUT", "PATCH", "DELETE"):
        sent = request.form.get("csrf_token", "")
        expected = session.get("csrf_token")
        # Пустой ожидаемый токен (нет сессии) не должен совпадать с пустым присланным.
        if not expected or not hmac.compare_digest(sent, expected):
            current_app.logger.warning("Отклонён запрос без верного CSRF-токена: %s", request.path)
            abort(400, description="Форма устарела. Обновите страницу и повторите действие.")
```

## BUG-002. Сбой при вводе цифры-«степени» в поле «Год издания»

| Параметр | Описание |
| --- | --- |
| Категория | Ошибка времени выполнения (обработка данных) (Реальная) |
| Условия возникновения | Пользователь вводит в поле «Год издания» символ «²» (или другую «цифру», не входящую в 0–9) и отправляет форму |
| Ожидаемое поведение | Сообщение «Поле должно быть целым числом» |
| Фактическое поведение | Код 500: ValueError: invalid literal for int() with base 10: '²' |
| Причина | Проверка `year.isdigit()` считает «²» цифрой, а `int()` такую строку не принимает; исключение не обрабатывалось |
| Способ исправления | Добавлена функция parse_int: принимает только ASCII-цифры 0–9, иначе выбрасывает ValidationError |
| Результат | Код 302, на странице сообщение о неверном формате; ошибка 500 не возникает |
| Файлы | `src/routes/catalog.py, src/utils/validation.py` |
| Тесты | `test_bug002_*` |

До исправления:

```python
def _form_values() -> dict:
    values = {field: request.form.get(field) for field in _BOOK_FIELDS}
    values["category"] = request.form.get("category")
    values["tags"] = request.form.get("tags")
    year = (values["year"] or "").strip()
    if year:
        values["year"] = int(year) if year.isdigit() else year  # нечисловой год отклонит валидация
    else:
        values["year"] = None
    return values
```

После исправления:

```python
def _form_values() -> dict:
    values = {field: request.form.get(field) for field in _BOOK_FIELDS}
    values["category"] = request.form.get("category")
    values["tags"] = request.form.get("tags")
    values["year"] = parse_int(values["year"], "год издания")
    return values

if not (text.isascii() and text.isdigit()):
    _bad_int(field)
return int(text)
```

## BUG-003. Открытое перенаправление через параметр next

| Параметр | Описание |
| --- | --- |
| Категория | Логическая ошибка (безопасность) (Реальная) |
| Условия возникновения | Форма возврата книги отправлена с изменённым скрытым полем next=https://evil.example/phish |
| Ожидаемое поведение | Перенаправление только на страницы приложения |
| Фактическое поведение | Заголовок Location: https://evil.example/phish |
| Причина | Значение поля next подставлялось в redirect() без проверки |
| Способ исправления | Добавлена функция safe_redirect_target: допускаются только относительные пути, внешние адреса заменяются адресом по умолчанию |
| Результат | Location: /books/1 (внешний адрес отброшен) |
| Файлы | `src/routes/helpers.py, src/routes/loans.py` |
| Тесты | `test_bug003_*` |

До исправления:

```python
def return_loan(loan_id: int):
    loan = services().loans.return_book(
        current_user().id,
        loan_id,
        return_date=parse_date(request.form.get("return_date"), "дата возврата", required=False),
        note=request.form.get("note"),
    )
    flash("Возврат оформлен.", "success")
    return redirect(request.form.get("next") or url_for("catalog.book", book_id=loan.book_id))
```

После исправления:

```python
def return_loan(loan_id: int):
    loan = services().loans.return_book(
        current_user().id,
        loan_id,
        return_date=parse_date(request.form.get("return_date"), "дата возврата", required=False),
        note=request.form.get("note"),
    )
    flash("Возврат оформлен.", "success")
    default = url_for("catalog.book", book_id=loan.book_id)
    return redirect(safe_redirect_target(request.form.get("next"), default))
```

## BUG-004. Записи-сироты после удаления книги

| Параметр | Описание |
| --- | --- |
| Категория | Ошибка интеграции (целостность данных) (Реальная) |
| Условия возникновения | Владелец удаляет книгу, по которой есть запрос читателя или отправленное напоминание |
| Ожидаемое поведение | Связанные записи удаляются вместе с книгой |
| Фактическое поведение | Запросов без книги: 1, напоминаний без выдачи: 1 |
| Причина | Каскадное удаление было настроено только для выдач; в SQLite контроль внешних ключей по умолчанию выключен |
| Способ исправления | Добавлены каскады Book.requests и Loan.reminders, а при каждом подключении к SQLite включается PRAGMA foreign_keys |
| Результат | Запросов без книги: 0, напоминаний без выдачи: 0 |
| Файлы | `src/models/book.py, src/models/loan.py, src/database.py` |
| Тесты | `test_bug004_*` |

До исправления:

```python
loans: Mapped[list["Loan"]] = relationship(
    back_populates="book", cascade="all, delete-orphan", order_by="Loan.id"
)
# запросы читателей и напоминания каскадом не удалялись
```

После исправления:

```python
loans: Mapped[list["Loan"]] = relationship(
    back_populates="book", cascade="all, delete-orphan", order_by="Loan.id"
)
requests: Mapped[list["BookRequest"]] = relationship(
    back_populates="book", cascade="all, delete-orphan"
)

# loan.py: reminders = relationship(cascade="all, delete-orphan")
# database.py: dbapi_connection.execute("PRAGMA foreign_keys = ON")
```

## BUG-005. Спецсимволы «%» и «_» в поиске работают как шаблоны

| Параметр | Описание |
| --- | --- |
| Категория | Логическая ошибка (Реальная) |
| Условия возникновения | Пользователь вводит в строку поиска символ «%» или «_» |
| Ожидаемое поведение | Поиск «%» находит только «Python на 100%», поиск «_» ничего не находит |
| Фактическое поведение | Оба запроса возвращали все книги (по 2 из 2) |
| Причина | Текст запроса подставлялся в шаблон LIKE без экранирования, и «%» и «_» трактовались как подстановочные знаки |
| Способ исправления | Добавлена функция _contains, экранирующая «\», «%» и «_» и задающая ESCAPE |
| Результат | Поиск «%» вернул 1 книгу, поиск «_» — 0 книг |
| Файлы | `src/models/repositories.py` |
| Тесты | `test_bug005_*` |

До исправления:

```python
def _lower_like(column, pattern: str):
    return func.lower(column).like(pattern)

# в search():
pattern = f"%{query.lower()}%"
stmt = stmt.where(or_(_lower_like(Book.title, pattern),
                      _lower_like(Book.author, pattern)))
```

После исправления:

```python
def _contains(column, text: str):
    escaped = text.lower().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return func.lower(column).like(f"%{escaped}%", escape="\\")
```

## BUG-006. Выдача книги пользователю из чужой библиотеки

| Параметр | Описание |
| --- | --- |
| Категория | Ошибка интеграции (права доступа) (Реальная) |
| Условия возникновения | Владелец отправляет форму выдачи с подменённым скрытым полем reader_id — идентификатором пользователя из другой библиотеки |
| Ожидаемое поведение | Отказ: «Читатель не найден в вашей библиотеке» |
| Фактическое поведение | Выдача оформлена, имя постороннего пользователя сохранено получателем и показано на страницах |
| Причина | Маршрут искал пользователя по любому идентификатору и не проверял, что он состоит в библиотеке Владельца |
| Способ исправления | Поиск получателя перенесён в сервис: _find_library_reader проверяет роль и библиотеку, иначе выбрасывает NotFoundError |
| Результат | Выдача отклонена, получатель не сохранён |
| Файлы | `src/routes/loans.py, src/services/loan_service.py` |
| Тесты | `test_bug006_*` |

До исправления:

```python
reader_id = request.form.get("reader_id", type=int)
borrower_name = request.form.get("borrower_name")
if reader_id:
    reader = services().auth.get_user(reader_id)
    borrower_name = borrower_name or reader.name
```

После исправления:

```python
def _find_library_reader(self, owner_id: int, reader_id: int | None):
    if reader_id is None:
        return None
    reader = self._users.get(reader_id)
    if reader is None or reader.is_owner() or reader.library_owner_id != owner_id:
        logger.warning(
            "Выдача отклонена: пользователь id=%s не состоит в библиотеке владельца id=%s",
            reader_id,
            owner_id,
        )
        raise NotFoundError("Читатель не найден в вашей библиотеке.")
    return reader
```

## BUG-007. Падение при одновременной регистрации с одним email

| Параметр | Описание |
| --- | --- |
| Категория | Ошибка времени выполнения (Искусственная (имитация гонки)) |
| Условия возникновения | Проверка «email уже занят» не видит запись (имитация одновременной регистрации: метод проверки подменён в тестовой среде) |
| Ожидаемое поведение | Сообщение «Пользователь с таким адресом уже существует» |
| Фактическое поведение | Код 500: IntegrityError (UNIQUE constraint failed: users.email) |
| Причина | Уникальность проверялась до записи, а отказ базы данных при записи не обрабатывался |
| Способ исправления | Перехват IntegrityError, откат транзакции и преобразование в BusinessRuleError |
| Результат | Код 302, понятное сообщение; сессия базы остаётся рабочей |
| Файлы | `src/services/auth_service.py` |
| Тесты | `test_bug007_*` |

До исправления:

```python
self._users.add(user)
self._session.commit()
return user
```

После исправления:

```python
try:
    self._users.add(user)
    self._session.commit()
except IntegrityError as error:
    # Одновременная регистрация: проверка выше не заметила email, но база его отклонила.
    self._session.rollback()
    logger.warning(
        "Регистрация отклонена базой данных: email %s уже занят", mask_email(clean_email)
    )
    raise BusinessRuleError(
        "Пользователь с таким адресом электронной почты уже существует."
    ) from error
logger.info("Зарегистрирован пользователь id=%s, роль=%s", user.id, role.value)
```

## BUG-008. Лишние SQL-запросы (N+1) на страницах выдач

| Параметр | Описание |
| --- | --- |
| Категория | Ошибка производительности (Реальная) |
| Условия возникновения | В библиотеке 300 открытых выдач; открываются страницы «На руках» и «История» |
| Ожидаемое поведение | Число запросов к БД не зависит от числа выдач |
| Фактическое поведение | 602 SQL-запроса, время ответа 111 мс (по два дополнительных запроса на каждую строку) |
| Причина | Книга и получатель каждой выдачи загружались отдельным запросом при обращении из шаблона (ленивая загрузка) |
| Способ исправления | Для списков выдач и запросов добавлена жадная загрузка связанных объектов (joinedload) |
| Результат | 2 SQL-запроса, время 30 мс; число запросов не растёт с числом выдач |
| Файлы | `src/models/repositories.py` |
| Тесты | `test_bug008_*` |

До исправления:

```python
def list_open(self, owner_id: int) -> list[Loan]:
    stmt = (
        select(Loan)
        .join(Book, Loan.book_id == Book.id)
        .where(Book.owner_id == owner_id, Loan.return_date.is_(None))
        .order_by(Loan.due_date, Loan.id)
    )
    return list(self._session.scalars(stmt))
```

После исправления:

```python
def list_open(self, owner_id: int) -> list[Loan]:
    stmt = (
        select(Loan)
        .join(Book, Loan.book_id == Book.id)
        .where(Book.owner_id == owner_id, Loan.return_date.is_(None))
        .options(*_LOAN_LOAD)
        .order_by(Loan.due_date, Loan.id)
    )
    return list(self._session.scalars(stmt))
```

## BUG-009. Нет постоянного журнала событий

| Параметр | Описание |
| --- | --- |
| Категория | Ошибка эксплуатации (отсутствие логирования) (Реальная) |
| Условия возникновения | Приложение запущено и выполняет операции; администратор ищет причину сбоя |
| Ожидаемое поведение | События и ошибки записываются в файл application.log |
| Фактическое поведение | Файл журнала не создаётся; ошибки видны только в консоли |
| Причина | Единый механизм логирования не был реализован |
| Способ исправления | Реализован модуль logging_config (файл с ротацией, уровни, скрытие секретов), добавлены записи во все сервисы и обработчики ошибок |
| Результат | Файл создаётся, в нём события пяти уровней |
| Файлы | `src/utils/logging_config.py и др.` |
| Тесты | `tests/test_logging.py` |

До исправления:

```python
# логирования нет: сообщения только print() и вывод Flask в консоль
```

После исправления:

```python
def setup_logging(
    log_dir: Path | None = None, level: str | None = None, console: bool = True
) -> Path:
    folder = Path(log_dir or settings.LOG_DIR)
    folder.mkdir(parents=True, exist_ok=True)
    log_path = folder / settings.LOG_FILE

    logger = logging.getLogger("src")
    logger.setLevel(_parse_level(level or settings.LOG_LEVEL))
    logger.propagate = False
    for handler in list(logger.handlers):
        handler.close()
        logger.removeHandler(handler)

    formatter = logging.Formatter(LOG_FORMAT, DATE_FORMAT)
    handlers: list[logging.Handler] = [
        RotatingFileHandler(
            log_path,
            maxBytes=settings.LOG_MAX_BYTES,
            backupCount=settings.LOG_BACKUP_COUNT,
    ...
```

## BUG-010. Записи запуска и CRITICAL не попадают в журнал при запуске python -m src.main

| Параметр | Описание |
| --- | --- |
| Категория | Ошибка интеграции (логирование) (Реальная (найдена при повторной проверке)) |
| Условия возникновения | Приложение запущено командой python -m src.main; база данных недоступна или приложение просто стартует |
| Ожидаемое поведение | В application.log есть записи «Приложение запущено» и CRITICAL «База данных недоступна» |
| Фактическое поведение | Этих записей в файле нет (в журнале пять уровней, но нет CRITICAL), сообщение видно лишь в консоли без даты |
| Причина | При запуске через -m имя модуля равно __main__, поэтому logging.getLogger(__name__) создавал логгер вне настроенной иерархии «src»; модульные тесты импортировали src.main и ошибку не заметили |
| Способ исправления | В точке входа задано явное имя логгера «src.main»; добавлен тест, запускающий приложение настоящей командой |
| Результат | Записи запуска, остановки и CRITICAL попадают в файл |
| Файлы | `src/main.py` |
| Тесты | `test_bug010_module_run_writes_startup_and_critical_to_file` |

До исправления:

```python
logger = logging.getLogger(__name__)   # при "python -m src.main" имя: __main__
```

После исправления:

```python
# Имя задано явно: при «python -m src.main» значение __name__ равно «__main__»
logger = logging.getLogger("src.main")
```

## Потенциальные проблемы (не исправлены)

| ID | Проблема | Последствие | План |
| --- | --- | --- | --- |
| P-01 | Нет ограничения числа неудачных попыток входа | Возможен подбор пароля | Счётчик попыток и временная блокировка (следующий этап) |
| P-02 | Напоминания отправляются только в точные дни (за 1 день до срока и в первый день просрочки) | Если задача --send-reminders не запускалась в этот день, письмо пропускается | Хранить дату последней проверки и догонять пропущенные дни |
| P-03 | Не реализовано резервное копирование базы данных (NFR-07) | При потере файла library.db данные теряются | Ежедневная копия файла и проверка восстановления |
| P-04 | Cookie сессии не помечена как Secure, HTTPS не настроен (NFR-05) | Перехват сессии при работе по HTTP в сети | Включить HTTPS и SESSION_COOKIE_SECURE при развёртывании |
