"""PDF forensic report generator using ReportLab (with pure-Python PDF 1.4 fallback)."""

from __future__ import annotations

import io
import textwrap
from datetime import datetime, timezone
from typing import Any, Dict, List

from deca import INVESTIGATIVE_WARNING

try:
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import LETTER
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

    HAS_REPORTLAB = True
except ImportError:
    HAS_REPORTLAB = False


def _escape_pdf_text(text: str) -> str:
    cleaned = text.encode("latin-1", errors="replace").decode("latin-1")
    return cleaned.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def _build_minimal_pdf(lines: List[str]) -> bytes:
    """Pure-Python standard PDF 1.4 writer when ReportLab is unavailable."""
    lines_per_page = 52
    pages_lines = [lines[i : i + lines_per_page] for i in range(0, max(1, len(lines)), lines_per_page)]

    objects: List[bytes] = []

    # 1: Catalog, 2: Pages, 3: Font
    objects.append(b"<< /Type /Catalog /Pages 2 0 R >>")
    page_obj_nums = [4 + i * 2 for i in range(len(pages_lines))]
    kids = " ".join(f"{n} 0 R" for n in page_obj_nums)
    objects.append(f"<< /Type /Pages /Kids [{kids}] /Count {len(pages_lines)} >>".encode("ascii"))
    objects.append(b"<< /Type /Font /Subtype /Type1 /BaseFont /Courier >>")

    for idx, page_lines in enumerate(pages_lines):
        page_num = 4 + idx * 2
        content_num = page_num + 1
        stream_parts = ["BT", "/F1 9 Tf", "40 755 Td", "13 TL"]
        for line in page_lines:
            stream_parts.append(f"({_escape_pdf_text(line)}) Tj T*")
        stream_parts.append("ET")
        stream_bytes = "\n".join(stream_parts).encode("latin-1", errors="replace")

        objects.append(
            f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            f"/Resources << /Font << /F1 3 0 R >> >> /Contents {content_num} 0 R >>".encode("ascii")
        )
        objects.append(
            f"<< /Length {len(stream_bytes)} >>\nstream\n".encode("ascii")
            + stream_bytes
            + b"\nendstream"
        )

    buf = io.BytesIO()
    buf.write(b"%PDF-1.4\n")
    offsets = [0]
    for i, obj in enumerate(objects, start=1):
        offsets.append(buf.tell())
        buf.write(f"{i} 0 obj\n".encode("ascii"))
        buf.write(obj)
        buf.write(b"\nendobj\n")

    xref_pos = buf.tell()
    buf.write(f"xref\n0 {len(objects) + 1}\n".encode("ascii"))
    buf.write(b"0000000000 65535 f \n")
    for off in offsets[1:]:
        buf.write(f"{off:010d} 00000 n \n".encode("ascii"))
    buf.write(
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode("ascii")
    )
    return buf.getvalue()


