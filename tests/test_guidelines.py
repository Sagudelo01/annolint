import json

import pytest

from annolint import GuidelineLintError, LLMConfig, lint_guidelines
from annolint.models import Severity


def _stub(response: str):
    def complete(config, messages):
        assert messages[0]["role"] == "system"
        assert messages[1]["content"]  # guidelines text forwarded
        return response

    return complete


def test_parses_structured_findings():
    payload = json.dumps(
        {
            "findings": [
                {
                    "kind": "contradiction",
                    "severity": "error",
                    "quote": "rule 3 and rule 4",
                    "explanation": "mixed reviews map to two labels",
                    "suggestion": "keep one rule",
                },
                {"kind": "ambiguity", "severity": "warning", "quote": "weigh appropriately"},
            ]
        }
    )
    report = lint_guidelines("some guidelines", LLMConfig(api_key="x"), complete=_stub(payload))
    assert report.model == "gpt-4o-mini"
    assert len(report.findings) == 2
    assert report.findings[0].severity is Severity.ERROR
    assert report.findings[1].kind == "ambiguity"


def test_handles_code_fenced_json():
    fenced = '```json\n{"findings": []}\n```'
    report = lint_guidelines("g", LLMConfig(api_key="x"), complete=_stub(fenced))
    assert report.findings == []


def test_accepts_bare_list():
    payload = json.dumps([{"kind": "gap", "severity": "warning", "quote": "q"}])
    report = lint_guidelines("g", LLMConfig(api_key="x"), complete=_stub(payload))
    assert report.findings[0].kind == "gap"


def test_invalid_severity_falls_back_to_kind_default():
    item = {"kind": "contradiction", "severity": "bogus", "quote": "q"}
    payload = json.dumps({"findings": [item]})
    report = lint_guidelines("g", LLMConfig(api_key="x"), complete=_stub(payload))
    assert report.findings[0].severity is Severity.ERROR


def test_unparseable_response_raises():
    with pytest.raises(GuidelineLintError, match="parse"):
        lint_guidelines("g", LLMConfig(api_key="x"), complete=_stub("not json at all"))


def test_empty_text_raises_without_calling_model():
    calls = []

    def complete(config, messages):
        calls.append(messages)
        return "{}"

    with pytest.raises(GuidelineLintError, match="empty"):
        lint_guidelines("   ", LLMConfig(api_key="x"), complete=complete)
    assert calls == []


def test_missing_api_key_raises_before_network():
    # Default transport with no key must fail without attempting a request.
    with pytest.raises(GuidelineLintError, match="API key"):
        lint_guidelines("g", LLMConfig(api_key=None))


def test_config_from_env(monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.setenv("ANNOLINT_API_KEY", "secret")
    monkeypatch.setenv("ANNOLINT_MODEL", "local-model")
    config = LLMConfig.from_env()
    assert config.api_key == "secret"
    assert config.model == "local-model"
    assert config.endpoint.endswith("/chat/completions")
