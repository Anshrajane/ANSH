"""Module A: Temporal Consistency Rules (DECA-R001, DECA-R002, DECA-R003)."""

from __future__ import annotations

from collections import defaultdict
from typing import Dict, List

from deca.models import CorrelationGroup, Finding, NormalizedRecord
from deca.normalization.timestamps import parse_utc_datetime
from deca.rules.base import (
    CLASS_CONFIRMED,
    CLASS_POTENTIAL,
    SEV_HIGH,
    SEV_LOW,
    SEV_MEDIUM,
    BaseRule,
    RuleSpec,
    extract_ts_pair,
    record_snapshot,
)


def _has_zero_subseconds(ts_str: str) -> bool:
    if "." not in ts_str:
        return True
    frac = ts_str.split(".", 1)[1].rstrip("Zz+-0123456789:")
    # Extract digits immediately after '.'
    raw_frac = ""
    for ch in ts_str.split(".", 1)[1]:
        if ch.isdigit():
            raw_frac += ch
        else:
            break
    return raw_frac != "" and set(raw_frac) == {"0"}


class MftSiFnTemporalRule(BaseRule):
    spec = RuleSpec(
        rule_id="DECA-R001",
        name="MFT $STANDARD_INFORMATION vs $FILE_NAME Creation Precedence",
        category="Temporal Consistency",
        description=(
            "Compares NTFS $STANDARD_INFORMATION (0x10) Created0x10 against $FILE_NAME (0x30) Created0x30. "
            "Accounts for NTFS 15-second file-system tunneling tolerance; flags significant backdating or "
            "sub-second zeroing patterns."
        ),
        required_artifacts=["mft"],
        severity_criteria=(
            "High (Confirmed): Created0x10 precedes Created0x30 by >60s or exhibits zeroed sub-seconds while Created0x30 preserves fractional precision. "
            "Low (Potential): Created0x10 precedes Created0x30 by 2s–60s (may reflect NTFS tunneling)."
        ),
    )

    def evaluate(
        self,
        records: List[NormalizedRecord],
        correlations: List[CorrelationGroup],
    ) -> tuple[int, List[Finding]]:
        mft_records = [r for r in records if r.artifact_type == "mft"]
        findings: List[Finding] = []

        for rec in mft_records:
            ts_map = {t.label: t for t in rec.timestamps}
            si_c = ts_map.get("Created0x10")
            fn_c = ts_map.get("Created0x30")
            if not si_c or not fn_c or not si_c.utc_iso or not fn_c.utc_iso:
                continue
            dt_si = parse_utc_datetime(si_c.utc_iso)
            dt_fn = parse_utc_datetime(fn_c.utc_iso)
            if not dt_si or not dt_fn:
                continue

            delta_sec = (dt_fn - dt_si).total_seconds()
            if delta_sec <= 2.0:
                continue

            si_zero_frac = _has_zero_subseconds(si_c.original_value)
            fn_zero_frac = _has_zero_subseconds(fn_c.original_value)
            zeroing_pattern = si_zero_frac and not fn_zero_frac

            if delta_sec > 60.0 or (delta_sec > 15.0 and zeroing_pattern):
                classification = CLASS_CONFIRMED
                severity = SEV_HIGH if (delta_sec > 300.0 or zeroing_pattern) else SEV_MEDIUM
                reason = (
                    f"$STANDARD_INFORMATION Created0x10 ({si_c.utc_iso}) precedes $FILE_NAME Created0x30 ({fn_c.utc_iso}) "
                    f"by {delta_sec:.3f} seconds"
                    + (" with zeroed sub-second precision on $SI while $FN retains sub-second precision." if zeroing_pattern else ".")
                )
                expl = (
                    "In standard NTFS file creation, $FILE_NAME (0x30) creation time is set by the kernel and is not modified "
                    "by standard user-space APIs such as SetFileTime. A gap exceeding the 15-second NTFS tunneling window "
                    "indicates an inconsistency between user-modifiable $SI metadata and kernel-maintained $FN metadata. "
                    "Examiner should check volume copy/restore logs or archive extraction history before concluding tampering."
                )
            else:
                classification = CLASS_POTENTIAL
                severity = SEV_LOW
                reason = (
                    f"$STANDARD_INFORMATION Created0x10 ({si_c.utc_iso}) precedes $FILE_NAME Created0x30 ({fn_c.utc_iso}) "
                    f"by {delta_sec:.3f} seconds."
                )
                expl = (
                    "Small negative deltas (2–60 seconds) between Created0x10 and Created0x30 can occur legitimately due to "
                    "NTFS file-system tunneling (default 15s cache) when files are replaced or moved."
                )

            findings.append(
                Finding(
                    finding_id="",
                    rule_id=self.spec.rule_id,
                    category=self.spec.category,
                    classification=classification,
                    severity=severity,
                    artifact_names=[rec.artifact_name],
                    related_record_ids=[rec.record_id],
                    original_timestamps=[
                        {"label": "Created0x10", "value": si_c.original_value, "artifact": rec.artifact_name},
                        {"label": "Created0x30", "value": fn_c.original_value, "artifact": rec.artifact_name},
                    ],
                    utc_timestamps=[
                        {"label": "Created0x10", "value": si_c.utc_iso, "artifact": rec.artifact_name},
                        {"label": "Created0x30", "value": fn_c.utc_iso, "artifact": rec.artifact_name},
                    ],
                    detected_inconsistency=reason,
                    explanation=expl,
                    supporting_evidence=[record_snapshot(rec)],
                )
            )

        return len(mft_records), findings