def generate_forensic_pdf(report_data: Dict[str, Any]) -> bytes:
    """Generate a structured forensic consistency report PDF."""
    summary = report_data.get("summary", {})
    files = report_data.get("files", [])
    findings = report_data.get("findings", [])
    rules = report_data.get("rules", [])
    generated_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    if HAS_REPORTLAB:
        buf = io.BytesIO()
        doc = SimpleDocTemplate(buf, pagesize=LETTER, leftMargin=40, rightMargin=40, topMargin=42, bottomMargin=42)
        styles = getSampleStyleSheet()
        title_style = ParagraphStyle("DecaTitle", parent=styles["Title"], fontSize=16, spaceAfter=8)
        h2_style = ParagraphStyle("DecaH2", parent=styles["Heading2"], fontSize=12, spaceBefore=12, spaceAfter=6)
        body_style = ParagraphStyle("DecaBody", parent=styles["Normal"], fontSize=9, leading=12)
        mono_style = ParagraphStyle("DecaMono", parent=styles["Code"], fontSize=8, leading=10)

        story: List[Any] = [
            Paragraph("DECA - Digital Evidence Consistency Analyser Report", title_style),
            Paragraph(f"Generated (UTC): {generated_at}", body_style),
            Spacer(1, 6),
            Paragraph(f"<b>{INVESTIGATIVE_WARNING}</b>", body_style),
            Spacer(1, 10),
            Paragraph("1. Analysis Summary", h2_style),
        ]

        sum_rows = [
            ["Metric", "Value"],
            ["Files Uploaded", str(summary.get("files_uploaded", 0))],
            ["Records Extracted", str(summary.get("records_extracted", 0))],
            ["Correlation Groups", str(summary.get("records_correlated", 0))],
            ["Rules Executed", str(summary.get("rules_executed", 0))],
            ["Confirmed Inconsistencies", str(summary.get("confirmed_inconsistencies", 0))],
            ["Potential Inconsistencies", str(summary.get("potential_inconsistencies", 0))],
            ["Insufficient Evidence Leads", str(summary.get("insufficient_evidence", 0))],
            ["Processing Time (ms)", str(summary.get("processing_time_ms", 0))],
        ]
        t_sum = Table(sum_rows, colWidths=[220, 300])
        t_sum.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1e293b")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                    ("FONTSIZE", (0, 0), (-1, -1), 8),
                ]
            )
        )
        story.extend([t_sum, Spacer(1, 10), Paragraph("2. Evidence Integrity (SHA-256)", h2_style)])

        file_rows = [["Filename", "Type", "Records", "Status", "SHA-256"]]
        for f in files:
            file_rows.append(
                [
                    str(f.get("filename", ""))[:26],
                    str(f.get("artifact_type", "")),
                    str(f.get("records_extracted", 0)),
                    str(f.get("status", "")),
                    str(f.get("sha256", ""))[:32] + "...",
                ]
            )
        t_files = Table(file_rows, colWidths=[130, 80, 50, 60, 200])
        t_files.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1e293b")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                    ("FONTSIZE", (0, 0), (-1, -1), 7.5),
                ]
            )
        )
        story.extend([t_files, Spacer(1, 10), Paragraph("3. Rule Execution Summary", h2_style)])
        for r in rules:
            status = "Executed" if r.get("executed") else f"Skipped ({r.get('skip_reason')})"
            story.append(
                Paragraph(
                    f"<b>{r.get('rule_id')}</b> - {r.get('name')} | {status} | Evaluated: {r.get('records_evaluated')} | Findings: {r.get('findings_count')}",
                    body_style,
                )
            )

        story.append(Paragraph("4. Findings Detail", h2_style))
        if not findings:
            story.append(Paragraph("No consistency anomalies detected in the analysed evidence set.", body_style))
        for f in findings:
            story.append(
                Paragraph(
                    f"<b>{f.get('finding_id')} [{f.get('rule_id')}]</b> | {f.get('classification')} | "
                    f"Severity: {f.get('severity')} | Status: {f.get('examiner_status', 'Unverified')}",
                    body_style,
                )
            )
            story.append(Paragraph(f"Inconsistency: {f.get('detected_inconsistency')}", body_style))
            story.append(Paragraph(f"Explanation: {f.get('explanation')}", body_style))
            story.append(Paragraph(f"Records: {', '.join(f.get('related_record_ids', []))}", mono_style))
            story.append(Spacer(1, 6))

        doc.build(story)
        return buf.getvalue()

    # Pure-Python PDF fallback
    lines: List[str] = [
        "DECA - DIGITAL EVIDENCE CONSISTENCY ANALYSER REPORT",
        f"Generated (UTC): {generated_at}",
        "=" * 88,
    ]
    lines.extend(textwrap.wrap(INVESTIGATIVE_WARNING, width=88))
    lines.extend(
        [
            "-" * 88,
            f"Files Uploaded: {summary.get('files_uploaded', 0)} | Records Extracted: {summary.get('records_extracted', 0)}",
            f"Correlation Groups: {summary.get('records_correlated', 0)} | Rules Executed: {summary.get('rules_executed', 0)}",
            f"Confirmed: {summary.get('confirmed_inconsistencies', 0)} | Potential: {summary.get('potential_inconsistencies', 0)} | Insufficient Evidence: {summary.get('insufficient_evidence', 0)}",
            "",
            "EVIDENCE INTEGRITY (SHA-256):",
        ]
    )
    for f in files:
        lines.append(f"  * {f.get('filename')} [{f.get('artifact_type')}] recs={f.get('records_extracted')} status={f.get('status')}")
        lines.append(f"    SHA-256: {f.get('sha256')}")
    lines.append("")
    lines.append("FINDINGS:")
    if not findings:
        lines.append("  No consistency anomalies detected.")
    for f in findings:
        lines.append(f"  [{f.get('finding_id')}] {f.get('rule_id')} | {f.get('classification')} | {f.get('severity')} | {f.get('examiner_status', 'Unverified')}")
        lines.extend(textwrap.wrap(f"    Inconsistency: {f.get('detected_inconsistency')}", width=88))
        lines.extend(textwrap.wrap(f"    Explanation: {f.get('explanation')}", width=88))
        lines.append(f"    Records: {', '.join(f.get('related_record_ids', []))}")
        lines.append("")

    return _build_minimal_pdf(lines)
