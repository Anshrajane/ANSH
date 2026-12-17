"""Unit tests for file validation, SHA-256 integrity, and artifact parsers."""

import tempfile
import unittest
from pathlib import Path

from deca.hashing import compute_sha256_file, validate_evidence_file
from deca.parsers import parse_browser_sqlite, parse_evtx_file, parse_mft_csv, parse_usn_csv
from deca.sample_data import create_sample_dataset


class TestParsersAndValidation(unittest.TestCase):
    def test_invalid_file_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            bad = Path(tmp) / "fake.sqlite"
            bad.write_bytes(b"NOT_A_SQLITE_FILE")
            ok, art_type, _, msg = validate_evidence_file(bad)
            self.assertFalse(ok)
            self.assertEqual(art_type, "unsupported")
            self.assertIn("SQLite", msg)

    def test_unsupported_extension_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            exe = Path(tmp) / "binary.exe"
            exe.write_bytes(b"MZ1234")
            ok, _, _, _ = validate_evidence_file(exe)
            self.assertFalse(ok)

    def test_sample_artifacts_parse_and_preserve_sha256(self):
        with tempfile.TemporaryDirectory() as tmp:
            paths = create_sample_dataset(tmp, scenario="clean")
            hashes_before = {p.name: compute_sha256_file(p) for p in paths}

            for p in paths:
                ok, art_type, _, _ = validate_evidence_file(p)
                self.assertTrue(ok, f"Expected valid file: {p.name}")
                if art_type == "browser_sqlite":
                    recs, _, _ = parse_browser_sqlite(p, "F1")
                    self.assertGreaterEqual(len(recs), 4)
                elif art_type == "mft_csv":
                    recs, _, _ = parse_mft_csv(p, "F2")
                    self.assertEqual(len(recs), 2)
                elif art_type == "usn_csv":
                    recs, _, _ = parse_usn_csv(p, "F3")
                    self.assertEqual(len(recs), 3)
                elif art_type == "evtx_xml":
                    recs, _, _ = parse_evtx_file(p, "F4", art_type)
                    self.assertEqual(len(recs), 1)

            # Verify original evidence files were never modified
            hashes_after = {p.name: compute_sha256_file(p) for p in paths}
            self.assertEqual(hashes_before, hashes_after)


if __name__ == "__main__":
    unittest.main()
