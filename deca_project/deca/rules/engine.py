"""Deterministic Rule Engine orchestrating all four DECA detection modules."""

from __future__ import annotations

from typing import List, Tuple

from deca.models import CorrelationGroup, Finding, NormalizedRecord, RuleExecutionRecord
from deca.rules.activity_rules import BrowserHostDownloadConsistencyRule
from deca.rules.attribute_rules import DownloadSizeAndAttributeRule
from deca.rules.base import (
    CLASS_CONFIRMED,
    CLASS_INSUFFICIENT,
    CLASS_POTENTIAL,
    BaseRule,
)
from deca.rules.filesystem_rules import MftUsnLifecycleRule, MftUsnLineageRule
from deca.rules.temporal_rules import (
    AuditAndTimeChangeRule,
    ChronologicalSequenceRule,
    MftSiFnTemporalRule,
)


def get_default_rules() -> List[BaseRule]:
    """Return the registered deterministic forensic rules."""
    return [
        MftSiFnTemporalRule(),
        ChronologicalSequenceRule(),
        AuditAndTimeChangeRule(),
        MftUsnLineageRule(),
        MftUsnLifecycleRule(),
        BrowserHostDownloadConsistencyRule(),
        DownloadSizeAndAttributeRule(),
    ]


def run_rule_engine(
    records: List[NormalizedRecord],
    correlations: List[CorrelationGroup],
    rules: List[BaseRule] | None = None,
) -> Tuple[List[Finding], List[RuleExecutionRecord]]:
    """Execute all deterministic rules and return findings + rule execution summary."""
    active_rules = rules or get_default_rules()
    present_artifacts = {r.artifact_type for r in records}

    all_findings: List[Finding] = []
    summaries: List[RuleExecutionRecord] = []
    finding_seq = 1

    for rule in active_rules:
        can_exec, skip_reason = rule.can_run(present_artifacts)
        if not can_exec:
            summaries.append(
                RuleExecutionRecord(
                    rule_id=rule.spec.rule_id,
                    name=rule.spec.name,
                    category=rule.spec.category,
                    description=rule.spec.description,
                    required_artifacts=rule.spec.required_artifacts,
                    severity_criteria=rule.spec.severity_criteria,
                    executed=False,
                    skip_reason=skip_reason,
                    records_evaluated=0,
                    findings_count=0,
                    confirmed_count=0,
                    potential_count=0,
                    insufficient_count=0,
                )
            )
            continue

        evaluated, rule_findings = rule.evaluate(records, correlations)
        confirmed = sum(1 for f in rule_findings if f.classification == CLASS_CONFIRMED)
        potential = sum(1 for f in rule_findings if f.classification == CLASS_POTENTIAL)
        insufficient = sum(1 for f in rule_findings if f.classification == CLASS_INSUFFICIENT)

        for f in rule_findings:
            f.finding_id = f"DECA-F{finding_seq:04d}"
            finding_seq += 1
            all_findings.append(f)

        summaries.append(
            RuleExecutionRecord(
                rule_id=rule.spec.rule_id,
                name=rule.spec.name,
                category=rule.spec.category,
                description=rule.spec.description,
                required_artifacts=rule.spec.required_artifacts,
                severity_criteria=rule.spec.severity_criteria,
                executed=True,
                skip_reason=None,
                records_evaluated=evaluated,
                findings_count=len(rule_findings),
                confirmed_count=confirmed,
                potential_count=potential,
                insufficient_count=insufficient,
            )
        )

    return all_findings, summaries
