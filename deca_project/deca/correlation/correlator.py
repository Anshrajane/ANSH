"""Deterministic cross-artifact correlator.

Links records across EVTX, Browser History, NTFS MFT, and USN Journal using:
1. NTFS File Reference Number (EntryNumber + SequenceNumber, and EntryNumber-level lineage).
2. Normalized Filename / TargetPath across Browser Downloads, MFT, USN, and EVTX.
3. Temporal proximity to high-significance audit/time events (e.g., Event IDs 1102, 4616, 104).
"""

from __future__ import annotations

from collections import defaultdict
from typing import Dict, List, Set

from deca.models import CorrelationGroup, NormalizedRecord
from deca.normalization.timestamps import parse_utc_datetime


def _norm_filename(name: str) -> str:
    return name.strip().replace("\\", "/").split("/")[-1].lower() if name else ""


def _summarize_record(rec: NormalizedRecord) -> Dict[str, object]:
    return {
        "record_id": rec.record_id,
        "artifact_name": rec.artifact_name,
        "artifact_type": rec.artifact_type,
        "record_type": rec.record_type,
        "primary_timestamp_utc": rec.primary_timestamp_utc,
        "primary_timestamp_original": rec.primary_timestamp_original,
        "identifiers": rec.identifiers,
        "attributes": rec.attributes,
    }


def correlate_records(records: List[NormalizedRecord]) -> List[CorrelationGroup]:
    """
    Build deterministic cross-artifact correlation groups.
    Only groups that span >= 2 distinct records or cross-artifact keys are emitted.
    """
    groups: List[CorrelationGroup] = []
    corr_counter = 1

    # 1. NTFS EntryNumber correlation (MFT <-> USN)
    by_entry: Dict[int, List[NormalizedRecord]] = defaultdict(list)
    for rec in records:
        if rec.artifact_type in {"mft", "usn"}:
            entry_num = rec.identifiers.get("EntryNumber")
            if isinstance(entry_num, int):
                by_entry[entry_num].append(rec)

    for entry_num, grp_recs in sorted(by_entry.items()):
        artifact_types = sorted({r.artifact_type for r in grp_recs})
        if len(artifact_types) >= 2 or len(grp_recs) >= 2:
            if len(artifact_types) >= 2:
                names = sorted({r.identifiers.get("FileName", "") for r in grp_recs if r.identifiers.get("FileName")})
                groups.append(
                    CorrelationGroup(
                        correlation_id=f"CORR-{corr_counter:04d}",
                        correlation_basis="ntfs_entry_number",
                        correlation_key=f"EntryNumber={entry_num}",
                        artifact_types=artifact_types,
                        record_ids=[r.record_id for r in grp_recs],
                        summary=(
                            f"NTFS EntryNumber {entry_num} linked across {', '.join(a.upper() for a in artifact_types)} "
                            f"({len(grp_recs)} records; names: {', '.join(names) or 'unknown'})."
                        ),
                        records_preview=[_summarize_record(r) for r in grp_recs[:12]],
                    )
                )
                corr_counter += 1

    # 2. Cross-artifact Filename / Target correlation (Browser Downloads, MFT, USN, EVTX)
    by_filename: Dict[str, List[NormalizedRecord]] = defaultdict(list)
    for rec in records:
        # Skip generic browser visits without file download/path semantics
        if rec.artifact_type == "browser" and rec.record_type != "BrowserDownload":
            continue
        fname = _norm_filename(str(rec.identifiers.get("FileName") or rec.identifiers.get("TargetPath") or ""))
        if fname:
            by_filename[fname].append(rec)

    for fname, grp_recs in sorted(by_filename.items()):
        artifact_types = sorted({r.artifact_type for r in grp_recs})
        if len(artifact_types) >= 2:
            groups.append(
                CorrelationGroup(
                    correlation_id=f"CORR-{corr_counter:04d}",
                    correlation_basis="filename_cross_artifact",
                    correlation_key=f"FileName={fname}",
                    artifact_types=artifact_types,
                    record_ids=[r.record_id for r in grp_recs],
                    summary=(
                        f"Object '{fname}' observed across {', '.join(a.upper() for a in artifact_types)} "
                        f"({len(grp_recs)} total records)."
                    ),
                    records_preview=[_summarize_record(r) for r in grp_recs[:12]],
                )
            )
            corr_counter += 1

    # 3. Audit / Time-change EVTX temporal proximity correlation (+/- 15 minutes)
    audit_events = [
        r
        for r in records
        if r.artifact_type == "evtx" and str(r.identifiers.get("EventID")) in {"1102", "104", "4616"}
    ]
    for ev in audit_events:
        ev_dt = parse_utc_datetime(ev.primary_timestamp_utc)
        if not ev_dt:
            continue
        nearby: List[NormalizedRecord] = [ev]
        seen_ids: Set[str] = {ev.record_id}
        for other in records:
            if other.record_id in seen_ids:
                continue
            other_dt = parse_utc_datetime(other.primary_timestamp_utc)
            if other_dt and abs((other_dt - ev_dt).total_seconds()) <= 900:
                nearby.append(other)
                seen_ids.add(other.record_id)
        artifact_types = sorted({r.artifact_type for r in nearby})
        if len(nearby) >= 2:
            groups.append(
                CorrelationGroup(
                    correlation_id=f"CORR-{corr_counter:04d}",
                    correlation_basis="temporal_audit_window",
                    correlation_key=f"EventID={ev.identifiers.get('EventID')}@{ev.primary_timestamp_utc}",
                    artifact_types=artifact_types,
                    record_ids=[r.record_id for r in nearby],
                    summary=(
                        f"EventID {ev.identifiers.get('EventID')} correlated with {len(nearby) - 1} records "
                        f"within ±15 minutes across {', '.join(a.upper() for a in artifact_types)}."
                    ),
                    records_preview=[_summarize_record(r) for r in nearby[:12]],
                )
            )
            corr_counter += 1

    return groups
