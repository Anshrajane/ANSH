"""Unit tests for DECA precision-aware UTC timestamp conversion."""

import unittest

from deca.normalization.timestamps import normalize_timestamp, parse_utc_datetime


class TestTimestampNormalization(unittest.TestCase):
    def test_webkit_microseconds_conversion(self):
        # 2026-03-10T09:15:00.000000Z in WebKit microseconds
        # Unix timestamp for 2026-03-10T09:15:00Z = 1773134100s
        webkit_val = 1773134100 * 1_000_000 + 11_644_473_600_000_000
        tf = normalize_timestamp(webkit_val, label="visit_time", semantics="Chrome visit", hint="webkit_us")
        self.assertEqual(tf.original_value, str(webkit_val))
        self.assertEqual(tf.utc_iso, "2026-03-10T09:15:00.000000Z")
        self.assertEqual(tf.precision, "microsecond")

    def test_firefox_unix_microseconds_conversion(self):
        unix_us = 1773134100 * 1_000_000 + 250_000
        tf = normalize_timestamp(unix_us, label="visit_date", semantics="Firefox visit", hint="unix_us")
        self.assertEqual(tf.utc_iso, "2026-03-10T09:15:00.250000Z")
        self.assertIn("Unix", tf.epoch_type)

    def test_windows_filetime_conversion(self):
        # 2026-03-10T09:15:00Z in FILETIME (100ns intervals since 1601)
        filetime = (1773134100 * 10_000_000) + 116_444_736_000_000_000
        tf = normalize_timestamp(filetime, label="ft", semantics="FILETIME", hint="filetime")
        self.assertEqual(tf.utc_iso, "2026-03-10T09:15:00.000000Z")

    def test_explicit_timezone_offset_preserved_and_converted(self):
        raw = "2026-03-10T14:45:00+05:30"
        tf = normalize_timestamp(raw, label="ev", semantics="Offset test", hint="auto")
        self.assertEqual(tf.original_value, raw)
        self.assertEqual(tf.utc_iso, "2026-03-10T09:15:00Z")
        self.assertIn("Explicit offset", tf.source_timezone)

    def test_mftecmd_7_digit_fractional_utc(self):
        raw = "2026-03-10 09:15:00.1234567"
        tf = normalize_timestamp(raw, label="Created0x10", semantics="$SI Created", hint="mftecmd_utc", assumed_utc_when_naive=True)
        self.assertEqual(tf.original_value, raw)
        self.assertEqual(tf.utc_iso, "2026-03-10T09:15:00.123456Z")
        self.assertIn("100ns", tf.precision)
        self.assertIsNotNone(parse_utc_datetime(tf.utc_iso))


if __name__ == "__main__":
    unittest.main()
