import { useRef, useState } from "react";
import { Download, FileUp, FolderCheck, Play, Trash2 } from "lucide-react";

interface UploadViewProps {
  loading: boolean;
  error: string | null;
  onAnalyzeFiles: (files: File[]) => Promise<void>;
  onLoadSample: (scenario: "clean" | "inconsistent") => Promise<void>;
}

const SUPPORTED_EXTS = [".evtx", ".xml", ".sqlite", ".db", ".csv"];
const MAX_SIZE_BYTES = 100 * 1024 * 1024;

export function UploadView({ loading, error, onAnalyzeFiles, onLoadSample }: UploadViewProps) {
  const inputRef = useRef<HTMLInputElement | null>(null);
  const [selectedFiles, setSelectedFiles] = useState<File[]>([]);
  const [clientWarning, setClientWarning] = useState<string | null>(null);

  function handleFileSelection(list: FileList | null) {
    if (!list) return;
    setClientWarning(null);
    const next: File[] = [];
    const rejected: string[] = [];

    Array.from(list).forEach((file) => {
      const lower = file.name.toLowerCase();
      const hasExt = SUPPORTED_EXTS.some((ext) => lower.endsWith(ext));
      if (!hasExt) {
        rejected.push(`${file.name} (unsupported extension)`);
      } else if (file.size === 0) {
        rejected.push(`${file.name} (empty 0-byte file)`);
      } else if (file.size > MAX_SIZE_BYTES) {
        rejected.push(`${file.name} (exceeds 100 MiB limit)`);
      } else {
        next.push(file);
      }
    });

    if (rejected.length > 0) {
      setClientWarning(`Rejected before upload: ${rejected.join("; ")}`);
    }
    if (next.length > 0) {
      setSelectedFiles((prev) => [...prev, ...next]);
    }
  }

  return (
    <div className="space-y-8">
      <section className="bg-white/70 backdrop-blur-md border border-slate-200/80 rounded-lg p-6">
        <div className="flex flex-col lg:flex-row lg:items-center lg:justify-between gap-4 pb-5 border-b border-slate-200/80">
          <div>
            <h2 className="text-lg font-semibold text-slate-900">Evidence Ingestion & Synthetic Fixtures</h2>
            <p className="text-sm text-slate-500 mt-1 max-w-2xl">
              Upload forensic artifacts for read-only SHA-256 hashing, UTC normalization, correlation, and rule evaluation.
              Original files are never modified or executed.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-3 shrink-0">
            <button
              type="button"
              disabled={loading}
              onClick={() => onLoadSample("clean")}
              className="px-4 py-2 text-xs font-medium rounded-md border border-slate-300/80 bg-white/80 text-slate-800 hover:bg-slate-100/80 disabled:opacity-50 transition-colors whitespace-nowrap"
            >
              Load Clean Synthetic Set
            </button>
            <button
              type="button"
              disabled={loading}
              onClick={() => onLoadSample("inconsistent")}
              className="px-4 py-2 text-xs font-medium rounded-md bg-sky-600 text-white hover:bg-sky-500 disabled:opacity-50 transition-colors whitespace-nowrap"
            >
              Load Controlled Inconsistent Set
            </button>
          </div>
        </div>

        <div className="mt-6">
          <div
            onDragOver={(e) => e.preventDefault()}
            onDrop={(e) => {
              e.preventDefault();
              handleFileSelection(e.dataTransfer.files);
            }}
            className="border border-dashed border-slate-300 bg-white/50 rounded-lg p-8 text-center"
          >
            <FileUp className="w-7 h-7 text-slate-400 mx-auto mb-3" />
            <p className="text-sm text-slate-800 font-medium">
              Drop forensic evidence files here or browse from disk
            </p>
            <p className="text-xs text-slate-500 mt-1">
              Accepted: .evtx / .xml (Windows Event Logs), .sqlite / .db (Browser History), .csv (MFTECmd MFT & USN Journal) · Max 100 MiB/file
            </p>
            <input
              ref={inputRef}
              type="file"
              multiple
              accept=".evtx,.xml,.sqlite,.db,.csv"
              className="hidden"
              onChange={(e) => handleFileSelection(e.target.files)}
            />
            <button
              type="button"
              onClick={() => inputRef.current?.click()}
              className="mt-4 px-4 py-2 text-xs font-medium rounded-md border border-slate-300/80 bg-white/85 text-slate-800 hover:bg-slate-100/80 transition-colors"
            >
              Select Evidence Files
            </button>
          </div>

          {clientWarning && (
            <div className="mt-4 border border-amber-300 bg-amber-50/80 rounded-md px-4 py-2.5 text-xs text-amber-900">
              {clientWarning}
            </div>
          )}

          {error && (
            <div className="mt-4 border border-red-300 bg-red-50/80 rounded-md px-4 py-2.5 text-xs text-red-800">
              {error}
            </div>
          )}

          {selectedFiles.length > 0 && (
            <div className="mt-5 border border-slate-200/80 bg-white/60 rounded-lg overflow-hidden">
              <div className="px-4 py-2.5 bg-slate-50/80 border-b border-slate-200/80 flex items-center justify-between">
                <span className="text-xs font-medium text-slate-700 flex items-center gap-2">
                  <FolderCheck className="w-4 h-4 text-sky-600" />
                  Queued Evidence Files ({selectedFiles.length})
                </span>
                <button
                  type="button"
                  onClick={() => setSelectedFiles([])}
                  className="text-xs text-slate-500 hover:text-slate-800"
                >
                  Clear Queue
                </button>
              </div>
              <ul className="divide-y divide-slate-200/70">
                {selectedFiles.map((f, idx) => (
                  <li key={`${f.name}-${idx}`} className="px-4 py-2.5 flex items-center justify-between text-xs">
                    <div className="flex items-center gap-3 min-w-0">
                      <span className="font-mono text-slate-800 truncate">{f.name}</span>
                      <span className="text-slate-500 font-mono tabular-nums shrink-0">
                        {(f.size / 1024).toFixed(1)} KiB
                      </span>
                    </div>
                    <button
                      type="button"
                      onClick={() => setSelectedFiles((prev) => prev.filter((_, i) => i !== idx))}
                      aria-label={`Remove ${f.name}`}
                      className="text-slate-400 hover:text-red-600 p-1"
                    >
                      <Trash2 className="w-3.5 h-3.5" />
                    </button>
                  </li>
                ))}
              </ul>
              <div className="px-4 py-3 bg-slate-50/70 border-t border-slate-200/80 flex justify-end">
                <button
                  type="button"
                  disabled={loading}
                  onClick={() => onAnalyzeFiles(selectedFiles)}
                  className="px-4 py-2 text-xs font-medium rounded-md bg-sky-600 text-white hover:bg-sky-500 disabled:opacity-50 inline-flex items-center gap-2 transition-colors"
                >
                  <Play className="w-3.5 h-3.5" />
                  {loading ? "Running Python Pipeline..." : "Run DECA Analysis"}
                </button>
              </div>
            </div>
          )}
        </div>
      </section>

      <section className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="bg-white/70 backdrop-blur-md border border-slate-200/80 rounded-lg p-5 flex flex-col justify-between">
          <div>
            <div className="flex items-center justify-between mb-2">
              <h3 className="text-sm font-semibold text-slate-900">MFTECmd $MFT CSV Specification</h3>
              <a
                href="/api/templates/mft"
                download="mftecmd_mft_template.csv"
                className="inline-flex items-center gap-1.5 text-xs text-sky-700 hover:text-sky-600 font-medium whitespace-nowrap"
              >
                <Download className="w-3.5 h-3.5" />
                Download Template
              </a>
            </div>
            <p className="text-xs text-slate-500 mb-3">
              Required: EntryNumber, SequenceNumber, FileName. Recommended for full DECA-R001/R004/R005/R007 coverage:
            </p>
            <pre className="text-xs font-mono text-slate-700 bg-white/65 border border-slate-200/80 rounded p-3 overflow-x-auto">
              EntryNumber, SequenceNumber, InUse, ParentEntryNumber, ParentSequenceNumber, ParentPath, FileName, Extension, FileSize, IsDirectory, Created0x10, Created0x30, LastModified0x10, LastModified0x30, LastRecordChange0x10, LastRecordChange0x30, LastAccess0x10, LastAccess0x30
            </pre>
          </div>
        </div>

        <div className="bg-white/70 backdrop-blur-md border border-slate-200/80 rounded-lg p-5 flex flex-col justify-between">
          <div>
            <div className="flex items-center justify-between mb-2">
              <h3 className="text-sm font-semibold text-slate-900">MFTECmd $UsnJrnl ($J) CSV Specification</h3>
              <a
                href="/api/templates/usn"
                download="mftecmd_usn_template.csv"
                className="inline-flex items-center gap-1.5 text-xs text-sky-700 hover:text-sky-600 font-medium whitespace-nowrap"
              >
                <Download className="w-3.5 h-3.5" />
                Download Template
              </a>
            </div>
            <p className="text-xs text-slate-500 mb-3">
              Required: Name, EntryNumber, UpdateTimestamp, UpdateReasons. Pipe-delimited UpdateReasons supported:
            </p>
            <pre className="text-xs font-mono text-slate-700 bg-white/65 border border-slate-200/80 rounded p-3 overflow-x-auto">
              Name, Extension, EntryNumber, SequenceNumber, ParentEntryNumber, ParentSequenceNumber, ParentPath, UpdateSequenceNumber, UpdateTimestamp, UpdateReasons, FileAttributes
            </pre>
          </div>
        </div>
      </section>

      <section className="bg-white/70 backdrop-blur-md border border-slate-200/80 rounded-lg p-5 text-xs text-slate-600 space-y-1.5">
        <h3 className="text-sm font-semibold text-slate-900 mb-2">Parser Scope & Honesty Notice</h3>
        <p>
          <span className="font-medium text-slate-800">Windows Event Logs:</span> Binary <span className="font-mono">.evtx</span> parsing uses <span className="font-mono">python-evtx</span> in the exportable Windows 11 Python environment (<span className="font-mono">requirements.txt</span>). In this hosted sandbox without third-party pip wheels, Event Log XML exports (<span className="font-mono">.xml</span>) parse natively, and binary <span className="font-mono">.evtx</span> uploads return an explicit dependency notice rather than fabricating results.
        </p>
        <p>
          <span className="font-medium text-slate-800">Browser History:</span> Chromium/Edge (<span className="font-mono">History</span>) visits &amp; downloads and Firefox (<span className="font-mono">places.sqlite</span>) visits are parsed strictly read-only via <span className="font-mono">sqlite3</span> URI mode.
        </p>
      </section>
    </div>
  );
}
