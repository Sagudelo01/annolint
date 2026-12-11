from pathlib import Path

from typer.testing import CliRunner

import annolint.cli as cli
from annolint.cli import app

runner = CliRunner()

_CSV = "text,label\nhello world,a\nbye now,b\n"


def _patch_browser(monkeypatch) -> list[str]:
    opened: list[str] = []

    def fake_open(url: str, *args, **kwargs) -> bool:
        opened.append(url)
        return True

    monkeypatch.setattr(cli.webbrowser, "open", fake_open)
    return opened


def test_check_open_writes_default_html_and_opens(tmp_path, monkeypatch):
    opened = _patch_browser(monkeypatch)
    monkeypatch.chdir(tmp_path)
    Path("data.csv").write_text(_CSV, encoding="utf-8")

    result = runner.invoke(app, ["check", "data.csv", "--open"])
    assert result.exit_code == 0
    report = Path("annolint-report.html")
    assert report.exists()
    assert report.read_text(encoding="utf-8").startswith("<!doctype html>")
    assert opened and opened[0].startswith("file://")


def test_check_open_prints_terminal_summary(tmp_path, monkeypatch):
    _patch_browser(monkeypatch)
    monkeypatch.chdir(tmp_path)
    Path("data.csv").write_text(_CSV, encoding="utf-8")
    result = runner.invoke(app, ["check", "data.csv", "--open"])
    assert result.exit_code == 0
    assert "Score:" in result.output
    assert "exact_duplicates" in result.output
    assert "wrote HTML report to" in result.output


def test_check_open_respects_output_path(tmp_path, monkeypatch):
    _patch_browser(monkeypatch)
    monkeypatch.chdir(tmp_path)
    Path("data.csv").write_text(_CSV, encoding="utf-8")

    result = runner.invoke(app, ["check", "data.csv", "--open", "-o", "custom.html"])
    assert result.exit_code == 0
    assert Path("custom.html").exists()
    assert not Path("annolint-report.html").exists()


def test_output_without_open_does_not_print_summary(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    Path("data.csv").write_text(_CSV, encoding="utf-8")
    result = runner.invoke(app, ["check", "data.csv", "-f", "markdown", "-o", "r.md"])
    assert result.exit_code == 0
    assert "Score:" not in result.output
    assert "wrote markdown report to" in result.output


def test_demo_creates_dataset_and_report(tmp_path, monkeypatch):
    opened = _patch_browser(monkeypatch)
    monkeypatch.chdir(tmp_path)

    result = runner.invoke(app, ["demo"])
    assert result.exit_code == 0
    assert Path("annolint-demo.csv").exists()
    assert Path("annolint-demo-report.html").exists()
    assert "Score:" in result.output
    assert opened


def test_demo_dataset_surfaces_variety_of_issues(tmp_path, monkeypatch):
    _patch_browser(monkeypatch)
    monkeypatch.chdir(tmp_path)

    out = runner.invoke(app, ["demo"]).output
    assert "label_conflicts" in out
    assert "exact_duplicates" in out
    assert "pii" in out


def test_friendly_missing_file_message():
    result = runner.invoke(app, ["check", "no-such-file.csv"])
    assert result.exit_code == 2
    assert "Could not find" in result.output


def test_friendly_unsupported_format_message(tmp_path):
    bad = tmp_path / "data.txt"
    bad.write_text("x", encoding="utf-8")
    result = runner.invoke(app, ["check", str(bad)])
    assert result.exit_code == 2
    assert "supports these file types" in result.output


def test_check_lang_es_text_output(tmp_path, monkeypatch):
    monkeypatch.delenv("ANNOLINT_LANG", raising=False)
    data = tmp_path / "data.csv"
    data.write_text("text,label\nhello world,a\nbye now,b\n", encoding="utf-8")
    result = runner.invoke(app, ["check", str(data), "--lang", "es"])
    assert result.exit_code == 0
    assert "Puntuación:" in result.output
    assert "Problemas:" in result.output


def test_check_json_stays_english_under_es(tmp_path, monkeypatch):
    monkeypatch.setenv("ANNOLINT_LANG", "es")
    data = tmp_path / "data.csv"
    data.write_text("text,label\nhello world,a\nhello world,b\n", encoding="utf-8")
    result = runner.invoke(app, ["check", str(data), "-f", "json", "--no-fail-on-error"])
    assert '"grade"' in result.output
    assert "exact_duplicates" in result.output or "label_conflicts" in result.output
    assert "Puntuación" not in result.output


def test_env_lang_applies_without_flag(tmp_path, monkeypatch):
    monkeypatch.setenv("ANNOLINT_LANG", "es")
    data = tmp_path / "data.csv"
    data.write_text("text,label\nhello world,a\nbye now,b\n", encoding="utf-8")
    result = runner.invoke(app, ["check", str(data)])
    assert "Puntuación:" in result.output


def test_error_message_translated_to_spanish():
    result = runner.invoke(app, ["check", "no-such-file.csv", "--lang", "es"])
    assert result.exit_code == 2
    assert "No se encontró" in result.output


def test_demo_lang_es(tmp_path, monkeypatch):
    _patch_browser(monkeypatch)
    monkeypatch.delenv("ANNOLINT_LANG", raising=False)
    monkeypatch.chdir(tmp_path)
    result = runner.invoke(app, ["demo", "--lang", "es"])
    assert result.exit_code == 0
    assert "Puntuación:" in result.output
    assert Path("annolint-demo-report.html").exists()