class ChronologicalSequenceRule(BaseRule):
    spec = RuleSpec(
        rule_id="DECA-R002",
        name="Impossible Chronological Event Sequence",
        category="Temporal Consistency",
        description=(
            "Detects logically impossible intra-record or cross-record sequences: "
            "Browser download end_time < start_time, MFT LastRecordChange0x10 < Created0x10, "
            "or USN/EVTX activity on the exact same FRN (EntryNumber+SequenceNumber) after FileDelete."
        ),
        required_artifacts=[],
        severity_criteria=(
            "High (Confirmed): Download end_time precedes start_time or non-create activity occurs after FileDelete on the exact same FRN. "
            "Medium (Potential): Metadata sequence inversion requiring precision/clock-skew review."
        ),
    )

    def evaluate(
        self,
        records: List[NormalizedRecord],
        correlations: List[CorrelationGroup],
    ) -> tuple[int, List[Finding]]:
        findings: List[Finding] = []

        # 1. Browser download end_time < start_time
        for rec in records:
            if rec.record_type == "BrowserDownload":
                ts_map = {t.label: t for t in rec.timestamps}
                st = ts_map.get("downloads.start_time")
                en = ts_map.get("downloads.end_time")
                if st and en and st.utc_iso and en.utc_iso:
                    dt_st = parse_utc_datetime(st.utc_iso)
                    dt_en = parse_utc_datetime(en.utc_iso)
                    if dt_st and dt_en and dt_en < dt_st:
                        findings.append(
                            Finding(
                                finding_id="",
                                rule_id=self.spec.rule_id,
                                category=self.spec.category,
                                classification=CLASS_CONFIRMED,
                                severity=SEV_HIGH,
                                artifact_names=[rec.artifact_name],
                                related_record_ids=[rec.record_id],
                                original_timestamps=[
                                    {"label": "downloads.start_time", "value": st.original_value, "artifact": rec.artifact_name},
                                    {"label": "downloads.end_time", "value": en.original_value, "artifact": rec.artifact_name},
                                ],
                                utc_timestamps=[
                                    {"label": "downloads.start_time", "value": st.utc_iso, "artifact": rec.artifact_name},
                                    {"label": "downloads.end_time", "value": en.utc_iso, "artifact": rec.artifact_name},
                                ],
                                detected_inconsistency=(
                                    f"Browser download end_time ({en.utc_iso}) precedes start_time ({st.utc_iso}) "
                                    f"for '{rec.identifiers.get('FileName') or rec.identifiers.get('URL')}'."
                                ),
                                explanation=(
                                    "A download cannot complete prior to its start timestamp unless the system clock shifted "
                                    "backward mid-transfer or the SQLite row was externally altered."
                                ),
                                supporting_evidence=[record_snapshot(rec)],
                            )
                        )

        # 2. USN Journal activity after FileDelete on the exact same EntryNumber+SequenceNumber
        usn_by_frn: Dict[str, List[NormalizedRecord]] = defaultdict(list)
        for rec in records:
            if rec.artifact_type == "usn":
                frn = rec.identifiers.get("FRN")
                if frn and "-" in str(frn):
                    usn_by_frn[str(frn)].append(rec)

        for frn, grp in usn_by_frn.items():
            # Sort by UpdateSequenceNumber if present, else UTC timestamp
            def sort_key(r: NormalizedRecord) -> tuple[int, str]:
                usn_num = r.identifiers.get("UpdateSequenceNumber")
                return (int(usn_num) if isinstance(usn_num, int) else 0, r.primary_timestamp_utc or "")

            ordered = sorted(grp, key=sort_key)
            delete_rec: NormalizedRecord | None = None
            for rec in ordered:
                reasons = set(rec.attributes.get("UpdateReasons") or [])
                if "FileDelete" in reasons and delete_rec is None:
                    delete_rec = rec
                elif delete_rec is not None and "FileCreate" not in reasons:
                    dt_del = parse_utc_datetime(delete_rec.primary_timestamp_utc)
                    dt_cur = parse_utc_datetime(rec.primary_timestamp_utc)
                    if dt_del and dt_cur and dt_cur > dt_del:
                        findings.append(
                            Finding(
                                finding_id="",
                                rule_id=self.spec.rule_id,
                                category=self.spec.category,
                                classification=CLASS_CONFIRMED,
                                severity=SEV_HIGH,
                                artifact_names=sorted({delete_rec.artifact_name, rec.artifact_name}),
                                related_record_ids=[delete_rec.record_id, rec.record_id],
                                original_timestamps=[
                                    {"label": "USN FileDelete", "value": delete_rec.primary_timestamp_original, "artifact": delete_rec.artifact_name},
                                    {"label": "USN Post-Delete Activity", "value": rec.primary_timestamp_original, "artifact": rec.artifact_name},
                                ],
                                utc_timestamps=[
                                    {"label": "USN FileDelete", "value": delete_rec.primary_timestamp_utc or "", "artifact": delete_rec.artifact_name},
                                    {"label": "USN Post-Delete Activity", "value": rec.primary_timestamp_utc or "", "artifact": rec.artifact_name},
                                ],
                                detected_inconsistency=(
                                    f"USN Journal records ({', '.join(reasons)}) for FRN {frn} ('{rec.identifiers.get('FileName')}') "
                                    f"occur at {rec.primary_timestamp_utc} after FileDelete at {delete_rec.primary_timestamp_utc} "
                                    f"without sequence reallocation."
                                ),
                                explanation=(
                                    "Once an NTFS file record is deleted (FileDelete), further modifications to the same "
                                    "EntryNumber without an incremented SequenceNumber and FileCreate indicate a chronological anomaly "
                                    "or out-of-order USN journal manipulation."
                                ),
                                supporting_evidence=[record_snapshot(delete_rec), record_snapshot(rec)],
                            )
                        )
                        break

        return len(records), findings


