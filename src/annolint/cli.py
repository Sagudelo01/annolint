from __future__ import annotations

import json
from enum import StrEnum
from pathlib import Path
from typing import Annotated

import typer

from . import __version__
from .audit import audit
from .checks import (
    AnnotatorAgreementCheck,
    Check,
    ClassImbalanceCheck,
    ExactDuplicateCheck,
    LabelConflictCheck,
    LengthCheck,
    NearDuplicateCheck,
    NearLabelConflictCheck,
    PIICheck,
)
from .dataset import DatasetError, load_dataset
from .guidelines import GuidelineLintError, LLMConfig, lint_guidelines
from .models import Severity
from .render import to_html, to_json, to_markdown
from .report import AuditReport
from .scoring import QualityScore, score_report

app = typer.Typer(
    help="Audit labeled and annotated datasets for quality issues.",
    no_args_is_help=True,
    add_completion=False,
)

_SEVERITY_MARK = {Severity.ERROR: "ERROR", Severity.WARNING: "WARN", Severity.INFO: "INFO"}


class Format(StrEnum):
    TEXT = "text"
    JSON = "json"
    MARKDOWN = "markdown"
    HTML = "html"


def _version_callback(value: bool) -> None:
    if value:
        typer.echo(f"annolint {__version__}")
        raise typer.Exit()


@app.callback()
def main(
    _version: Annotated[
        bool,
        typer.Option("--version", callback=_version_callback, is_eager=True, help="Show version."),
    ] = False,
) -> None:
    pass


def _text_report(report: AuditReport, score: QualityScore) -> str:
    lines = [
        f"Dataset: {report.source or '<unknown>'}",
        f"Examples: {report.example_count}",
        f"Score: {score.overall}/100 ({score.grade})",
    ]
    components = "  ".join(f"{dim}={val}" for dim, val in score.components.items())
    if components:
        lines.append(f"  {components}")
    counts = report.issues_by_severity()
    lines.append("")
    lines.append("Issues: " + ", ".join(f"{counts[sev]} {sev.value}" for sev in Severity))

    for result in report.results:
        header = f"{result.check} ({len(result.issues)})"
        lines += ["", header, "-" * len(header)]
        if result.summary:
            lines.append(f"  {result.summary}")
        if not result.issues:
            if not result.summary:
                lines.append("  clean")
            continue
        for issue in result.issues:
            lines.append(f"  [{_SEVERITY_MARK[issue.severity]}] {issue.message}")
            if issue.example_ids:
                lines.append(f"         examples: {', '.join(issue.example_ids)}")
    return "\n".join(lines)


def _render(report: AuditReport, score: QualityScore, fmt: Format) -> str:
    if fmt is Format.JSON:
        return to_json(report, score)
    if fmt is Format.MARKDOWN:
        return to_markdown(report, score)
    if fmt is Format.HTML:
        return to_html(report, score)
    return _text_report(report, score)


@app.command()
def check(
    dataset: Annotated[Path, typer.Argument(help="Path to a .jsonl, .json or .csv dataset.")],
    fmt: Annotated[
        Format,
        typer.Option("--format", "-f", help="Report format."),
    ] = Format.TEXT,
    output: Annotated[
        Path | None,
        typer.Option("--output", "-o", help="Write the report to a file instead of stdout."),
    ] = None,
    near_threshold: Annotated[
        float,
        typer.Option(
            "--near-threshold",
            min=0.0,
            max=1.0,
            help="Near-duplicate similarity cutoff.",
        ),
    ] = 0.85,
    fail_on_error: Annotated[
        bool,
        typer.Option(
            "--fail-on-error/--no-fail-on-error",
            help="Exit non-zero if errors are found.",
        ),
    ] = True,
) -> None:
    """Run the quality checks over a dataset and write a report."""
    try:
        data = load_dataset(dataset)
    except DatasetError as exc:
        typer.secho(f"error: {exc}", fg=typer.colors.RED, err=True)
        raise typer.Exit(code=2) from exc

    checks: list[Check] = [
        ExactDuplicateCheck(),
        NearDuplicateCheck(threshold=near_threshold),
        LabelConflictCheck(),
        NearLabelConflictCheck(threshold=near_threshold),
        ClassImbalanceCheck(),
        LengthCheck(),
        PIICheck(),
        AnnotatorAgreementCheck(),
    ]
    report = audit(data, checks=checks)
    score = score_report(report)
    rendered = _render(report, score, fmt)

    if output is not None:
        output.write_text(rendered + "\n", encoding="utf-8")
        typer.echo(f"wrote {fmt.value} report to {output}")
    else:
        typer.echo(rendered)

    if fail_on_error and report.has_errors:
        raise typer.Exit(code=1)


@app.command()
def guidelines(
    path: Annotated[Path, typer.Argument(help="Path to an annotation guidelines document.")],
    model: Annotated[
        str | None,
        typer.Option("--model", help="Model name (default: env ANNOLINT_MODEL or gpt-4o-mini)."),
    ] = None,
    base_url: Annotated[
        str | None,
        typer.Option("--base-url", help="OpenAI-compatible base URL (default: env or OpenAI)."),
    ] = None,
    as_json: Annotated[
        bool,
        typer.Option("--json", help="Emit findings as JSON."),
    ] = False,
) -> None:
    """Lint annotation guidelines with an LLM for ambiguity and contradictions.

    This is the only command that contacts a network service. It reads your API
    key from ANNOLINT_API_KEY (or OPENAI_API_KEY) and sends the guidelines text
    to the configured endpoint only when you run it.
    """
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        typer.secho(f"error: {exc}", fg=typer.colors.RED, err=True)
        raise typer.Exit(code=2) from exc

    config = LLMConfig.from_env(model=model, base_url=base_url)
    try:
        report = lint_guidelines(text, config)
    except GuidelineLintError as exc:
        typer.secho(f"error: {exc}", fg=typer.colors.RED, err=True)
        raise typer.Exit(code=2) from exc

    if as_json:
        payload = {
            "model": report.model,
            "findings": [
                {
                    "kind": f.kind,
                    "severity": f.severity.value,
                    "quote": f.quote,
                    "explanation": f.explanation,
                    "suggestion": f.suggestion,
                }
                for f in report.findings
            ],
        }
        typer.echo(json.dumps(payload, indent=2, ensure_ascii=False))
        return

    typer.echo(f"Model: {report.model}")
    typer.echo(f"Findings: {len(report.findings)}")
    for finding in report.findings:
        typer.echo("")
        typer.echo(f"  [{_SEVERITY_MARK[finding.severity]}] {finding.kind}: {finding.explanation}")
        if finding.quote:
            typer.echo(f'         quote: "{finding.quote}"')
        if finding.suggestion:
            typer.echo(f"         fix: {finding.suggestion}")
