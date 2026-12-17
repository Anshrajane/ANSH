"""Base classes and classification constants for the DECA deterministic rule engine."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any, Dict, List

from deca.models import CorrelationGroup, Finding, NormalizedRecord

CLASS_CONFIRMED = "Confirmed inconsistency"
CLASS_POTENTIAL = "Potential inconsistency"
CLASS_INSUFFICIENT = "Insufficient evidence"

SEV_HIGH = "High"
SEV_MEDIUM = "Medium"
SEV_LOW = "Low"
SEV_INFO = "Informational"


@dataclass(frozen=True)
class RuleSpec:
    rule_id: str
    name: str
    category: str
    description: str
    required_artifacts: List[str]
    severity_criteria: str


def record_snapshot(rec: NormalizedRecord) -> Dict[str, Any]:
    """Produce a concise, traceable evidence snapshot for a Finding."""
    return {
        "record_id": rec.record_id,
        "artifact_name": rec.artifact_name,
        "artifact_type": rec.artifact_type,
        "record_type": rec.record_type,
        "primary_timestamp_original": rec.primary_timestamp_original,
        "primary_timestamp_utc": rec.primary_timestamp_utc,
        "primary_timestamp_semantics": rec.primary_timestamp_semantics,
        "identifiers": rec.identifiers,
        "attributes": rec.attributes,
    }


def extract_ts_pair(rec: NormalizedRecord, label: str) -> tuple[str, str]:
    """Return (original_value, utc_iso) for a specific TimestampField label if present."""
    for tf in rec.timestamps:
        if tf.label == label:
            return tf.original_value, (tf.utc_iso or "")
    return rec.primary_timestamp_original, (rec.primary_timestamp_utc or "")


class BaseRule(ABC):
    """Abstract deterministic forensic consistency rule."""

    spec: RuleSpec

    def can_run(self, present_artifacts: set[str]) -> tuple[bool, str | None]:
        """Check whether required input artifacts exist in the current evidence set."""
        if not self.spec.required_artifacts:
            return True, None
        missing = [a for a in self.spec.required_artifacts if a not in present_artifacts]
        if missing:
            return False, f"Missing required artifact type(s): {', '.join(m.upper() for m in missing)}"
        return True, None

    @abstractmethod
    def evaluate(
        self,
        records: List[NormalizedRecord],
        correlations: List[CorrelationGroup],
    ) -> tuple[int, List[Finding]]:
        """
        Evaluate records and correlation groups.
        Returns (records_evaluated, findings).
        """
