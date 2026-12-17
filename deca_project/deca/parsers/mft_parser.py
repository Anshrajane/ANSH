"""MFTECmd-compatible NTFS $MFT CSV parser."""

from __future__ import annotations

import csv
import os
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from deca.models import NormalizedRecord, TimestampField
from deca.normalization.timestamps import normalize_timestamp

REQUIRED_MFT_COLUMNS = {"EntryNumber", "SequenceNumber", "FileName"}

MFT_TIMESTAMP_SEMANTICS = {
    "Created0x10": "$STANDARD_INFORMATION (0x10) Created",
    "LastModified0x10": "$STANDARD_INFORMATION (0x10) LastModified",
    "LastRecordChange0x10": "$STANDARD_INFORMATION (0x10) MFT Record Change",
    "LastAccess0x10": "$STANDARD_INFORMATION (0x10) LastAccess",
    "Created0x30": "$FILE_NAME (0x30) Created",
    "LastModified0x30": "$FILE_NAME (0x30) LastModified",
    "LastRecordChange0x30": "$FILE_NAME (0x30) MFT Record Change",
    "LastAccess0x30": "$FILE_NAME (0x30) LastAccess",
}


def _parse_bool(val: Optional[str]) -> Optional[bool]:
    if val is None or str(val).strip() == "":
        return None
    s = str(val).strip().lower()
    if s in {"true", "1", "yes"}:
        return True
    if s in {"false", "0", "no"}:
        return False
    return None


def _parse_int(val: Optional[str]) -> Optional[int]:
    if val is None or str(val).strip() == "":
        return None
    try:
        return int(str(val).strip())
    except ValueError:
        return None


def parse_mft_csv(file_path: str | Path, file_id: str) -> Tuple[List[NormalizedRecord], List[str], str]:
    """
    Parse an MFTECmd-generated $MFT CSV export.
    Preserves both $STANDARD_INFORMATION (0x10) and $FILE_NAME (0x30) timestamps separately.
    """
    p = Path(file_path)
    warnings: List[str] = []
    records: List[NormalizedRecord] = []

    with open(p, "r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        if not reader.fieldnames:
            raise ValueError(f"MFT CSV '{p.name}' has no header row.")

        col_map: Dict[str, str] = {c.strip().lower(): c for c in reader.fieldnames if c}
        missing = [req for req in REQUIRED_MFT_COLUMNS if req.lower() not in col_map]
        if missing:
            raise ValueError(
                f"MFT CSV '{p.name}' is missing required MFTECmd columns: {', '.join(missing)}"
            )

        for idx, raw_row in enumerate(reader, start=1):
            def get_val(name: str) -> str:
                actual = col_map.get(name.lower())
                return (raw_row.get(actual) or "").strip() if actual else ""

            entry_num = _parse_int(get_val("EntryNumber"))
            seq_num = _parse_int(get_val("SequenceNumber"))
            parent_entry = _parse_int(get_val("ParentEntryNumber"))
            parent_seq = _parse_int(get_val("ParentSequenceNumber"))
            filename = get_val("FileName")
            parent_path = get_val("ParentPath")
            full_path = os.path.join(parent_path, filename) if parent_path and filename else (filename or parent_path)

            if entry_num is None:
                warnings.append(f"Row {idx}: missing integer EntryNumber; skipped.")
                continue

            ts_fields: List[TimestampField] = []
            ts_by_label: Dict[str, TimestampField] = {}
            for col_name, sem in MFT_TIMESTAMP_SEMANTICS.items():
                raw_ts = get_val(col_name)
                if raw_ts:
                    tf = normalize_timestamp(
                        raw_ts,
                        label=col_name,
                        semantics=sem,
                        hint="mftecmd_utc",
                        assumed_utc_when_naive=True,
                    )
                    ts_fields.append(tf)
                    ts_by_label[col_name] = tf

            primary_tf = ts_by_label.get("Created0x10") or ts_by_label.get("Created0x30") or (ts_fields[0] if ts_fields else None)

            file_size = _parse_int(get_val("FileSize"))
            in_use = _parse_bool(get_val("InUse"))
            is_dir = _parse_bool(get_val("IsDirectory"))

            records.append(
                NormalizedRecord(
                    record_id=f"{file_id}:MFT:{entry_num}-{seq_num if seq_num is not None else 0}:{idx}",
                    file_id=file_id,
                    artifact_name=p.name,
                    artifact_type="mft",
                    record_type="MFTEntry",
                    primary_timestamp_utc=primary_tf.utc_iso if primary_tf else None,
                    primary_timestamp_original=primary_tf.original_value if primary_tf else "",
                    primary_timestamp_semantics=primary_tf.semantics if primary_tf else "No MFT timestamp",
                    timestamps=ts_fields,
                    identifiers={
                        "EntryNumber": entry_num,
                        "SequenceNumber": seq_num,
                        "FRN": f"{entry_num}-{seq_num}" if seq_num is not None else str(entry_num),
                        "ParentEntryNumber": parent_entry,
                        "ParentSequenceNumber": parent_seq,
                        "FileName": filename,
                        "ParentPath": parent_path,
                        "TargetPath": full_path,
                    },
                    attributes={
                        "FileSize": file_size,
                        "InUse": in_use,
                        "IsDirectory": is_dir,
                        "Extension": get_val("Extension") or Path(filename).suffix,
                        "SiFlags": get_val("SiFlags"),
                        "TimestompedFlag": _parse_bool(get_val("Timestomped")),
                    },
                    raw_excerpt={k: v for k, v in raw_row.items() if v not in (None, "")},
                )
            )

    return records, warnings, "csv.DictReader (MFTECmd $MFT CSV)"
