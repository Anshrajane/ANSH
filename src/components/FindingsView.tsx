import { useMemo, useState } from "react";
import type { ClassificationType, ExaminerStatus, Finding } from "../types/deca";

interface FindingsViewProps {
  findings: Finding[];
  selectedFindingId: string | null;
  onSelectFinding: (id: string | null) => void;
  onUpdateStatus: (findingId: string, status: ExaminerStatus) => void;
  onCompareRecords: (leftId: string, rightId?: string) => void;
}

const CLASSIFICATIONS: Array<ClassificationType | "All"> = [
  "All",
  "Confirmed inconsistency",
  "Potential inconsistency",
  "Insufficient evidence",
];

const EXAMINER_STATUSES: ExaminerStatus[] = [
  "Unverified",
  "Confirmed Lead",
  "Needs Follow-up",
  "Dismissed",
];

function classificationColor(cls: ClassificationType): string {
  if (cls === "Confirmed inconsistency") return "text-red-700";
  if (cls === "Potential inconsistency") return "text-amber-700";
  return "text-sky-700";
}

function severityColor(sev: Finding["severity"]): string {
  if (sev === "High") return "text-red-700";
  if (sev === "Medium") return "text-amber-700";
  if (sev === "Low") return "text-slate-600";
  return "text-sky-700";
}

