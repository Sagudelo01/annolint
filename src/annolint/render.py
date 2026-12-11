from __future__ import annotations

import html
import json
from datetime import UTC, datetime

from .i18n import DEFAULT_LANG, dimension_label, severity_label, translate
from .report import AuditReport
from .scoring import QualityScore, score_report, severity_counts

_GRADE_COLOR = {"A": "#1a7f37", "B": "#2da44e", "C": "#bf8700", "D": "#cf6b00", "F": "#cf222e"}


def report_to_dict(report: AuditReport, score: QualityScore | None = None) -> dict[str, object]:
    score = score or score_report(report)
    return {
        "source": report.source,
        "example_count": report.example_count,
        "score": {
            "overall": score.overall,
            "grade": score.grade,
            "components": score.components,
        },
        "issues_by_severity": severity_counts(report),
        "checks": [
            {
                "check": result.check,
                "summary": result.summary,
                "metrics": result.metrics,
                "issues": [
                    {
                        "severity": issue.severity.value,
                        "message": issue.message,
                        "example_ids": issue.example_ids,
                        "details": issue.details,
                    }
                    for issue in result.issues
                ],
            }
            for result in report.results
        ],
    }


def to_json(report: AuditReport, score: QualityScore | None = None) -> str:
    return json.dumps(report_to_dict(report, score), indent=2, ensure_ascii=False)


def to_markdown(
    report: AuditReport, score: QualityScore | None = None, lang: str = DEFAULT_LANG
) -> str:
    score = score or score_report(report)
    counts = severity_counts(report)
    source = report.source or translate("report.unknown_source", lang)
    issue_counts = ", ".join(f"{counts[s]} {severity_label(s, lang)}" for s in counts)
    lines = [
        f"# {translate('report.title', lang)}",
        "",
        f"- {translate('report.dataset', lang)}: `{source}`",
        f"- {translate('report.examples', lang)}: {report.example_count}",
        f"- {translate('report.quality_score', lang)}: **{score.overall}/100 ({score.grade})**",
        f"- {translate('report.issues', lang)}: {issue_counts}",
        "",
        f"## {translate('report.score_breakdown', lang)}",
        "",
        f"| {translate('report.dimension', lang)} | {translate('report.score', lang)} |",
        "| --- | --- |",
    ]
    lines += [f"| {dimension_label(dim, lang)} | {val} |" for dim, val in score.components.items()]
    lines += ["", f"## {translate('report.checks', lang)}", ""]

    for result in report.results:
        lines.append(f"### {result.check}")
        if result.summary:
            lines.append(f"_{result.summary}_")
        if not result.issues:
            lines.append("")
            lines.append(translate("report.no_issues", lang))
            lines.append("")
            continue
        lines.append("")
        for issue in result.issues:
            refs = f" ({', '.join(issue.example_ids)})" if issue.example_ids else ""
            label = severity_label(issue.severity.value, lang)
            lines.append(f"- **{label}** {issue.localized(lang)}{refs}")
        lines.append("")

    return "\n".join(lines).rstrip() + "\n"


def to_html(
    report: AuditReport, score: QualityScore | None = None, lang: str = DEFAULT_LANG
) -> str:
    score = score or score_report(report)
    counts = severity_counts(report)
    generated = datetime.now(UTC).strftime("%Y-%m-%d %H:%M UTC")
    color = _GRADE_COLOR.get(score.grade, "#57606a")

    severity_header = html.escape(translate("report.severity", lang))
    message_header = html.escape(translate("report.message", lang))
    examples_header = html.escape(translate("report.examples", lang))

    components = "".join(
        f'<div class="component"><span>{html.escape(dimension_label(dim, lang))}</span>'
        f"<strong>{val}</strong></div>"
        for dim, val in score.components.items()
    )

    sections = []
    for result in report.results:
        summary = f'<p class="summary">{html.escape(result.summary)}</p>' if result.summary else ""
        if result.issues:
            rows = "".join(
                f"<tr><td><span class='sev sev-{issue.severity.value}'>"
                f"{html.escape(severity_label(issue.severity.value, lang))}</span></td>"
                f"<td>{html.escape(issue.localized(lang))}</td>"
                f"<td>{html.escape(', '.join(issue.example_ids))}</td></tr>"
                for issue in result.issues
            )
            body = (
                f"<table><thead><tr><th>{severity_header}</th><th>{message_header}</th>"
                f"<th>{examples_header}</th></tr></thead><tbody>{rows}</tbody></table>"
            )
        else:
            body = f'<p class="clean">{html.escape(translate("report.no_issues", lang))}</p>'
        sections.append(
            f"<section><h2>{html.escape(result.check)} "
            f"<span class='count'>{len(result.issues)}</span></h2>{summary}{body}</section>"
        )

    return _HTML_TEMPLATE.format(
        lang=html.escape(lang),
        title=html.escape(translate("report.title", lang)),
        examples_label=html.escape(translate("report.examples", lang)),
        generated_label=html.escape(
            translate("report.generated_by", lang, when=generated)
        ),
        source=html.escape(report.source or translate("report.unknown_source", lang)),
        examples=report.example_count,
        overall=score.overall,
        grade=score.grade,
        color=color,
        errors=counts["error"],
        warnings=counts["warning"],
        infos=counts["info"],
        err_label=html.escape(severity_label("error", lang)),
        warn_label=html.escape(severity_label("warning", lang)),
        info_label=html.escape(severity_label("info", lang)),
        components=components,
        sections="".join(sections),
    )


