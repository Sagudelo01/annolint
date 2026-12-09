from __future__ import annotations

from pathlib import Path
from typing import Annotated

import typer

from . import __version__
from .audit import audit
from .checks import (
    AnnotatorAgreementCheck,
    Check,
    ExactDuplicateCheck,
    LabelConflictCheck,
    NearDuplicateCheck,
    NearLabelConflictCheck,
)
from .dataset import DatasetError, load_dataset
from .models import Severity
from .report import AuditReport

app = typer.Typer(
    help="Audit labeled and annotated datasets for quality issues.",
    no_args_is_help=True,
    add_completion=False,
)

_SEVERITY_MARK = {Severity.ERROR: "ERROR", Severity.WARNING: "WARN", Severity.INFO: "INFO"}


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


def _print_report(report: AuditReport) -> None:
    typer.echo(f"Dataset: {report.source or '<unknown>'}")
    typer.echo(f"Examples: {report.example_count}")
    typer.echo("")

    counts = report.issues_by_severity()
    summary = ", ".join(f"{counts[sev]} {sev.value}" for sev in Severity)
    typer.echo(f"Issues: {summary}")

    for result in report.results:
        header = f"{result.check} ({len(result.issues)})"
        typer.echo("")
        typer.echo(header)
        typer.echo("-" * len(header))
        if result.summary:
            typer.echo(f"  {result.summary}")
        if not result.issues:
            if not result.summary:
                typer.echo("  clean")
            continue
        for issue in result.issues:
            refs = ", ".join(issue.example_ids)
            typer.echo(f"  [{_SEVERITY_MARK[issue.severity]}] {issue.message}")
            if refs:
                typer.echo(f"         examples: {refs}")


@app.command()
def check(
    dataset: Annotated[Path, typer.Argument(help="Path to a .jsonl, .json or .csv dataset.")],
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
    """Run the quality checks over a dataset and print a report."""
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
        AnnotatorAgreementCheck(),
    ]
    report = audit(data, checks=checks)
    _print_report(report)

    if fail_on_error and report.has_errors:
        raise typer.Exit(code=1)
