"""Настройки приложения.

Значения по умолчанию подходят для разработки. В рабочей среде их
переопределяют переменными окружения (см. config/.env.example).
"""

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

# Версия приложения (семантическое версионирование, День 13).
VERSION = "1.0.0"

# База данных (NFR-12: SQLite).
DATABASE_URL = os.getenv("HOMELIBRARY_DATABASE_URL", f"sqlite:///{BASE_DIR / 'library.db'}")

# Пароли (FR-01, NFR-03).
MIN_PASSWORD_LENGTH = 8
MAX_PASSWORD_LENGTH = 128
PASSWORD_HASH_ITERATIONS = 200_000

# Ограничения на текстовые поля.
MAX_NAME_LENGTH = 100
MAX_EMAIL_LENGTH = 254
MAX_TEXT_LENGTH = 200
MAX_NOTE_LENGTH = 500

# Правила выдачи книг (FR-10).
MAX_LOAN_DAYS = 90
DEFAULT_LOAN_DAYS = 14  # срок по умолчанию в форме выдачи

# Приглашения читателей (FR-03).
INVITATION_DAYS = 7

# Категории и теги (FR-14).
MAX_TAGS_PER_BOOK = 10

# Веб-приложение (NFR-05: сессия завершается через 30 минут бездействия).
SECRET_KEY = os.getenv("HOMELIBRARY_SECRET_KEY", "dev-only-secret-change-me")
SESSION_LIFETIME_MINUTES = 30
HOST = os.getenv("HOMELIBRARY_HOST", "127.0.0.1")
PORT = int(os.getenv("HOMELIBRARY_PORT", "5000"))

# Напоминания (FR-15): «console» печатает письма в консоль, «smtp» отправляет через сервер.
MAIL_BACKEND = os.getenv("HOMELIBRARY_MAIL_BACKEND", "console")
SMTP_HOST = os.getenv("HOMELIBRARY_SMTP_HOST", "localhost")
SMTP_PORT = int(os.getenv("HOMELIBRARY_SMTP_PORT", "587"))
SMTP_USER = os.getenv("HOMELIBRARY_SMTP_USER", "")
SMTP_PASSWORD = os.getenv("HOMELIBRARY_SMTP_PASSWORD", "")
MAIL_FROM = os.getenv("HOMELIBRARY_MAIL_FROM", "homelibrary@example.com")

# Журнал событий (День 6): файл application.log с ротацией, чтобы он не рос бесконечно.
LOG_DIR = Path(os.getenv("HOMELIBRARY_LOG_DIR", str(BASE_DIR / "logs")))
LOG_FILE = "application.log"
LOG_LEVEL = os.getenv("HOMELIBRARY_LOG_LEVEL", "INFO")
LOG_MAX_BYTES = 1_000_000
LOG_BACKUP_COUNT = 3