_HTML_TEMPLATE = """<!doctype html>
<html lang="{lang}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<style>
:root {{ color-scheme: light; }}
* {{ box-sizing: border-box; }}
body {{
  margin: 0; padding: 2.5rem 1.25rem; background: #f6f8fa; color: #1f2328;
  font: 15px/1.6 -apple-system, BlinkMacSystemFont, "Segoe UI", Helvetica, Arial, sans-serif;
}}
main {{ max-width: 880px; margin: 0 auto; }}
h1 {{ font-size: 1.6rem; margin: 0 0 1.5rem; }}
.card {{ background: #fff; border: 1px solid #d0d7de; border-radius: 10px; padding: 1.5rem; }}
.head {{ display: flex; gap: 1.5rem; align-items: center; flex-wrap: wrap; }}
.badge {{
  width: 96px; height: 96px; border-radius: 50%; display: grid; place-content: center;
  color: #fff; background: {color}; flex: none;
}}
.badge strong {{ font-size: 2rem; line-height: 1; }}
.badge span {{ font-size: .8rem; opacity: .9; }}
.meta {{ flex: 1; min-width: 220px; }}
.meta .src {{ font-family: ui-monospace, SFMono-Regular, Menlo, monospace; color: #57606a; }}
.counts {{ display: flex; gap: .5rem; margin-top: .75rem; flex-wrap: wrap; }}
.pill {{ border-radius: 2rem; padding: .15rem .7rem; font-size: .85rem; border: 1px solid #d0d7de; }}
.pill.error {{ background: #ffebe9; border-color: #ffced0; }}
.pill.warning {{ background: #fff8c5; border-color: #f0e3a0; }}
.pill.info {{ background: #ddf4ff; border-color: #b6e3ff; }}
.components {{ display: flex; gap: .75rem; flex-wrap: wrap; margin-top: 1.5rem; }}
.component {{
  background: #f6f8fa; border: 1px solid #d0d7de; border-radius: 8px; padding: .6rem 1rem;
  display: flex; flex-direction: column; min-width: 110px;
}}
.component span {{ font-size: .8rem; color: #57606a; text-transform: capitalize; }}
.component strong {{ font-size: 1.4rem; }}
section {{ margin-top: 1.75rem; }}
section h2 {{ font-size: 1.1rem; margin: 0 0 .5rem; display: flex; align-items: center; gap: .5rem; }}
.count {{ font-size: .8rem; background: #eaeef2; border-radius: 2rem; padding: .05rem .6rem; color: #57606a; }}
.summary {{ color: #57606a; margin: 0 0 .5rem; }}
.clean {{ color: #1a7f37; margin: 0; }}
table {{ width: 100%; border-collapse: collapse; font-size: .9rem; }}
th, td {{ text-align: left; padding: .5rem .6rem; border-bottom: 1px solid #eaeef2; vertical-align: top; }}
th {{ color: #57606a; font-weight: 600; }}
.sev {{ font-size: .75rem; text-transform: uppercase; font-weight: 600; padding: .1rem .5rem; border-radius: 4px; }}
.sev-error {{ background: #ffebe9; color: #cf222e; }}
.sev-warning {{ background: #fff8c5; color: #9a6700; }}
.sev-info {{ background: #ddf4ff; color: #0969da; }}
footer {{ margin-top: 2rem; color: #8c959f; font-size: .8rem; text-align: center; }}
</style>
</head>
<body>
<main>
<h1>{title}</h1>
<div class="card">
  <div class="head">
    <div class="badge"><strong>{overall}</strong><span>{grade}</span></div>
    <div class="meta">
      <div class="src">{source}</div>
      <div>{examples} {examples_label}</div>
      <div class="counts">
        <span class="pill error">{errors} {err_label}</span>
        <span class="pill warning">{warnings} {warn_label}</span>
        <span class="pill info">{infos} {info_label}</span>
      </div>
    </div>
  </div>
  <div class="components">{components}</div>
</div>
{sections}
<footer>{generated_label}</footer>
</main>
</body>
</html>
"""
