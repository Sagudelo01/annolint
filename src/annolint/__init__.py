from __future__ import annotations

from .audit import audit
from .checks import (
    Check,
    ExactDuplicateCheck,
    LabelConflictCheck,
    NearDuplicateCheck,
    NearLabelConflictCheck,
    default_checks,
)
from .dataset import Dataset, DatasetError, load_dataset
from .models import CheckResult, Example, Issue, Severity
from .report import AuditReport

__version__ = "0.1.0"

__all__ = [
    "AuditReport",
    "Check",
    "CheckResult",
    "Dataset",
    "DatasetError",
    "Example",
    "ExactDuplicateCheck",
    "Issue",
    "LabelConflictCheck",
    "NearDuplicateCheck",
    "NearLabelConflictCheck",
    "Severity",
    "audit",
    "default_checks",
    "load_dataset",
]
