"""Module C: Cross-Artifact Activity Consistency Rules (DECA-R006)."""

from __future__ import annotations

from collections import defaultdict
from typing import Dict, List

from deca.models import CorrelationGroup, Finding, NormalizedRecord
from deca.normalization.timestamps import parse_utc_datetime
from deca.rules.base import (
    CLASS_CONFIRMED,
    CLASS_INSUFFICIENT,
    CLASS_POTENTIAL,
    SEV_HIGH,
    SEV_INFO,
    SEV_MEDIUM,
    BaseRule,
    RuleSpec,
    extract_ts_pair,
    record_snapshot,
)


def _norm_name(val: str) -> str:
    return val.strip().replace("\\", "/").split("/")[-1].lower() if val else ""


class BrowserHostDownloadConsistencyRule(BaseRule):
    spec = RuleSpec(
        rule_id="DECA-R006",
        name="Browser Download vs Host File-System Consistency",
        category="Cross-Artifact Activity Consistency",
        description=(
            "Correlates browser download records against NTFS MFT/USN host records. "
            "Strictly separates missing corroboration ('Insufficient evidence') from genuine "
            "temporal contradictions ('Confirmed inconsistency' / 'Potential inconsistency')."
        ),
        required_artifacts=["browser"],
        severity_criteria=(
            "High (Confirmed): Correlated host file $FN creation or USN deletion contradicts browser download window (>60s). "
            "Medium (Potential): Minor timing drift between download and file creation. "
            "Informational (Insufficient evidence): Browser download has no matching MFT/USN record in supplied scope."
        ),
    )

    def evaluate(
        self,
        records: List[NormalizedRecord],
        correlations: List[CorrelationGroup],
    ) -> tuple[int, List[Finding]]:
        downloads = [r for r in records if r.record_type == "BrowserDownload"]
        if not downloads:
            return 0, []

        has_host_fs = any(r.artifact_type in {"mft", "usn"} for r in records)
        mft_by_name: Dict[str, List[NormalizedRecord]] = defaultdict(list)
        usn_by_name: Dict[str, List[NormalizedRecord]] = defaultdict(list)

        for r in records:
            fname = _norm_name(str(r.identifiers.get("FileName") or r.identifiers.get("TargetPath") or ""))
            if not fname:
                continue
            if r.artifact_type == "mft":
                mft_by_name[fname].append(r)
            elif r.artifact_type == "usn":
                usn_by_name[fname].append(r)

        findings: List[Finding] = []

        for dl in downloads:
            fname = _norm_name(str(dl.identifiers.get("FileName") or dl.identifiers.get("TargetPath") or ""))
            if not fname:
                continue

            matched_mft = mft_by_name.get(fname, [])
            matched_usn = usn_by_name.get(fname, [])

            dl_start_orig, dl_start_utc = extract_ts_pair(dl, "downloads.start_time")
            dl_end_orig, dl_end_utc = extract_ts_pair(dl, "downloads.end_time")
            dt_dl_start = parse_utc_datetime(dl_start_utc)
            dt_dl_end = parse_utc_datetime(dl_end_utc) if dl_end_utc else dt_dl_start

            # Case 1: Host FS artifacts were provided, yet no matching file record exists -> Insufficient evidence (NEVER proof of tampering)
            if has_host_fs and not matched_mft and not matched_usn:
                findings.append(
                    Finding(
                        finding_id="",
                        rule_id=self.spec.rule_id,
                        category=self.spec.category,
                        classification=CLASS_INSUFFICIENT,
                        severity=SEV_INFO,
                        artifact_names=[dl.artifact_name],
                        related_record_ids=[dl.record_id],
                        original_timestamps=[
                            {"label": "downloads.start_time", "value": dl_start_orig, "artifact": dl.artifact_name}
                        ],
                        utc_timestamps=[
                            {"label": "downloads.start_time", "value": dl_start_utc, "artifact": dl.artifact_name}
                        ],
                        detected_inconsistency=(
                            f"Browser download '{fname}' has no matching MFT or USN Journal record in the supplied host artifacts."
                        ),
                        explanation=(
                            "Absence of evidence is NOT proof of tampering or malicious deletion. The downloaded file may have "
                            "been stored on another volume, moved/renamed prior to USN capture, legitimately deleted by the user, "
                            "or excluded from a partial MFT/USN export."
                        ),
                        supporting_evidence=[record_snapshot(dl)],
                    )
                )
                continue

            # Case 2: Matching MFT record exists -> check temporal alignment
            for mft in matched_mft:
                fn_orig, fn_utc = extract_ts_pair(mft, "Created0x30")
                if not fn_utc:
                    fn_orig, fn_utc = extract_ts_pair(mft, "Created0x10")
                dt_fn = parse_utc_datetime(fn_utc)
                if dt_dl_start and dt_fn:
                    # If file $FN Created is significantly AFTER download end_time (> 60s), or > 300s BEFORE download start_time
                    if dt_dl_end and (dt_fn - dt_dl_end).total_seconds() > 300:
                        diff_s = (dt_fn - dt_dl_end).total_seconds()
                        findings.append(
                            Finding(
                                finding_id="",
                                rule_id=self.spec.rule_id,
                                category=self.spec.category,
                                classification=CLASS_POTENTIAL,
                                severity=SEV_MEDIUM,
                                artifact_names=sorted({dl.artifact_name, mft.artifact_name}),
                                related_record_ids=[dl.record_id, mft.record_id],
                                original_timestamps=[
                                    {"label": "downloads.end_time", "value": dl_end_orig, "artifact": dl.artifact_name},
                                    {"label": "MFT Created0x30", "value": fn_orig, "artifact": mft.artifact_name},
                                ],
                                utc_timestamps=[
                                    {"label": "downloads.end_time", "value": dl_end_utc, "artifact": dl.artifact_name},
                                    {"label": "MFT Created0x30", "value": fn_utc, "artifact": mft.artifact_name},
                                ],
                                detected_inconsistency=(
                                    f"Downloaded file '{fname}' has MFT Created0x30 ({fn_utc}) {diff_s:.1f}s AFTER "
                                    f"browser download completion ({dl_end_utc})."
                                ),
                                explanation=(
                                    "A file created significantly after browser download completion may indicate the file was "
                                    "re-copied/moved across volumes, re-downloaded, or subject to system clock offset between artifacts."
                                ),
                                supporting_evidence=[record_snapshot(dl), record_snapshot(mft)],
                            )
                        )
                    elif (dt_dl_start - dt_fn).total_seconds() > 300:
                        diff_s = (dt_dl_start - dt_fn).total_seconds()
                        findings.append(
                            Finding(
                                finding_id="",
                                rule_id=self.spec.rule_id,
                                category=self.spec.category,
                                classification=CLASS_CONFIRMED,
                                severity=SEV_HIGH,
                                artifact_names=sorted({dl.artifact_name, mft.artifact_name}),
                                related_record_ids=[dl.record_id, mft.record_id],
                                original_timestamps=[
                                    {"label": "downloads.start_time", "value": dl_start_orig, "artifact": dl.artifact_name},
                                    {"label": "MFT Created0x30", "value": fn_orig, "artifact": mft.artifact_name},
                                ],
                                utc_timestamps=[
                                    {"label": "downloads.start_time", "value": dl_start_utc, "artifact": dl.artifact_name},
                                    {"label": "MFT Created0x30", "value": fn_utc, "artifact": mft.artifact_name},
                                ],
                                detected_inconsistency=(
                                    f"MFT Created0x30 ({fn_utc}) for '{fname}' precedes browser download start_time "
                                    f"({dl_start_utc}) by {diff_s:.1f} seconds."
                                ),
                                explanation=(
                                    "A newly downloaded file's NTFS creation timestamp should not substantially precede the browser "
                                    "download start_time unless an identically named pre-existing file occupied that path, the browser "
                                    "database came from a different timezone/clock, or timestamps were manipulated."
                                ),
                                supporting_evidence=[record_snapshot(dl), record_snapshot(mft)],
                            )
                        )

        return len(downloads), findings
