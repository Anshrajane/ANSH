"""End-to-end DECA deterministic forensic analysis pipeline."""

from __future__ import annotations

import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

from deca import INVESTIGATIVE_WARNING
from deca.correlation.correlator import correlate_records
from deca.hashing import compute_sha256_file, validate_evidence_file
from deca.models import EvidenceFileMeta, NormalizedRecord
from deca.parsers import parse_browser_sqlite, parse_evtx_file, parse_mft_csv, parse_usn_csv
from deca.rules.base import CLASS_CONFIRMED, CLASS_INSUFFICIENT, CLASS_POTENTIAL
from deca.rules.engine import run_rule_engine


def run_analysis(file_paths: List[str | Path]) -> Dict[str, Any]:
    """
    Execute the complete DECA forensic pipeline on read-only evidence files:
    Validation & SHA-256 -> Extraction -> UTC Normalization -> Correlation -> Rule Engine -> Summary.
    """
    t0 = time.perf_counter()
    started_utc = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    files_meta: List[EvidenceFileMeta] = []
    all_records: List[NormalizedRecord] = []

    for idx, raw_path in enumerate(file_paths, start=1):
        p = Path(raw_path)
        file_id = f"EVD-{idx:03d}"
        is_valid, artifact_type, size_bytes, msg = validate_evidence_file(p)
        sha256 = compute_sha256_file(p) if p.exists() and p.is_file() else ""

        if not is_valid:
            files_meta.append(
                EvidenceFileMeta(
                    file_id=file_id,
                    filename=p.name,
                    artifact_type=artifact_type,
                    size_bytes=size_bytes,
                    sha256=sha256,
                    ingested_utc=started_utc,
                    status="error",
                    records_extracted=0,
                    error_message=msg,
                )
            )
            continue

        try:
            if artifact_type in {"evtx", "evtx_xml"}:
                recs, warns, parser_used = parse_evtx_file(p, file_id, artifact_type)
            elif artifact_type == "browser_sqlite":
                recs, warns, parser_used = parse_browser_sqlite(p, file_id)
            elif artifact_type == "mft_csv":
                recs, warns, parser_used = parse_mft_csv(p, file_id)
            elif artifact_type == "usn_csv":
                recs, warns, parser_used = parse_usn_csv(p, file_id)
            else:
                raise ValueError(f"Unsupported artifact type: {artifact_type}")

            all_records.extend(recs)
            files_meta.append(
                EvidenceFileMeta(
                    file_id=file_id,
                    filename=p.name,
                    artifact_type=artifact_type,
                    size_bytes=size_bytes,
                    sha256=sha256,
                    ingested_utc=started_utc,
                    status="warning" if warns else "parsed",
                    records_extracted=len(recs),
                    warnings=warns,
                    parser_used=parser_used,
                )
            )
        except Exception as exc:
            files_meta.append(
                EvidenceFileMeta(
                    file_id=file_id,
                    filename=p.name,
                    artifact_type=artifact_type,
                    size_bytes=size_bytes,
                    sha256=sha256,
                    ingested_utc=started_utc,
                    status="error",
                    records_extracted=0,
                    error_message=str(exc),
                )
            )

    correlations = correlate_records(all_records)
    findings, rule_summaries = run_rule_engine(all_records, correlations)

    elapsed_ms = round((time.perf_counter() - t0) * 1000, 2)

    confirmed_cnt = sum(1 for f in findings if f.classification == CLASS_CONFIRMED)
    potential_cnt = sum(1 for f in findings if f.classification == CLASS_POTENTIAL)
    insufficient_cnt = sum(1 for f in findings if f.classification == CLASS_INSUFFICIENT)
    executed_rules = sum(1 for r in rule_summaries if r.executed)

    summary = {
        "started_utc": started_utc,
        "files_uploaded": len(files_meta),
        "files_parsed": sum(1 for fm in files_meta if fm.status in {"parsed", "warning"}),
        "files_errored": sum(1 for fm in files_meta if fm.status == "error"),
        "records_extracted": len(all_records),
        "records_correlated": len(correlations),
        "rules_executed": executed_rules,
        "rules_total": len(rule_summaries),
        "confirmed_inconsistencies": confirmed_cnt,
        "potential_inconsistencies": potential_cnt,
        "insufficient_evidence": insufficient_cnt,
        "processing_time_ms": elapsed_ms,
        "investigative_warning": INVESTIGATIVE_WARNING,
    }

    return {
        "summary": summary,
        "files": [f.to_dict() for f in files_meta],
        "records": [r.to_dict() for r in all_records],
        "correlations": [c.to_dict() for c in correlations],
        "findings": [f.to_dict() for f in findings],
        "rules": [r.to_dict() for r in rule_summaries],
    }
