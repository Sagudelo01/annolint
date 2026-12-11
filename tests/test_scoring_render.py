import json
from pathlib import Path

from typer.testing import CliRunner

from annolint import (
    Dataset,
    Example,
    audit,
    score_report,
    to_html,
    to_json,
    to_markdown,
)
from annolint.cli import app

runner = CliRunner()
SAMPLES = Path(__file__).resolve().parent.parent / "samples"


def _clean() -> Dataset:
    return Dataset(
        [Example(input=f"sentence number {i} here", label="a" if i % 2 else "b") for i in range(10)]
    )


def test_clean_dataset_scores_high():
    score = score_report(audit(_clean()))
    assert score.overall >= 90
    assert score.grade == "A"


def test_conflicts_lower_the_score():
    noisy = Dataset(
        [
            Example(input="same text", label="a", id="1"),
            Example(input="same text", label="b", id="2"),
            Example(input="same text", label="c", id="3"),
        ]
    )
    assert score_report(audit(noisy)).overall < score_report(audit(_clean())).overall


def test_agreement_dimension_only_when_annotators_present():
    assert "agreement" not in score_report(audit(_clean())).components
    data = load_toxicity()
    assert "agreement" in score_report(audit(data)).components


def test_json_report_is_valid_and_structured():
    report = audit(_clean())
    payload = json.loads(to_json(report))
    assert payload["score"]["grade"] == "A"
    assert {c["check"] for c in payload["checks"]}
    assert "components" in payload["score"]


def test_markdown_contains_score_and_sections():
    md = to_markdown(audit(_clean()))
    assert "# Dataset quality report" in md
    assert "Quality score" in md
    assert "## Checks" in md


def test_html_is_standalone():
    html = to_html(audit(load_toxicity()))
    assert html.startswith("<!doctype html>")
    assert "http://" not in html and "https://" not in html  # no external resources
    assert "annotator_agreement" in html


def test_cli_json_format_to_file(tmp_path):
    out = tmp_path / "report.json"
    result = runner.invoke(
        app,
        ["check", str(SAMPLES / "sentiment.jsonl"), "-f", "json", "-o", str(out)],
    )
    assert result.exit_code == 1  # sentiment has conflicts
    payload = json.loads(out.read_text(encoding="utf-8"))
    assert payload["example_count"] == 12


def load_toxicity() -> Dataset:
    from annolint import load_dataset

    return load_dataset(SAMPLES / "toxicity.jsonl")
