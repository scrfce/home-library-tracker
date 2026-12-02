"""Автоматический сеанс отладчика pdb с четырьмя точками останова (протокол для отчёта).

Запуск: ``python -m scripts.debug_session``. Команды отладчика выполняются по сценарию,
каждая печатается после приглашения ``(Pdb)``, как при ручной работе.
"""

import io
import pdb
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def line_of(relative_path: str, marker: str) -> int:
    """Находит номер строки с маркером в файле, чтобы не хранить номера строк вручную."""
    for number, line in enumerate(
        (ROOT / relative_path).read_text(encoding="utf-8").splitlines(), 1
    ):
        if marker in line:
            return number
    raise ValueError(f"маркер не найден: {marker}")


BREAKPOINTS = [
    ("src/services/auth_service.py", "clean_email = validate_email(email)"),
    ("src/models/repositories.py", "if query:"),
    ("src/services/loan_service.py", "if not book.is_available():"),
    ("src/services/request_service.py", "open_requests = self._requests.list_open"),
]

# Команды отладчика: p — показать значение, next — шаг без захода в вызовы, step — шаг
# с заходом внутрь, where — стек вызовов, up/down — переход между кадрами стека.
STEPS = [
    # 1. Регистрация: проверка данных
    "continue",
    "p name, email",
    "p len(password)",
    "next",
    "next",
    "p clean_email",
    "where",
    # 2. Поиск: условия запроса
    "continue",
    "p query",
    "p genre, status",
    "next",
    "p str(stmt)[:90]",
    # 3. Выдача: проверка доступности книги, шаг внутрь метода
    "continue",
    "p book.title, book.status",
    "p due_date",
    "step",
    "p self.status",
    "return",
    # 4. Закрытие запросов: вызов другого сервиса, стек вызовов из трёх слоёв
    "continue",
    "p book_id",
    "where",
    "next",
    "p open_requests",
    "up",
    "p book.id",
    "down",
    "continue",
]
SCRIPT = (
    [f"break {path}:{line_of(path, marker)}" for path, marker in BREAKPOINTS] + ["break"] + STEPS
)


class EchoPdb(pdb.Pdb):
    """Отладчик, который печатает выполняемые команды и скрывает служебные кадры стека."""

    def precmd(self, line):
        print(line)
        return super().precmd(line)

    def print_stack_entry(self, frame_lineno, prompt_prefix=pdb.line_prefix):
        path = frame_lineno[0].f_code.co_filename
        if "/lib/python" in path or "<frozen" in path:
            return
        super().print_stack_entry(frame_lineno, prompt_prefix)


def main() -> None:
    sys.path.insert(0, str(ROOT))
    from scripts import debug_demo

    commands = io.StringIO("\n".join(SCRIPT) + "\n")
    debugger = EchoPdb(stdin=commands, stdout=sys.stdout)
    debugger.use_rawinput = False
    debugger.prompt = "(Pdb) "
    debugger.runcall(debug_demo.run)


if __name__ == "__main__":
    main()
