import { useEffect, useState } from "react";
import {
  AlertTriangle,
  Clock,
  Columns2,
  FileCheck2,
  FileDown,
  GitMerge,
  LayoutDashboard,
  Scale,
  ShieldAlert,
  Upload,
} from "lucide-react";
import { ComparisonView } from "./components/ComparisonView";
import { CorrelationView } from "./components/CorrelationView";
import { ExportView } from "./components/ExportView";
import { ExtractionStatusView } from "./components/ExtractionStatusView";
import { FindingsView } from "./components/FindingsView";
import { OverviewView } from "./components/OverviewView";
import { RulesView } from "./components/RulesView";
import { TimelineView } from "./components/TimelineView";
import { UploadView } from "./components/UploadView";
import type { AnalysisResult, ExaminerStatus, NavTab } from "./types/deca";

const NAV_ITEMS: Array<{ id: NavTab; label: string; icon: typeof LayoutDashboard }> = [
  { id: "overview", label: "Overview", icon: LayoutDashboard },
  { id: "upload", label: "Evidence Upload", icon: Upload },
  { id: "extraction", label: "Extraction Status", icon: FileCheck2 },
  { id: "timeline", label: "Timeline Viewer", icon: Clock },
  { id: "correlation", label: "Cross-Artifact Links", icon: GitMerge },
  { id: "findings", label: "Findings", icon: ShieldAlert },
  { id: "comparison", label: "Record Comparison", icon: Columns2 },
  { id: "rules", label: "Rule Summary", icon: Scale },
  { id: "export", label: "Report Export", icon: FileDown },
];

