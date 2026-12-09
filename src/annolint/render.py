from __future__ import annotations

import html
import json
from datetime import UTC, datetime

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


def to_markdown(report: AuditReport, score: QualityScore | None = None) -> str:
    score = score or score_report(report)
    counts = severity_counts(report)
    lines = [
        "# annolint report",
        "",
        f"- Dataset: `{report.source or 'unknown'}`",
        f"- Examples: {report.example_count}",
        f"- Quality score: **{score.overall}/100 ({score.grade})**",
        f"- Issues: {counts['error']} error, {counts['warning']} warning, {counts['info']} info",
        "",
        "## Score breakdown",
        "",
        "| Dimension | Score |",
        "| --- | --- |",
    ]
    lines += [f"| {dim} | {val} |" for dim, val in score.components.items()]
    lines += ["", "## Checks", ""]

    for result in report.results:
        lines.append(f"### {result.check}")
        if result.summary:
            lines.append(f"_{result.summary}_")
        if not result.issues:
            lines.append("")
            lines.append("No issues.")
            lines.append("")
            continue
        lines.append("")
        for issue in result.issues:
            refs = f" ({', '.join(issue.example_ids)})" if issue.example_ids else ""
            lines.append(f"- **{issue.severity.value}** {issue.message}{refs}")
        lines.append("")

    return "\n".join(lines).rstrip() + "\n"


def to_html(report: AuditReport, score: QualityScore | None = None) -> str:
    score = score or score_report(report)
    counts = severity_counts(report)
    generated = datetime.now(UTC).strftime("%Y-%m-%d %H:%M UTC")
    color = _GRADE_COLOR.get(score.grade, "#57606a")

    components = "".join(
        f'<div class="component"><span>{html.escape(dim)}</span><strong>{val}</strong></div>'
        for dim, val in score.components.items()
    )

    sections = []
    for result in report.results:
        summary = f'<p class="summary">{html.escape(result.summary)}</p>' if result.summary else ""
        if result.issues:
            rows = "".join(
                f"<tr><td><span class='sev sev-{issue.severity.value}'>"
                f"{issue.severity.value}</span></td>"
                f"<td>{html.escape(issue.message)}</td>"
                f"<td>{html.escape(', '.join(issue.example_ids))}</td></tr>"
                for issue in result.issues
            )
            body = (
                "<table><thead><tr><th>Severity</th><th>Message</th><th>Examples</th>"
                f"</tr></thead><tbody>{rows}</tbody></table>"
            )
        else:
            body = '<p class="clean">No issues.</p>'
        sections.append(
            f"<section><h2>{html.escape(result.check)} "
            f"<span class='count'>{len(result.issues)}</span></h2>{summary}{body}</section>"
        )

    return _HTML_TEMPLATE.format(
        source=html.escape(report.source or "unknown"),
        examples=report.example_count,
        overall=score.overall,
        grade=score.grade,
        color=color,
        errors=counts["error"],
        warnings=counts["warning"],
        infos=counts["info"],
        components=components,
        sections="".join(sections),
        generated=generated,
    )


_HTML_TEMPLATE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>annolint report</title>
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
<h1>Dataset quality report</h1>
<div class="card">
  <div class="head">
    <div class="badge"><strong>{overall}</strong><span>{grade}</span></div>
    <div class="meta">
      <div class="src">{source}</div>
      <div>{examples} examples</div>
      <div class="counts">
        <span class="pill error">{errors} error</span>
        <span class="pill warning">{warnings} warning</span>
        <span class="pill info">{infos} info</span>
      </div>
    </div>
  </div>
  <div class="components">{components}</div>
</div>
{sections}
<footer>Generated by annolint on {generated}</footer>
</main>
</body>
</html>
"""
