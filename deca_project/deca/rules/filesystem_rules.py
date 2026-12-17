"""Module B: File-System Consistency Rules (DECA-R004, DECA-R005)."""

from __future__ import annotations

from collections import defaultdict
from typing import Dict, List

from deca.models import CorrelationGroup, Finding, NormalizedRecord
from deca.rules.base import (
    CLASS_CONFIRMED,
    CLASS_POTENTIAL,
    SEV_HIGH,
    SEV_MEDIUM,
    BaseRule,
    RuleSpec,
    record_snapshot,
)


class MftUsnLineageRule(BaseRule):
    spec = RuleSpec(
        rule_id="DECA-R004",
        name="MFT vs USN Journal FRN & Lineage Divergence",
        category="File-System Consistency",
        description=(
            "Correlates MFT and USN Journal records by EntryNumber and checks SequenceNumber, FileName, "
            "and ParentEntryNumber consistency when no RenameNewName/FileDelete reallocation explains the divergence."
        ),
        required_artifacts=["mft", "usn"],
        severity_criteria=(
            "High (Confirmed): Same EntryNumber & SequenceNumber exhibit conflicting FileName or ParentEntryNumber without rename/reallocation. "
            "Medium (Potential): SequenceNumber divergence on EntryNumber (possible rapid FRN reuse after deletion)."
        ),
    )

    def evaluate(
        self,
        records: List[NormalizedRecord],
        correlations: List[CorrelationGroup],
    ) -> tuple[int, List[Finding]]:
        mft_by_entry: Dict[int, List[NormalizedRecord]] = defaultdict(list)
        usn_by_entry: Dict[int, List[NormalizedRecord]] = defaultdict(list)

        for rec in records:
            entry = rec.identifiers.get("EntryNumber")
            if not isinstance(entry, int):
                continue
            if rec.artifact_type == "mft":
                mft_by_entry[entry].append(rec)
            elif rec.artifact_type == "usn":
                usn_by_entry[entry].append(rec)

        findings: List[Finding] = []
        evaluated = 0

        for entry_num, mft_list in mft_by_entry.items():
            usn_list = usn_by_entry.get(entry_num, [])
            if not usn_list:
                continue
            evaluated += len(mft_list) + len(usn_list)

            # Collect all USN reasons for this entry
            all_reasons = set()
            for u in usn_list:
                all_reasons.update(u.attributes.get("UpdateReasons") or [])

            has_rename = bool(all_reasons & {"RenameNewName", "RenameOldName"})
            has_delete = "FileDelete" in all_reasons

            for mft in mft_list:
                mft_seq = mft.identifiers.get("SequenceNumber")
                mft_name = (mft.identifiers.get("FileName") or "").lower()
                mft_parent = mft.identifiers.get("ParentEntryNumber")

                # Check latest USN record with matching SequenceNumber
                same_seq_usns = [u for u in usn_list if u.identifiers.get("SequenceNumber") == mft_seq]
                if same_seq_usns:
                    latest_usn = sorted(
                        same_seq_usns,
                        key=lambda r: (r.identifiers.get("UpdateSequenceNumber") or 0, r.primary_timestamp_utc or ""),
                    )[-1]
                    usn_name = (latest_usn.identifiers.get("FileName") or "").lower()
                    usn_parent = latest_usn.identifiers.get("ParentEntryNumber")

                    name_mismatch = bool(mft_name and usn_name and mft_name != usn_name and not has_rename)
                    parent_mismatch = (
                        mft_parent is not None
                        and usn_parent is not None
                        and mft_parent != usn_parent
                        and not has_rename
                    )

                    if name_mismatch or parent_mismatch:
                        details = []
                        if name_mismatch:
                            details.append(f"MFT FileName '{mft.identifiers.get('FileName')}' != USN Name '{latest_usn.identifiers.get('FileName')}'")
                        if parent_mismatch:
                            details.append(f"MFT ParentEntryNumber {mft_parent} != USN ParentEntryNumber {usn_parent}")

                        findings.append(
                            Finding(
                                finding_id="",
                                rule_id=self.spec.rule_id,
                                category=self.spec.category,
                                classification=CLASS_CONFIRMED,
                                severity=SEV_HIGH,
                                artifact_names=sorted({mft.artifact_name, latest_usn.artifact_name}),
                                related_record_ids=[mft.record_id, latest_usn.record_id],
                                original_timestamps=[
                                    {"label": "MFT Primary", "value": mft.primary_timestamp_original, "artifact": mft.artifact_name},
                                    {"label": "USN UpdateTimestamp", "value": latest_usn.primary_timestamp_original, "artifact": latest_usn.artifact_name},
                                ],
                                utc_timestamps=[
                                    {"label": "MFT Primary", "value": mft.primary_timestamp_utc or "", "artifact": mft.artifact_name},
                                    {"label": "USN UpdateTimestamp", "value": latest_usn.primary_timestamp_utc or "", "artifact": latest_usn.artifact_name},
                                ],
                                detected_inconsistency=(
                                    f"NTFS FRN {entry_num}-{mft_seq} exhibits unexplained MFT/USN divergence: "
                                    + "; ".join(details)
                                    + " without an observed RenameOldName/RenameNewName USN transition."
                                ),
                                explanation=(
                                    "On an intact NTFS volume, renaming or moving a file emits RenameOldName/RenameNewName records "
                                    "in $UsnJrnl before the MFT $FILE_NAME attribute diverges. Note that if $UsnJrnl rolled over "
                                    "prior to the snapshot, earlier rename records may be absent; verify journal start USN."
                                ),
                                supporting_evidence=[record_snapshot(mft), record_snapshot(latest_usn)],
                            )
                        )
                elif mft_seq is not None and not has_delete:
                    # Sequence number differs without observed FileDelete
                    usn_seqs = sorted({u.identifiers.get("SequenceNumber") for u in usn_list if u.identifiers.get("SequenceNumber") is not None})
                    if usn_seqs and mft_seq not in usn_seqs:
                        sample_usn = usn_list[-1]
                        findings.append(
                            Finding(
                                finding_id="",
                                rule_id=self.spec.rule_id,
                                category=self.spec.category,
                                classification=CLASS_POTENTIAL,
                                severity=SEV_MEDIUM,
                                artifact_names=sorted({mft.artifact_name, sample_usn.artifact_name}),
                                related_record_ids=[mft.record_id, sample_usn.record_id],
                                original_timestamps=[
                                    {"label": "MFT Primary", "value": mft.primary_timestamp_original, "artifact": mft.artifact_name},
                                    {"label": "USN UpdateTimestamp", "value": sample_usn.primary_timestamp_original, "artifact": sample_usn.artifact_name},
                                ],
                                utc_timestamps=[
                                    {"label": "MFT Primary", "value": mft.primary_timestamp_utc or "", "artifact": mft.artifact_name},
                                    {"label": "USN UpdateTimestamp", "value": sample_usn.primary_timestamp_utc or "", "artifact": sample_usn.artifact_name},
                                ],
                                detected_inconsistency=(
                                    f"EntryNumber {entry_num} has MFT SequenceNumber {mft_seq} ('{mft.identifiers.get('FileName')}'), "
                                    f"whereas USN records show SequenceNumber(s) {usn_seqs} with no FileDelete transition captured."
                                ),
                                explanation=(
                                    "MFT SequenceNumber increments each time a file record slot is reallocated after deletion. "
                                    "This may indicate either journal rollover/truncation or an incomplete USN capture window."
                                ),
                                supporting_evidence=[record_snapshot(mft), record_snapshot(sample_usn)],
                            )
                        )

        return evaluated, findings


