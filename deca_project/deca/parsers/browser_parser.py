"""SQLite3 Browser History parser supporting Chromium/Chrome/Edge and Firefox schemas."""

from __future__ import annotations

import os
import sqlite3
from pathlib import Path
from typing import Any, Dict, List, Tuple

from deca.models import NormalizedRecord
from deca.normalization.timestamps import normalize_timestamp


def _open_readonly_sqlite(file_path: Path) -> sqlite3.Connection:
    """Open SQLite file strictly in read-only URI mode so original evidence is never altered."""
    uri = f"file:{file_path.resolve()}?mode=ro"
    return sqlite3.connect(uri, uri=True)


def _get_tables(conn: sqlite3.Connection) -> set[str]:
    cur = conn.execute("SELECT name FROM sqlite_master WHERE type='table'")
    return {row[0] for row in cur.fetchall()}


def _get_columns(conn: sqlite3.Connection, table_name: str) -> set[str]:
    cur = conn.execute(f"PRAGMA table_info({table_name})")
    return {row[1] for row in cur.fetchall()}


def parse_browser_sqlite(file_path: str | Path, file_id: str) -> Tuple[List[NormalizedRecord], List[str], str]:
    """
    Parse Chromium/Edge 'History' or Firefox 'places.sqlite' strictly read-only.
    Returns (records, warnings, parser_used).
    """
    p = Path(file_path)
    warnings: List[str] = []
    records: List[NormalizedRecord] = []

    conn = _open_readonly_sqlite(p)
    conn.row_factory = sqlite3.Row
    try:
        tables = _get_tables(conn)

        is_chromium = {"urls", "visits"}.issubset(tables)
        is_firefox = {"moz_places", "moz_historyvisits"}.issubset(tables)

        if not is_chromium and not is_firefox:
            raise ValueError(
                f"SQLite file '{p.name}' does not match Chromium ('urls', 'visits') or "
                f"Firefox ('moz_places', 'moz_historyvisits') schemas. Found tables: {sorted(tables)}"
            )

        if is_chromium:
            parser_used = "sqlite3 (Chromium/Edge History)"
            visit_cols = _get_columns(conn, "visits")
            url_cols = _get_columns(conn, "urls")

            # Visits joined with URLs
            cur = conn.execute(
                """
                SELECT v.id AS visit_id, v.visit_time, v.transition,
                       u.id AS url_id, u.url, u.title, u.visit_count
                FROM visits v
                JOIN urls u ON v.url = u.id
                ORDER BY v.visit_time ASC
                """
            )
            for row in cur.fetchall():
                ts_visit = normalize_timestamp(
                    row["visit_time"],
                    label="visits.visit_time",
                    semantics="Chromium WebKit visit_time (UTC µs since 1601-01-01)",
                    hint="webkit_us",
                )
                url_str = row["url"] or ""
                records.append(
                    NormalizedRecord(
                        record_id=f"{file_id}:BRW_VISIT:{row['visit_id']}",
                        file_id=file_id,
                        artifact_name=p.name,
                        artifact_type="browser",
                        record_type="BrowserVisit",
                        primary_timestamp_utc=ts_visit.utc_iso,
                        primary_timestamp_original=ts_visit.original_value,
                        primary_timestamp_semantics=ts_visit.semantics,
                        timestamps=[ts_visit],
                        identifiers={
                            "VisitID": row["visit_id"],
                            "UrlID": row["url_id"],
                            "URL": url_str,
                        },
                        attributes={
                            "Title": row["title"] or "",
                            "VisitCount": row["visit_count"],
                            "Transition": row["transition"],
                            "BrowserSchema": "Chromium",
                        },
                        raw_excerpt=dict(row),
                    )
                )

            # Downloads (if present)
            if "downloads" in tables:
                dl_cols = _get_columns(conn, "downloads")
                target_col = "target_path" if "target_path" in dl_cols else ("current_path" if "current_path" in dl_cols else None)
                state_col = "state" if "state" in dl_cols else None
                url_chain_join = ""
                url_select = "'' AS source_url"
                if "downloads_url_chains" in tables:
                    url_chain_join = "LEFT JOIN downloads_url_chains duc ON duc.id = d.id AND duc.chain_index = 0"
                    url_select = "COALESCE(duc.url, '') AS source_url"
                elif "tab_url" in dl_cols:
                    url_select = "COALESCE(d.tab_url, '') AS source_url"

                select_target = f"d.{target_col} AS target_path" if target_col else "'' AS target_path"
                select_state = f"d.{state_col} AS state" if state_col else "NULL AS state"
                select_received = "d.received_bytes" if "received_bytes" in dl_cols else "NULL AS received_bytes"
                select_total = "d.total_bytes" if "total_bytes" in dl_cols else "NULL AS total_bytes"
                select_end = "d.end_time" if "end_time" in dl_cols else "NULL AS end_time"
                select_mime = "d.mime_type" if "mime_type" in dl_cols else "'' AS mime_type"

                dl_cur = conn.execute(
                    f"""
                    SELECT d.id AS download_id, d.start_time, {select_end}, {select_target},
                           {select_received}, {select_total}, {select_state}, {select_mime},
                           {url_select}
                    FROM downloads d
                    {url_chain_join}
                    ORDER BY d.start_time ASC
                    """
                )
                for row in dl_cur.fetchall():
                    ts_start = normalize_timestamp(
                        row["start_time"],
                        label="downloads.start_time",
                        semantics="Chromium download start_time (UTC µs since 1601-01-01)",
                        hint="webkit_us",
                    )
                    ts_list = [ts_start]
                    if row["end_time"] is not None and str(row["end_time"]).strip() not in {"", "0"}:
                        ts_end = normalize_timestamp(
                            row["end_time"],
                            label="downloads.end_time",
                            semantics="Chromium download end_time (UTC µs since 1601-01-01)",
                            hint="webkit_us",
                        )
                        ts_list.append(ts_end)
                    target_path = row["target_path"] or ""
                    filename_only = os.path.basename(target_path.replace("\\", "/")) if target_path else ""
                    state_map = {0: "in_progress", 1: "complete", 2: "cancelled", 3: "interrupted"}
                    state_val = state_map.get(row["state"], str(row["state"])) if row["state"] is not None else "unknown"

                    records.append(
                        NormalizedRecord(
                            record_id=f"{file_id}:BRW_DL:{row['download_id']}",
                            file_id=file_id,
                            artifact_name=p.name,
                            artifact_type="browser",
                            record_type="BrowserDownload",
                            primary_timestamp_utc=ts_start.utc_iso,
                            primary_timestamp_original=ts_start.original_value,
                            primary_timestamp_semantics=ts_start.semantics,
                            timestamps=ts_list,
                            identifiers={
                                "DownloadID": row["download_id"],
                                "TargetPath": target_path,
                                "FileName": filename_only,
                                "URL": row["source_url"] or "",
                            },
                            attributes={
                                "ReceivedBytes": row["received_bytes"],
                                "TotalBytes": row["total_bytes"],
                                "DownloadState": state_val,
                                "MimeType": row["mime_type"] or "",
                                "BrowserSchema": "Chromium",
                            },
                            raw_excerpt=dict(row),
                        )
                    )
            else:
                warnings.append("No 'downloads' table found in Chromium SQLite database; parsed visits only.")

            return records, warnings, parser_used

        # Firefox places.sqlite
        parser_used = "sqlite3 (Firefox places.sqlite)"
        cur = conn.execute(
            """
            SELECT hv.id AS visit_id, hv.visit_date, hv.visit_type,
                   p.id AS place_id, p.url, p.title, p.visit_count
            FROM moz_historyvisits hv
            JOIN moz_places p ON hv.place_id = p.id
            ORDER BY hv.visit_date ASC
            """
        )
        for row in cur.fetchall():
            ts_visit = normalize_timestamp(
                row["visit_date"],
                label="moz_historyvisits.visit_date",
                semantics="Firefox PRTime visit_date (UTC µs since 1970-01-01)",
                hint="unix_us",
            )
            records.append(
                NormalizedRecord(
                    record_id=f"{file_id}:FF_VISIT:{row['visit_id']}",
                    file_id=file_id,
                    artifact_name=p.name,
                    artifact_type="browser",
                    record_type="BrowserVisit",
                    primary_timestamp_utc=ts_visit.utc_iso,
                    primary_timestamp_original=ts_visit.original_value,
                    primary_timestamp_semantics=ts_visit.semantics,
                    timestamps=[ts_visit],
                    identifiers={
                        "VisitID": row["visit_id"],
                        "PlaceID": row["place_id"],
                        "URL": row["url"] or "",
                    },
                    attributes={
                        "Title": row["title"] or "",
                        "VisitCount": row["visit_count"],
                        "VisitType": row["visit_type"],
                        "BrowserSchema": "Firefox",
                    },
                    raw_excerpt=dict(row),
                )
            )
        return records, warnings, parser_used
    finally:
        conn.close()
