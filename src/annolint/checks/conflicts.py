from __future__ import annotations

from collections import defaultdict

from ..dataset import Dataset
from ..models import CheckResult, Issue, Severity
from ..text import jaccard, normalize
from .base import build_blocking, example_ref


class LabelConflictCheck:
    """Flag identical inputs that carry more than one distinct label."""

    name = "label_conflicts"

    def run(self, dataset: Dataset) -> CheckResult:
        groups: dict[str, list[tuple[str, str]]] = defaultdict(list)
        for index, example in enumerate(dataset):
            if example.label is None:
                continue
            groups[normalize(example.input)].append((example_ref(example, index), example.label))

        issues: list[Issue] = []
        for members in groups.values():
            labels = {label for _, label in members}
            if len(labels) > 1:
                issues.append(
                    Issue(
                        check=self.name,
                        severity=Severity.ERROR,
                        message=(
                            f"identical input labeled {len(labels)} different ways: "
                            + ", ".join(sorted(labels))
                        ),
                        example_ids=[ref for ref, _ in members],
                        details={"labels": sorted(labels)},
                    )
                )

        return CheckResult(
            check=self.name,
            issues=issues,
            metrics={"conflicting_groups": len(issues)},
        )


class NearLabelConflictCheck:
    """Flag near-identical inputs that disagree on their label.

    These often point to genuine annotation drift rather than true ambiguity
    in the data, and are easy to miss by eye.
    """

    name = "near_label_conflicts"

    def __init__(self, threshold: float = 0.85, shingle_size: int = 3) -> None:
        if not 0.0 < threshold <= 1.0:
            raise ValueError("threshold must be in (0, 1]")
        self.threshold = threshold
        self.shingle_size = shingle_size

    def run(self, dataset: Dataset) -> CheckResult:
        block = build_blocking(dataset, self.shingle_size)
        issues: list[Issue] = []
        for a, b in block.candidates:
            ex_a, ex_b = dataset[a], dataset[b]
            if ex_a.label is None or ex_b.label is None or ex_a.label == ex_b.label:
                continue
            if block.normals[a] == block.normals[b]:
                continue  # exact conflict, reported by LabelConflictCheck
            score = jaccard(block.signatures[a], block.signatures[b])
            if score >= self.threshold:
                issues.append(
                    Issue(
                        check=self.name,
                        severity=Severity.ERROR,
                        message=(
                            f"{score:.0%}-similar inputs disagree: "
                            f"{ex_a.label!r} vs {ex_b.label!r}"
                        ),
                        example_ids=[example_ref(ex_a, a), example_ref(ex_b, b)],
                        details={
                            "similarity": round(score, 4),
                            "labels": [ex_a.label, ex_b.label],
                        },
                    )
                )

        return CheckResult(
            check=self.name,
            issues=issues,
            metrics={"near_conflict_pairs": len(issues), "threshold": self.threshold},
        )
