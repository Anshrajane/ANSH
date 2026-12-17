"""Synthetic dataset generator for Clean and Controlled Inconsistent demonstration scenarios.

All generated records are strictly synthetic test fixtures clearly labeled as synthetic.
"""

from __future__ import annotations

import csv
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import List

from deca.normalization.timestamps import CHROME_EPOCH_OFFSET_US
from deca.sample_data.templates import MFT_TEMPLATE_COLUMNS, USN_TEMPLATE_COLUMNS


def _to_webkit_us(iso_utc: str) -> int:
    dt = datetime.fromisoformat(iso_utc.replace("Z", "+00:00")).astimezone(timezone.utc)
    unix_us = int(dt.timestamp() * 1_000_000)
    return unix_us + CHROME_EPOCH_OFFSET_US


def _write_chrome_history(db_path: Path, urls: list, visits: list, downloads: list) -> None:
    if db_path.exists():
        db_path.unlink()
    conn = sqlite3.connect(str(db_path))
    try:
        conn.executescript(
            """
            CREATE TABLE urls (
                id INTEGER PRIMARY KEY,
                url TEXT NOT NULL,
                title TEXT,
                visit_count INTEGER DEFAULT 1
            );
            CREATE TABLE visits (
                id INTEGER PRIMARY KEY,
                url INTEGER NOT NULL,
                visit_time INTEGER NOT NULL,
                transition INTEGER DEFAULT 0
            );
            CREATE TABLE downloads (
                id INTEGER PRIMARY KEY,
                target_path TEXT,
                start_time INTEGER NOT NULL,
                end_time INTEGER,
                received_bytes INTEGER,
                total_bytes INTEGER,
                state INTEGER,
                mime_type TEXT
            );
            CREATE TABLE downloads_url_chains (
                id INTEGER NOT NULL,
                chain_index INTEGER NOT NULL,
                url TEXT NOT NULL
            );
            """
        )
        conn.executemany("INSERT INTO urls VALUES (?, ?, ?, ?)", urls)
        conn.executemany("INSERT INTO visits VALUES (?, ?, ?, ?)", visits)
        for dl in downloads:
            dl_id, target_path, start_t, end_t, rx, tot, state, mime, src_url = dl
            conn.execute(
                "INSERT INTO downloads VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (dl_id, target_path, start_t, end_t, rx, tot, state, mime),
            )
            conn.execute(
                "INSERT INTO downloads_url_chains VALUES (?, 0, ?)",
                (dl_id, src_url),
            )
        conn.commit()
    finally:
        conn.close()


def _write_csv(path: Path, columns: List[str], rows: List[List[str]]) -> None:
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(columns)
        w.writerows(rows)


def _write_evtx_xml(path: Path, events: List[dict]) -> None:
    lines = ['<?xml version="1.0" encoding="utf-8"?>', "<Events>"]
    for ev in events:
        lines.append('  <Event xmlns="http://schemas.microsoft.com/win/2004/08/events/event">')
        lines.append("    <System>")
        lines.append(f'      <Provider Name="{ev["provider"]}" />')
        lines.append(f'      <EventID>{ev["event_id"]}</EventID>')
        lines.append(f'      <Level>{ev.get("level", "4")}</Level>')
        lines.append(f'      <TimeCreated SystemTime="{ev["time"]}" />')
        lines.append(f'      <EventRecordID>{ev["record_id"]}</EventRecordID>')
        lines.append(f'      <Channel>{ev.get("channel", "Security")}</Channel>')
        lines.append(f'      <Computer>{ev.get("computer", "SYNTH-WIN11-WS01")}</Computer>')
        lines.append("    </System>")
        lines.append("    <EventData>")
        for k, v in ev.get("data", {}).items():
            lines.append(f'      <Data Name="{k}">{v}</Data>')
        lines.append("    </EventData>")
        lines.append("  </Event>")
    lines.append("</Events>")
    path.write_text("\n".join(lines), encoding="utf-8")


