from __future__ import annotations

from .annotators import AnnotatorAgreementCheck, AnnotatorStats
from .base import Blocking, Check, build_blocking, different_annotators, example_ref
from .conflicts import LabelConflictCheck, NearLabelConflictCheck
from .duplicates import ExactDuplicateCheck, NearDuplicateCheck
from .quality import ClassImbalanceCheck, LengthCheck, PIICheck

__all__ = [
    "AnnotatorAgreementCheck",
    "AnnotatorStats",
    "Blocking",
    "Check",
    "ClassImbalanceCheck",
    "ExactDuplicateCheck",
    "LabelConflictCheck",
    "LengthCheck",
    "NearDuplicateCheck",
    "NearLabelConflictCheck",
    "PIICheck",
    "build_blocking",
    "default_checks",
    "different_annotators",
    "example_ref",
]


def default_checks() -> list[Check]:
    """The checks run by :func:`annolint.audit` when none are given."""
    return [
        ExactDuplicateCheck(),
        NearDuplicateCheck(),
        LabelConflictCheck(),
        NearLabelConflictCheck(),
        ClassImbalanceCheck(),
        LengthCheck(),
        PIICheck(),
        AnnotatorAgreementCheck(),
    ]