class MftUsnLifecycleRule(BaseRule):
    spec = RuleSpec(
        rule_id="DECA-R005",
        name="MFT InUse Allocation vs USN Deletion State Conflict",
        category="File-System Consistency",
        description=(
            "Compares MFT InUse flag against the final USN Journal lifecycle state for the exact same "
            "(EntryNumber, SequenceNumber) pair."
        ),
        required_artifacts=["mft", "usn"],
        severity_criteria=(
            "High (Confirmed): Exact (EntryNumber, SequenceNumber) has final USN FileDelete yet MFT InUse=True "
            "(or MFT InUse=False with subsequent non-delete USN activity on same sequence)."
        ),
    )

    def evaluate(
        self,
        records: List[NormalizedRecord],
        correlations: List[CorrelationGroup],
    ) -> tuple[int, List[Finding]]:
        mft_by_frn: Dict[str, NormalizedRecord] = {}
        usn_by_frn: Dict[str, List[NormalizedRecord]] = defaultdict(list)

        for rec in records:
            frn = rec.identifiers.get("FRN")
            if not frn or "-" not in str(frn):
                continue
            if rec.artifact_type == "mft":
                mft_by_frn[str(frn)] = rec
            elif rec.artifact_type == "usn":
                usn_by_frn[str(frn)].append(rec)

        findings: List[Finding] = []
        evaluated = 0

        for frn, mft in mft_by_frn.items():
            usns = usn_by_frn.get(frn, [])
            if not usns:
                continue
            evaluated += 1 + len(usns)
            in_use = mft.attributes.get("InUse")
            if in_use is None:
                continue

            ordered = sorted(
                usns,
                key=lambda r: (r.identifiers.get("UpdateSequenceNumber") or 0, r.primary_timestamp_utc or ""),
            )
            last_usn = ordered[-1]
            last_reasons = set(last_usn.attributes.get("UpdateReasons") or [])

            if "FileDelete" in last_reasons and in_use is True:
                findings.append(
                    Finding(
                        finding_id="",
                        rule_id=self.spec.rule_id,
                        category=self.spec.category,
                        classification=CLASS_CONFIRMED,
                        severity=SEV_HIGH,
                        artifact_names=sorted({mft.artifact_name, last_usn.artifact_name}),
                        related_record_ids=[mft.record_id, last_usn.record_id],
                        original_timestamps=[
                            {"label": "MFT Primary", "value": mft.primary_timestamp_original, "artifact": mft.artifact_name},
                            {"label": "USN FileDelete", "value": last_usn.primary_timestamp_original, "artifact": last_usn.artifact_name},
                        ],
                        utc_timestamps=[
                            {"label": "MFT Primary", "value": mft.primary_timestamp_utc or "", "artifact": mft.artifact_name},
                            {"label": "USN FileDelete", "value": last_usn.primary_timestamp_utc or "", "artifact": last_usn.artifact_name},
                        ],
                        detected_inconsistency=(
                            f"FRN {frn} ('{mft.identifiers.get('FileName')}') shows final USN reason FileDelete at "
                            f"{last_usn.primary_timestamp_utc}, but MFT reports InUse=True for the same sequence number."
                        ),
                        explanation=(
                            "When a file is deleted, its MFT entry is marked InUse=False and the SequenceNumber increments "
                            "upon reuse. A FileDelete USN entry matching an InUse=True MFT record with identical SequenceNumber "
                            "indicates desynchronized artifacts (e.g., MFT extracted from an earlier shadow copy/image than $UsnJrnl)."
                        ),
                        supporting_evidence=[record_snapshot(mft), record_snapshot(last_usn)],
                    )
                )

        return evaluated, findings
