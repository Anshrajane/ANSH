"""MFTECmd-compatible NTFS $UsnJrnl ($J) CSV parser."""

from __future__ import annotations

import csv
import os
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from deca.models import NormalizedRecord
from deca.normalization.timestamps import normalize_timestamp

REQUIRED_USN_COLUMNS = {"Name", "EntryNumber", "UpdateTimestamp", "UpdateReasons"}


def _parse_int(val: Optional[str]) -> Optional[int]:
    if val is None or str(val).strip() == "":
        return None
    try:
        return int(str(val).strip())
    except ValueError:
        return None


def parse_usn_csv(file_path: str | Path, file_id: str) -> Tuple[List[NormalizedRecord], List[str], str]:
    """
    Parse an MFTECmd-generated NTFS USN Journal ($J) CSV export.
    """
    p = Path(file_path)
    warnings: List[str] = []
    records: List[NormalizedRecord] = []

    with open(p, "r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        if not reader.fieldnames:
            raise ValueError(f"USN Journal CSV '{p.name}' has no header row.")

        col_map: Dict[str, str] = {c.strip().lower(): c for c in reader.fieldnames if c}
        missing = [req for req in REQUIRED_USN_COLUMNS if req.lower() not in col_map]
        if missing:
            raise ValueError(
                f"USN Journal CSV '{p.name}' is missing required MFTECmd columns: {', '.join(missing)}"
            )

        for idx, raw_row in enumerate(reader, start=1):
            def get_val(name: str) -> str:
                actual = col_map.get(name.lower())
                return (raw_row.get(actual) or "").strip() if actual else ""

            entry_num = _parse_int(get_val("EntryNumber"))
            seq_num = _parse_int(get_val("SequenceNumber"))
            parent_entry = _parse_int(get_val("ParentEntryNumber"))
            parent_seq = _parse_int(get_val("ParentSequenceNumber"))
            usn = _parse_int(get_val("UpdateSequenceNumber"))
            name = get_val("Name")
            parent_path = get_val("ParentPath")
            reasons_raw = get_val("UpdateReasons")
            reasons_list = [r.strip() for r in reasons_raw.replace(";", "|").split("|") if r.strip()]

            ts_field = normalize_timestamp(
                get_val("UpdateTimestamp"),
                label="UpdateTimestamp",
                semantics="NTFS $UsnJrnl UpdateTimestamp (UTC)",
                hint="mftecmd_utc",
                assumed_utc_when_naive=True,
            )

            full_path = os.path.join(parent_path, name) if parent_path and name else (name or parent_path)

            records.append(
                NormalizedRecord(
                    record_id=f"{file_id}:USN:{usn if usn is not None else idx}:{entry_num}-{seq_num if seq_num is not None else 0}",
                    file_id=file_id,
                    artifact_name=p.name,
                    artifact_type="usn",
                    record_type="USNRecord",
                    primary_timestamp_utc=ts_field.utc_iso,
                    primary_timestamp_original=ts_field.original_value,
                    primary_timestamp_semantics=ts_field.semantics,
                    timestamps=[ts_field],
                    identifiers={
                        "UpdateSequenceNumber": usn,
                        "EntryNumber": entry_num,
                        "SequenceNumber": seq_num,
                        "FRN": f"{entry_num}-{seq_num}" if (entry_num is not None and seq_num is not None) else str(entry_num),
                        "ParentEntryNumber": parent_entry,
                        "ParentSequenceNumber": parent_seq,
                        "FileName": name,
                        "ParentPath": parent_path,
                        "TargetPath": full_path,
                    },
                    attributes={
                        "UpdateReasons": reasons_list,
                        "UpdateReasonsRaw": reasons_raw,
                        "FileAttributes": get_val("FileAttributes"),
                        "Extension": get_val("Extension") or Path(name).suffix,
                    },
                    raw_excerpt={k: v for k, v in raw_row.items() if v not in (None, "")},
                )
            )

    return records, warnings, "csv.DictReader (MFTECmd $UsnJrnl CSV)"
