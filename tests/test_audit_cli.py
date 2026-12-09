from pathlib import Path

from typer.testing import CliRunner

from annolint import Dataset, Example, audit
from annolint.cli import app

runner = CliRunner()
SAMPLES = Path(__file__).resolve().parent.parent / "samples"


def test_audit_runs_default_checks():
    data = Dataset(
        [
            Example(input="hello", label="a", id="1"),
            Example(input="hello", label="b", id="2"),
        ]
    )
    report = audit(data)
    assert report.example_count == 2
    assert {r.check for r in report.results} == {
        "exact_duplicates",
        "near_duplicates",
        "label_conflicts",
        "near_label_conflicts",
        "class_imbalance",
        "length",
        "pii",
        "annotator_agreement",
    }
    assert report.has_errors


def test_audit_clean_dataset_has_no_errors():
    data = Dataset(
        [
            Example(input="the first unremarkable sentence", label="x"),
            Example(input="a second distinct sentence here", label="y"),
        ]
    )
    report = audit(data)
    assert not report.has_errors
    assert report.issues == []


def test_cli_on_sample_reports_conflicts_and_fails():
    result = runner.invoke(app, ["check", str(SAMPLES / "sentiment.jsonl")])
    assert result.exit_code == 1  # sample contains label conflicts
    assert "label_conflicts" in result.stdout
    assert "s5" in result.stdout


def test_cli_version():
    result = runner.invoke(app, ["--version"])
    assert result.exit_code == 0
    assert "annolint" in result.stdout


def test_cli_missing_file_exits_two():
    result = runner.invoke(app, ["check", "does-not-exist.jsonl"])
    assert result.exit_code == 2


def test_cli_no_fail_flag():
    result = runner.invoke(app, ["check", str(SAMPLES / "sentiment.jsonl"), "--no-fail-on-error"])
    assert result.exit_code == 0
