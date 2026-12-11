from __future__ import annotations

import math
from collections import Counter
from dataclasses import asdict, dataclass, field
from itertools import combinations
from statistics import pstdev

from ..dataset import Dataset
from ..metrics import build_reliability_table, cohen_kappa, krippendorff_alpha
from ..models import CheckResult, Issue, Severity


@dataclass
class AnnotatorStats:
    items: int
    comparable_items: int
    majority_agreement: float | None
    mean_kappa: float | None
    label_distribution: dict[str, int] = field(default_factory=dict)


def _majority(labels: list[str]) -> str | None:
    """The single most common label, or ``None`` when the top is tied."""
    counts = Counter(labels).most_common()
    if len(counts) >= 2 and counts[0][1] == counts[1][1]:
        return None
    return counts[0][0]


class AnnotatorAgreementCheck:
    """Measure inter-annotator agreement and flag outlier annotators.

    Reports Krippendorff's alpha over all multiply-annotated items and mean
    pairwise Cohen's kappa, keeps per-annotator statistics, and raises an issue
    for annotators whose agreement with the majority sits well below the group.
    """

    name = "annotator_agreement"

    def __init__(
        self,
        alpha_threshold: float = 0.667,
        outlier_min_items: int = 3,
        outlier_std: float = 1.0,
    ) -> None:
        self.alpha_threshold = alpha_threshold
        self.outlier_min_items = outlier_min_items
        self.outlier_std = outlier_std

    def run(self, dataset: Dataset) -> CheckResult:
        table = build_reliability_table(dataset)
        multi = {item: votes for item, votes in table.items() if len(votes) >= 2}
        annotators = sorted({a for votes in table.values() for a in votes})

        if not multi or len(annotators) < 2:
            return CheckResult(
                check=self.name,
                summary="no multiply-annotated items to measure agreement",
            )

        alpha = krippendorff_alpha([list(votes.values()) for votes in multi.values()])
        pair_kappas = self._pairwise_kappas(table, annotators)
        per_annotator = self._annotator_stats(table, multi, annotators, pair_kappas)

        issues: list[Issue] = []
        if not math.isnan(alpha) and alpha < self.alpha_threshold:
            issues.append(
                Issue(
                    check=self.name,
                    severity=Severity.WARNING,
                    message_key="finding.low_agreement",
                    message_params={"alpha": f"{alpha:.2f}"},
                    details={"krippendorff_alpha": round(alpha, 4)},
                )
            )
        issues.extend(self._outlier_issues(per_annotator))

        mean_kappa = sum(pair_kappas.values()) / len(pair_kappas) if pair_kappas else math.nan
        summary = (
            f"alpha {_fmt(alpha)}, mean pairwise kappa {_fmt(mean_kappa)}, "
            f"{len(multi)} multi-annotated items, {len(annotators)} annotators"
        )

        return CheckResult(
            check=self.name,
            issues=issues,
            summary=summary,
            metrics={
                "krippendorff_alpha": None if math.isnan(alpha) else round(alpha, 4),
                "mean_pairwise_kappa": None if math.isnan(mean_kappa) else round(mean_kappa, 4),
                "multi_annotated_items": len(multi),
                "pairwise_kappa": {f"{a}|{b}": round(k, 4) for (a, b), k in pair_kappas.items()},
                "annotators": {name: asdict(stats) for name, stats in per_annotator.items()},
            },
        )

    def _pairwise_kappas(
        self, table: dict[str, dict[str, str]], annotators: list[str]
    ) -> dict[tuple[str, str], float]:
        kappas: dict[tuple[str, str], float] = {}
        for a, b in combinations(annotators, 2):
            labels_a: list[str] = []
            labels_b: list[str] = []
            for votes in table.values():
                if a in votes and b in votes:
                    labels_a.append(votes[a])
                    labels_b.append(votes[b])
            if labels_a:
                kappa = cohen_kappa(labels_a, labels_b)
                if not math.isnan(kappa):
                    kappas[(a, b)] = kappa
        return kappas

    def _annotator_stats(
        self,
        table: dict[str, dict[str, str]],
        multi: dict[str, dict[str, str]],
        annotators: list[str],
        pair_kappas: dict[tuple[str, str], float],
    ) -> dict[str, AnnotatorStats]:
        stats: dict[str, AnnotatorStats] = {}
        for annotator in annotators:
            agree = 0
            comparable = 0
            for votes in multi.values():
                if annotator not in votes:
                    continue
                majority = _majority(list(votes.values()))
                if majority is None:
                    continue
                comparable += 1
                if votes[annotator] == majority:
                    agree += 1

            own_kappas = [k for (a, b), k in pair_kappas.items() if annotator in (a, b)]
            distribution = Counter(
                votes[annotator] for votes in table.values() if annotator in votes
            )
            stats[annotator] = AnnotatorStats(
                items=sum(1 for votes in table.values() if annotator in votes),
                comparable_items=comparable,
                majority_agreement=round(agree / comparable, 4) if comparable else None,
                mean_kappa=round(sum(own_kappas) / len(own_kappas), 4) if own_kappas else None,
                label_distribution=dict(distribution),
            )
        return stats

    def _outlier_issues(self, per_annotator: dict[str, AnnotatorStats]) -> list[Issue]:
        rates: dict[str, float] = {
            name: stats.majority_agreement
            for name, stats in per_annotator.items()
            if stats.majority_agreement is not None
            and stats.comparable_items >= self.outlier_min_items
        }
        if len(rates) < 3:
            return []

        values = list(rates.values())
        mean = sum(values) / len(values)
        spread = pstdev(values)
        if spread == 0.0:
            return []

        cutoff = mean - self.outlier_std * spread
        issues: list[Issue] = []
        for name, rate in sorted(rates.items()):
            if rate < cutoff:
                issues.append(
                    Issue(
                        check=self.name,
                        severity=Severity.WARNING,
                        message_key="finding.outlier_annotator",
                        message_params={
                            "annotator": name,
                            "rate": f"{rate:.0%}",
                            "mean": f"{mean:.0%}",
                        },
                        details={
                            "annotator": name,
                            "majority_agreement": rate,
                            "group_mean": round(mean, 4),
                        },
                    )
                )
        return issues


def _fmt(value: float) -> str:
    return "n/a" if math.isnan(value) else f"{value:.2f}"