def create_sample_dataset(output_dir: str | Path, scenario: str = "inconsistent") -> List[Path]:
    """
    Generate either 'clean' or 'inconsistent' synthetic multi-artifact datasets.
    Returns list of generated file paths.
    """
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)

    if scenario == "clean":
        db_path = out / "clean_synthetic_chrome_History.sqlite"
        mft_path = out / "clean_synthetic_MFT.csv"
        usn_path = out / "clean_synthetic_USN.csv"
        evtx_path = out / "clean_synthetic_Security_EVTX.xml"

        _write_chrome_history(
            db_path,
            urls=[
                (1, "https://intranet.synthetic.local/docs/budget_2026.pdf", "Synthetic Budget PDF", 1),
                (2, "https://releases.synthetic.local/tools/viewer_setup.msi", "Synthetic Viewer Setup", 1),
            ],
            visits=[
                (101, 1, _to_webkit_us("2026-03-10T09:14:50Z"), 0),
                (102, 2, _to_webkit_us("2026-03-10T10:02:10Z"), 0),
            ],
            downloads=[
                (
                    1,
                    r"C:\Users\Analyst\Downloads\budget_2026.pdf",
                    _to_webkit_us("2026-03-10T09:15:00Z"),
                    _to_webkit_us("2026-03-10T09:15:04Z"),
                    512000,
                    512000,
                    1,
                    "application/pdf",
                    "https://intranet.synthetic.local/docs/budget_2026.pdf",
                ),
                (
                    2,
                    r"C:\Users\Analyst\Downloads\viewer_setup.msi",
                    _to_webkit_us("2026-03-10T10:02:12Z"),
                    _to_webkit_us("2026-03-10T10:02:18Z"),
                    2048000,
                    2048000,
                    1,
                    "application/x-msi",
                    "https://releases.synthetic.local/tools/viewer_setup.msi",
                ),
            ],
        )

        _write_csv(
            mft_path,
            MFT_TEMPLATE_COLUMNS,
            [
                [
                    "2100", "4", "True", "500", "1", r".\Users\Analyst\Downloads",
                    "budget_2026.pdf", ".pdf", "512000", "False",
                    "2026-03-10 09:15:00.2104500", "2026-03-10 09:15:00.2104500",
                    "2026-03-10 09:15:04.1002300", "2026-03-10 09:15:04.1002300",
                    "2026-03-10 09:15:04.1002300", "2026-03-10 09:15:04.1002300",
                    "2026-03-10 09:15:04.1002300", "2026-03-10 09:15:00.2104500", "False",
                ],
                [
                    "2105", "2", "True", "500", "1", r".\Users\Analyst\Downloads",
                    "viewer_setup.msi", ".msi", "2048000", "False",
                    "2026-03-10 10:02:12.4000000", "2026-03-10 10:02:12.4000000",
                    "2026-03-10 10:02:18.0120000", "2026-03-10 10:02:18.0120000",
                    "2026-03-10 10:02:18.0120000", "2026-03-10 10:02:18.0120000",
                    "2026-03-10 10:02:18.0120000", "2026-03-10 10:02:12.4000000", "False",
                ],
            ],
        )

        _write_csv(
            usn_path,
            USN_TEMPLATE_COLUMNS,
            [
                [
                    "budget_2026.pdf", ".pdf", "2100", "4", "500", "1",
                    r".\Users\Analyst\Downloads", "9100001", "2026-03-10 09:15:00.2104500",
                    "FileCreate", "Archive",
                ],
                [
                    "budget_2026.pdf", ".pdf", "2100", "4", "500", "1",
                    r".\Users\Analyst\Downloads", "9100002", "2026-03-10 09:15:04.1002300",
                    "DataExtend|Close", "Archive",
                ],
                [
                    "viewer_setup.msi", ".msi", "2105", "2", "500", "1",
                    r".\Users\Analyst\Downloads", "9100020", "2026-03-10 10:02:12.4000000",
                    "FileCreate|DataExtend|Close", "Archive",
                ],
            ],
        )

        _write_evtx_xml(
            evtx_path,
            [
                {
                    "provider": "Microsoft-Windows-Security-Auditing",
                    "event_id": 4688,
                    "time": "2026-03-10T10:03:05.120000Z",
                    "record_id": 5001,
                    "data": {
                        "SubjectUserName": "Analyst",
                        "NewProcessName": r"C:\Windows\System32\msiexec.exe",
                        "CommandLine": r"msiexec /i C:\Users\Analyst\Downloads\viewer_setup.msi",
                    },
                }
            ],
        )

        return [db_path, mft_path, usn_path, evtx_path]

    # Controlled Inconsistent Synthetic Dataset
    db_path = out / "inconsistent_synthetic_chrome_History.sqlite"
    mft_path = out / "inconsistent_synthetic_MFT.csv"
    usn_path = out / "inconsistent_synthetic_USN.csv"
    evtx_path = out / "inconsistent_synthetic_Security_EVTX.xml"

    _write_chrome_history(
        db_path,
        urls=[
            (1, "https://cdn.synthetic-test.invalid/packages/toolkit_drop.exe", "Synthetic Toolkit", 1),
            (2, "https://docs.synthetic-test.invalid/notes/readme_offline.txt", "Synthetic Offline Note", 1),
            (3, "https://repo.synthetic-test.invalid/archives/audit_bundle.zip", "Synthetic Audit Bundle", 1),
        ],
        visits=[
            (201, 1, _to_webkit_us("2026-03-12T14:20:00Z"), 0),
            (202, 2, _to_webkit_us("2026-03-12T14:25:00Z"), 0),
            (203, 3, _to_webkit_us("2026-03-12T14:30:00Z"), 0),
        ],
        downloads=[
            # Download 1: MFT FileSize mismatch (DECA-R007) + MFT $FN created 2 hours earlier (DECA-R006)
            (
                1,
                r"C:\Users\Analyst\Downloads\toolkit_drop.exe",
                _to_webkit_us("2026-03-12T14:20:05Z"),
                _to_webkit_us("2026-03-12T14:20:15Z"),
                1048576,
                1048576,
                1,
                "application/octet-stream",
                "https://cdn.synthetic-test.invalid/packages/toolkit_drop.exe",
            ),
            # Download 2: No MFT/USN record -> tests Insufficient evidence classification (DECA-R006)
            (
                2,
                r"D:\ExternalDrive\readme_offline.txt",
                _to_webkit_us("2026-03-12T14:25:02Z"),
                _to_webkit_us("2026-03-12T14:25:04Z"),
                4096,
                4096,
                1,
                "text/plain",
                "https://docs.synthetic-test.invalid/notes/readme_offline.txt",
            ),
            # Download 3: Inverted end_time < start_time (DECA-R002)
            (
                3,
                r"C:\Users\Analyst\Downloads\audit_bundle.zip",
                _to_webkit_us("2026-03-12T14:30:10Z"),
                _to_webkit_us("2026-03-12T14:28:00Z"),
                81920,
                81920,
                1,
                "application/zip",
                "https://repo.synthetic-test.invalid/archives/audit_bundle.zip",
            ),
        ],
    )

    _write_csv(
        mft_path,
        MFT_TEMPLATE_COLUMNS,
        [
            # Entry 4100: DECA-R001 ($SI Created0x10 backdated by 7 days with .0000000 zeroing vs $FN Created0x30)
            # AND DECA-R006 (Created0x30 at 12:10Z is >2h before download start 14:20Z)
            # AND DECA-R007 (FileSize 734003 vs Download 1048576)
            [
                "4100", "7", "True", "500", "1", r".\Users\Analyst\Downloads",
                "toolkit_drop.exe", ".exe", "734003", "False",
                "2026-03-05 08:00:00.0000000", "2026-03-12 12:10:00.4829103",
                "2026-03-05 08:00:00.0000000", "2026-03-12 12:10:02.1140021",
                "2026-03-12 14:20:15.1140021", "2026-03-12 12:10:02.1140021",
                "2026-03-12 14:20:15.1140021", "2026-03-12 12:10:00.4829103", "False",
            ],
            # Entry 4101: DECA-R004 (MFT FileName 'staged_payload.bin' conflicts with USN 'temp_cache.dat' with no Rename)
            # AND DECA-R005 (MFT InUse=True conflicts with final USN FileDelete on same FRN 4101-2)
            [
                "4101", "2", "True", "512", "1", r".\Users\Public",
                "staged_payload.bin", ".bin", "65536", "False",
                "2026-03-12 14:21:00.1000000", "2026-03-12 14:21:00.1000000",
                "2026-03-12 14:21:05.2000000", "2026-03-12 14:21:05.2000000",
                "2026-03-12 14:21:05.2000000", "2026-03-12 14:21:05.2000000",
                "2026-03-12 14:21:05.2000000", "2026-03-12 14:21:00.1000000", "False",
            ],
            # Entry 4102: Clean entry matching audit_bundle.zip size so only R002 fires on it
            [
                "4102", "1", "True", "500", "1", r".\Users\Analyst\Downloads",
                "audit_bundle.zip", ".zip", "81920", "False",
                "2026-03-12 14:30:10.3210000", "2026-03-12 14:30:10.3210000",
                "2026-03-12 14:30:12.5000000", "2026-03-12 14:30:12.5000000",
                "2026-03-12 14:30:12.5000000", "2026-03-12 14:30:12.5000000",
                "2026-03-12 14:30:12.5000000", "2026-03-12 14:30:10.3210000", "False",
            ],
        ],
    )

    _write_csv(
        usn_path,
        USN_TEMPLATE_COLUMNS,
        [
            [
                "toolkit_drop.exe", ".exe", "4100", "7", "500", "1",
                r".\Users\Analyst\Downloads", "9200001", "2026-03-12 12:10:00.4829103",
                "FileCreate|DataExtend|Close", "Archive",
            ],
            [
                "temp_cache.dat", ".dat", "4101", "2", "512", "1",
                r".\Users\Public", "9200010", "2026-03-12 14:21:00.1000000",
                "FileCreate", "Archive",
            ],
            [
                "temp_cache.dat", ".dat", "4101", "2", "512", "1",
                r".\Users\Public", "9200011", "2026-03-12 14:22:10.0000000",
                "FileDelete|Close", "Archive",
            ],
            # Post-delete DataExtend on same FRN 4101-2 -> triggers DECA-R002
            [
                "temp_cache.dat", ".dat", "4101", "2", "512", "1",
                r".\Users\Public", "9200012", "2026-03-12 14:23:00.0000000",
                "DataExtend", "Archive",
            ],
            [
                "temp_cache.dat", ".dat", "4101", "2", "512", "1",
                r".\Users\Public", "9200013", "2026-03-12 14:23:15.0000000",
                "FileDelete|Close", "Archive",
            ],
        ],
    )

    _write_evtx_xml(
        evtx_path,
        [
            {
                "provider": "Microsoft-Windows-Security-Auditing",
                "event_id": 4616,
                "time": "2026-03-12T14:22:30.000000Z",
                "record_id": 8801,
                "data": {
                    "SubjectUserName": "Analyst",
                    "ProcessName": r"C:\Windows\System32\svchost.exe",
                    "PreviousTime": "2026-03-12T14:22:30.000000Z",
                    "NewTime": "2026-03-05T08:00:00.000000Z",
                },
            },
            {
                "provider": "Microsoft-Windows-Eventlog",
                "event_id": 1102,
                "time": "2026-03-12T14:24:00.000000Z",
                "record_id": 8802,
                "data": {
                    "SubjectUserName": "Analyst",
                },
            },
        ],
    )

    return [db_path, mft_path, usn_path, evtx_path]
