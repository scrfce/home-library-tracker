"""Измерение производительности ключевых операций (День 12).

Пять замеров для каждой операции в одинаковых условиях: БД с 300 книгами,
один и тот же экземпляр приложения, последовательные запросы.
"""

import json
import re
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from src.app import create_app
from src.database import create_session_factory
from src.services.auth_service import AuthService
from src.services.catalog_service import CatalogService

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs/metrics/performance-after.json"

TITLES = [f"Книга номер {i:04d}" for i in range(300)]


def seed_database(url: str) -> None:
    with create_session_factory(url)() as session:
        auth = AuthService(session)
        catalog = CatalogService(session)
        owner = auth.register_user("Мария", "maria@example.com", "secret-pass-1")
        for i, title in enumerate(TITLES):
            catalog.add_book(
                owner.id,
                title,
                f"Автор {i % 20}",
                category=f"Категория {i % 10}",
                tags=f"тег{i % 15}, общий",
            )


def csrf(client) -> str:
    html = client.get("/login").get_data(as_text=True)
    return re.search(r'name="csrf_token" value="([0-9a-f]+)"', html).group(1)


def login(client) -> None:
    client.post(
        "/login",
        data={
            "email": "maria@example.com",
            "password": "secret-pass-1",
            "csrf_token": csrf(client),
        },
    )


def measure_app_start() -> list[float]:
    values = []
    script = (
        "import time; s=time.perf_counter(); "
        "from src.app import create_app; create_app(); "
        "print(round((time.perf_counter()-s)*1000,2))"
    )
    for _ in range(5):
        cp = subprocess.run(
            [sys.executable, "-c", script],
            cwd=str(ROOT),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        values.append(float(cp.stdout.strip().splitlines()[-1]))
    return values


def measure(out: Path) -> dict:
    folder = tempfile.mkdtemp(prefix="hl_metrics_")
    db_url = f"sqlite:///{Path(folder) / 'metrics.db'}"
    seed_database(db_url)
    app = create_app({"TESTING": True}, session_factory=create_session_factory(db_url))
    client = app.test_client()
    login(client)

    catalog = []
    for _ in range(5):
        start = time.perf_counter()
        response = client.get("/books")
        assert response.status_code == 200
        catalog.append(round((time.perf_counter() - start) * 1000, 2))

    search = []
    for _ in range(5):
        start = time.perf_counter()
        response = client.get("/books?q=номер%20299")
        assert response.status_code == 200
        search.append(round((time.perf_counter() - start) * 1000, 2))

    create = []
    for i in range(5):
        start = time.perf_counter()
        response = client.post(
            "/books/new",
            data={
                "csrf_token": csrf(client),
                "title": f"Новая книга {i}",
                "author": "Автор",
                "category": "Категория 1",
            },
        )
        assert response.status_code in (200, 302)
        create.append(round((time.perf_counter() - start) * 1000, 2))

    result = {}
    for name, values in {
        "app_start_ms": measure_app_start(),
        "catalog_load_ms": catalog,
        "search_ms": search,
        "create_book_ms": create,
    }.items():
        result[name] = {
            "runs": values,
            "avg_ms": round(statistics.mean(values), 2),
            "min_ms": min(values),
            "max_ms": max(values),
            "spread_ms": round(max(values) - min(values), 2),
        }
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    measure(OUT)
