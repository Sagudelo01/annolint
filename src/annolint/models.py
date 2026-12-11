from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any

from .i18n import DEFAULT_LANG, translate


class Severity(StrEnum):
    INFO = "info"
    WARNING = "warning"
    ERROR = "error"

    @property
    def rank(self) -> int:
        return {"info": 0, "warning": 1, "error": 2}[self.value]


@dataclass(frozen=True)
class Example:
    """A single labeled record from a dataset."""

    input: str
    label: str | None = None
    id: str | None = None
    annotator: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class Issue:
    """A single problem found by a check.

    ``message`` is the English text, used for JSON output and as the default.
    When ``message_key`` is set, the message can be re-rendered in another
    language with :meth:`localized`; the English ``message`` is then derived
    from the catalog if not given explicitly.
    """

    check: str
    severity: Severity
    message: str = ""
    message_key: str | None = None
    message_params: dict[str, Any] = field(default_factory=dict)
    example_ids: list[str] = field(default_factory=list)
    details: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.message and self.message_key:
            english = translate(self.message_key, DEFAULT_LANG, **self.message_params)
            object.__setattr__(self, "message", english)

    def localized(self, lang: str = DEFAULT_LANG) -> str:
        if self.message_key:
            return translate(self.message_key, lang, **self.message_params)
        return self.message


@dataclass
class CheckResult:
    """Output of one check: the issues it raised plus structured metrics."""

    check: str
    issues: list[Issue] = field(default_factory=list)
    metrics: dict[str, Any] = field(default_factory=dict)
    summary: str | None = None
