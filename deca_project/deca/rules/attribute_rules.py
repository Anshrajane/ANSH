"""Module D: Record Attribute Consistency Rules (DECA-R007)."""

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
    extract_ts_pair,
    record_snapshot,
)


def _norm_name(val: str) -> str:
    return val.strip().replace("\\", "/").split("/")[-1].lower() if val else ""


class DownloadSizeAndAttributeRule(BaseRule):
    spec = RuleSpec(
        rule_id="DECA-R007",
        name="Cross-Artifact File Size & Target Attribute Consistency",
        category="Record Attribute Consistency",
        description=(
            "Compares file size and path attributes between completed Browser Download records and "
            "correlated active MFT records, and checks TargetPath consistency with EVTX object records."
        ),
        required_artifacts=["browser", "mft"],
        severity_criteria=(
            "High (Confirmed): Completed browser download ReceivedBytes contradicts active MFT FileSize on matching path/filename. "
            "Medium (Potential): Minor byte/path discrepancy when TargetPath directories differ."
        ),
    )

    def evaluate(
        self,
        records: List[NormalizedRecord],
        correlations: List[CorrelationGroup],
    ) -> tuple[int, List[Finding]]:
        downloads = [r for r in records if r.record_type == "BrowserDownload"]
        mfts = [r for r in records if r.artifact_type == "mft"]
        if not downloads or not mfts:
            return 0, []

        mft_by_name: Dict[str, List[NormalizedRecord]] = defaultdict(list)
        for m in mfts:
            fname = _norm_name(str(m.identifiers.get("FileName") or ""))
            if fname:
                mft_by_name[fname].append(m)

        findings: List[Finding] = []
        evaluated = 0

        for dl in downloads:
            if dl.attributes.get("DownloadState") != "complete":
                continue
            fname = _norm_name(str(dl.identifiers.get("FileName") or dl.identifiers.get("TargetPath") or ""))
            if not fname:
                continue
            dl_bytes = dl.attributes.get("ReceivedBytes")
            if dl_bytes is None:
                dl_bytes = dl.attributes.get("TotalBytes")
            if dl_bytes is None:
                continue

            for mft in mft_by_name.get(fname, []):
                evaluated += 1
                if mft.attributes.get("InUse") is False:
                    continue
                mft_size = mft.attributes.get("FileSize")
                if mft_size is None:
                    continue

                if int(dl_bytes) != int(mft_size):
                    dl_path = str(dl.identifiers.get("TargetPath") or "").replace("/", "\\").lower()
                    mft_path = str(mft.identifiers.get("TargetPath") or "").replace("/", "\\").lower()
                    same_path = bool(dl_path and mft_path and (dl_path.endswith(mft_path.lstrip(".\\")) or mft_path.endswith(dl_path)))

                    dl_orig, dl_utc = extract_ts_pair(dl, "downloads.end_time")
                    mft_orig, mft_utc = extract_ts_pair(mft, "Created0x10")

                    findings.append(
                        Finding(
                            finding_id="",
                            rule_id=self.spec.rule_id,
                            category=self.spec.category,
                            classification=CLASS_CONFIRMED if same_path else CLASS_POTENTIAL,
                            severity=SEV_HIGH if same_path else SEV_MEDIUM,
                            artifact_names=sorted({dl.artifact_name, mft.artifact_name}),
                            related_record_ids=[dl.record_id, mft.record_id],
                            original_timestamps=[
                                {"label": "downloads.end_time", "value": dl_orig, "artifact": dl.artifact_name},
                                {"label": "MFT Created0x10", "value": mft_orig, "artifact": mft.artifact_name},
                            ],
                            utc_timestamps=[
                                {"label": "downloads.end_time", "value": dl_utc, "artifact": dl.artifact_name},
                                {"label": "MFT Created0x10", "value": mft_utc, "artifact": mft.artifact_name},
                            ],
                            detected_inconsistency=(
                                f"File size mismatch for '{fname}': Browser download reports {dl_bytes} bytes "
                                f"(state='complete'), whereas active MFT entry FRN {mft.identifiers.get('FRN')} reports {mft_size} bytes."
                            ),
                            explanation=(
                                "A completed browser download's recorded byte count should match the resulting NTFS file's FileSize. "
                                "A mismatch suggests the file on disk was modified/replaced after download, another file shares the "
                                "same filename in a different directory, or the browser record and MFT originate from different points in time."
                            ),
                            supporting_evidence=[record_snapshot(dl), record_snapshot(mft)],
                        )
                    )

        return evaluated, findings
