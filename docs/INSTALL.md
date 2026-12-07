# Установка и локальный запуск «ДомБиблиотека» v1.0.0

## 1. Требования

- Python 3.12 (рекомендуется); Windows, Linux или macOS.
- Git для получения исходного кода.
- Браузер (Edge, Chrome или Firefox).

## 2. Установка

```bash
git clone https://github.com/scrfce/home-library-tracker.git
cd home-library-tracker
python -m venv .venv
# Windows:
.venv\Scripts\activate
# Linux/macOS:
source .venv/bin/activate
pip install -r requirements.txt
```

## 3. Конфигурация

Скопируйте `config/.env.example` в `.env` и задайте собственный
`HOMELIBRARY_SECRET_KEY`. Переменные окружения можно передать напрямую:

```bash
set HOMELIBRARY_DATABASE_URL=sqlite:///library.db
set HOMELIBRARY_SECRET_KEY=длинная-случайная-строка
```

Файл `.env` и база данных `*.db` не попадают в Git (см. `.gitignore`).

## 4. Запуск

```bash
python -m src.main
```

Откройте `http://127.0.0.1:5000`. Проверка работоспособности:
`http://127.0.0.1:5000/health` → `{"status":"ok"}`.

Дополнительные режимы:

```bash
python -m src.main --version          # показать версию 1.0.0
python -m src.main --send-reminders   # ежедневная проверка сроков возврата
```

## 5. Первые шаги

1. Зарегистрировать первого пользователя — он станет Владельцем.
2. Добавить книги через кнопку «Добавить книгу».
3. Создать приглашение Читателя в разделе «Приглашения».
4. Выдать книгу из карточки, указав срок возврата.

## 6. Тесты

```bash
python -m pytest -q --disable-warnings
python -m ruff check src tests scripts
```

## 7. Почему не GitHub Pages

Проект — серверное приложение Flask с базой данных SQLite, сессиями и
PBKDF2-хэшированием. GitHub Pages обслуживает только статические файлы и не
поддерживает Python, базу данных и серверную логику. Поэтому публикация
выполняется локально по инструкции выше; для онлайн-развёртывания потребуется
хостинг с поддержкой Python (например, Render или Fly.io) и внешняя БД.
