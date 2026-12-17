"""Unit tests for CSV and PDF report generation."""

import tempfile
import unittest

from deca.pipeline import run_analysis
from deca.reporting import generate_findings_csv, generate_forensic_pdf, generate_timeline_csv
from deca.sample_data import create_sample_dataset


class TestReporting(unittest.TestCase):
    def test_csv_and_pdf_generation(self):
        with tempfile.TemporaryDirectory() as tmp:
            paths = create_sample_dataset(tmp, scenario="inconsistent")
            res = run_analysis(paths)

            csv_findings = generate_findings_csv(res["findings"])
            self.assertIn("DECA-R001", csv_findings)
            self.assertIn("Confirmed inconsistency", csv_findings)

            csv_timeline = generate_timeline_csv(res["records"])
            self.assertIn("primary_timestamp_utc", csv_timeline)

            pdf_bytes = generate_forensic_pdf(res)
            self.assertTrue(pdf_bytes.startswith(b"%PDF-"))
            self.assertGreater(len(pdf_bytes), 500)


if __name__ == "__main__":
    unittest.main()
