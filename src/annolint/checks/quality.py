from __future__ import annotations

import re
from collections import Counter
from statistics import mean, pstdev

from ..dataset import Dataset
from ..models import CheckResult, Issue, Severity
from ..text import tokens
from .base import example_ref


class ClassImbalanceCheck:
    """Report the label distribution and flag severe class imbalance."""

    name = "class_imbalance"

    def __init__(self, ratio_threshold: float = 10.0) -> None:
        self.ratio_threshold = ratio_threshold

    def run(self, dataset: Dataset) -> CheckResult:
        counts = Counter(dataset.labels)
        if len(counts) < 2:
            return CheckResult(
                check=self.name,
                summary="not enough labeled classes to assess balance",
                metrics={"classes": len(counts)},
            )

        total = sum(counts.values())
        most = counts.most_common()
        majority_count = most[0][1]
        minority_label, minority_count = most[-1]
        ratio = majority_count / minority_count
        min_fraction = minority_count / total

        issues: list[Issue] = []
        if ratio >= self.ratio_threshold:
            issues.append(
                Issue(
                    check=self.name,
                    severity=Severity.WARNING,
                    message_key="finding.class_imbalance",
                    message_params={
                        "ratio": f"{ratio:.1f}",
                        "label": minority_label,
                        "count": minority_count,
                        "total": total,
                    },
                    details={"ratio": round(ratio, 2), "minority_label": minority_label},
                )
            )

        return CheckResult(
            check=self.name,
            issues=issues,
            summary=f"{len(counts)} classes, imbalance {ratio:.1f}:1",
            metrics={
                "classes": len(counts),
                "distribution": dict(counts),
                "imbalance_ratio": round(ratio, 4),
                "min_class_fraction": round(min_fraction, 4),
            },
        )


class LengthCheck:
    """Flag empty and very short inputs, and note length outliers."""

    name = "length"

    def __init__(self, short_tokens: int = 1, outlier_sigma: float = 3.0) -> None:
        self.short_tokens = short_tokens
        self.outlier_sigma = outlier_sigma

    def run(self, dataset: Dataset) -> CheckResult:
        lengths = [len(tokens(e.input)) for e in dataset]
        issues: list[Issue] = []

        for index, example in enumerate(dataset):
            ref = example_ref(example, index)
            length = lengths[index]
            if not example.input.strip():
                issues.append(
                    Issue(
                        check=self.name,
                        severity=Severity.ERROR,
                        message_key="finding.length_empty",
                        example_ids=[ref],
                    )
                )
            elif length <= self.short_tokens:
                key = "finding.length_short_one" if length == 1 else "finding.length_short_many"
                issues.append(
                    Issue(
                        check=self.name,
                        severity=Severity.WARNING,
                        message_key=key,
                        message_params={"count": length},
                        example_ids=[ref],
                    )
                )

        if len(lengths) >= 20:
            avg = mean(lengths)
            spread = pstdev(lengths)
            if spread > 0:
                cutoff = avg + self.outlier_sigma * spread
                for index, length in enumerate(lengths):
                    if length > cutoff:
                        issues.append(
                            Issue(
                                check=self.name,
                                severity=Severity.INFO,
                                message_key="finding.length_outlier",
                                message_params={"count": length, "mean": f"{avg:.0f}"},
                                example_ids=[example_ref(dataset[index], index)],
                            )
                        )

        return CheckResult(
            check=self.name,
            issues=issues,
            metrics={
                "mean_tokens": round(mean(lengths), 2) if lengths else 0,
                "min_tokens": min(lengths) if lengths else 0,
                "max_tokens": max(lengths) if lengths else 0,
            },
        )


def _luhn_valid(digits: str) -> bool:
    total = 0
    for i, ch in enumerate(reversed(digits)):
        d = int(ch)
        if i % 2 == 1:
            d *= 2
            if d > 9:
                d -= 9
        total += d
    return total % 10 == 0


_PII_PATTERNS = {
    "email": re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+"),
    "ssn": re.compile(r"(?<!\d)\d{3}-\d{2}-\d{4}(?!\d)"),
    "ip_address": re.compile(r"(?<!\d)(?:\d{1,3}\.){3}\d{1,3}(?!\d)"),
    "phone": re.compile(
        r"(?<!\w)(?:\+?\d{1,3}[\s.-]?)?\(?\d{3}\)?[\s.-]?\d{3}[\s.-]?\d{4}(?!\w)"
    ),
}
_CARD_PATTERN = re.compile(r"(?<!\d)(?:\d[ -]?){13,19}(?!\d)")


class PIICheck:
    """Flag inputs that match common personally identifiable patterns."""

    name = "pii"

    def run(self, dataset: Dataset) -> CheckResult:
        issues: list[Issue] = []
        totals: Counter[str] = Counter()

        for index, example in enumerate(dataset):
            found = sorted(
                {name for name, pattern in _PII_PATTERNS.items() if pattern.search(example.input)}
            )
            for match in _CARD_PATTERN.finditer(example.input):
                digits = re.sub(r"\D", "", match.group())
                if 13 <= len(digits) <= 19 and _luhn_valid(digits):
                    found.append("credit_card")
                    break
            if found:
                totals.update(found)
                issues.append(
                    Issue(
                        check=self.name,
                        severity=Severity.WARNING,
                        message_key="finding.pii",
                        message_params={"kinds": ", ".join(sorted(set(found)))},
                        example_ids=[example_ref(example, index)],
                        details={"kinds": sorted(set(found))},
                    )
                )

        return CheckResult(
            check=self.name,
            issues=issues,
            metrics={"by_kind": dict(totals)},
        )
