"""Unit tests for cross-artifact correlation and deterministic detection rules."""

import tempfile
import unittest

from deca.pipeline import run_analysis
from deca.rules.base import CLASS_CONFIRMED, CLASS_INSUFFICIENT, CLASS_POTENTIAL
from deca.sample_data import create_sample_dataset


class TestRulesAndCorrelation(unittest.TestCase):
    def test_clean_dataset_produces_zero_inconsistencies(self):
        with tempfile.TemporaryDirectory() as tmp:
            paths = create_sample_dataset(tmp, scenario="clean")
            res = run_analysis(paths)
            summary = res["summary"]
            self.assertEqual(summary["files_errored"], 0)
            self.assertEqual(summary["confirmed_inconsistencies"], 0)
            self.assertEqual(summary["potential_inconsistencies"], 0)
            self.assertEqual(summary["insufficient_evidence"], 0)
            self.assertGreaterEqual(summary["records_correlated"], 2)

    def test_controlled_inconsistent_dataset_triggers_all_expected_rules(self):
        with tempfile.TemporaryDirectory() as tmp:
            paths = create_sample_dataset(tmp, scenario="inconsistent")
            res = run_analysis(paths)
            findings = res["findings"]
            rule_ids = {f["rule_id"] for f in findings}

            # All 7 rules should produce their expected deterministic findings
            for expected_rule in [
                "DECA-R001",
                "DECA-R002",
                "DECA-R003",
                "DECA-R004",
                "DECA-R005",
                "DECA-R006",
                "DECA-R007",
            ]:
                self.assertIn(expected_rule, rule_ids, f"Missing expected finding from {expected_rule}")

            # Verify epistemological distinction: missing corroboration is Insufficient evidence, not Confirmed
            r006_insufficient = [
                f for f in findings
                if f["rule_id"] == "DECA-R006" and f["classification"] == CLASS_INSUFFICIENT
            ]
            self.assertGreaterEqual(len(r006_insufficient), 1)

            # Verify confirmed and potential counts exist
            self.assertGreaterEqual(res["summary"]["confirmed_inconsistencies"], 4)
            self.assertGreaterEqual(res["summary"]["potential_inconsistencies"], 1)

            # Verify traceability fields on every finding
            for f in findings:
                self.assertTrue(f["finding_id"].startswith("DECA-F"))
                self.assertIn(f["classification"], {CLASS_CONFIRMED, CLASS_POTENTIAL, CLASS_INSUFFICIENT})
                self.assertGreaterEqual(len(f["related_record_ids"]), 1)
                self.assertGreaterEqual(len(f["supporting_evidence"]), 1)


if __name__ == "__main__":
    unittest.main()
