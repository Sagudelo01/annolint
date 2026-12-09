from __future__ import annotations

from .annotators import AnnotatorAgreementCheck, AnnotatorStats
from .base import Blocking, Check, build_blocking, example_ref
from .conflicts import LabelConflictCheck, NearLabelConflictCheck
from .duplicates import ExactDuplicateCheck, NearDuplicateCheck

__all__ = [
    "AnnotatorAgreementCheck",
    "AnnotatorStats",
    "Blocking",
    "Check",
    "ExactDuplicateCheck",
    "LabelConflictCheck",
    "NearDuplicateCheck",
    "NearLabelConflictCheck",
    "build_blocking",
    "default_checks",
    "example_ref",
]


def default_checks() -> list[Check]:
    """The checks run by :func:`annolint.audit` when none are given."""
    return [
        ExactDuplicateCheck(),
        NearDuplicateCheck(),
        LabelConflictCheck(),
        NearLabelConflictCheck(),
        AnnotatorAgreementCheck(),
    ]
