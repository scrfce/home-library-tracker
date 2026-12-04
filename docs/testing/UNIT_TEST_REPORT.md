# Отчёт по автоматическим модульным тестам «ДомБиблиотека» (День 10)

Дата: 03.12.2026 · Исполнитель: Шабалин М.Н., группа ИСП431

## 1. Выбор инструмента

Проект написан на Python (Flask + SQLAlchemy), поэтому непосредственное использование Vitest невозможно
без переписывания проекта на JavaScript, что заданием запрещено. В качестве
аналога выбран **pytest** — основной инструмент модульного тестирования в Python.

Обоснование выбора:

| Критерий | Vitest (эталон задания) | Аналог в проекте |
| --- | --- | --- |
| Описание тестов | `describe()` / `it()` | `pytest.mark.parametrize` и функции `test_*` |
| Проверки | `expect()` + матчеры | `assert` + `pytest.raises(..., match=...)` |
| Группировка | `describe()` | имя файла и префикс `UT-xx` в названии теста |
| Запуск | `vitest run` | `python -m pytest -q` |
| Покрытие | `@vitest/coverage-v8` | `pytest-cov` (coverage.py) |
| CI | `npm run test:run` | `python -m pytest` в GitHub Actions |

Пакеты зафиксированы в `requirements.txt`: `pytest>=8.0`, `pytest-cov>=5.0`.

## 2. Функции, выбранные для автоматизации

| ID | Функция | Назначение | Причина автоматизации |
| --- | --- | --- | --- |
| UT-01 | `validate_email` | Проверка email и приведение к нижнему регистру | Критически важная функция регистрации, много граничных случаев |
| UT-02 | `validate_password` | Проверка длины и наличия пароля | Требует точных границ 8/128 символов |
| UT-03 | `validate_year` | Проверка года издания | Диапазон 1000…текущий+1, частые ошибки ввода |
| UT-04 | `parse_int` | Преобразование строки в целое | Нестандартные цифры, минус, дроби |
| UT-05 | `parse_date` | Преобразование даты из формы | Формат ГГГГ-ММ-ДД, некалендарные даты |
| UT-06 | `validate_tags` | Проверка и дедупликация тегов | до 10 тегов, регистронезависимые повторы |
| UT-07 | `validate_isbn` | Проверка ISBN | 10/13 цифр, дефисы, нечисловые значения |
| UT-08 | `validate_loan_dates` | Проверка сроков выдачи | Зависимость от даты выдачи, лимит 90 дней |
| UT-09 | `safe_redirect_target` | Защита от открытых перенаправлений | Вопросы безопасности (open redirect) |
| UT-10 | `hash_password` / `verify_password` | PBKDF2-хэширование и проверка пароля | Критично для аутентификации |
| UT-11 | `reader_required` | Ограничение читательских маршрутов | Проверка прав доступа (NFR-04) |

## 3. Тестовая среда

- ОС Windows 11 Pro, Python 3.12.10, виртуальное окружение `.venv`.
- pytest 9.2.0, pytest-cov 7.1.0, coverage 7.17.5.
- Каталог тестов: `tests/`; новый файл — `tests/test_unit_automation.py`.
- CI: Ubuntu-latest, Python 3.12, `.github/workflows/tests.yml`.

## 4. Процесс настройки

```powershell
pip install -r requirements.txt          # pytest и pytest-cov уже в списке
python -m pytest tests/test_unit_automation.py -q
python -m pytest -q --cov=src.utils.validation --cov=src.utils.security \
  --cov=src.routes.helpers --cov-branch --cov-report=term-missing
```

Отдельного `vitest.config.js` не требуется: конфигурация coverage задаётся
флагами команды, а для CI — параметрами шага в workflow.

## 5. Разработанные тесты

Всего в новом файле **58 тестовых случаев** (включая параметризованные),
покрывающих 11 функций/методов. Для каждой функции есть позитивные, негативные
и граничные проверки. Пример:

```python
@pytest.mark.parametrize("value", ["20261204", "2026-W01-1", "не дата"])
def test_ut05_parse_date_rejects_wrong_format(value):
    with pytest.raises(ValidationError, match="формате ГГГГ-ММ-ДД"):
        parse_date(value, "дата")
```

## 6. Результаты выполнения

| ID | Проверяемая функция | Ожидаемый результат | Фактический результат | Статус |
| --- | --- | --- | --- | --- |
| UT-01 | `validate_email` | Корректные адреса приняты, некорректные отклонены | Совпало | Passed |
| UT-02 | `validate_password` | 8–128 символов, пустой и длинный отклонены | Совпало | Passed |
| UT-03 | `validate_year` | 1000…2027 приняты, 999/3000/текст отклонены | Совпало | Passed |
| UT-04 | `parse_int` | Цифры ASCII приняты, `-5`, `²`, `١٩٦٧` отклонены | Совпало | Passed |
| UT-05 | `parse_date` | ISO принят, компактный/недельный/несуществующий отклонён | Совпало | Passed |
| UT-06 | `validate_tags` | Повторы удалены, >10 и несписок отклонены | Совпало | Passed |
| UT-07 | `validate_isbn` | 10/13 цифр приняты, мусор отклонён | Совпало | Passed |
| UT-08 | `validate_loan_dates` | Корректный срок принят, ранний и >90 дней отклонены | Совпало | Passed |
| UT-09 | `safe_redirect_target` | Локальные пути приняты, внешние отклонены | Совпало | Passed |
| UT-10 | `hash_password` / `verify_password` | Пароль не хранится открыто, проверка верная/неверная | Совпало | Passed |
| UT-11 | `reader_required` | Владелец получает 403 на `/my-books` | Совпало | Passed |

Итог: новые тесты — 58 passed; весь набор проекта — **294 passed, 0 failed**
(до Дня 10 было 236). Протокол: [unit-tests-day10.txt](unit-tests-day10.txt).
Неуспешных проверок после исправления тестов не осталось.

## 7. Скриншоты

- [Структура тестов](../testing/screenshots/day10_tests_tree.png)
- [Исходный код тестируемых функций](../testing/screenshots/day10_source.png)
- [Автоматические тесты](../testing/screenshots/day10_tests_code.png)
- [Успешный запуск тестов](../testing/screenshots/day10_tests_passed.png)
- [Отчёт о покрытии](../testing/screenshots/day10_coverage.png)
- [CI: успех](../testing/screenshots/day10_ci_success.png) — [run #2](https://github.com/scrfce/home-library-tracker/actions/runs/47262686136)
- [CI: намеренная ошибка](../testing/screenshots/day10_ci_failure.png) — [run #4](https://github.com/scrfce/home-library-tracker/actions/runs/47263069751)
- После восстановления теста повторный запуск также завершился успешно; намеренно сломанных тестов в проекте нет.
