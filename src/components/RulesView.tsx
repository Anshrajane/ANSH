import type { RuleExecutionRecord } from "../types/deca";

interface RulesViewProps {
  rules: RuleExecutionRecord[];
}

export function RulesView({ rules }: RulesViewProps) {
  return (
    <div className="bg-white/70 backdrop-blur-md border border-slate-200/80 rounded-lg p-5 space-y-5">
      <div>
        <h2 className="text-lg font-semibold text-slate-900">Deterministic Rule Execution Summary</h2>
        <p className="text-xs text-slate-500 mt-0.5">
          All rules use explicit deterministic Python conditions across Temporal, File-System, Cross-Artifact Activity, and Record Attribute modules. No AI or ML classifiers are used.
        </p>
      </div>

      <div className="space-y-3">
        {rules.map((r) => (
          <div key={r.rule_id} className="border border-slate-200/80 bg-white/55 rounded-lg p-4">
            <div className="flex flex-col md:flex-row md:items-center justify-between gap-2 mb-2">
              <div className="flex flex-wrap items-center gap-2 text-sm">
                <span className="font-mono font-semibold text-sky-700">{r.rule_id}</span>
                <span className="font-semibold text-slate-900">{r.name}</span>
                <span className="text-xs text-slate-500">· {r.category}</span>
              </div>
              <div className="flex items-center gap-4 text-xs font-mono tabular-nums">
                <span className={r.executed ? "text-emerald-700 font-medium" : "text-slate-500"}>
                  {r.executed ? "EXECUTED" : `SKIPPED (${r.skip_reason})`}
                </span>
                <span className="text-slate-600">Evaluated: {r.records_evaluated}</span>
                <span className="text-slate-900 font-semibold">Findings: {r.findings_count}</span>
              </div>
            </div>
            <p className="text-xs text-slate-700 leading-relaxed">{r.description}</p>
            <div className="mt-2 pt-2 border-t border-slate-200/70 flex flex-col sm:flex-row sm:items-center justify-between gap-2 text-[11px] text-slate-500">
              <span>
                Required inputs: {r.required_artifacts.length ? r.required_artifacts.map((a) => a.toUpperCase()).join(", ") : "Any available artifacts"}
              </span>
              <span className="font-mono tabular-nums">
                Confirmed: {r.confirmed_count} · Potential: {r.potential_count} · Insufficient Evidence: {r.insufficient_count}
              </span>
            </div>
            <p className="text-[11px] text-slate-500 mt-1">Severity criteria: {r.severity_criteria}</p>
          </div>
        ))}
      </div>
    </div>
  );
}