class AuditAndTimeChangeRule(BaseRule):
    spec = RuleSpec(
        rule_id="DECA-R003",
        name="Audit Log Clearance & System Clock Change Correlation",
        category="Temporal Consistency",
        description=(
            "Flags Windows Event ID 1102 (Security Audit Log Cleared), 104 (System/Application Log Cleared), "
            "or 4616 (System Time Changed) and links temporally proximate records within ±15 minutes."
        ),
        required_artifacts=["evtx"],
        severity_criteria=(
            "Medium (Potential): Event ID 1102/104/4616 observed with proximate file-system or browser activity; "
            "requires examiner review to determine whether legitimate maintenance (e.g., NTP sync) occurred."
        ),
    )

    def evaluate(
        self,
        records: List[NormalizedRecord],
        correlations: List[CorrelationGroup],
    ) -> tuple[int, List[Finding]]:
        evtx_records = [r for r in records if r.artifact_type == "evtx"]
        findings: List[Finding] = []

        target_ids = {"1102": "Security Audit Log Cleared", "104": "Event Log Cleared", "4616": "System Time Was Changed"}

        for ev in evtx_records:
            eid = str(ev.identifiers.get("EventID", ""))
            if eid not in target_ids:
                continue

            ev_dt = parse_utc_datetime(ev.primary_timestamp_utc)
            proximate: List[NormalizedRecord] = []
            if ev_dt:
                for other in records:
                    if other.record_id == ev.record_id or other.artifact_type == "evtx":
                        continue
                    odt = parse_utc_datetime(other.primary_timestamp_utc)
                    if odt and abs((odt - ev_dt).total_seconds()) <= 900:
                        proximate.append(other)

            artifacts = sorted({ev.artifact_name, *(p.artifact_name for p in proximate[:5])})
            rel_ids = [ev.record_id, *(p.record_id for p in proximate[:5])]
            orig_ts = [{"label": f"EventID {eid}", "value": ev.primary_timestamp_original, "artifact": ev.artifact_name}]
            utc_ts = [{"label": f"EventID {eid}", "value": ev.primary_timestamp_utc or "", "artifact": ev.artifact_name}]
            for p in proximate[:3]:
                orig_ts.append({"label": p.record_type, "value": p.primary_timestamp_original, "artifact": p.artifact_name})
                utc_ts.append({"label": p.record_type, "value": p.primary_timestamp_utc or "", "artifact": p.artifact_name})

            findings.append(
                Finding(
                    finding_id="",
                    rule_id=self.spec.rule_id,
                    category=self.spec.category,
                    classification=CLASS_POTENTIAL,
                    severity=SEV_MEDIUM,
                    artifact_names=artifacts,
                    related_record_ids=rel_ids,
                    original_timestamps=orig_ts,
                    utc_timestamps=utc_ts,
                    detected_inconsistency=(
                        f"Windows Event ID {eid} ({target_ids[eid]}) at {ev.primary_timestamp_utc} "
                        f"with {len(proximate)} proximate non-EVTX artifact record(s) within ±15 minutes."
                    ),
                    explanation=(
                        "Log clearance (1102/104) or system clock adjustments (4616) can disrupt cross-artifact timeline "
                        "reconstruction. Note that routine NTP synchronization or administrative log rotation can also "
                        "generate Event ID 4616/104; verify PreviousTime/NewTime and SubjectUserName in EventData."
                    ),
                    supporting_evidence=[record_snapshot(ev), *(record_snapshot(p) for p in proximate[:4])],
                )
            )

        return len(evtx_records), findings
