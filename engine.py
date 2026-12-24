"""Compatibility API for ClosureLens. Vendor-specific imports stay in the host."""

import csv
import io
import json

from adapters import decode
from closurelens_review.core import (
    NAME,
    POLICIES,
    RELEASE,
    VOCABULARY,
    Case,
    Claim,
    Decision,
    Event,
    Evidence,
    Gap,
    MailContext,
    MailProof,
    Statement,
    Strict,
    analyze,
    assess,
    audit,
    detection_context,
    gaps,
    merge_gaps,
    trail,
)
from formats import PROFILES, project

PORT = 8766
__all__ = [
    "IMPORTS",
    "NAME",
    "POLICIES",
    "PORT",
    "PROFILES",
    "RELEASE",
    "VOCABULARY",
    "Case",
    "Claim",
    "Decision",
    "Event",
    "Evidence",
    "Gap",
    "MailContext",
    "MailProof",
    "Statement",
    "Strict",
    "analyze",
    "apply_import",
    "assess",
    "audit",
    "detection_context",
    "gaps",
    "merge_gaps",
    "trail",
]

IMPORTS = {
    "evidence": {
        "fields": {"id": "str", "time": "clock", "action": "str"},
        "settings": {
            "id": "E3",
            "source": "authentication",
            "start": "2026-12-01T10:00:00Z",
            "end": "2026-12-01T10:05:00Z",
            "received": "2026-12-01T10:12:00Z",
            "status": "partial",
            "actions": {},
        },
    }
}


def check_empty_columns(upload, audit, doc):
    """Validate the declared schema even when there is no first row to project."""
    columns = []
    if audit["format"] == "CSV":
        columns.append(next(csv.reader(io.StringIO(upload.data.lstrip("\ufeff")), strict=True)))
    elif audit["format"] == "Log Analytics table":
        columns.extend(
            t["columns"] for t in doc["tables"] if not upload.table or t.get("name") == upload.table
        )
    elif audit["format"] == "Splunk search":
        chunks = doc if isinstance(doc, list) else [doc]
        columns.extend(chunk["fields"] for chunk in chunks if "fields" in chunk)
    for group in columns:
        if not isinstance(group, list):
            raise ValueError("Check the empty export schema")
        names = [col.get("name") if isinstance(col, dict) else col for col in group]
        if not all(isinstance(n, str) and n.strip() for n in names) or len(names) != len(set(names)):
            raise ValueError("Use distinct, named columns for an empty export")
        if upload.profile == "qradar" and any(n.casefold() == "devicetime" for n in names):
            names.append("deviceTime")
        if not set(audit["mapping"].values()).issubset(names):
            raise ValueError("Empty export does not include the mapped columns")


def apply_import(case, upload):
    events, audit = project(upload, IMPORTS)
    # The shared projection discards unmapped fields. Validate the full nested
    # JSON export as well, without changing the seven pinned adapter contracts.
    doc = None
    if upload.data.lstrip("\ufeff").lstrip().startswith(("[", "{")):
        doc, _ = decode(upload.data)
        json.dumps(doc, allow_nan=False)
    if not events:
        check_empty_columns(upload, audit, doc)
    settings = dict(upload.settings)
    values = settings.pop("actions", {})
    if not isinstance(values, dict):
        raise ValueError("Use an explicit action map")
    for e in events:
        e["action"] = values.get(e["action"], e["action"])
    if audit["warnings"]:
        settings["status"] = "truncated"
    if set(settings) != {"id", "source", "start", "end", "received", "status"}:
        raise ValueError("Supply evidence ID, source, interval, receipt and query status")
    record = dict(settings, events=events, profile=upload.profile, import_hash=audit["file_sha256"])
    return {**case, "evidence": [*case["evidence"], record]}, audit
