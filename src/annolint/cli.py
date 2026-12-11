from __future__ import annotations

import json
import sys
import webbrowser
from enum import StrEnum
from pathlib import Path
from typing import Annotated

import typer
from typer.main import get_command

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
from .i18n import DEFAULT_LANG, dimension_label, resolve_lang, severity_label, translate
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


class Lang(StrEnum):
    EN = "en"
    ES = "es"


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


def _text_report(report: AuditReport, score: QualityScore, lang: str = DEFAULT_LANG) -> str:
    source = report.source or translate("report.unknown_source", lang)
    lines = [
        f"{translate('report.dataset', lang)}: {source}",
        f"{translate('report.examples', lang)}: {report.example_count}",
        f"{translate('report.score', lang)}: {score.overall}/100 ({score.grade})",
    ]
    components = "  ".join(f"{dimension_label(d, lang)}={v}" for d, v in score.components.items())
    if components:
        lines.append(f"  {components}")
    counts = report.issues_by_severity()
    issues = ", ".join(f"{counts[sev]} {severity_label(sev.value, lang)}" for sev in Severity)
    lines += ["", f"{translate('report.issues', lang)}: {issues}"]

    examples_label = translate("report.examples", lang).lower()
    for result in report.results:
        header = f"{result.check} ({len(result.issues)})"
        lines += ["", header, "-" * len(header)]
        if result.summary:
            lines.append(f"  {result.summary}")
        if not result.issues:
            if not result.summary:
                lines.append(f"  {translate('report.clean', lang)}")
            continue
        for issue in result.issues:
            lines.append(f"  [{_SEVERITY_MARK[issue.severity]}] {issue.localized(lang)}")
            if issue.example_ids:
                lines.append(f"         {examples_label}: {', '.join(issue.example_ids)}")
    return "\n".join(lines)


def _render(report: AuditReport, score: QualityScore, fmt: Format, lang: str) -> str:
    if fmt is Format.JSON:
        return to_json(report, score)
    if fmt is Format.MARKDOWN:
        return to_markdown(report, score, lang)
    if fmt is Format.HTML:
        return to_html(report, score, lang)
    return _text_report(report, score, lang)


def _default_cli_checks(near_threshold: float) -> list[Check]:
    return [
        ExactDuplicateCheck(),
        NearDuplicateCheck(threshold=near_threshold),
        LabelConflictCheck(),
        NearLabelConflictCheck(threshold=near_threshold),
        ClassImbalanceCheck(),
        LengthCheck(),
        PIICheck(),
        AnnotatorAgreementCheck(),
    ]


def _write_and_open_html(
    report: AuditReport, score: QualityScore, path: Path, lang: str
) -> None:
    path.write_text(to_html(report, score, lang) + "\n", encoding="utf-8")
    opened = webbrowser.open(path.resolve().as_uri())
    key = "cli.wrote_html_opened" if opened else "cli.wrote_html_only"
    typer.echo(translate(key, lang, path=path))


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
    open_browser: Annotated[
        bool,
        typer.Option(
            "--open",
            help="Write the HTML report (to --output or a default path) and open it in a browser.",
        ),
    ] = False,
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
    lang: Annotated[
        Lang | None,
        typer.Option("--lang", help="Language for messages and reports (en or es)."),
    ] = None,
) -> None:
    """Run the quality checks over a dataset and write a report.

    With --open the report is written as HTML and opened in your browser,
    regardless of --format.

    Examples:

      annolint check data.csv

      annolint check data.csv --open

      annolint check data.csv --format json --output report.json

      annolint check data.csv --lang es
    """
    language = resolve_lang(lang.value if lang else None)
    try:
        data = load_dataset(dataset)
    except DatasetError as exc:
        typer.secho(translate(exc.key, language, **exc.params), fg=typer.colors.RED, err=True)
        raise typer.Exit(code=2) from exc

    report = audit(data, checks=_default_cli_checks(near_threshold))
    score = score_report(report)

    if open_browser:
        typer.echo(_text_report(report, score, language))
        typer.echo("")
        _write_and_open_html(report, score, output or Path("annolint-report.html"), language)
    elif output is not None:
        output.write_text(_render(report, score, fmt, language) + "\n", encoding="utf-8")
        typer.echo(translate("cli.wrote_report", language, fmt=fmt.value, path=output))
    else:
        typer.echo(_render(report, score, fmt, language))

    if fail_on_error and report.has_errors:
        raise typer.Exit(code=1)


