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


def test_check_open_respects_output_path(tmp_path, monkeypatch):
    _patch_browser(monkeypatch)
    monkeypatch.chdir(tmp_path)
    Path("data.csv").write_text(_CSV, encoding="utf-8")

    result = runner.invoke(app, ["check", "data.csv", "--open", "-o", "custom.html"])
    assert result.exit_code == 0
    assert Path("custom.html").exists()
    assert not Path("annolint-report.html").exists()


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
