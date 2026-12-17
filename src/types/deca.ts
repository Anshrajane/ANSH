export type ExaminerStatus = "Unverified" | "Confirmed Lead" | "Needs Follow-up" | "Dismissed";

export type ClassificationType =
  | "Confirmed inconsistency"
  | "Potential inconsistency"
  | "Insufficient evidence";

export type SeverityType = "High" | "Medium" | "Low" | "Informational";

export interface TimestampField {
  label: string;
  original_value: string;
  utc_iso: string | null;
  epoch_type: string;
  precision: string;
  source_timezone: string;
  semantics: string;
  parse_error?: string | null;
}

export interface EvidenceFileMeta {
  file_id: string;
  filename: string;
  artifact_type: string;
  size_bytes: number;
  sha256: string;
  ingested_utc: string;
  status: "parsed" | "error" | "warning";
  records_extracted: number;
  error_message?: string | null;
  warnings: string[];
  parser_used: string;
}

export interface NormalizedRecord {
  record_id: string;
  file_id: string;
  artifact_name: string;
  artifact_type: "evtx" | "browser" | "mft" | "usn";
  record_type: string;
  primary_timestamp_utc: string | null;
  primary_timestamp_original: string;
  primary_timestamp_semantics: string;
  timestamps: TimestampField[];
  identifiers: Record<string, unknown>;
  attributes: Record<string, unknown>;
  raw_excerpt: Record<string, unknown>;
}

export interface CorrelationGroup {
  correlation_id: string;
  correlation_basis: string;
  correlation_key: string;
  artifact_types: string[];
  record_ids: string[];
  summary: string;
  records_preview: Array<{
    record_id: string;
    artifact_name: string;
    artifact_type: string;
    record_type: string;
    primary_timestamp_utc: string | null;
    primary_timestamp_original: string;
    identifiers: Record<string, unknown>;
    attributes: Record<string, unknown>;
  }>;
}

export interface TimestampRef {
  label: string;
  value: string;
  artifact: string;
}

export interface Finding {
  finding_id: string;
  rule_id: string;
  category: string;
  classification: ClassificationType;
  severity: SeverityType;
  artifact_names: string[];
  related_record_ids: string[];
  original_timestamps: TimestampRef[];
  utc_timestamps: TimestampRef[];
  detected_inconsistency: string;
  explanation: string;
  supporting_evidence: Array<Record<string, unknown>>;
  examiner_status: ExaminerStatus;
}

export interface RuleExecutionRecord {
  rule_id: string;
  name: string;
  category: string;
  description: string;
  required_artifacts: string[];
  severity_criteria: string;
  executed: boolean;
  skip_reason?: string | null;
  records_evaluated: number;
  findings_count: number;
  confirmed_count: number;
  potential_count: number;
  insufficient_count: number;
}

export interface AnalysisSummary {
  started_utc: string;
  files_uploaded: number;
  files_parsed: number;
  files_errored: number;
  records_extracted: number;
  records_correlated: number;
  rules_executed: number;
  rules_total: number;
  confirmed_inconsistencies: number;
  potential_inconsistencies: number;
  insufficient_evidence: number;
  processing_time_ms: number;
  investigative_warning: string;
}

export interface AnalysisResult {
  summary: AnalysisSummary;
  files: EvidenceFileMeta[];
  records: NormalizedRecord[];
  correlations: CorrelationGroup[];
  findings: Finding[];
  rules: RuleExecutionRecord[];
  scenario?: string;
  synthetic_notice?: string;
}

export type NavTab =
  | "overview"
  | "upload"
  | "extraction"
  | "timeline"
  | "correlation"
  | "findings"
  | "comparison"
  | "rules"
  | "export";
