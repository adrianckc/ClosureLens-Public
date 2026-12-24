"""Compatibility imports for users of the original quality module."""

from closurelens_review.quality import (
    Decision,
    Gap,
    Statement,
    Strict,
    audit,
    detection_context,
    digest,
    merge_gaps,
    trail,
)

__all__ = [
    "Decision",
    "Gap",
    "Statement",
    "Strict",
    "audit",
    "detection_context",
    "digest",
    "merge_gaps",
    "trail",
]
