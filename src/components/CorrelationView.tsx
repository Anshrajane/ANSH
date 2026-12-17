import { useState } from "react";
import type { CorrelationGroup } from "../types/deca";

interface CorrelationViewProps {
  correlations: CorrelationGroup[];
  onComparePair: (leftId: string, rightId: string) => void;
}

export function CorrelationView({ correlations, onComparePair }: CorrelationViewProps) {
  const [basisFilter, setBasisFilter] = useState<string>("all");

  const bases = ["all", ...Array.from(new Set(correlations.map((c) => c.correlation_basis)))];
  const visible = correlations.filter((c) => basisFilter === "all" || c.correlation_basis === basisFilter);

  return (
    <div className="space-y-6">
      <div className="bg-white/70 backdrop-blur-md border border-slate-200/80 rounded-lg p-5">
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 mb-5">
          <div>
            <h2 className="text-lg font-semibold text-slate-900">Cross-Artifact Correlation Groups</h2>
            <p className="text-xs text-slate-500 mt-0.5">
              Deterministic linkage across EVTX, Browser History, MFT, and USN Journal by FRN, filename, and temporal audit windows.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            {bases.map((b) => (
              <button
                key={b}
                type="button"
                onClick={() => setBasisFilter(b)}
                className={`px-3 py-1.5 text-xs font-medium rounded-md border transition-colors whitespace-nowrap ${
                  basisFilter === b
                    ? "bg-slate-900/5 border-slate-300 text-slate-900"
                    : "bg-white/40 border-slate-200/80 text-slate-500 hover:text-slate-800"
                }`}
              >
                {b === "all" ? "All Bases" : b}
              </button>
            ))}
          </div>
        </div>

        {visible.length === 0 ? (
          <p className="text-sm text-slate-500 py-6">No cross-artifact correlation clusters formed for this dataset.</p>
        ) : (
          <div className="space-y-4">
            {visible.map((grp) => (
              <div key={grp.correlation_id} className="border border-slate-200/80 bg-white/55 rounded-lg p-4">
                <div className="flex flex-col md:flex-row md:items-center justify-between gap-2 mb-3">
                  <div className="flex flex-wrap items-center gap-2 text-xs">
                    <span className="font-mono font-semibold text-sky-700">{grp.correlation_id}</span>
                    <span className="text-slate-300">·</span>
                    <span className="font-mono text-slate-800">{grp.correlation_key}</span>
                    <span className="text-slate-300">·</span>
                    <span className="text-slate-500">{grp.artifact_types.map((a) => a.toUpperCase()).join(" + ")}</span>
                  </div>
                  {grp.record_ids.length >= 2 && (
                    <button
                      type="button"
                      onClick={() => onComparePair(grp.record_ids[0], grp.record_ids[1])}
                      className="text-xs text-sky-700 hover:text-sky-600 font-medium whitespace-nowrap"
                    >
                      Compare First Two Records
                    </button>
                  )}
                </div>
                <p className="text-xs text-slate-700 mb-3">{grp.summary}</p>
                <div className="overflow-x-auto">
                  <table className="w-full text-left border-collapse text-xs">
                    <thead>
                      <tr className="border-b border-slate-200/80 text-slate-500">
                        <th className="py-1.5 pr-4 font-medium">Record ID</th>
                        <th className="py-1.5 pr-4 font-medium">Artifact</th>
                        <th className="py-1.5 pr-4 font-medium">Type</th>
                        <th className="py-1.5 pr-4 font-medium">Normalized UTC</th>
                        <th className="py-1.5 font-medium">Key Attributes</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-200/60">
                      {grp.records_preview.map((rec) => (
                        <tr key={rec.record_id}>
                          <td className="py-1.5 pr-4 font-mono text-slate-800 whitespace-nowrap">{rec.record_id}</td>
                          <td className="py-1.5 pr-4 font-mono text-slate-500 whitespace-nowrap">
                            {rec.artifact_type.toUpperCase()} ({rec.artifact_name})
                          </td>
                          <td className="py-1.5 pr-4 text-slate-800 whitespace-nowrap">{rec.record_type}</td>
                          <td className="py-1.5 pr-4 font-mono tabular-nums text-slate-700 whitespace-nowrap">
                            {rec.primary_timestamp_utc || "—"}
                          </td>
                          <td className="py-1.5 font-mono text-slate-500 truncate max-w-md">
                            {JSON.stringify(rec.identifiers)}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
