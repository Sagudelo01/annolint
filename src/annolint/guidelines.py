from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass, field

from .models import Severity

Completion = Callable[["LLMConfig", list[dict[str, str]]], str]

_KIND_SEVERITY = {
    "contradiction": Severity.ERROR,
    "ambiguity": Severity.WARNING,
    "gap": Severity.WARNING,
    "other": Severity.INFO,
}

_SYSTEM_PROMPT = (
    "You review data annotation guidelines for quality. Find rules that are "
    "ambiguous, mutually contradictory, or leave common cases unspecified. "
    "Respond with a single JSON object of the form "
    '{"findings": [{"kind": "ambiguity|contradiction|gap", '
    '"severity": "error|warning|info", "quote": "<short excerpt>", '
    '"explanation": "<why it is a problem>", "suggestion": "<how to fix it>"}]}. '
    "Quote text verbatim from the guidelines. Return only the JSON object, with "
    "an empty list when the guidelines are clear."
)


class GuidelineLintError(RuntimeError):
    """Raised when the guideline linter cannot complete a request."""


@dataclass
class LLMConfig:
    """Connection settings for an OpenAI-compatible chat completions endpoint."""

    api_key: str | None = None
    base_url: str = "https://api.openai.com/v1"
    model: str = "gpt-4o-mini"
    timeout: float = 60.0

    @classmethod
    def from_env(
        cls,
        *,
        model: str | None = None,
        base_url: str | None = None,
    ) -> LLMConfig:
        return cls(
            api_key=os.environ.get("ANNOLINT_API_KEY") or os.environ.get("OPENAI_API_KEY"),
            base_url=(
                base_url
                or os.environ.get("ANNOLINT_BASE_URL")
                or os.environ.get("OPENAI_BASE_URL")
                or "https://api.openai.com/v1"
            ),
            model=model or os.environ.get("ANNOLINT_MODEL") or "gpt-4o-mini",
        )

    @property
    def endpoint(self) -> str:
        return self.base_url.rstrip("/") + "/chat/completions"


@dataclass
class GuidelineFinding:
    kind: str
    severity: Severity
    quote: str
    explanation: str
    suggestion: str = ""


@dataclass
class GuidelineReport:
    model: str
    findings: list[GuidelineFinding] = field(default_factory=list)


def _post_chat(config: LLMConfig, messages: list[dict[str, str]]) -> str:
    payload = json.dumps(
        {"model": config.model, "messages": messages, "temperature": 0}
    ).encode("utf-8")
    request = urllib.request.Request(
        config.endpoint,
        data=payload,
        method="POST",
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {config.api_key}",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=config.timeout) as response:
            body = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", "replace")[:500]
        raise GuidelineLintError(f"endpoint returned HTTP {exc.code}: {detail}") from exc
    except urllib.error.URLError as exc:
        raise GuidelineLintError(f"could not reach {config.endpoint}: {exc.reason}") from exc

    try:
        content = body["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError) as exc:
        raise GuidelineLintError("unexpected response shape from endpoint") from exc
    if not isinstance(content, str):
        raise GuidelineLintError("endpoint returned a non-text message")
    return content


def _extract_json(content: str) -> object:
    text = content.strip()
    if text.startswith("```"):
        text = text.split("```", 2)[1]
        if text.startswith("json"):
            text = text[4:]
        text = text.strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        start = text.find("{")
        end = text.rfind("}")
        if start != -1 and end > start:
            return json.loads(text[start : end + 1])
        raise GuidelineLintError("could not parse JSON from the model response") from None


def _parse_findings(parsed: object) -> list[GuidelineFinding]:
    if isinstance(parsed, dict):
        raw = parsed.get("findings", [])
    elif isinstance(parsed, list):
        raw = parsed
    else:
        raise GuidelineLintError("model response did not contain a findings list")

    findings: list[GuidelineFinding] = []
    for item in raw:
        if not isinstance(item, dict):
            continue
        kind = str(item.get("kind", "other")).lower()
        severity_name = str(item.get("severity", "")).lower()
        try:
            severity = Severity(severity_name)
        except ValueError:
            severity = _KIND_SEVERITY.get(kind, Severity.WARNING)
        findings.append(
            GuidelineFinding(
                kind=kind,
                severity=severity,
                quote=str(item.get("quote", "")).strip(),
                explanation=str(item.get("explanation", "")).strip(),
                suggestion=str(item.get("suggestion", "")).strip(),
            )
        )
    return findings


def lint_guidelines(
    text: str,
    config: LLMConfig,
    *,
    complete: Completion | None = None,
) -> GuidelineReport:
    """Review annotation guidelines with an LLM and return structured findings.

    This is the only part of annolint that contacts a network service, and only
    when it is called. ``complete`` lets a caller supply its own transport; by
    default a request is sent to the OpenAI-compatible endpoint in ``config``.
    """
    if not text.strip():
        raise GuidelineLintError("guidelines text is empty")
    transport = complete or _post_chat
    if transport is _post_chat and not config.api_key:
        raise GuidelineLintError(
            "no API key set; export ANNOLINT_API_KEY (or OPENAI_API_KEY) to use the linter"
        )

    messages = [
        {"role": "system", "content": _SYSTEM_PROMPT},
        {"role": "user", "content": text},
    ]
    content = transport(config, messages)
    findings = _parse_findings(_extract_json(content))
    return GuidelineReport(model=config.model, findings=findings)