export function FindingsView({
  findings,
  selectedFindingId,
  onSelectFinding,
  onUpdateStatus,
  onCompareRecords,
}: FindingsViewProps) {
  const [clsFilter, setClsFilter] = useState<ClassificationType | "All">("All");
  const [search, setSearch] = useState("");

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase();
    return findings
      .filter((f) => clsFilter === "All" || f.classification === clsFilter)
      .filter((f) => {
        if (!q) return true;
        return (
          f.finding_id.toLowerCase().includes(q) ||
          f.rule_id.toLowerCase().includes(q) ||
          f.detected_inconsistency.toLowerCase().includes(q) ||
          f.category.toLowerCase().includes(q)
        );
      });
  }, [findings, clsFilter, search]);

  const activeFinding = useMemo(
    () => filtered.find((f) => f.finding_id === selectedFindingId) ?? filtered[0] ?? null,
    [filtered, selectedFindingId]
  );

  return (
    <div className="space-y-6">
      <div className="bg-white/70 backdrop-blur-md border border-slate-200/80 rounded-lg p-5">
        <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4">
          <div>
            <h2 className="text-lg font-semibold text-slate-900">Contradiction Findings & Leads</h2>
            <p className="text-xs text-slate-500 mt-0.5">
              Deterministic findings trace directly to extracted artifact records. Absence of evidence is classified strictly as Insufficient evidence.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            {CLASSIFICATIONS.map((cls) => (
              <button
                key={cls}
                type="button"
                onClick={() => setClsFilter(cls)}
                className={`px-3 py-1.5 text-xs font-medium rounded-md border transition-colors whitespace-nowrap ${
                  clsFilter === cls
                    ? "bg-slate-900/5 border-slate-300 text-slate-900"
                    : "bg-white/40 border-slate-200/80 text-slate-500 hover:text-slate-800"
                }`}
              >
                {cls}
              </button>
            ))}
            <input
              type="search"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search finding or rule ID..."
              className="px-3 py-1.5 text-xs bg-white/80 border border-slate-300/80 rounded-md text-slate-900 placeholder:text-slate-400 focus:outline-none focus:border-sky-600 w-52"
            />
          </div>
        </div>
      </div>

      {filtered.length === 0 ? (
        <div className="bg-white/70 backdrop-blur-md border border-slate-200/80 rounded-lg p-8 text-center text-sm text-slate-500">
          {findings.length === 0
            ? "No findings raised for the active dataset."
            : "No findings match the selected classification or search filter."}
        </div>
      ) : (
        <div className="grid grid-cols-1 xl:grid-cols-[420px_1fr] gap-6 items-start">
          <div className="bg-white/70 backdrop-blur-md border border-slate-200/80 rounded-lg divide-y divide-slate-200/70 overflow-hidden">
            {filtered.map((f) => {
              const isSelected = activeFinding?.finding_id === f.finding_id;
              return (
                <button
                  key={f.finding_id}
                  type="button"
                  onClick={() => onSelectFinding(f.finding_id)}
                  className={`w-full text-left p-4 transition-colors ${
                    isSelected ? "bg-slate-900/5" : "hover:bg-slate-900/[0.03]"
                  }`}
                >
                  <div className="flex items-center justify-between gap-2 text-xs mb-1">
                    <span className="font-mono font-semibold text-slate-900">
                      {f.finding_id} · {f.rule_id}
                    </span>
                    <span className={`font-medium ${severityColor(f.severity)}`}>{f.severity}</span>
                  </div>
                  <div className={`text-xs font-medium mb-1 ${classificationColor(f.classification)}`}>
                    {f.classification}
                  </div>
                  <p className="text-xs text-slate-700 line-clamp-2">{f.detected_inconsistency}</p>
                  <div className="mt-2 flex items-center justify-between text-[11px] text-slate-500">
                    <span>{f.category}</span>
                    <span>Status: {f.examiner_status}</span>
                  </div>
                </button>
              );
            })}
          </div>

          {activeFinding && (
            <div className="bg-white/70 backdrop-blur-md border border-slate-200/80 rounded-lg p-6 space-y-6">
              <div className="flex flex-col md:flex-row md:items-start justify-between gap-4 pb-4 border-b border-slate-200/80">
                <div>
                  <div className="flex flex-wrap items-center gap-2 text-xs text-slate-500 mb-1">
                    <span className="font-mono text-slate-800">{activeFinding.finding_id}</span>
                    <span>·</span>
                    <span className="font-mono text-sky-700">{activeFinding.rule_id}</span>
                    <span>·</span>
                    <span>{activeFinding.category}</span>
                    <span>·</span>
                    <span className={severityColor(activeFinding.severity)}>Severity: {activeFinding.severity}</span>
                  </div>
                  <h3 className={`text-base font-semibold ${classificationColor(activeFinding.classification)}`}>
                    {activeFinding.classification}
                  </h3>
                </div>

                <div className="flex items-center gap-2 shrink-0">
                  <label htmlFor="examiner-status-select" className="text-xs text-slate-500 whitespace-nowrap">
                    Examiner Verification:
                  </label>
                  <select
                    id="examiner-status-select"
                    value={activeFinding.examiner_status}
                    onChange={(e) => onUpdateStatus(activeFinding.finding_id, e.target.value as ExaminerStatus)}
                    className="px-2.5 py-1.5 text-xs bg-white/85 border border-slate-300/80 rounded-md text-slate-900 focus:outline-none focus:border-sky-600"
                  >
                    {EXAMINER_STATUSES.map((st) => (
                      <option key={st} value={st}>
                        {st}
                      </option>
                    ))}
                  </select>
                </div>
              </div>

              <div className="space-y-4 text-sm">
                <div>
                  <h4 className="text-xs font-semibold text-slate-500 mb-1">Detected Inconsistency</h4>
                  <p className="text-slate-900 leading-relaxed">{activeFinding.detected_inconsistency}</p>
                </div>

                <div>
                  <h4 className="text-xs font-semibold text-slate-500 mb-1">Forensic Explanation</h4>
                  <p className="text-slate-700 text-xs leading-relaxed">{activeFinding.explanation}</p>
                </div>

                <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                  <div className="border border-slate-200/80 bg-white/60 rounded-md p-3.5">
                    <h4 className="text-xs font-semibold text-slate-700 mb-2">Original Timestamps</h4>
                    <div className="space-y-1.5 text-xs font-mono">
                      {activeFinding.original_timestamps.map((t, idx) => (
                        <div key={idx} className="flex flex-col">
                          <span className="text-slate-500">
                            {t.label} ({t.artifact})
                          </span>
                          <span className="text-slate-900 tabular-nums">{t.value || "—"}</span>
                        </div>
                      ))}
                    </div>
                  </div>

                  <div className="border border-slate-200/80 bg-white/60 rounded-md p-3.5">
                    <h4 className="text-xs font-semibold text-slate-700 mb-2">Normalized UTC Timestamps</h4>
                    <div className="space-y-1.5 text-xs font-mono">
                      {activeFinding.utc_timestamps.map((t, idx) => (
                        <div key={idx} className="flex flex-col">
                          <span className="text-slate-500">
                            {t.label} ({t.artifact})
                          </span>
                          <span className="text-sky-700 tabular-nums">{t.value || "—"}</span>
                        </div>
                      ))}
                    </div>
                  </div>
                </div>

                <div>
                  <div className="flex items-center justify-between mb-2">
                    <h4 className="text-xs font-semibold text-slate-500">
                      Related Record Identifiers ({activeFinding.related_record_ids.length})
                    </h4>
                    {activeFinding.related_record_ids.length >= 1 && (
                      <button
                        type="button"
                        onClick={() =>
                          onCompareRecords(
                            activeFinding.related_record_ids[0],
                            activeFinding.related_record_ids[1]
                          )
                        }
                        className="text-xs text-sky-700 hover:text-sky-600 font-medium"
                      >
                        Open in Record Comparison Panel
                      </button>
                    )}
                  </div>
                  <div className="text-xs font-mono text-slate-800 bg-white/60 border border-slate-200/80 rounded-md px-3 py-2">
                    {activeFinding.related_record_ids.join(" · ")}
                  </div>
                </div>

                <div>
                  <h4 className="text-xs font-semibold text-slate-500 mb-2">Supporting Evidence Snapshots</h4>
                  <pre className="text-xs font-mono text-slate-700 bg-white/60 border border-slate-200/80 rounded-md p-3.5 overflow-x-auto max-h-72">
                    {JSON.stringify(activeFinding.supporting_evidence, null, 2)}
                  </pre>
                </div>
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
