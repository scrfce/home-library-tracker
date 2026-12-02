"""Проверка единой системы логирования (День 6)."""

import re
import time

from src.utils.logging import configure_logging, get_logger, mask_email, mask_secrets
from tests.helpers import add_book, register_and_login, submit


def read_log(path) -> str:
    time.sleep(0.01)  # дать обработчику дописать буфер (на всякий случай)
    return path.read_text(encoding="utf-8")


def test_log_file_has_timestamp_level_and_message(tmp_path):
    path = tmp_path / "application.log"
    configure_logging(path, level="DEBUG", force=True)
    get_logger("tests").info("Тестовое событие")
    content = read_log(path)
    assert re.search(r"\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2} INFO Тестовое событие", content)


def test_all_levels_are_written(tmp_path):
    path = tmp_path / "application.log"
    configure_logging(path, level="DEBUG", force=True)
    logger = get_logger("tests.levels")
    logger.debug("Отладка")
    logger.info("Информация")
    logger.warning("Предупреждение")
    logger.error("Ошибка")
    logger.critical("Критическая ошибка")
    content = read_log(path)
    for level in ("DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"):
        assert f" {level} " in content


def test_secrets_are_masked(tmp_path):
    path = tmp_path / "application.log"
    configure_logging(path, level="DEBUG", force=True)
    get_logger("tests.secrets").info(
        "Вход: password=%s, csrf_token=%s", "super-secret-1", "abc123def456"
    )
    content = read_log(path)
    assert "super-secret-1" not in content
    assert "abc123def456" not in content
    assert "password=***" in content and "csrf_token=***" in content


def test_mask_helpers():
    assert mask_secrets("token=abc password=xyz") == "token=*** password=***"
    assert mask_email("maria@example.com") == "m***@example.com"
    assert mask_email(None) == "***"


def test_application_events_are_logged(tmp_path, client):
    path = tmp_path / "application.log"
    configure_logging(path, level="INFO", force=True)

    register_and_login(client)
    add_book(client)
    submit(client, "/login", {"email": "maria@example.com", "password": "wrong-password-1"})

    content = read_log(path)
    assert "Зарегистрирован пользователь" in content
    assert "Пользователь вошёл в систему" in content
    assert "Книга добавлена" in content
    assert "Неудачная попытка входа" in content
    assert "secret-pass-1" not in content
