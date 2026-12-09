from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field

from .models import CheckResult, Issue, Severity


@dataclass
class AuditReport:
    """The combined result of running a set of checks over a dataset."""

    source: str | None
    example_count: int
    results: list[CheckResult] = field(default_factory=list)

    @property
    def issues(self) -> list[Issue]:
        return [issue for result in self.results for issue in result.issues]

    def issues_by_severity(self) -> dict[Severity, int]:
        counts = Counter(issue.severity for issue in self.issues)
        return {sev: counts.get(sev, 0) for sev in Severity}

    @property
    def has_errors(self) -> bool:
        return any(issue.severity is Severity.ERROR for issue in self.issues)
