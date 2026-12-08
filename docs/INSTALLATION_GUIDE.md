# Инструкция по установке и запуску — ДомБиблиотека v1.0.0

Дата: 08.12.2026 · Версия продукта: `1.0.0` (релиз `v1.0.0`)
Инструкция проверена 08.12.2026 в чистой среде: отдельный клон репозитория,
новое виртуальное окружение, пустая база данных.

## 1. Системные требования

| Компонент | Минимальная версия | Проверенная версия |
| --- | --- | --- |
| Операционная система | Windows 10/11, Linux, macOS | Windows 11 Pro |
| Python | 3.11 | 3.12.10 |
| pip | 23+ | 25.x |
| Браузер | Edge/Chrome/Firefox | Edge (Playwright) |
| Свободное место | 200 МБ | — |

## 2. Необходимые программные компоненты

Зависимости перечислены в `requirements.txt`:

- Flask ≥ 3.0 (проверено 3.1.3) — веб-сервер и маршруты;
- SQLAlchemy ≥ 2.0 (проверено 2.1.9) — ORM;
- pytest ≥ 8.0 (проверено 9.2.0) — тесты;
- pytest-cov ≥ 5.0 (проверено 7.1.0) — покрытие;
- ruff ≥ 0.5 (проверено 0.17.6) — статический анализ.

SQLite входит в стандартную библиотеку Python, отдельно не устанавливается.
Дополнительно для измерений Дня 12 использовался `radon` 6.0.1 — для запуска
приложения он не нужен.

## 3. Получение исходного кода

```bash
git clone https://github.com/scrfce/home-library-tracker.git
cd home-library-tracker
git checkout v1.0.0
```

Если нужен актуальный код после релиза: `git checkout main && git pull`.

## 4. Создание виртуального окружения и установка зависимостей

```bash
# Windows (PowerShell)
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt

# Linux / macOS
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

Проверка установки:

```powershell
.\.venv\Scripts\python.exe -m src.main --version
# ДомБиблиотека 1.0.0
```

## 5. Настройка конфигурации

Приложение читает переменные окружения через `config/settings.py`.
Файл `config/.env.example` — только шаблон: он **не загружается автоматически**,
поэтому значения нужно экспортировать вручную.

**Windows (PowerShell):**

```powershell
$env:HOMELIBRARY_DATABASE_URL = "sqlite:///library.db"
$env:HOMELIBRARY_SECRET_KEY = "длинная-случайная-строка-не-менее-32-символов"
$env:HOMELIBRARY_HOST = "127.0.0.1"
$env:HOMELIBRARY_PORT = "5000"
$env:HOMELIBRARY_LOG_LEVEL = "INFO"
```

**Linux / macOS (bash):**

```bash
export HOMELIBRARY_DATABASE_URL="sqlite:///library.db"
export HOMELIBRARY_SECRET_KEY="длинная-случайная-строка-не-менее-32-символов"
export HOMELIBRARY_HOST="127.0.0.1"
export HOMELIBRARY_PORT="5000"
export HOMELIBRARY_LOG_LEVEL="INFO"
```

Не используйте значение по умолчанию `dev-only-secret-change-me` в рабочей среде.
Секретный ключ и файл базы данных не должны попадать в Git (см. `.gitignore`).

Необязательные переменные:

| Переменная | Назначение | Значение по умолчанию |
| --- | --- | --- |
| `HOMELIBRARY_MAIL_BACKEND` | `console` или `smtp` | `console` |
| `HOMELIBRARY_SMTP_HOST` / `HOMELIBRARY_SMTP_PORT` | SMTP-сервер | `localhost:587` |
| `HOMELIBRARY_SMTP_USER` / `HOMELIBRARY_SMTP_PASSWORD` | учётные данные SMTP | пусто |
| `HOMELIBRARY_MAIL_FROM` | адрес отправителя | `homelibrary@example.com` |
| `HOMELIBRARY_LOG_DIR` | каталог журнала | `logs/` в корне проекта |

## 6. Настройка базы данных

База SQLite создаётся автоматически при первом запуске: таблицы и связи объявлены
в `src/models/` и создаются функцией `create_session_factory()` в `src/database.py`.
Действия пользователя:

1. Убедиться, что каталог проекта доступен для записи.
2. Не создавать `library.db` вручную — приложение сделает это само.
3. Для тестового запуска можно указать отдельный файл, например
   `HOMELIBRARY_DATABASE_URL=sqlite:///test.db`, чтобы не трогать рабочую базу.
4. Резервная копия — обычное копирование файла `library.db` при остановленном приложении.

## 7. Запуск приложения

```powershell
.\.venv\Scripts\python.exe -m src.main
```

Откройте `http://127.0.0.1:5000`. Дополнительные режимы:

```powershell
.\.venv\Scripts\python.exe -m src.main --port 5055   # другой порт
.\.venv\Scripts\python.exe -m src.main --send-reminders  # напоминания (для cron)
.\.venv\Scripts\python.exe -m src.main --version       # версия
```

## 8. Проверка успешности установки

1. `GET http://127.0.0.1:5000/health` → `{"status":"ok"}`.
2. Открыть `/login` — форма входа отображается без ошибок.
3. Зарегистрировать Владельца и добавить книгу.
4. Запустить тесты:

```powershell
.\.venv\Scripts\python.exe -m pytest -q --disable-warnings
.\.venv\Scripts\python.exe -m ruff check src tests scripts
```

Ожидаемый результат: `296 passed`, Ruff — 0 замечаний.

## 9. Обновление приложения

```bash
git checkout main
git pull origin main
git checkout v1.0.0        # или остаться на main для актуальной версии
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pytest -q --disable-warnings
```

Перед обновлением скопируйте `library.db` и `.env` (если создавали) в безопасное место.
Файл базы данных не перезаписывается кодом репозитория.

## 10. Удаление приложения

1. Остановить процесс приложения (Ctrl+C в терминале, где оно запущено).
2. Удалить каталог проекта (`rm -rf home-library-tracker` или через Проводник).
3. При необходимости удалить отдельно созданную базу `library.db` и каталог `logs/`.
4. Виртуальное окружение `.venv` удаляется вместе с каталогом проекта; глобальные
   пакеты не устанавливались, дополнительных действий не требуется.
