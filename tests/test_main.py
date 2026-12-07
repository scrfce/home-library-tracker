"""Проверка точки входа приложения."""

import pytest

from config import settings
from src.app import create_app
from src.main import build_parser, main


def test_parser_defaults_come_from_settings():
    args = build_parser().parse_args([])
    assert args.host == settings.HOST and args.port == settings.PORT
    assert args.debug is False and args.send_reminders is False
    assert args.version is False


def test_parser_accepts_options():
    args = build_parser().parse_args(["--port", "8080", "--send-reminders"])
    assert args.port == 8080 and args.send_reminders is True


def test_version_option_prints_version(capsys):
    assert main(["--version"]) == 0
    assert f"ДомБиблиотека {settings.VERSION}" in capsys.readouterr().out


def test_app_connects_all_modules(app):
    endpoints = {rule.endpoint for rule in app.url_map.iter_rules()}
    for expected in ("auth.login", "catalog.books", "loans.issue", "book_requests.create"):
        assert expected in endpoints


def test_session_lifetime_is_thirty_minutes(app):
    assert app.permanent_session_lifetime.total_seconds() == 30 * 60


def test_create_app_accepts_overrides():
    app = create_app({"TESTING": True, "SECRET_KEY": "test-key"})
    assert app.config["SECRET_KEY"] == "test-key"


def test_send_reminders_command_runs_and_exits(monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(settings, "DATABASE_URL", f"sqlite:///{tmp_path / 'test.db'}")
    assert main(["--send-reminders"]) == 0
    assert "Напоминания: отправлено 0" in capsys.readouterr().out


def test_main_starts_server_and_shuts_down(monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(settings, "DATABASE_URL", f"sqlite:///{tmp_path / 'run.db'}")
    started = {}

    def fake_run(self, host, port, debug):
        started.update(host=host, port=port)

    monkeypatch.setattr("flask.Flask.run", fake_run)
    assert main(["--host", "127.0.0.1", "--port", "5055"]) == 0
    assert started == {"host": "127.0.0.1", "port": 5055}
    assert "ДомБиблиотека запущена" in capsys.readouterr().out


def test_ctrl_c_is_handled_gracefully(monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(settings, "DATABASE_URL", f"sqlite:///{tmp_path / 'stop.db'}")

    def interrupted(self, host, port, debug):
        raise KeyboardInterrupt

    monkeypatch.setattr("flask.Flask.run", interrupted)
    assert main([]) == 0
    assert "остановлено" in capsys.readouterr().out


@pytest.mark.parametrize("flag", ["--unknown"])
def test_unknown_option_exits_with_error(flag):
    with pytest.raises(SystemExit) as error:
        main([flag])
    assert error.value.code == 2
