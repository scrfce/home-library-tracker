# Отчёт о покрытии кода тестами «ДомБиблиотека» (День 10)

Дата: 03.12.2026 · Инструмент: pytest-cov 7.1.0 (coverage.py 7.17.5) с включённым
анализом ветвей (`--cov-branch`).

## 1. Команда запуска

```powershell
python -m pytest -q --disable-warnings \
  --cov=src.utils.validation \
  --cov=src.utils.security \
  --cov=src.routes.helpers \
  --cov-branch --cov-report=term-missing \
  --cov-report=html:docs/testing/coverage-html
python -m coverage json -o docs/testing/coverage-day10.json
```

## 2. Показатели покрытия выбранных модулей

| Метрика | Покрыто | Всего | Процент | Целевой ориентир |
| --- | --- | --- | --- | --- |
| Statements | 195 | 195 | **100 %** | ≥ 60 % |
| Branches | 82 | 82 | **100 %** | ≥ 60 % |
| Functions | 27 | 27 | **100 %** | ≥ 60 % |
| Lines | 195 | 195 | **100 %** | ≥ 60 % |

| Модуль | Инструкций | Ветвей | Покрытие |
| --- | --- | --- | --- |
| `src/utils/validation.py` | 103 | 62 | 100 % |
| `src/utils/security.py` | 19 | 2 | 100 % |
| `src/routes/helpers.py` | 73 | 18 | 100 % |
| **ИТОГО** | **195** | **82** | **100 %** |

## 3. Какие функции покрыты

- `validation.py`: `require_text`, `validate_email`, `validate_password`,
  `validate_year`, `validate_isbn`, `validate_loan_dates`, `parse_date`,
  `validate_tags`, `_bad_int`, `parse_int` (все 11 функций).
- `security.py`: `hash_password`, `verify_password`.
- `helpers.py`: `services`, `current_user`, `library_owner_id`, `login_required`,
  `owner_required`, `reader_required`, `safe_redirect_target`, `csrf_token`,
  `check_csrf` (все 13 функций/обёрток).

## 4. Анализ непокрытых участков

На первом прогоне остались непроверёнными 4 строки:
- `validation.py:116` — случай, когда в `parse_date` уже передан объект `date`;
- `validation.py:128–129` — обработка `ValueError` для корректно отформатированной,
  но несуществующей даты (`2026-13-45`);
- `helpers.py:89` — отказ `reader_required` для Владельца.

Добавлены три теста (`test_ut05_parse_date_accepts_date_object`,
`test_ut05_parse_date_rejects_impossible_calendar_date`,
`test_ut11_owner_cannot_open_reader_only_page`), после чего покрытие стало 100 %.
Непокрытых ветвей и функций не осталось.

## 5. Покрытие кода vs покрытие требований

Покрытие требований (День 8) показывает, *какие функциональные требования*
проверены тест-кейсами (FR-01…FR-18, 100 %). Покрытие кода (этот отчёт) показывает,
*какие строки и ветви исходного кода* выполнены тестами. Это разные метрики:
можно покрыть 100 % строк, но не проверить требование целиком, и наоборот.
Поэтому в проекте используются обе оценки.

## 6. Выводы

Цель — не менее 60 % покрытия для выбранных модулей — достигнута с запасом:
100 % по всем четырём метрикам. Дальнейшее расширение покрытия целесообразно
на остальные модули (`services/catalog_service.py`, `services/loan_service.py`,
`routes/catalog.py`), которые пока покрываются интеграционными тестами.

Доказательства: [unit-tests-day10.txt](unit-tests-day10.txt),
[coverage-day10.json](coverage-day10.json),
[скриншот отчёта](screenshots/day10_coverage.png).
