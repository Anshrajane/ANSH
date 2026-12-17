"""CSV report generators for DECA findings and normalized UTC timeline."""

from __future__ import annotations

import csv
import io
import json
from typing import Any, Dict, List


def generate_findings_csv(findings: List[Dict[str, Any]]) -> str:
    """Export findings list to RFC-4180 CSV string."""
    buf = io.StringIO()
    fieldnames = [
        "finding_id",
        "rule_id",
        "category",
        "classification",
        "severity",
        "examiner_status",
        "artifact_names",
        "related_record_ids",
        "original_timestamps",
        "utc_timestamps",
        "detected_inconsistency",
        "explanation",
    ]
    writer = csv.DictWriter(buf, fieldnames=fieldnames)
    writer.writeheader()
    for f in findings:
        writer.writerow(
            {
                "finding_id": f.get("finding_id", ""),
                "rule_id": f.get("rule_id", ""),
                "category": f.get("category", ""),
                "classification": f.get("classification", ""),
                "severity": f.get("severity", ""),
                "examiner_status": f.get("examiner_status", "Unverified"),
                "artifact_names": "; ".join(f.get("artifact_names", [])),
                "related_record_ids": "; ".join(f.get("related_record_ids", [])),
                "original_timestamps": json.dumps(f.get("original_timestamps", []), ensure_ascii=False),
                "utc_timestamps": json.dumps(f.get("utc_timestamps", []), ensure_ascii=False),
                "detected_inconsistency": f.get("detected_inconsistency", ""),
                "explanation": f.get("explanation", ""),
            }
        )
    return buf.getvalue()


def generate_timeline_csv(records: List[Dict[str, Any]]) -> str:
    """Export normalized UTC timeline records to CSV."""
    buf = io.StringIO()
    fieldnames = [
        "record_id",
        "primary_timestamp_utc",
        "primary_timestamp_original",
        "primary_timestamp_semantics",
        "artifact_type",
        "artifact_name",
        "record_type",
        "identifiers",
        "attributes",
    ]
    writer = csv.DictWriter(buf, fieldnames=fieldnames)
    writer.writeheader()
    sorted_recs = sorted(records, key=lambda r: r.get("primary_timestamp_utc") or "9999")
    for r in sorted_recs:
        writer.writerow(
            {
                "record_id": r.get("record_id", ""),
                "primary_timestamp_utc": r.get("primary_timestamp_utc") or "",
                "primary_timestamp_original": r.get("primary_timestamp_original", ""),
                "primary_timestamp_semantics": r.get("primary_timestamp_semantics", ""),
                "artifact_type": r.get("artifact_type", ""),
                "artifact_name": r.get("artifact_name", ""),
                "record_type": r.get("record_type", ""),
                "identifiers": json.dumps(r.get("identifiers", {}), ensure_ascii=False),
                "attributes": json.dumps(r.get("attributes", {}), ensure_ascii=False),
            }
        )
    return buf.getvalue()
