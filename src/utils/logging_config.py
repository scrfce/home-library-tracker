"""Единый механизм логирования приложения.

Все модули получают логгер через ``logging.getLogger(__name__)``; их имена
начинаются с ``src.``, поэтому достаточно настроить один родительский логгер ``src``.
Записи выводятся в консоль и в файл ``logs/application.log`` (с ротацией).
Пароли, токены и хэши в журнал не попадают: их скрывает ``SensitiveDataFilter``.
"""

import logging
import re
import sys
from logging.handlers import RotatingFileHandler
from pathlib import Path

from config import settings

LOG_FORMAT = "%(asctime)s %(levelname)s %(name)s %(message)s"
DATE_FORMAT = "%Y-%m-%d %H:%M:%S"
MASK = "[скрыто]"

# «password=...», «token: ...», «csrf_token=...» и т. п.
_SECRET_PAIR = re.compile(
    r"(?i)\b(password|passwd|pwd|token|csrf_token|secret|secret_key|password_hash|authorization)"
    r"\b(\s*[=:]\s*)(\S+)"
)
# Хэш пароля в формате pbkdf2_sha256$итерации$соль$хэш.
_PASSWORD_HASH = re.compile(r"pbkdf2_sha256\$\d+\$[0-9a-f]+\$[0-9a-f]+")


def mask_secrets(text: str) -> str:
    """Заменяет пароли, токены и хэши в тексте на ``[скрыто]``."""
    text = _PASSWORD_HASH.sub(MASK, text)
    return _SECRET_PAIR.sub(lambda match: f"{match.group(1)}{match.group(2)}{MASK}", text)


def mask_email(email: str | None) -> str:
    """Скрывает часть адреса: ``maria@example.com`` -> ``m***@example.com``."""
    if not email or "@" not in email:
        return MASK
    name, _, domain = str(email).partition("@")
    return f"{name[:1]}***@{domain}"


class SensitiveDataFilter(logging.Filter):
    """Скрывает конфиденциальные данные в тексте записи и в её аргументах."""

    def filter(self, record: logging.LogRecord) -> bool:
        record.msg = mask_secrets(record.getMessage())
        record.args = ()
        return True


def setup_logging(
    log_dir: Path | None = None, level: str | None = None, console: bool = True
) -> Path:
    """Настраивает журнал приложения и возвращает путь к файлу журнала.

    Повторный вызов заменяет обработчики, поэтому записи не дублируются.

    Args:
        log_dir: Каталог журнала; по умолчанию ``settings.LOG_DIR``.
        level: Уровень (DEBUG, INFO, WARNING, ERROR, CRITICAL); по умолчанию из настроек.
        console: Дополнительно выводить записи в консоль.
    """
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
            encoding="utf-8",
        )
    ]
    if console:
        handlers.append(logging.StreamHandler(sys.stdout))
    for handler in handlers:
        handler.setFormatter(formatter)
        handler.addFilter(SensitiveDataFilter())
        logger.addHandler(handler)
    return log_path


def shutdown_logging() -> None:
    """Закрывает обработчики журнала (вызывается при завершении приложения)."""
    logger = logging.getLogger("src")
    for handler in list(logger.handlers):
        handler.flush()
        handler.close()
        logger.removeHandler(handler)
    logger.propagate = True
    logger.setLevel(logging.NOTSET)


def _parse_level(name: str) -> int:
    """Преобразует название уровня в число; неизвестное название даёт INFO."""
    value = logging.getLevelName(str(name).upper())
    return value if isinstance(value, int) else logging.INFO
