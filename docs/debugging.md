# Отладка приложения

## Инструменты

| Инструмент | Для чего |
| --- | --- |
| VS Code + расширение Python | точки останова, шаги, переменные, стек вызовов, Watch |
| pdb (`python -m pdb`) | отладка из консоли без IDE |
| Режим отладки Flask (`python -m src.main --debug`) | страница с трассировкой и интерактивной консолью, автоперезапуск |
| Chrome DevTools (F12) | вкладки Elements, Console, Network, Application, Sources; режим устройства для проверки адаптивности |
| `python -m scripts.reproduce_bugs` | воспроизведение найденных ошибок |
| `python -m scripts.debug_session` | автоматический сеанс pdb с четырьмя точками останова |

## VS Code: настройка

1. Установите VS Code (`winget install Microsoft.VisualStudioCode`) и расширение **Python**.
2. Откройте папку проекта, выберите интерпретатор из `.venv` (Ctrl+Shift+P → Python: Select Interpreter).
3. Создайте файл `.vscode/launch.json`:

```json
{
  "version": "0.2.0",
  "configurations": [
    {
      "name": "ДомБиблиотека (python -m src.main)",
      "type": "debugpy",
      "request": "launch",
      "module": "src.main",
      "args": ["--port", "5000"],
      "justMyCode": true
    },
    {
      "name": "Демо для отладчика",
      "type": "debugpy",
      "request": "launch",
      "module": "scripts.debug_demo"
    }
  ]
}
```

## Три точки останова для практики

Запустите конфигурацию «ДомБиблиотека» (F5), а затем выполните действие в браузере.

| № | Файл и строка | Когда срабатывает | Что смотреть |
| --- | --- | --- | --- |
| 1 | `src/routes/loans.py`, строка вызова `services().loans.issue_book(` | выдача книги в карточке | Variables: `book_id`, `request.form` |
| 2 | `src/services/loan_service.py`, строка `if not book.is_available():` | та же выдача | `book.status`, `due_date`; Step Into (F11) в `is_available()` |
| 3 | `src/services/request_service.py`, строка `open_requests = ...` | закрытие запросов при выдаче | Call Stack: маршрут → LoanService → RequestService |
| 4 | `src/app.py`, строка `check_csrf()` в `open_session` | любой запрос | `request.method`, `session` |

Клавиши: F5 — продолжить, F10 — Step Over, F11 — Step Into, Shift+F11 — Step Out, правый щелчок по строке → Add Watch.

## pdb: основные команды

| Команда | Действие |
| --- | --- |
| `break файл:строка` | поставить точку останова |
| `continue` (`c`) | продолжить до следующей точки |
| `next` (`n`) | шаг без захода в вызываемые функции (Step Over) |
| `step` (`s`) | шаг с заходом внутрь (Step Into) |
| `return` (`r`) | выполнить до выхода из функции (Step Out) |
| `p выражение` | показать значение |
| `where` (`w`) | стек вызовов |
| `up` / `down` | перейти в вызывающий / вызываемый кадр |

Пример готового сеанса: `docs/debug-session.txt`.

## Chrome DevTools

1. Откройте страницу «Новая книга», нажмите F12.
2. **Network** → отправьте форму → найдите запрос `new` (POST, 302): во вкладках Headers и Payload видны `csrf_token` и заголовок `Location`.
3. **Application → Cookies**: cookie `session` с флагом HttpOnly.
4. **Elements**: найдите `<input type="hidden" name="csrf_token">`.
5. **Console**: убедитесь, что нет красных ошибок.
6. **Device toolbar** (Ctrl+Shift+M): ширина 360 px — проверка адаптивности (NFR-08).
7. **Sources → Event Listener Breakpoints → Control → submit**: нажмите «Удалить» в карточке книги, выполнение остановится на отправке формы; смотрите Call Stack и Scope.
