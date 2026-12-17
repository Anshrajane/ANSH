"""Cryptographic hashing and read-only evidence file validation."""

from __future__ import annotations

import hashlib
import os
from pathlib import Path
from typing import Tuple

MAX_EVIDENCE_FILE_BYTES = 100 * 1024 * 1024  # 100 MiB safety limit

ALLOWED_EXTENSIONS = {".evtx", ".xml", ".sqlite", ".db", ".csv"}


def compute_sha256_bytes(data: bytes) -> str:
    """Calculate SHA-256 hex digest from raw bytes."""
    h = hashlib.sha256()
    h.update(data)
    return h.hexdigest()


def compute_sha256_file(file_path: str | Path) -> str:
    """Calculate SHA-256 hex digest of a file without modifying it."""
    h = hashlib.sha256()
    with open(file_path, "rb") as f:
        while True:
            chunk = f.read(65536)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def detect_artifact_type(filename: str, header_bytes: bytes) -> Tuple[str, Optional[str]]:
    """
    Identify evidence artifact type from filename and magic bytes.
    Returns (artifact_type, error_message).
    """
    ext = Path(filename).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        return (
            "unsupported",
            f"Unsupported file extension '{ext or '(none)'}'. Supported formats: .evtx, .xml (EVTX XML), .sqlite, .db, .csv (MFTECmd MFT/USN).",
        )

    if len(header_bytes) == 0:
        return "unsupported", "File is empty (0 bytes)."

    if ext == ".evtx":
        if header_bytes.startswith(b"ElfFile\x00"):
            return "evtx", None
        # Allow XML mistakenly saved or exported with .evtx? No, validate strictly for forensic accuracy.
        return (
            "unsupported",
            "Invalid .evtx binary header (expected Windows EVTX magic 'ElfFile\\x00').",
        )

    if ext == ".xml":
        stripped = header_bytes.lstrip(b"\xef\xbb\xbf\r\n\t ")
        if stripped.startswith(b"<") and (b"Event" in header_bytes[:512] or b"<?xml" in stripped[:64]):
            return "evtx_xml", None
        return (
            "unsupported",
            "XML file does not appear to be a Windows Event Log XML export (<Events> / <Event>).",
        )

    if ext in {".sqlite", ".db"}:
        if header_bytes.startswith(b"SQLite format 3\x00"):
            return "browser_sqlite", None
        return (
            "unsupported",
            "Invalid SQLite database header (expected 'SQLite format 3\\x00').",
        )

    if ext == ".csv":
        try:
            first_line = header_bytes.splitlines()[0].decode("utf-8-sig", errors="replace").strip()
        except Exception:
            first_line = ""
        cols = {c.strip().strip('"').lower() for c in first_line.split(",") if c.strip()}
        # MFTECmd MFT indicators
        mft_markers = {"entrynumber", "sequencenumber", "parententrynumber", "created0x10", "created0x30"}
        usn_markers = {"updatetimestamp", "updatereasons", "updatesequencenumber"}
        if len(cols & usn_markers) >= 2 or ("updatetimestamp" in cols and "updatereasons" in cols):
            return "usn_csv", None
        if len(cols & mft_markers) >= 2 or ("entrynumber" in cols and "created0x10" in cols):
            return "mft_csv", None
        return (
            "unsupported",
            "CSV header does not match MFTECmd MFT or USN Journal columns. "
            "See the CSV Templates section for required MFTECmd headers.",
        )

    return "unsupported", "Unable to determine artifact type."


def validate_evidence_file(file_path: str | Path, max_bytes: int = MAX_EVIDENCE_FILE_BYTES) -> Tuple[bool, str, int, str]:
    """
    Validate an on-disk evidence file read-only.
    Returns (is_valid, artifact_type, size_bytes, error_or_ok).
    """
    p = Path(file_path)
    if not p.exists() or not p.is_file():
        return False, "unsupported", 0, f"File does not exist: {p.name}"

    size_bytes = os.path.getsize(p)
    if size_bytes == 0:
        return False, "unsupported", 0, "File is empty (0 bytes)."
    if size_bytes > max_bytes:
        return False, "unsupported", size_bytes, f"File exceeds maximum allowed size ({max_bytes // (1024 * 1024)} MiB)."

    with open(p, "rb") as f:
        header = f.read(4096)

    artifact_type, err = detect_artifact_type(p.name, header)
    if err:
        return False, artifact_type, size_bytes, err
    return True, artifact_type, size_bytes, "OK"
