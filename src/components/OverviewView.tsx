import type { AnalysisResult, Finding, NavTab } from "../types/deca";

interface OverviewViewProps {
  analysis: AnalysisResult;
  onNavigate: (tab: NavTab) => void;
  onSelectFinding: (findingId: string) => void;
}

function classificationTone(cls: Finding["classification"]): string {
  if (cls === "Confirmed inconsistency") return "text-red-700";
  if (cls === "Potential inconsistency") return "text-amber-700";
  return "text-sky-700";
}

export function OverviewView({ analysis, onNavigate, onSelectFinding }: OverviewViewProps) {
  const { summary, findings, files, rules } = analysis;

  const metrics = [
    { label: "Files Uploaded", value: summary.files_uploaded, sub: `${summary.files_parsed} parsed · ${summary.files_errored} errors` },
    { label: "Records Extracted", value: summary.records_extracted, sub: "Normalized to UTC" },
    { label: "Correlation Groups", value: summary.records_correlated, sub: "Cross-artifact links" },
    { label: "Rules Executed", value: `${summary.rules_executed} / ${summary.rules_total}`, sub: "Deterministic checks" },
    { label: "Confirmed Inconsistencies", value: summary.confirmed_inconsistencies, sub: "Direct conflicts", accent: summary.confirmed_inconsistencies > 0 ? "text-red-700" : "text-emerald-700" },
    { label: "Potential Inconsistencies", value: summary.potential_inconsistencies, sub: "Require review", accent: summary.potential_inconsistencies > 0 ? "text-amber-700" : "text-slate-900" },
    { label: "Insufficient Evidence", value: summary.insufficient_evidence, sub: "Missing corroboration", accent: "text-sky-700" },
    { label: "Processing Time", value: `${summary.processing_time_ms} ms`, sub: "Local Python engine" },
  ];

  const categories = Array.from(
    findings.reduce((acc, f) => {
      acc.set(f.category, (acc.get(f.category) || 0) + 1);
      return acc;
    }, new Map<string, number>())
  );
  const maxCatCount = Math.max(1, ...categories.map(([, c]) => c));

  const artifactCounts = Array.from(
    analysis.records.reduce((acc, r) => {
      acc.set(r.artifact_type, (acc.get(r.artifact_type) || 0) + 1);
      return acc;
    }, new Map<string, number>())
  );
  const maxArtCount = Math.max(1, ...artifactCounts.map(([, c]) => c));

  return (
    <div className="space-y-8">
      {analysis.synthetic_notice && (
        <div className="border border-sky-300/80 bg-sky-50/75 backdrop-blur-sm rounded-lg px-4 py-3 text-sm text-sky-900">
          {analysis.synthetic_notice}
        </div>
      )}

      <section>
        <div className="flex items-baseline justify-between mb-4">
          <h2 className="text-lg font-semibold text-slate-900 tracking-tight">Case Analysis Metrics</h2>
          <span className="text-xs font-mono text-slate-500 tabular-nums">
            Ingested {summary.started_utc}
          </span>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          {metrics.map((m) => (
            <div
              key={m.label}
              className="bg-white/70 backdrop-blur-md border border-slate-200/80 rounded-lg p-4 flex flex-col justify-between"
            >
              <span className="text-xs font-medium text-slate-500">{m.label}</span>
              <div className={`text-2xl font-semibold font-mono tabular-nums mt-2 ${m.accent ?? "text-slate-900"}`}>
                {m.value}
              </div>
              <span className="text-xs text-slate-500 mt-1">{m.sub}</span>
            </div>
          ))}
        </div>
      </section>

      <section className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="bg-white/70 backdrop-blur-md border border-slate-200/80 rounded-lg p-5">
          <div className="flex items-center justify-between mb-4">
            <h3 className="text-sm font-semibold text-slate-900">Extracted Records by Artifact Source</h3>
            <button
              onClick={() => onNavigate("extraction")}
              className="text-xs text-sky-700 hover:text-sky-600 font-medium transition-colors whitespace-nowrap"
            >
              Inspect Integrity
            </button>
          </div>
          {artifactCounts.length === 0 ? (
            <p className="text-sm text-slate-500">No records extracted.</p>
          ) : (
            <div className="space-y-3">
              {artifactCounts.map(([type, count]) => (
                <div key={type} className="space-y-1">
                  <div className="flex justify-between text-xs">
                    <span className="font-mono text-slate-700">{type.toUpperCase()}</span>
                    <span className="font-mono tabular-nums text-slate-500">{count} records</span>
                  </div>
                  <div className="h-2 bg-slate-100/80 rounded overflow-hidden border border-slate-200/80">
                    <div
                      className="h-full bg-sky-600"
                      style={{ width: `${Math.max(4, (count / maxArtCount) * 100)}%` }}
                    />
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="bg-white/70 backdrop-blur-md border border-slate-200/80 rounded-lg p-5">
          <div className="flex items-center justify-between mb-4">
            <h3 className="text-sm font-semibold text-slate-900">Findings by Detection Module</h3>
            <button
              onClick={() => onNavigate("rules")}
              className="text-xs text-sky-700 hover:text-sky-600 font-medium transition-colors whitespace-nowrap"
            >
              View {rules.length} Rules
            </button>
          </div>
          {categories.length === 0 ? (
            <p className="text-sm text-emerald-700">
              No inconsistencies or insufficient-evidence alerts raised across {summary.records_extracted} records.
            </p>
          ) : (
            <div className="space-y-3">
              {categories.map(([cat, count]) => (
                <div key={cat} className="space-y-1">
                  <div className="flex justify-between text-xs">
                    <span className="text-slate-700">{cat}</span>
                    <span className="font-mono tabular-nums text-slate-500">{count} findings</span>
                  </div>
                  <div className="h-2 bg-slate-100/80 rounded overflow-hidden border border-slate-200/80">
                    <div
                      className="h-full bg-amber-500"
                      style={{ width: `${Math.max(4, (count / maxCatCount) * 100)}%` }}
                    />
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </section>

      <section className="bg-white/70 backdrop-blur-md border border-slate-200/80 rounded-lg p-5">
        <div className="flex items-center justify-between mb-4">
          <h3 className="text-sm font-semibold text-slate-900">Recent Consistency Findings</h3>
          <button
            onClick={() => onNavigate("findings")}
            className="text-xs text-sky-700 hover:text-sky-600 font-medium transition-colors whitespace-nowrap"
          >
            Open Findings Workbench
          </button>
        </div>

        {findings.length === 0 ? (
          <div className="py-6 text-sm text-slate-500">
            All evaluated rules returned consistent cross-artifact states for this evidence set ({files.length} files).
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse text-sm">
              <thead>
                <tr className="border-b border-slate-200/80 text-xs text-slate-500">
                  <th className="py-2.5 pr-4 font-medium">Finding</th>
                  <th className="py-2.5 pr-4 font-medium">Rule</th>
                  <th className="py-2.5 pr-4 font-medium">Classification</th>
                  <th className="py-2.5 pr-4 font-medium">Severity</th>
                  <th className="py-2.5 pr-4 font-medium">Summary</th>
                  <th className="py-2.5 font-medium text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-200/60">
                {findings.slice(0, 8).map((f) => (
                  <tr key={f.finding_id} className="hover:bg-slate-900/5 transition-colors">
                    <td className="py-2.5 pr-4 font-mono text-xs text-slate-900 whitespace-nowrap">{f.finding_id}</td>
                    <td className="py-2.5 pr-4 font-mono text-xs text-slate-600 whitespace-nowrap">{f.rule_id}</td>
                    <td className={`py-2.5 pr-4 text-xs font-medium whitespace-nowrap ${classificationTone(f.classification)}`}>
                      {f.classification}
                    </td>
                    <td className="py-2.5 pr-4 text-xs text-slate-700 whitespace-nowrap">{f.severity}</td>
                    <td className="py-2.5 pr-4 text-xs text-slate-700 max-w-md truncate">{f.detected_inconsistency}</td>
                    <td className="py-2.5 text-right whitespace-nowrap">
                      <button
                        onClick={() => {
                          onSelectFinding(f.finding_id);
                          onNavigate("findings");
                        }}
                        className="text-xs text-sky-700 hover:text-sky-600 font-medium"
                      >
                        Inspect
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  );
}
