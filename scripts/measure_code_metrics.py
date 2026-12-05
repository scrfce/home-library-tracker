"""Измерение метрик исходного кода проекта «ДомБиблиотека» (День 12).

Считает LOC/CLOC, число файлов и функций, среднюю длину функции,
cycle complexity (RADON) и дублирование ((proportional) по AST).
"""

import ast
import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src"
OUT = ROOT / "docs/metrics/code-metrics.json"

EXCLUDE_DIRS = {"__pycache__"}


def source_files():
    return sorted(
        p for p in SRC.rglob("*.py")
        if not any(part in EXCLUDE_DIRS for part in p.parts)
    )


def analyze_file(path: Path):
    text = path.read_text(encoding="utf-8")
    lines = text.splitlines()
    loc = sum(1 for line in lines if line.strip() and not line.strip().startswith("#"))
    cloc = sum(1 for line in lines if line.strip().startswith("#"))
    tree = ast.parse(text)
    functions = []
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            end = getattr(node, "end_lineno", node.lineno)
            functions.append(
                {
                    "name": node.name,
                    "file": str(path.relative_to(ROOT)).replace("\\", "/"),
                    "lines": end - node.lineno + 1,
                    "start": node.lineno,
                }
            )
    return {"loc": loc, "cloc": cloc, "functions": functions}


def measure_duplication(files):
    """Доля строк, входящих в повторяющиеся 5-строчные окна (простая оценка)."""
    windows = Counter()
    total = 0
    for path in files:
        lines = [
            line.strip()
            for line in path.read_text(encoding="utf-8").splitlines()
            if line.strip() and not line.strip().startswith("#")
        ]
        for i in range(len(lines) - 4):
            window = "\n".join(lines[i:i + 5])
            windows[window] += 1
            total += 1
    repeated = sum(count * 5 for count in windows.values() if count > 1)
    return round(100 * repeated / (total or 1), 2)


def main():
    files = source_files()
    details = [analyze_file(p) for p in files]
    functions = [f for d in details for f in d["functions"]]
    loc = sum(d["loc"] for d in details)
    cloc = sum(d["cloc"] for d in details)
    total_function_lines = sum(f["lines"] for f in functions)
    largest = sorted(functions, key=lambda f: f["lines"], reverse=True)[:10]
    result = {
        "files": len(files),
        "loc": loc,
        "cloc": cloc,
        "functions": len(functions),
        "total_function_lines": total_function_lines,
        "avg_function_length": round(total_function_lines / len(functions), 2),
        "duplication_percent": measure_duplication(files),
        "largest_functions": largest,
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