_DEMO_CSV = """id,text,label
1,My order never arrived and support ignored me,complaint
2,My order never arrived and support ignored me,complaint
3,The app keeps crashing on startup after the update,bug
4,The app keeps crashing on startup after the update again,bug
5,Please cancel my subscription immediately,complaint
6,Please cancel my subscription immediately,request
7,How do I reset my password,question
8,Email me at jane@example.com about the refund,question
9,ok,complaint
10,"   ",question
11,Great service and very fast replies,praise
12,I really like the new dashboard layout,praise
"""


@app.command()
def demo(
    near_threshold: Annotated[
        float,
        typer.Option(
            "--near-threshold",
            min=0.0,
            max=1.0,
            help="Near-duplicate similarity cutoff.",
        ),
    ] = 0.85,
    lang: Annotated[
        Lang | None,
        typer.Option("--lang", help="Language for messages and reports (en or es)."),
    ] = None,
) -> None:
    """Write a small example dataset with deliberate issues, check it, and open the report.

    Creates annolint-demo.csv in the current folder, runs the checks, and opens
    an HTML report so you can see what annolint finds.

    Examples:

      annolint demo

      annolint demo --lang es
    """
    language = resolve_lang(lang.value if lang else None)
    dataset_path = Path("annolint-demo.csv")
    dataset_path.write_text(_DEMO_CSV, encoding="utf-8")
    typer.echo(translate("cli.wrote_dataset", language, path=dataset_path))

    report = audit(load_dataset(dataset_path), checks=_default_cli_checks(near_threshold))
    score = score_report(report)
    typer.echo("")
    typer.echo(_text_report(report, score, language))
    typer.echo("")
    _write_and_open_html(report, score, Path("annolint-demo-report.html"), language)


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


_COMMANDS = {"check", "demo", "guidelines"}
_PASSTHROUGH = {"--help", "-h", "--version"}


def _extract_lang(argv: list[str]) -> str:
    if "--lang" in argv:
        index = argv.index("--lang")
        if index + 1 < len(argv):
            return resolve_lang(argv[index + 1])
    return resolve_lang(None)


def _plan(argv: list[str]) -> tuple[str, object]:
    """Decide how a bare ``annolint`` invocation should be handled.

    Returns ``("guide", lang)`` to print the guide, or ``("app", args)`` with
    the argument list to hand to the Typer app. A path as the first argument is
    rewritten to ``check <args> --open``.
    """
    if not argv:
        return ("guide", resolve_lang(None))
    first = argv[0]
    if first in _COMMANDS or first in _PASSTHROUGH:
        return ("app", argv)
    if first.startswith("-"):
        return ("guide", _extract_lang(argv))
    return ("app", ["check", *argv, "--open"])


def guide_text(lang: str) -> str:
    lines = [
        translate("guide.tagline", lang),
        "",
        translate("guide.commands_header", lang),
        "  annolint demo",
        f"      {translate('guide.cmd_demo', lang)}",
        "  annolint yourfile.csv",
        f"      {translate('guide.cmd_file', lang)}",
        "  annolint check yourfile.csv --format json",
        f"      {translate('guide.cmd_json', lang)}",
        "",
        translate("guide.more_help", lang),
    ]
    return "\n".join(lines)


def run() -> None:
    """Console entry point that adds the bare-path shortcut and the guide."""
    plan, payload = _plan(sys.argv[1:])
    if plan == "guide":
        assert isinstance(payload, str)
        typer.echo(guide_text(payload))
        return
    assert isinstance(payload, list)
    get_command(app)(args=payload)
