import { useMemo } from "react";
import type { NormalizedRecord } from "../types/deca";

interface ComparisonViewProps {
  records: NormalizedRecord[];
  leftId: string;
  rightId: string;
  onChangeLeft: (id: string) => void;
  onChangeRight: (id: string) => void;
}

function RecordInspector({ record }: { record: NormalizedRecord | undefined }) {
  if (!record) {
    return <div className="text-xs text-slate-500 p-4">Select a record to inspect.</div>;
  }

  return (
    <div className="space-y-4">
      <div className="border-b border-slate-200/80 pb-3">
        <div className="font-mono text-xs text-sky-700">{record.record_id}</div>
        <div className="text-sm font-semibold text-slate-900 mt-0.5">
          {record.record_type} · {record.artifact_name}
        </div>
        <div className="text-xs text-slate-500 mt-1">
          Artifact Type: <span className="font-mono text-slate-800">{record.artifact_type.toUpperCase()}</span>
        </div>
      </div>

      <div>
        <h4 className="text-xs font-semibold text-slate-500 mb-2">Timestamps (Original vs UTC)</h4>
        <div className="space-y-2">
          {record.timestamps.map((ts, idx) => (
            <div key={idx} className="bg-white/60 border border-slate-200/80 rounded p-2.5 text-xs">
              <div className="flex justify-between gap-2">
                <span className="font-mono text-slate-800">{ts.label}</span>
                <span className="text-slate-500">{ts.precision}</span>
              </div>
              <div className="font-mono text-sky-700 mt-1 tabular-nums">UTC: {ts.utc_iso || "—"}</div>
              <div className="font-mono text-slate-500 tabular-nums">Raw: {ts.original_value || "—"}</div>
              <div className="text-slate-500 mt-1">
                {ts.epoch_type} · {ts.source_timezone}
              </div>
            </div>
          ))}
        </div>
      </div>

      <div>
        <h4 className="text-xs font-semibold text-slate-500 mb-1.5">Identifiers</h4>
        <pre className="text-xs font-mono text-slate-700 bg-white/60 border border-slate-200/80 rounded p-3 overflow-x-auto">
          {JSON.stringify(record.identifiers, null, 2)}
        </pre>
      </div>

      <div>
        <h4 className="text-xs font-semibold text-slate-500 mb-1.5">Attributes</h4>
        <pre className="text-xs font-mono text-slate-700 bg-white/60 border border-slate-200/80 rounded p-3 overflow-x-auto">
          {JSON.stringify(record.attributes, null, 2)}
        </pre>
      </div>
    </div>
  );
}

export function ComparisonView({
  records,
  leftId,
  rightId,
  onChangeLeft,
  onChangeRight,
}: ComparisonViewProps) {
  const recMap = useMemo(() => new Map(records.map((r) => [r.record_id, r])), [records]);
  const leftRec = recMap.get(leftId) ?? records[0];
  const rightRec = recMap.get(rightId) ?? records[1] ?? records[0];

  const deltaSeconds = useMemo(() => {
    if (!leftRec?.primary_timestamp_utc || !rightRec?.primary_timestamp_utc) return null;
    const ms1 = Date.parse(leftRec.primary_timestamp_utc);
    const ms2 = Date.parse(rightRec.primary_timestamp_utc);
    if (Number.isNaN(ms1) || Number.isNaN(ms2)) return null;
    return (ms2 - ms1) / 1000;
  }, [leftRec, rightRec]);

  return (
    <div className="space-y-6">
      <div className="bg-white/70 backdrop-blur-md border border-slate-200/80 rounded-lg p-5">
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
          <div>
            <h2 className="text-lg font-semibold text-slate-900">Evidence Record Comparison Panel</h2>
            <p className="text-xs text-slate-500 mt-0.5">
              Compare normalized UTC timestamps, raw original values, identifiers, and attributes side-by-side.
            </p>
          </div>
          {deltaSeconds !== null && (
            <div className="text-xs font-mono tabular-nums text-slate-800 border border-slate-300/80 bg-white/75 rounded px-3 py-1.5">
              Primary UTC Delta (Right - Left): {deltaSeconds >= 0 ? "+" : ""}
              {deltaSeconds.toFixed(3)}s
            </div>
          )}
        </div>
      </div>

      {records.length === 0 ? (
        <div className="bg-white/70 backdrop-blur-md border border-slate-200/80 rounded-lg p-8 text-center text-sm text-slate-500">
          No records available for comparison.
        </div>
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          <div className="bg-white/70 backdrop-blur-md border border-slate-200/80 rounded-lg p-5 space-y-4">
            <div>
              <label htmlFor="left-rec-select" className="block text-xs font-medium text-slate-500 mb-1.5">
                Left Evidence Record
              </label>
              <select
                id="left-rec-select"
                value={leftRec?.record_id || ""}
                onChange={(e) => onChangeLeft(e.target.value)}
                className="w-full px-3 py-2 text-xs font-mono bg-white/85 border border-slate-300/80 rounded-md text-slate-900 focus:outline-none focus:border-sky-600"
              >
                {records.map((r) => (
                  <option key={r.record_id} value={r.record_id}>
                    {r.record_id} · {r.record_type} · {String(r.identifiers.FileName || r.identifiers.EventID || r.primary_timestamp_utc || "")}
                  </option>
                ))}
              </select>
            </div>
            <RecordInspector record={leftRec} />
          </div>

          <div className="bg-white/70 backdrop-blur-md border border-slate-200/80 rounded-lg p-5 space-y-4">
            <div>
              <label htmlFor="right-rec-select" className="block text-xs font-medium text-slate-500 mb-1.5">
                Right Evidence Record
              </label>
              <select
                id="right-rec-select"
                value={rightRec?.record_id || ""}
                onChange={(e) => onChangeRight(e.target.value)}
                className="w-full px-3 py-2 text-xs font-mono bg-white/85 border border-slate-300/80 rounded-md text-slate-900 focus:outline-none focus:border-sky-600"
              >
                {records.map((r) => (
                  <option key={r.record_id} value={r.record_id}>
                    {r.record_id} · {r.record_type} · {String(r.identifiers.FileName || r.identifiers.EventID || r.primary_timestamp_utc || "")}
                  </option>
                ))}
              </select>
            </div>
            <RecordInspector record={rightRec} />
          </div>
        </div>
      )}
    </div>
  );
}
