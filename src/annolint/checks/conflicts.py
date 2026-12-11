from __future__ import annotations

from collections import defaultdict

from ..dataset import Dataset
from ..models import CheckResult, Issue, Severity
from ..text import jaccard, normalize
from .base import build_blocking, different_annotators, example_ref


class LabelConflictCheck:
    """Flag identical inputs that carry more than one distinct label.

    When examples carry an annotator, inputs are grouped per annotator, so
    disagreement between annotators on the same item is left to the agreement
    check; only a single annotator contradicting themselves is flagged here.
    """

    name = "label_conflicts"

    def run(self, dataset: Dataset) -> CheckResult:
        groups: dict[tuple[str, str | None], list[tuple[str, str]]] = defaultdict(list)
        for index, example in enumerate(dataset):
            if example.label is None:
                continue
            key = (normalize(example.input), example.annotator)
            groups[key].append((example_ref(example, index), example.label))

        issues: list[Issue] = []
        for (_, annotator), members in groups.items():
            labels = {label for _, label in members}
            if len(labels) > 1:
                params: dict[str, object] = {
                    "count": len(labels),
                    "labels": ", ".join(sorted(labels)),
                }
                details: dict[str, object] = {"labels": sorted(labels)}
                if annotator is not None:
                    msg_key = "finding.label_conflicts_annotator"
                    params["annotator"] = annotator
                    details["annotator"] = annotator
                else:
                    msg_key = "finding.label_conflicts"
                issues.append(
                    Issue(
                        check=self.name,
                        severity=Severity.ERROR,
                        message_key=msg_key,
                        message_params=params,
                        example_ids=[ref for ref, _ in members],
                        details=details,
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
            if different_annotators(ex_a, ex_b):
                continue  # disagreement across annotators, measured by agreement check
            score = jaccard(block.signatures[a], block.signatures[b])
            if score >= self.threshold:
                issues.append(
                    Issue(
                        check=self.name,
                        severity=Severity.ERROR,
                        message_key="finding.near_label_conflicts",
                        message_params={
                            "percent": f"{score:.0%}",
                            "label_a": ex_a.label,
                            "label_b": ex_b.label,
                        },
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
