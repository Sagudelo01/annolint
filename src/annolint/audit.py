from __future__ import annotations

from collections.abc import Sequence

from .checks import Check, default_checks
from .dataset import Dataset
from .report import AuditReport


def audit(dataset: Dataset, checks: Sequence[Check] | None = None) -> AuditReport:
    """Run ``checks`` over ``dataset`` and collect the results.

    With no checks given, the set returned by
    :func:`annolint.checks.default_checks` is used.
    """
    active = list(checks) if checks is not None else default_checks()
    results = [check.run(dataset) for check in active]
    return AuditReport(
        source=dataset.source,
        example_count=len(dataset),
        results=results,
    )
