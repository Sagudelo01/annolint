from __future__ import annotations

from .audit import audit
from .checks import (
    AnnotatorAgreementCheck,
    AnnotatorStats,
    Check,
    ClassImbalanceCheck,
    ExactDuplicateCheck,
    LabelConflictCheck,
    LengthCheck,
    NearDuplicateCheck,
    NearLabelConflictCheck,
    PIICheck,
    default_checks,
)
from .dataset import Dataset, DatasetError, load_dataset
from .metrics import build_reliability_table, cohen_kappa, krippendorff_alpha
from .models import CheckResult, Example, Issue, Severity
from .render import report_to_dict, to_html, to_json, to_markdown
from .report import AuditReport
from .scoring import QualityScore, score_report

__version__ = "0.1.0"

__all__ = [
    "AnnotatorAgreementCheck",
    "AnnotatorStats",
    "AuditReport",
    "Check",
    "CheckResult",
    "ClassImbalanceCheck",
    "Dataset",
    "DatasetError",
    "Example",
    "ExactDuplicateCheck",
    "Issue",
    "LabelConflictCheck",
    "LengthCheck",
    "NearDuplicateCheck",
    "NearLabelConflictCheck",
    "PIICheck",
    "QualityScore",
    "Severity",
    "audit",
    "build_reliability_table",
    "cohen_kappa",
    "default_checks",
    "krippendorff_alpha",
    "load_dataset",
    "report_to_dict",
    "score_report",
    "to_html",
    "to_json",
    "to_markdown",
]
