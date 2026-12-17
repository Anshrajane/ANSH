"""DECA - Digital Evidence Consistency Analyser (Streamlit Forensic Workbench)."""

from __future__ import annotations

import json
import tempfile
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

from deca import INVESTIGATIVE_WARNING, __version__
from deca.pipeline import run_analysis
from deca.reporting import generate_findings_csv, generate_forensic_pdf, generate_timeline_csv
from deca.sample_data import MFT_TEMPLATE_CSV, USN_TEMPLATE_CSV, create_sample_dataset

st.set_page_config(
    page_title="DECA – Digital Evidence Consistency Analyser",
    layout="wide",
    initial_sidebar_state="expanded",
)

# White & translucent forensic styling
st.markdown(
    """
    <style>
    .stApp {
        background: linear-gradient(135deg, #ffffff 0%, #f8fafc 60%, #f0f9ff 100%);
        color: #0f172a;
    }
    section[data-testid="stSidebar"] {
        background-color: rgba(255, 255, 255, 0.72);
        backdrop-filter: blur(12px);
        border-right: 1px solid rgba(148, 163, 184, 0.35);
    }
    .deca-warning {
        background-color: rgba(255, 251, 235, 0.78);
        backdrop-filter: blur(8px);
        border: 1px solid rgba(217, 119, 6, 0.45);
        border-radius: 6px;
        padding: 12px 16px;
        color: #92400e;
        font-size: 0.9rem;
        margin-bottom: 16px;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

if "analysis_result" not in st.session_state:
    st.session_state["analysis_result"] = None
if "examiner_statuses" not in st.session_state:
    st.session_state["examiner_statuses"] = {}
if "dataset_label" not in st.session_state:
    st.session_state["dataset_label"] = None

PAGES = [
    "Overview Dashboard",
    "Evidence Upload & Templates",
    "Artifact Extraction Status",
    "Timeline Viewer",
    "Cross-Artifact Correlation",
    "Contradiction Findings",
    "Evidence Record Comparison",
    "Rule Execution Summary",
    "Report Export",
]

with st.sidebar:
    st.title("DECA")
    st.caption(f"Digital Evidence Consistency Analyser · v{__version__}")
    page = st.radio("Navigation", PAGES, label_visibility="collapsed")
    st.divider()
    st.markdown("**Local-Only Processing**")
    st.caption("No external APIs, cloud storage, or generative AI are used for forensic decisions.")


def _apply_examiner_statuses(findings: list[dict]) -> list[dict]:
    statuses = st.session_state["examiner_statuses"]
    out = []
    for f in findings:
        copy_f = dict(f)
        fid = copy_f.get("finding_id", "")
        if fid in statuses:
            copy_f["examiner_status"] = statuses[fid]
        out.append(copy_f)
    return out


st.markdown(f'<div class="deca-warning">{INVESTIGATIVE_WARNING}</div>', unsafe_allow_html=True)

result = st.session_state.get("analysis_result")

if page == "Evidence Upload & Templates":
    st.header("Evidence Upload & Integrity Ingestion")
    st.write(
        "Upload read-only forensic evidence files. DECA computes SHA-256 digests prior to parsing "
        "and never modifies original evidence."
    )

    uploaded = st.file_uploader(
        "Select Evidence Files (.evtx, .xml, .sqlite, .db, .csv)",
        type=["evtx", "xml", "sqlite", "db", "csv"],
        accept_multiple_files=True,
    )

    col_run, col_clean, col_inc = st.columns(3)
    with col_run:
        run_uploaded = st.button("Analyze Uploaded Files", type="primary", use_container_width=True)
    with col_clean:
        load_clean = st.button("Load Clean Synthetic Dataset", use_container_width=True)
    with col_inc:
        load_inc = st.button("Load Controlled Inconsistent Dataset", use_container_width=True)

    if run_uploaded:
        if not uploaded:
            st.error("Please select at least one evidence file before running analysis.")
        else:
            with tempfile.TemporaryDirectory(prefix="deca_upload_") as tmp:
                saved_paths = []
                for uf in uploaded:
                    dest = Path(tmp) / Path(uf.name).name
                    dest.write_bytes(uf.getvalue())
                    saved_paths.append(dest)
                st.session_state["analysis_result"] = run_analysis(saved_paths)
                st.session_state["examiner_statuses"] = {}
                st.session_state["dataset_label"] = "Uploaded Evidence Set"
                st.success(f"Analysis complete for {len(saved_paths)} file(s).")
                result = st.session_state["analysis_result"]

    if load_clean or load_inc:
        scenario = "clean" if load_clean else "inconsistent"
        with tempfile.TemporaryDirectory(prefix="deca_sample_") as tmp:
            sample_paths = create_sample_dataset(tmp, scenario=scenario)
            st.session_state["analysis_result"] = run_analysis(sample_paths)
            st.session_state["examiner_statuses"] = {}
            st.session_state["dataset_label"] = f"SYNTHETIC ({scenario.upper()})"
            st.info(f"Loaded synthetic {scenario} demonstration dataset (all records are synthetic test fixtures).")
            result = st.session_state["analysis_result"]

    st.subheader("Expected MFTECmd CSV Columns & Templates")
    c1, c2 = st.columns(2)
    with c1:
        st.markdown("**NTFS $MFT CSV (MFTECmd)**")
        st.code("EntryNumber, SequenceNumber, InUse, ParentEntryNumber, ParentSequenceNumber, ParentPath, FileName, Extension, FileSize, IsDirectory, Created0x10, Created0x30, LastModified0x10, LastModified0x30, LastRecordChange0x10, LastRecordChange0x30, LastAccess0x10, LastAccess0x30")
        st.download_button("Download MFT CSV Template", MFT_TEMPLATE_CSV, file_name="mftecmd_mft_template.csv", mime="text/csv")
    with c2:
        st.markdown("**NTFS $UsnJrnl ($J) CSV (MFTECmd)**")
        st.code("Name, Extension, EntryNumber, SequenceNumber, ParentEntryNumber, ParentSequenceNumber, ParentPath, UpdateSequenceNumber, UpdateTimestamp, UpdateReasons, FileAttributes")
        st.download_button("Download USN CSV Template", USN_TEMPLATE_CSV, file_name="mftecmd_usn_template.csv", mime="text/csv")

elif result is None:
    st.info("No evidence dataset loaded yet. Go to 'Evidence Upload & Templates' to upload artifacts or load a synthetic demonstration dataset.")

else:
    summary = result["summary"]
    files = result["files"]
    records = result["records"]
    correlations = result["correlations"]
    findings = _apply_examiner_statuses(result["findings"])
    rules = result["rules"]

    if page == "Overview Dashboard":
        st.header("Overview Dashboard")
        if st.session_state.get("dataset_label"):
            st.caption(f"Active Dataset: {st.session_state['dataset_label']}")

        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Files Uploaded", summary["files_uploaded"])
        m2.metric("Records Extracted", summary["records_extracted"])
        m3.metric("Correlation Groups", summary["records_correlated"])
        m4.metric("Rules Executed", f"{summary['rules_executed']}/{summary['rules_total']}")

        m5, m6, m7, m8 = st.columns(4)
        m5.metric("Confirmed Inconsistencies", summary["confirmed_inconsistencies"])
        m6.metric("Potential Inconsistencies", summary["potential_inconsistencies"])
        m7.metric("Insufficient Evidence", summary["insufficient_evidence"])
        m8.metric("Processing Time", f"{summary['processing_time_ms']} ms")

        if findings:
            df_f = pd.DataFrame(findings)
            c1, c2 = st.columns(2)
            with c1:
                fig_cls = px.bar(
                    df_f.groupby("classification").size().reset_index(name="count"),
                    x="classification",
                    y="count",
                    title="Findings by Classification",
                    template="plotly_white",
                )
                st.plotly_chart(fig_cls, use_container_width=True)
            with c2:
                fig_cat = px.bar(
                    df_f.groupby("category").size().reset_index(name="count"),
                    x="category",
                    y="count",
                    title="Findings by Detection Module",
                    template="plotly_white",
                )
                st.plotly_chart(fig_cat, use_container_width=True)
        else:
            st.success("No consistency anomalies detected across the analysed records.")

    elif page == "Artifact Extraction Status":
        st.header("Artifact Extraction Status & SHA-256 Verification")
        st.dataframe(pd.DataFrame(files), use_container_width=True)

    elif page == "Timeline Viewer":
        st.header("Normalized UTC Timeline Viewer")
        df_rec = pd.DataFrame(records)
        if df_rec.empty or df_rec["primary_timestamp_utc"].isna().all():
            st.warning("No normalized UTC timestamps available to plot.")
        else:
            art_filter = st.multiselect(
                "Filter Artifact Types",
                options=sorted(df_rec["artifact_type"].unique()),
                default=sorted(df_rec["artifact_type"].unique()),
            )
            df_plot = df_rec[df_rec["artifact_type"].isin(art_filter)].dropna(subset=["primary_timestamp_utc"]).copy()
            df_plot["utc_dt"] = pd.to_datetime(df_plot["primary_timestamp_utc"], utc=True)
            df_plot["label"] = df_plot["record_type"] + " (" + df_plot["artifact_name"] + ")"
            fig = px.scatter(
                df_plot,
                x="utc_dt",
                y="artifact_type",
                color="artifact_type",
                hover_data=["record_id", "record_type", "primary_timestamp_original", "primary_timestamp_utc"],
                title="Cross-Artifact Normalized UTC Event Timeline",
                template="plotly_white",
            )
            st.plotly_chart(fig, use_container_width=True)
            st.dataframe(
                df_plot[["record_id", "primary_timestamp_utc", "primary_timestamp_original", "primary_timestamp_semantics", "artifact_type", "record_type"]],
                use_container_width=True,
            )

    elif page == "Cross-Artifact Correlation":
        st.header("Cross-Artifact Correlation Groups")
        if not correlations:
            st.info("No cross-artifact correlations were formed.")
        else:
            for grp in correlations:
                with st.expander(f"{grp['correlation_id']} · {grp['correlation_key']} ({', '.join(grp['artifact_types'])})"):
                    st.write(grp["summary"])
                    st.dataframe(pd.DataFrame(grp["records_preview"]), use_container_width=True)

    elif page == "Contradiction Findings":
        st.header("Contradiction Findings & Examiner Verification")
        if not findings:
            st.success("Zero findings generated for this dataset.")
        else:
            cls_opts = sorted({f["classification"] for f in findings})
            sel_cls = st.multiselect("Classification Filter", cls_opts, default=cls_opts)
            filtered = [f for f in findings if f["classification"] in sel_cls]

            for f in filtered:
                with st.expander(f"{f['finding_id']} · [{f['rule_id']}] {f['classification']} · Severity: {f['severity']} · {f['detected_inconsistency'][:90]}"):
                    st.write(f"**Category:** {f['category']} | **Artifacts:** {', '.join(f['artifact_names'])}")
                    st.write(f"**Detected Inconsistency:** {f['detected_inconsistency']}")
                    st.write(f"**Explanation:** {f['explanation']}")
                    st.write(f"**Related Record IDs:** {', '.join(f['related_record_ids'])}")
                    c1, c2 = st.columns(2)
                    with c1:
                        st.markdown("**Original Timestamps**")
                        st.json(f["original_timestamps"])
                    with c2:
                        st.markdown("**Normalized UTC Timestamps**")
                        st.json(f["utc_timestamps"])
                    st.markdown("**Supporting Evidence**")
                    st.json(f["supporting_evidence"])
                    status_choices = ["Unverified", "Confirmed Lead", "Needs Follow-up", "Dismissed"]
                    cur_status = f.get("examiner_status", "Unverified")
                    new_status = st.selectbox(
                        "Examiner Verification Status",
                        status_choices,
                        index=status_choices.index(cur_status) if cur_status in status_choices else 0,
                        key=f"status_{f['finding_id']}",
                    )
                    st.session_state["examiner_statuses"][f["finding_id"]] = new_status

    elif page == "Evidence Record Comparison":
        st.header("Evidence Record Comparison Panel")
        if len(records) < 2:
            st.info("At least two extracted records are required for side-by-side comparison.")
        else:
            rec_ids = [r["record_id"] for r in records]
            rec_map = {r["record_id"]: r for r in records}
            c1, c2 = st.columns(2)
            with c1:
                left_id = st.selectbox("Left Record", rec_ids, index=0)
                st.json(rec_map[left_id])
            with c2:
                right_id = st.selectbox("Right Record", rec_ids, index=min(1, len(rec_ids) - 1))
                st.json(rec_map[right_id])

    elif page == "Rule Execution Summary":
        st.header("Deterministic Rule Execution Summary")
        st.dataframe(pd.DataFrame(rules), use_container_width=True)

    elif page == "Report Export":
        st.header("Forensic Report Export")
        export_payload = dict(result)
        export_payload["findings"] = findings

        csv_findings = generate_findings_csv(findings)
        csv_timeline = generate_timeline_csv(records)
        pdf_bytes = generate_forensic_pdf(export_payload)

        c1, c2, c3 = st.columns(3)
        with c1:
            st.download_button("Export Findings CSV", csv_findings, file_name="deca_findings.csv", mime="text/csv", use_container_width=True)
        with c2:
            st.download_button("Export UTC Timeline CSV", csv_timeline, file_name="deca_utc_timeline.csv", mime="text/csv", use_container_width=True)
        with c3:
            st.download_button("Export Forensic PDF Report", pdf_bytes, file_name="deca_forensic_report.pdf", mime="application/pdf", use_container_width=True)
