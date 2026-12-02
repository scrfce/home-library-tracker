"""Единая система логирования приложения «ДомБиблиотека».

Все модули пишут события через дочерние логгеры ``homelibrary.*``.
Настройка выполняется один раз при запуске приложения: журнал пишется
в файл ``application.log`` (с ротацией) и содержит время, уровень и описание.

Пароли, токены и другие секреты в журнал не попадают: перед записью
сообщение проходит через маску ``***``, а адреса электронной почты
сокращаются до вида ``m***@example.com``.
"""

from __future__ import annotations

import logging
import re
from logging.handlers import RotatingFileHandler
from pathlib import Path

from config import settings

LOGGER_NAME = "homelibrary"

# Ключи, значения которых нельзя писать в журнал открытым текстом.
_SECRET_RE = re.compile(
    r"(?i)\b(password|passwd|pwd|secret|token|access_token|refresh_token|"
    r"csrf_token|api[_-]?key)\b(\s*[=:]\s*)(\"[^\"]*\"|'[^']*'|[^\s,;]+)"
)
_SECRET_REPLACEMENT = r"\1\2***"

_configured_path: Path | None = None

# Пока логирование не настроено, сообщения не должны попадать в stderr
# (например, при создании приложения в тестах).
logging.getLogger(LOGGER_NAME).addHandler(logging.NullHandler())


def mask_secrets(text: str) -> str:
    """Заменяет значения паролей и токенов в строке на ``***``."""
    return _SECRET_RE.sub(_SECRET_REPLACEMENT, text)


def mask_email(email: str | None) -> str:
    """Сокращает адрес электронной почты, оставляя домен для диагностики."""
    if not email or "@" not in email:
        return "***"
    local, domain = email.split("@", 1)
    return f"{local[:1]}***@{domain}"


class MaskingFormatter(logging.Formatter):
    """Форматтер, который вырезает секреты из готовой строки журнала."""

    def format(self, record: logging.LogRecord) -> str:
        return mask_secrets(super().format(record))


def configure_logging(
    log_file: str | Path | None = None,
    level: str | int | None = None,
    *,
    force: bool = False,
    console: bool = False,
) -> Path:
    """Настраивает единый журнал приложения.

    Args:
        log_file: Путь к файлу журнала; по умолчанию ``settings.LOG_FILE``.
        level: Уровень логирования; по умолчанию ``settings.LOG_LEVEL``.
        force: Пересоздать обработчики (используется в тестах).
        console: Дополнительно выводить записи в консоль.

    Returns:
        Путь к файлу журнала.
    """
    global _configured_path

    path = Path(log_file or settings.LOG_FILE)
    if _configured_path == path and not force:
        return path

    logger = logging.getLogger(LOGGER_NAME)
    for handler in list(logger.handlers):
        if getattr(handler, "_homelibrary_handler", False):
            logger.removeHandler(handler)
            handler.close()

    if isinstance(level, str):
        level_value = logging.getLevelNamesMapping().get(level.upper(), logging.INFO)
    else:
        level_value = level if level is not None else logging.INFO
    if level is None:
        level_value = logging.getLevelNamesMapping().get(settings.LOG_LEVEL, logging.INFO)

    logger.setLevel(level_value)
    logger.propagate = False

    path.parent.mkdir(parents=True, exist_ok=True)
    file_handler = RotatingFileHandler(
        path,
        maxBytes=settings.LOG_MAX_BYTES,
        backupCount=settings.LOG_BACKUP_COUNT,
        encoding="utf-8",
    )
    file_handler._homelibrary_handler = True  # type: ignore[attr-defined]
    file_handler.setFormatter(
        MaskingFormatter("%(asctime)s %(levelname)s %(message)s", datefmt="%Y-%m-%d %H:%M:%S")
    )
    logger.addHandler(file_handler)

    if console:
        console_handler = logging.StreamHandler()
        console_handler._homelibrary_handler = True  # type: ignore[attr-defined]
        console_handler.setFormatter(
            MaskingFormatter("%(asctime)s %(levelname)s %(message)s", datefmt="%H:%M:%S")
        )
        logger.addHandler(console_handler)

    _configured_path = path
    return path


def get_logger(name: str | None = None) -> logging.Logger:
    """Возвращает логгер модуля внутри общего пространства ``homelibrary``."""
    return logging.getLogger(f"{LOGGER_NAME}.{name}" if name else LOGGER_NAME)
