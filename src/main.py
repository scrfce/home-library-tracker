"""Точка входа приложения «ДомБиблиотека».

Запуск веб-приложения:        python -m src.main
Проверка сроков и письма:     python -m src.main --send-reminders

Порядок работы: загрузка настроек, подключение к базе данных, создание сервисов
и веб-приложения, запуск основного сценария и корректное завершение.
"""

import argparse
import logging
import sys
from datetime import date

from sqlalchemy.exc import SQLAlchemyError

from config import settings
from src.app import create_app
from src.database import create_session_factory
from src.services.reminder_service import ReminderService
from src.utils.logging_config import setup_logging, shutdown_logging
from src.utils.mail import create_mail_sender

# Имя задано явно: при запуске «python -m src.main» значение __name__ равно «__main__»,
# и записи не попали бы в журнал, настроенный для логгера «src».
logger = logging.getLogger("src.main")


def build_parser() -> argparse.ArgumentParser:
    """Описывает параметры командной строки."""
    parser = argparse.ArgumentParser(description="ДомБиблиотека: учёт домашней библиотеки")
    parser.add_argument(
        "--version", action="store_true", help="показать версию приложения и завершить работу"
    )
    parser.add_argument("--host", default=settings.HOST, help="адрес сервера")
    parser.add_argument("--port", type=int, default=settings.PORT, help="порт сервера")
    parser.add_argument("--debug", action="store_true", help="режим отладки Flask")
    parser.add_argument(
        "--send-reminders",
        action="store_true",
        help="отправить напоминания о возврате и завершить работу (для планировщика)",
    )
    return parser


def run_reminders(session_factory) -> int:
    """Выполняет ежедневную проверку сроков (FR-15) и печатает итог."""
    with session_factory() as session:
        report = ReminderService(session, create_mail_sender()).send_due_reminders(date.today())
    print(
        f"Напоминания: отправлено {len(report.sent)}, "
        f"ошибок {len(report.failed)}, пропущено {report.skipped}."
    )
    for failure in report.failed:
        print(f"  ошибка: {failure}", file=sys.stderr)
    return 1 if report.failed else 0


def main(argv: list[str] | None = None) -> int:
    """Инициализирует приложение и запускает выбранный сценарий.

    Returns:
        Код завершения: 0 при успехе, 1 при ошибке базы данных или отправки напоминаний.
    """
    args = build_parser().parse_args(argv)
    if args.version:
        print(f"ДомБиблиотека {settings.VERSION}")
        return 0
    log_path = setup_logging()
    mode = "проверка сроков" if args.send_reminders else "веб-приложение"
    logger.info("Приложение запущено (режим: %s, журнал: %s)", mode, log_path)
    try:
        session_factory = create_session_factory()
    except (SQLAlchemyError, OSError) as error:
        reason = str(error).splitlines()[
            0
        ]  # SQLAlchemy добавляет к тексту ссылки: в журнал одна строка
        logger.critical("База данных недоступна, запуск невозможен: %s", reason)
        print(f"Критическая ошибка: база данных недоступна ({reason})", file=sys.stderr)
        shutdown_logging()
        return 1
    try:
        if args.send_reminders:
            return run_reminders(session_factory)
        app = create_app(session_factory=session_factory)
        print(f"ДомБиблиотека запущена: http://{args.host}:{args.port} (остановка — Ctrl+C)")
        app.run(host=args.host, port=args.port, debug=args.debug)
        return 0
    except KeyboardInterrupt:
        print("\nПриложение остановлено пользователем.")
        return 0
    finally:
        session_factory.kw["bind"].dispose()  # корректно закрываем соединения с БД
        logger.info("Приложение остановлено")
        shutdown_logging()


if __name__ == "__main__":
    sys.exit(main())
