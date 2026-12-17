import { useMemo, useState } from "react";
import type { NormalizedRecord } from "../types/deca";

interface TimelineViewProps {
  records: NormalizedRecord[];
  onCompareRecord: (recordId: string) => void;
}

const ARTIFACT_LANES: Array<{ key: NormalizedRecord["artifact_type"]; label: string; color: string }> = [
  { key: "evtx", label: "EVTX", color: "#0284c7" },
  { key: "browser", label: "Browser", color: "#7c3aed" },
  { key: "mft", label: "MFT", color: "#059669" },
  { key: "usn", label: "USN Journal", color: "#d97706" },
];

export function TimelineView({ records, onCompareRecord }: TimelineViewProps) {
  const [activeTypes, setActiveTypes] = useState<Set<string>>(new Set(["evtx", "browser", "mft", "usn"]));
  const [search, setSearch] = useState("");
  const [hoveredId, setHoveredId] = useState<string | null>(null);

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase();
    return records
      .filter((r) => activeTypes.has(r.artifact_type))
      .filter((r) => {
        if (!q) return true;
        return (
          r.record_id.toLowerCase().includes(q) ||
          r.record_type.toLowerCase().includes(q) ||
          r.artifact_name.toLowerCase().includes(q) ||
          JSON.stringify(r.identifiers).toLowerCase().includes(q)
        );
      })
      .sort((a, b) => (a.primary_timestamp_utc || "9999").localeCompare(b.primary_timestamp_utc || "9999"));
  }, [records, activeTypes, search]);

  const plotted = useMemo(() => {
    const withMs = filtered
      .map((r) => ({
        rec: r,
        ms: r.primary_timestamp_utc ? Date.parse(r.primary_timestamp_utc) : NaN,
      }))
      .filter((item) => !Number.isNaN(item.ms));

    if (withMs.length === 0) return { items: [], minMs: 0, maxMs: 0 };
    const minMs = Math.min(...withMs.map((i) => i.ms));
    const maxMs = Math.max(...withMs.map((i) => i.ms));
    return { items: withMs, minMs, maxMs };
  }, [filtered]);

  const hoveredRec = useMemo(
    () => filtered.find((r) => r.record_id === hoveredId) ?? null,
    [filtered, hoveredId]
  );

  function toggleType(key: string) {
    setActiveTypes((prev) => {
      const next = new Set(prev);
      if (next.has(key)) next.delete(key);
      else next.add(key);
      return next;
    });
  }

  return (
    <div className="space-y-6">
      <div className="bg-white/70 backdrop-blur-md border border-slate-200/80 rounded-lg p-5">
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 mb-5">
          <div>
            <h2 className="text-lg font-semibold text-slate-900">Normalized UTC Timeline</h2>
            <p className="text-xs text-slate-500 mt-0.5">
              Original timestamps are preserved alongside UTC-normalized timestamps without silent clock-skew correction.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            {ARTIFACT_LANES.map((lane) => {
              const active = activeTypes.has(lane.key);
              return (
                <button
                  key={lane.key}
                  type="button"
                  onClick={() => toggleType(lane.key)}
                  className={`px-3 py-1.5 text-xs font-medium rounded-md border transition-colors whitespace-nowrap ${
                    active
                      ? "bg-slate-900/5 border-slate-300 text-slate-900"
                      : "bg-white/40 border-slate-200/80 text-slate-400 hover:text-slate-700"
                  }`}
                >
                  {lane.label}
                </button>
              );
            })}
            <input
              type="search"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Filter filename, FRN, EventID..."
              className="px-3 py-1.5 text-xs bg-white/80 border border-slate-300/80 rounded-md text-slate-900 placeholder:text-slate-400 focus:outline-none focus:border-sky-600 w-56"
            />
          </div>
        </div>

        {plotted.items.length === 0 ? (
          <div className="py-10 text-center text-sm text-slate-500 border border-slate-200/80 rounded-md bg-white/50">
            No timestamped records match the current filter.
          </div>
        ) : (
          <div className="border border-slate-200/80 rounded-lg bg-white/55 p-4">
            <div className="flex justify-between text-[11px] font-mono text-slate-500 mb-3 tabular-nums">
              <span>{new Date(plotted.minMs).toISOString()}</span>
              <span>Span: {Math.round((plotted.maxMs - plotted.minMs) / 1000).toLocaleString()}s · {plotted.items.length} plotted events</span>
              <span>{new Date(plotted.maxMs).toISOString()}</span>
            </div>

            <div className="space-y-3">
              {ARTIFACT_LANES.map((lane) => {
                const laneItems = plotted.items.filter((i) => i.rec.artifact_type === lane.key);
                const span = Math.max(1, plotted.maxMs - plotted.minMs);
                return (
                  <div key={lane.key} className="grid grid-cols-[110px_1fr] items-center gap-3">
                    <span className="text-xs font-mono text-slate-700">{lane.label}</span>
                    <div className="relative h-8 bg-slate-100/75 border border-slate-200/80 rounded">
                      {laneItems.map(({ rec, ms }) => {
                        const pct = plotted.maxMs === plotted.minMs ? 50 : ((ms - plotted.minMs) / span) * 96 + 2;
                        const isHovered = hoveredId === rec.record_id;
                        return (
                          <button
                            key={rec.record_id}
                            type="button"
                            onMouseEnter={() => setHoveredId(rec.record_id)}
                            onFocus={() => setHoveredId(rec.record_id)}
                            onClick={() => onCompareRecord(rec.record_id)}
                            title={`${rec.record_type} · ${rec.primary_timestamp_utc}`}
                            style={{
                              left: `${pct}%`,
                              backgroundColor: lane.color,
                            }}
                            className={`absolute top-1/2 -translate-y-1/2 -translate-x-1/2 rounded-full transition-transform ${
                              isHovered ? "w-3.5 h-3.5 ring-2 ring-slate-900 z-10" : "w-2.5 h-2.5 opacity-85 hover:opacity-100"
                            }`}
                          />
                        );
                      })}
                    </div>
                  </div>
                );
              })}
            </div>

            <div className="mt-3 pt-3 border-t border-slate-200/80 text-xs min-h-[24px]">
              {hoveredRec ? (
                <div className="flex flex-wrap items-center gap-3 text-slate-700 font-mono">
                  <span className="text-sky-700 font-medium">{hoveredRec.record_id}</span>
                  <span>·</span>
                  <span>{hoveredRec.record_type}</span>
                  <span>·</span>
                  <span>UTC: {hoveredRec.primary_timestamp_utc}</span>
                  <span>·</span>
                  <span className="text-slate-500">Raw: {hoveredRec.primary_timestamp_original}</span>
                </div>
              ) : (
                <span className="text-slate-500">Hover any timeline marker to inspect timestamps, or click to open in Comparison Panel.</span>
              )}
            </div>
          </div>
        )}
      </div>

      <div className="bg-white/70 backdrop-blur-md border border-slate-200/80 rounded-lg p-5">
        <h3 className="text-sm font-semibold text-slate-900 mb-3">Chronological Record Table ({filtered.length})</h3>
        <div className="overflow-x-auto max-h-[420px]">
          <table className="w-full text-left border-collapse text-xs">
            <thead className="sticky top-0 bg-white/95 backdrop-blur-sm">
              <tr className="border-b border-slate-200/80 text-slate-500">
                <th className="py-2 pr-4 font-medium">Normalized UTC</th>
                <th className="py-2 pr-4 font-medium">Original Timestamp</th>
                <th className="py-2 pr-4 font-medium">Artifact</th>
                <th className="py-2 pr-4 font-medium">Record Type</th>
                <th className="py-2 pr-4 font-medium">Key Identifiers</th>
                <th className="py-2 font-medium text-right">Compare</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200/60">
              {filtered.map((r) => (
                <tr key={r.record_id} className="hover:bg-slate-900/5">
                  <td className="py-2 pr-4 font-mono tabular-nums text-slate-900 whitespace-nowrap">
                    {r.primary_timestamp_utc || "—"}
                  </td>
                  <td className="py-2 pr-4 font-mono tabular-nums text-slate-500 whitespace-nowrap">
                    {r.primary_timestamp_original || "—"}
                  </td>
                  <td className="py-2 pr-4 font-mono text-slate-700 whitespace-nowrap">
                    {r.artifact_type.toUpperCase()} · {r.artifact_name}
                  </td>
                  <td className="py-2 pr-4 text-slate-800 whitespace-nowrap">{r.record_type}</td>
                  <td className="py-2 pr-4 font-mono text-slate-500 truncate max-w-sm">
                    {String(r.identifiers.FileName || r.identifiers.URL || r.identifiers.EventID || r.record_id)}
                    {r.identifiers.FRN ? ` (FRN ${String(r.identifiers.FRN)})` : ""}
                  </td>
                  <td className="py-2 text-right whitespace-nowrap">
                    <button
                      type="button"
                      onClick={() => onCompareRecord(r.record_id)}
                      className="text-sky-700 hover:text-sky-600 font-medium"
                    >
                      Inspect
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
