"""Core data models for DECA forensic pipeline."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Dict, List, Optional


@dataclass
class TimestampField:
    """Preserves original timestamp representation alongside normalized UTC value."""

    label: str
    original_value: str
    utc_iso: Optional[str]
    epoch_type: str
    precision: str
    source_timezone: str
    semantics: str
    parse_error: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class EvidenceFileMeta:
    """Metadata and cryptographic integrity record for an uploaded evidence file."""

    file_id: str
    filename: str
    artifact_type: str  # evtx | evtx_xml | browser_sqlite | mft_csv | usn_csv | unsupported
    size_bytes: int
    sha256: str
    ingested_utc: str
    status: str  # parsed | error | warning
    records_extracted: int = 0
    error_message: Optional[str] = None
    warnings: List[str] = field(default_factory=list)
    parser_used: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class NormalizedRecord:
    """Canonical representation of a forensic record extracted from an artifact."""

    record_id: str
    file_id: str
    artifact_name: str
    artifact_type: str  # evtx | browser | mft | usn
    record_type: str    # e.g., EventRecord, BrowserVisit, BrowserDownload, MFTEntry, USNRecord
    primary_timestamp_utc: Optional[str]
    primary_timestamp_original: str
    primary_timestamp_semantics: str
    timestamps: List[TimestampField] = field(default_factory=list)
    identifiers: Dict[str, Any] = field(default_factory=dict)
    attributes: Dict[str, Any] = field(default_factory=dict)
    raw_excerpt: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        data = asdict(self)
        data["timestamps"] = [t.to_dict() for t in self.timestamps]
        return data


@dataclass
class CorrelationGroup:
    """Cross-artifact correlation cluster linking related records."""

    correlation_id: str
    correlation_basis: str  # frn | filename_path | download_target | temporal_window
    correlation_key: str
    artifact_types: List[str]
    record_ids: List[str]
    summary: str
    records_preview: List[Dict[str, Any]] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class Finding:
    """Traceable rule-based consistency finding."""

    finding_id: str
    rule_id: str
    category: str
    classification: str  # Confirmed inconsistency | Potential inconsistency | Insufficient evidence
    severity: str        # High | Medium | Low | Informational
    artifact_names: List[str]
    related_record_ids: List[str]
    original_timestamps: List[Dict[str, str]]
    utc_timestamps: List[Dict[str, str]]
    detected_inconsistency: str
    explanation: str
    supporting_evidence: List[Dict[str, Any]]
    examiner_status: str = "Unverified"

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class RuleExecutionRecord:
    """Summary of deterministic rule execution."""

    rule_id: str
    name: str
    category: str
    description: str
    required_artifacts: List[str]
    severity_criteria: str
    executed: bool
    skip_reason: Optional[str]
    records_evaluated: int
    findings_count: int
    confirmed_count: int
    potential_count: int
    insufficient_count: int

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)
