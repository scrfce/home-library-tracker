"""Точка входа приложения «ДомБиблиотека».

Запуск веб-приложения:        python -m src.main
Проверка сроков и письма:     python -m src.main --send-reminders

Порядок работы: загрузка настроек, подключение к базе данных, создание сервисов
и веб-приложения, запуск основного сценария и корректное завершение.
"""

import argparse
import sys
from datetime import date

from config import settings
from src.app import create_app
from src.database import create_session_factory
from src.services.reminder_service import ReminderService
from src.utils.logging import configure_logging, get_logger
from src.utils.mail import create_mail_sender

logger = get_logger(__name__)


def build_parser() -> argparse.ArgumentParser:
    """Описывает параметры командной строки."""
    parser = argparse.ArgumentParser(description="ДомБиблиотека: учёт домашней библиотеки")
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
    logger.info(
        "Служебный запуск напоминаний: отправлено %s, ошибок %s, пропущено %s",
        len(report.sent),
        len(report.failed),
        report.skipped,
    )
    for failure in report.failed:
        logger.error("Ошибка напоминания: %s", failure)
        print(f"  ошибка: {failure}", file=sys.stderr)
    return 1 if report.failed else 0


def main(argv: list[str] | None = None) -> int:
    """Инициализирует приложение и запускает выбранный сценарий.

    Returns:
        Код завершения: 0 при успехе, 1 при ошибках отправки напоминаний.
    """
    args = build_parser().parse_args(argv)
    log_path = configure_logging()
    logger.info(
        "Запуск приложения: режим=%s, адрес=%s, порт=%s, журнал=%s",
        "напоминания" if args.send_reminders else "веб-сервер",
        args.host,
        args.port,
        log_path.name,
    )
    session_factory = create_session_factory()
    try:
        if args.send_reminders:
            return run_reminders(session_factory)
        app = create_app(session_factory=session_factory)
        print(f"ДомБиблиотека запущена: http://{args.host}:{args.port} (остановка — Ctrl+C)")
        logger.info("Веб-сервер слушает http://%s:%s", args.host, args.port)
        app.run(host=args.host, port=args.port, debug=args.debug)
        return 0
    except KeyboardInterrupt:
        logger.info("Приложение остановлено пользователем (Ctrl+C)")
        print("\nПриложение остановлено пользователем.")
        return 0
    except Exception:
        logger.critical("Критическая ошибка при запуске приложения", exc_info=True)
        raise
    finally:
        session_factory.kw["bind"].dispose()  # корректно закрываем соединения с БД
        logger.info("Приложение завершило работу, соединения с БД закрыты")


if __name__ == "__main__":
    sys.exit(main())
