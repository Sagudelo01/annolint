from __future__ import annotations

from collections import defaultdict

from ..dataset import Dataset
from ..models import CheckResult, Issue, Severity
from ..text import jaccard, normalize
from .base import build_blocking, different_annotators, example_ref


class ExactDuplicateCheck:
    """Flag groups of examples whose inputs are identical after normalization.

    When examples carry an annotator, inputs are grouped per annotator, so the
    same item labeled by several people is not counted as a duplicate; only a
    single annotator repeating an input is.
    """

    name = "exact_duplicates"

    def run(self, dataset: Dataset) -> CheckResult:
        groups: dict[tuple[str, str | None], list[str]] = defaultdict(list)
        for index, example in enumerate(dataset):
            key = (normalize(example.input), example.annotator)
            groups[key].append(example_ref(example, index))

        issues: list[Issue] = []
        redundant = 0
        for (_, annotator), refs in groups.items():
            if len(refs) > 1:
                redundant += len(refs) - 1
                params: dict[str, object] = {"count": len(refs)}
                details = {}
                if annotator is not None:
                    msg_key = "finding.exact_duplicates_annotator"
                    params["annotator"] = annotator
                    details["annotator"] = annotator
                else:
                    msg_key = "finding.exact_duplicates"
                issues.append(
                    Issue(
                        check=self.name,
                        severity=Severity.WARNING,
                        message_key=msg_key,
                        message_params=params,
                        example_ids=refs,
                        details=details,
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
            if different_annotators(dataset[a], dataset[b]):
                continue  # same item seen by different annotators
            score = jaccard(block.signatures[a], block.signatures[b])
            if score >= self.threshold:
                issues.append(
                    Issue(
                        check=self.name,
                        severity=Severity.WARNING,
                        message_key="finding.near_duplicates",
                        message_params={"percent": f"{score:.0%}"},
                        example_ids=[example_ref(dataset[a], a), example_ref(dataset[b], b)],
                        details={"similarity": round(score, 4)},
                    )
                )

        return CheckResult(
            check=self.name,
            issues=issues,
            metrics={"near_duplicate_pairs": len(issues), "threshold": self.threshold},
        )
