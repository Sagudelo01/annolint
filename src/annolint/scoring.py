from __future__ import annotations

from dataclasses import dataclass, field

from .models import Severity
from .report import AuditReport

# Each dimension maps to the checks that feed it and a weight. Weights are
# renormalized over the dimensions that actually apply to a dataset.
_DIMENSION_CHECKS = {
    "consistency": ("label_conflicts", "near_label_conflicts"),
    "agreement": ("annotator_agreement",),
    "duplication": ("exact_duplicates", "near_duplicates"),
    "integrity": ("length", "pii"),
    "balance": ("class_imbalance",),
}
_WEIGHTS = {
    "consistency": 0.30,
    "agreement": 0.25,
    "duplication": 0.15,
    "integrity": 0.15,
    "balance": 0.15,
}
# Consistency problems are errors; weight affected examples more heavily there.
_AFFECTED_MULTIPLIER = {"consistency": 1.5, "duplication": 1.0, "integrity": 1.0}


@dataclass
class QualityScore:
    overall: int
    grade: str
    components: dict[str, int] = field(default_factory=dict)


def _grade(score: int) -> str:
    for threshold, letter in ((90, "A"), (80, "B"), (70, "C"), (60, "D")):
        if score >= threshold:
            return letter
    return "F"


def _affected_fraction(report: AuditReport, checks: tuple[str, ...], multiplier: float) -> int:
    affected: set[str] = set()
    for result in report.results:
        if result.check in checks:
            for issue in result.issues:
                affected.update(issue.example_ids)
    n = max(report.example_count, 1)
    penalty = min(1.0, multiplier * len(affected) / n)
    return round(100 * (1 - penalty))


def _balance_subscore(report: AuditReport) -> int | None:
    result = next((r for r in report.results if r.check == "class_imbalance"), None)
    if result is None or result.metrics.get("classes", 0) < 2:
        return None
    classes = int(result.metrics["classes"])
    min_fraction = float(result.metrics["min_class_fraction"])
    uniform = 1 / classes
    return round(100 * min(1.0, min_fraction / uniform))


def _agreement_subscore(report: AuditReport) -> int | None:
    result = next((r for r in report.results if r.check == "annotator_agreement"), None)
    if result is None:
        return None
    alpha = result.metrics.get("krippendorff_alpha")
    if alpha is None:
        return None
    return round(100 * max(0.0, min(1.0, float(alpha))))


def score_report(report: AuditReport) -> QualityScore:
    """Compute an overall 0-100 quality score with a per-dimension breakdown.

    Each dimension yields a sub-score: example-based dimensions lose points in
    proportion to the fraction of examples they implicate, balance is scored
    against a uniform distribution, and agreement follows Krippendorff's alpha.
    The overall score is the weighted mean over the applicable dimensions.
    """
    components: dict[str, int] = {}
    for dimension in ("consistency", "duplication", "integrity"):
        components[dimension] = _affected_fraction(
            report, _DIMENSION_CHECKS[dimension], _AFFECTED_MULTIPLIER[dimension]
        )

    balance = _balance_subscore(report)
    if balance is not None:
        components["balance"] = balance
    agreement = _agreement_subscore(report)
    if agreement is not None:
        components["agreement"] = agreement

    total_weight = sum(_WEIGHTS[d] for d in components)
    overall = round(sum(components[d] * _WEIGHTS[d] for d in components) / total_weight)

    return QualityScore(overall=overall, grade=_grade(overall), components=components)


def severity_counts(report: AuditReport) -> dict[str, int]:
    counts = report.issues_by_severity()
    return {sev.value: counts[sev] for sev in Severity}
