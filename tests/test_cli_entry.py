import sys
from pathlib import Path

import pytest

import annolint.cli as cli

_CSV = "text,label\nhello world,a\nbye now,b\n"


def _patch_browser(monkeypatch) -> list[str]:
    opened: list[str] = []
    monkeypatch.setattr(cli.webbrowser, "open", lambda url, *a, **k: opened.append(url) or True)
    return opened


def test_plan_bare_path_rewrites_to_check_open():
    assert cli._plan(["data.csv"]) == ("app", ["check", "data.csv", "--open"])
    assert cli._plan(["data.csv", "--lang", "es"]) == (
        "app",
        ["check", "data.csv", "--lang", "es", "--open"],
    )


def test_plan_known_commands_pass_through():
    assert cli._plan(["check", "x"]) == ("app", ["check", "x"])
    assert cli._plan(["demo"]) == ("app", ["demo"])
    assert cli._plan(["--help"]) == ("app", ["--help"])


def test_plan_no_args_is_guide(monkeypatch):
    monkeypatch.delenv("ANNOLINT_LANG", raising=False)
    assert cli._plan([]) == ("guide", "en")


def test_plan_options_only_shows_guide_in_requested_lang(monkeypatch):
    monkeypatch.delenv("ANNOLINT_LANG", raising=False)
    assert cli._plan(["--lang", "es"]) == ("guide", "es")


def test_guide_text_english_and_spanish():
    en = cli.guide_text("en")
    assert "annolint demo" in en
    assert "annolint yourfile.csv" in en
    assert "Common commands:" in en
    assert "Comandos comunes:" in cli.guide_text("es")


def test_main_no_args_prints_guide(monkeypatch, capsys):
    monkeypatch.delenv("ANNOLINT_LANG", raising=False)
    monkeypatch.setattr(sys, "argv", ["annolint"])
    cli.run()
    out = capsys.readouterr().out
    assert "annolint demo" in out
    assert "Common commands:" in out


def test_main_guide_respects_env_lang(monkeypatch, capsys):
    monkeypatch.setenv("ANNOLINT_LANG", "es")
    monkeypatch.setattr(sys, "argv", ["annolint"])
    cli.run()
    assert "Comandos comunes:" in capsys.readouterr().out


def test_main_bare_path_runs_check_and_opens(tmp_path, monkeypatch):
    opened = _patch_browser(monkeypatch)
    monkeypatch.chdir(tmp_path)
    Path("data.csv").write_text(_CSV, encoding="utf-8")
    monkeypatch.setattr(sys, "argv", ["annolint", "data.csv"])

    with pytest.raises(SystemExit) as exit_info:
        cli.run()
    assert exit_info.value.code == 0
    assert Path("annolint-report.html").exists()
    assert opened and opened[0].startswith("file://")


def test_main_bare_path_prints_summary(tmp_path, monkeypatch, capsys):
    _patch_browser(monkeypatch)
    monkeypatch.chdir(tmp_path)
    Path("data.csv").write_text(_CSV, encoding="utf-8")
    monkeypatch.setattr(sys, "argv", ["annolint", "data.csv"])
    with pytest.raises(SystemExit):
        cli.run()
    out = capsys.readouterr().out
    assert "Score:" in out
    assert "wrote HTML report to" in out


def test_main_bare_path_still_fails_on_errors(tmp_path, monkeypatch):
    _patch_browser(monkeypatch)
    monkeypatch.chdir(tmp_path)
    # identical input, different labels -> a label conflict (error severity)
    Path("data.csv").write_text("text,label\nsame,a\nsame,b\n", encoding="utf-8")
    monkeypatch.setattr(sys, "argv", ["annolint", "data.csv"])

    with pytest.raises(SystemExit) as exit_info:
        cli.run()
    assert exit_info.value.code == 1
