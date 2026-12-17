import type { EvidenceFileMeta } from "../types/deca";

interface ExtractionStatusViewProps {
  files: EvidenceFileMeta[];
}

export function ExtractionStatusView({ files }: ExtractionStatusViewProps) {
  return (
    <div className="bg-white/70 backdrop-blur-md border border-slate-200/80 rounded-lg p-5">
      <div className="flex items-baseline justify-between mb-4">
        <div>
          <h2 className="text-lg font-semibold text-slate-900">Artifact Extraction Status & Cryptographic Hashes</h2>
          <p className="text-xs text-slate-500 mt-0.5">
            SHA-256 digests computed prior to read-only parsing. Files failing header/schema validation are isolated safely.
          </p>
        </div>
        <span className="text-xs font-mono text-slate-500 tabular-nums">{files.length} files</span>
      </div>

      <div className="overflow-x-auto">
        <table className="w-full text-left border-collapse text-xs">
          <thead>
            <tr className="border-b border-slate-200/80 text-slate-500">
              <th className="py-2.5 pr-4 font-medium">ID</th>
              <th className="py-2.5 pr-4 font-medium">Filename</th>
              <th className="py-2.5 pr-4 font-medium">Type</th>
              <th className="py-2.5 pr-4 font-medium">Parser</th>
              <th className="py-2.5 pr-4 font-medium text-right">Size</th>
              <th className="py-2.5 pr-4 font-medium text-right">Records</th>
              <th className="py-2.5 pr-4 font-medium">Status</th>
              <th className="py-2.5 font-medium">SHA-256 Digest</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-200/60">
            {files.map((f) => (
              <tr key={f.file_id} className="hover:bg-slate-900/5 transition-colors align-top">
                <td className="py-3 pr-4 font-mono text-slate-700 whitespace-nowrap">{f.file_id}</td>
                <td className="py-3 pr-4 font-mono text-slate-900">
                  <div>{f.filename}</div>
                  {f.error_message && <div className="text-red-700 font-sans mt-1">{f.error_message}</div>}
                  {f.warnings.map((w, i) => (
                    <div key={i} className="text-amber-700 font-sans mt-1">{w}</div>
                  ))}
                </td>
                <td className="py-3 pr-4 font-mono text-slate-700 whitespace-nowrap">{f.artifact_type}</td>
                <td className="py-3 pr-4 text-slate-500 whitespace-nowrap">{f.parser_used || "—"}</td>
                <td className="py-3 pr-4 font-mono tabular-nums text-right text-slate-700 whitespace-nowrap">
                  {f.size_bytes.toLocaleString()} B
                </td>
                <td className="py-3 pr-4 font-mono tabular-nums text-right text-slate-900 whitespace-nowrap">
                  {f.records_extracted}
                </td>
                <td className="py-3 pr-4 whitespace-nowrap">
                  <span
                    className={
                      f.status === "parsed"
                        ? "text-emerald-700 font-medium"
                        : f.status === "warning"
                        ? "text-amber-700 font-medium"
                        : "text-red-700 font-medium"
                    }
                  >
                    {f.status.toUpperCase()}
                  </span>
                </td>
                <td className="py-3 font-mono text-slate-500 break-all max-w-xs">{f.sha256 || "—"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
