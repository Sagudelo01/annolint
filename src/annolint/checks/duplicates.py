from __future__ import annotations

from collections import defaultdict

from ..dataset import Dataset
from ..models import CheckResult, Issue, Severity
from ..text import jaccard, normalize
from .base import build_blocking, example_ref


class ExactDuplicateCheck:
    """Flag groups of examples whose inputs are identical after normalization."""

    name = "exact_duplicates"

    def run(self, dataset: Dataset) -> CheckResult:
        groups: dict[str, list[str]] = defaultdict(list)
        for index, example in enumerate(dataset):
            groups[normalize(example.input)].append(example_ref(example, index))

        issues: list[Issue] = []
        redundant = 0
        for refs in groups.values():
            if len(refs) > 1:
                redundant += len(refs) - 1
                issues.append(
                    Issue(
                        check=self.name,
                        severity=Severity.WARNING,
                        message=f"{len(refs)} examples share an identical input",
                        example_ids=refs,
                    )
                )

        return CheckResult(
            check=self.name,
            issues=issues,
            metrics={"duplicate_groups": len(issues), "redundant_examples": redundant},
        )


class NearDuplicateCheck:
    """Flag pairs of examples with highly similar but non-identical inputs."""

    name = "near_duplicates"

    def __init__(self, threshold: float = 0.85, shingle_size: int = 3) -> None:
        if not 0.0 < threshold <= 1.0:
            raise ValueError("threshold must be in (0, 1]")
        self.threshold = threshold
        self.shingle_size = shingle_size

    def run(self, dataset: Dataset) -> CheckResult:
        block = build_blocking(dataset, self.shingle_size)
        issues: list[Issue] = []
        for a, b in block.candidates:
            if block.normals[a] == block.normals[b]:
                continue  # exact duplicate, reported by ExactDuplicateCheck
            score = jaccard(block.signatures[a], block.signatures[b])
            if score >= self.threshold:
                issues.append(
                    Issue(
                        check=self.name,
                        severity=Severity.WARNING,
                        message=f"inputs are {score:.0%} similar",
                        example_ids=[example_ref(dataset[a], a), example_ref(dataset[b], b)],
                        details={"similarity": round(score, 4)},
                    )
                )

        return CheckResult(
            check=self.name,
            issues=issues,
            metrics={"near_duplicate_pairs": len(issues), "threshold": self.threshold},
        )