export default function App() {
  const [activeTab, setActiveTab] = useState<NavTab>("overview");
  const [analysis, setAnalysis] = useState<AnalysisResult | null>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);
  const [selectedFindingId, setSelectedFindingId] = useState<string | null>(null);
  const [compareLeftId, setCompareLeftId] = useState<string>("");
  const [compareRightId, setCompareRightId] = useState<string>("");

  async function loadSample(scenario: "clean" | "inconsistent") {
    setLoading(true);
    setError(null);
    try {
      const resp = await fetch("/api/sample", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ scenario }),
      });
      if (!resp.ok) throw new Error(await resp.text());
      const data: AnalysisResult = await resp.json();
      setAnalysis(data);
      setSelectedFindingId(data.findings[0]?.finding_id ?? null);
      setCompareLeftId(data.records[0]?.record_id ?? "");
      setCompareRightId(data.records[1]?.record_id ?? data.records[0]?.record_id ?? "");
      setActiveTab("overview");
    } catch (err) {
      setError(`Failed to load synthetic dataset: ${String(err)}`);
    } finally {
      setLoading(false);
    }
  }

  async function analyzeUploadedFiles(files: File[]) {
    setLoading(true);
    setError(null);
    try {
      const form = new FormData();
      files.forEach((f) => form.append("files", f));
      const resp = await fetch("/api/analyze", {
        method: "POST",
        body: form,
      });
      if (!resp.ok) throw new Error(await resp.text());
      const data: AnalysisResult = await resp.json();
      setAnalysis(data);
      setSelectedFindingId(data.findings[0]?.finding_id ?? null);
      setCompareLeftId(data.records[0]?.record_id ?? "");
      setCompareRightId(data.records[1]?.record_id ?? data.records[0]?.record_id ?? "");
      setActiveTab("extraction");
    } catch (err) {
      setError(`Analysis failed: ${String(err)}`);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadSample("inconsistent");
  }, []);

  function updateExaminerStatus(findingId: string, status: ExaminerStatus) {
    setAnalysis((prev) => {
      if (!prev) return prev;
      return {
        ...prev,
        findings: prev.findings.map((f) =>
          f.finding_id === findingId ? { ...f, examiner_status: status } : f
        ),
      };
    });
  }

  function openCompare(leftId: string, rightId?: string) {
    setCompareLeftId(leftId);
    if (rightId) setCompareRightId(rightId);
    setActiveTab("comparison");
  }

  const activeNavLabel = NAV_ITEMS.find((n) => n.id === activeTab)?.label ?? "Overview";

  return (
    <div className="min-h-screen bg-gradient-to-br from-white via-slate-50 to-sky-50/40 text-slate-900 flex">
      <aside className="w-64 shrink-0 bg-white/70 backdrop-blur-md border-r border-slate-200/80 flex flex-col justify-between">
        <div>
          <div className="px-5 py-5 border-b border-slate-200/80">
            <div className="text-base font-bold tracking-tight text-slate-900">DECA</div>
            <div className="text-xs text-slate-500 mt-0.5">Digital Evidence Consistency Analyser</div>
          </div>

          <nav className="p-3 space-y-1">
            {NAV_ITEMS.map((item) => {
              const Icon = item.icon;
              const isActive = activeTab === item.id;
              return (
                <button
                  key={item.id}
                  type="button"
                  onClick={() => setActiveTab(item.id)}
                  className={`w-full flex items-center justify-between px-3 py-2 text-xs font-medium rounded-md transition-colors whitespace-nowrap ${
                    isActive
                      ? "bg-slate-900/5 text-slate-900 border border-slate-200/90"
                      : "text-slate-600 hover:text-slate-900 hover:bg-slate-900/5 border border-transparent"
                  }`}
                >
                  <span className="flex items-center gap-2.5">
                    <Icon className="w-4 h-4 shrink-0" />
                    <span>{item.label}</span>
                  </span>
                  {item.id === "findings" && analysis && (
                    <span className="font-mono tabular-nums text-[11px] text-slate-500">
                      {analysis.findings.length}
                    </span>
                  )}
                </button>
              );
            })}
          </nav>
        </div>

        <div className="p-4 border-t border-slate-200/80 text-[11px] text-slate-500 space-y-2">
          <div className="font-medium text-slate-700">Deterministic Local Engine</div>
          <p className="leading-relaxed">
            Python 3 forensics backend. Zero external APIs, zero cloud storage, zero generative AI decisions.
          </p>
        </div>
      </aside>

      <div className="flex-1 min-w-0 flex flex-col">
        <header className="h-14 border-b border-slate-200/80 bg-white/70 backdrop-blur-md px-6 flex items-center justify-between gap-8 shrink-0 sticky top-0 z-20">
          <div className="text-xs text-slate-500 whitespace-nowrap shrink-0">
            <span className="text-slate-900 font-medium">DECA</span>
            <span className="mx-2 text-slate-300">/</span>
            <span>{activeNavLabel}</span>
          </div>
        </header>

        <main className="flex-1 p-6 max-w-[1400px] w-full mx-auto space-y-6">
          <div className="border border-amber-300/80 bg-amber-50/75 backdrop-blur-sm rounded-lg px-4 py-3 flex items-start gap-3 text-xs text-amber-900">
            <AlertTriangle className="w-4 h-4 text-amber-600 shrink-0 mt-0.5" />
            <span>
              <strong className="font-semibold">Investigative Lead Notice:</strong> DECA findings represent deterministic cross-artifact inconsistencies requiring examiner verification—not proof of tampering or malicious intent. Absence of evidence is never treated as proof of deletion or manipulation.
            </span>
          </div>

          {activeTab === "upload" ? (
            <UploadView
              loading={loading}
              error={error}
              onAnalyzeFiles={analyzeUploadedFiles}
              onLoadSample={loadSample}
            />
          ) : loading && !analysis ? (
            <div className="bg-white/70 backdrop-blur-md border border-slate-200/80 rounded-lg p-10 text-center text-sm text-slate-500">
              Executing Python forensic pipeline...
            </div>
          ) : error && !analysis ? (
            <div className="bg-red-50/80 backdrop-blur-md border border-red-200 rounded-lg p-6 text-sm text-red-700">
              {error}
            </div>
          ) : !analysis ? (
            <UploadView
              loading={loading}
              error={error}
              onAnalyzeFiles={analyzeUploadedFiles}
              onLoadSample={loadSample}
            />
          ) : (
            <>
              {activeTab === "overview" && (
                <OverviewView
                  analysis={analysis}
                  onNavigate={setActiveTab}
                  onSelectFinding={(id) => setSelectedFindingId(id)}
                />
              )}
              {activeTab === "extraction" && <ExtractionStatusView files={analysis.files} />}
              {activeTab === "timeline" && (
                <TimelineView
                  records={analysis.records}
                  onCompareRecord={(id) => openCompare(id, compareRightId || id)}
                />
              )}
              {activeTab === "correlation" && (
                <CorrelationView
                  correlations={analysis.correlations}
                  onComparePair={(l, r) => openCompare(l, r)}
                />
              )}
              {activeTab === "findings" && (
                <FindingsView
                  findings={analysis.findings}
                  selectedFindingId={selectedFindingId}
                  onSelectFinding={setSelectedFindingId}
                  onUpdateStatus={updateExaminerStatus}
                  onCompareRecords={openCompare}
                />
              )}
              {activeTab === "comparison" && (
                <ComparisonView
                  records={analysis.records}
                  leftId={compareLeftId}
                  rightId={compareRightId}
                  onChangeLeft={setCompareLeftId}
                  onChangeRight={setCompareRightId}
                />
              )}
              {activeTab === "rules" && <RulesView rules={analysis.rules} />}
              {activeTab === "export" && <ExportView analysis={analysis} />}
            </>
          )}
        </main>
      </div>
    </div>
  );
}
