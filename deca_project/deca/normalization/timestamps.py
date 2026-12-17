"""Precision-aware timestamp identification and UTC normalization.

Design principles:
1. Always preserve the original raw timestamp verbatim.
2. Never assume naive timestamps are local time or silently apply clock-skew correction.
3. Explicitly record epoch, unit, precision, timezone confidence, and forensic semantics.
"""

from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone
from typing import Optional, Union

from deca.models import TimestampField

# Microseconds between 1601-01-01 00:00:00 UTC and 1970-01-01 00:00:00 UTC
CHROME_EPOCH_OFFSET_US = 11_644_473_600_000_000

# 100-nanosecond intervals between 1601-01-01 and 1970-01-01
WINDOWS_EPOCH_OFFSET_100NS = 116_444_736_000_000_000

UNIX_EPOCH = datetime(1970, 1, 1, tzinfo=timezone.utc)
WINDOWS_EPOCH = datetime(1601, 1, 1, tzinfo=timezone.utc)

_TZ_OFFSET_RE = re.compile(r"(Z|[+-]\d{2}:?\d{2})$", re.IGNORECASE)
_FRAC_RE = re.compile(r"\.(\d+)")


def format_utc_iso(dt: datetime, precision: str = "microsecond") -> str:
    """Format a UTC-aware datetime into standardized ISO-8601 UTC string."""
    dt_utc = dt.astimezone(timezone.utc)
    if precision == "second":
        return dt_utc.strftime("%Y-%m-%dT%H:%M:%SZ")
    if precision == "millisecond":
        ms = dt_utc.microsecond // 1000
        return dt_utc.strftime("%Y-%m-%dT%H:%M:%S") + f".{ms:03d}Z"
    return dt_utc.strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def parse_utc_datetime(utc_iso: Optional[str]) -> Optional[datetime]:
    """Parse a normalized UTC ISO-8601 string back into a timezone-aware datetime."""
    if not utc_iso:
        return None
    s = utc_iso.strip()
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(s)
        if dt.tzinfo is None:
            return dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    except ValueError:
        return None


def normalize_webkit_microseconds(raw_val: Union[int, float, str], label: str, semantics: str) -> TimestampField:
    """Convert Chromium/WebKit timestamp (microseconds since 1601-01-01 UTC)."""
    orig = str(raw_val)
    try:
        val_int = int(float(raw_val))
        if val_int <= 0:
            return TimestampField(
                label=label,
                original_value=orig,
                utc_iso=None,
                epoch_type="WebKit/Chromium (1601-01-01 µs)",
                precision="microsecond",
                source_timezone="UTC (epoch-defined)",
                semantics=semantics,
                parse_error="Zero or non-positive WebKit timestamp (unset)",
            )
        unix_us = val_int - CHROME_EPOCH_OFFSET_US
        dt = UNIX_EPOCH + timedelta(microseconds=unix_us)
        return TimestampField(
            label=label,
            original_value=orig,
            utc_iso=format_utc_iso(dt, "microsecond"),
            epoch_type="WebKit/Chromium (1601-01-01 µs)",
            precision="microsecond",
            source_timezone="UTC (epoch-defined)",
            semantics=semantics,
        )
    except Exception as exc:
        return TimestampField(
            label=label,
            original_value=orig,
            utc_iso=None,
            epoch_type="WebKit/Chromium (1601-01-01 µs)",
            precision="unknown",
            source_timezone="UTC (epoch-defined)",
            semantics=semantics,
            parse_error=f"Invalid WebKit timestamp: {exc}",
        )


def normalize_unix_microseconds(raw_val: Union[int, float, str], label: str, semantics: str) -> TimestampField:
    """Convert Firefox moz_historyvisits / Unix microseconds since 1970-01-01 UTC."""
    orig = str(raw_val)
    try:
        val_int = int(float(raw_val))
        if val_int <= 0:
            return TimestampField(
                label=label,
                original_value=orig,
                utc_iso=None,
                epoch_type="Unix epoch (1970-01-01 µs)",
                precision="microsecond",
                source_timezone="UTC (epoch-defined)",
                semantics=semantics,
                parse_error="Zero or non-positive Unix µs timestamp (unset)",
            )
        dt = UNIX_EPOCH + timedelta(microseconds=val_int)
        return TimestampField(
            label=label,
            original_value=orig,
            utc_iso=format_utc_iso(dt, "microsecond"),
            epoch_type="Unix epoch (1970-01-01 µs)",
            precision="microsecond",
            source_timezone="UTC (epoch-defined)",
            semantics=semantics,
        )
    except Exception as exc:
        return TimestampField(
            label=label,
            original_value=orig,
            utc_iso=None,
            epoch_type="Unix epoch (1970-01-01 µs)",
            precision="unknown",
            source_timezone="UTC (epoch-defined)",
            semantics=semantics,
            parse_error=f"Invalid Unix µs timestamp: {exc}",
        )


def normalize_windows_filetime(raw_val: Union[int, float, str], label: str, semantics: str) -> TimestampField:
    """Convert Windows FILETIME (100-nanosecond intervals since 1601-01-01 UTC)."""
    orig = str(raw_val)
    try:
        val_int = int(raw_val)
        if val_int <= 0:
            return TimestampField(
                label=label,
                original_value=orig,
                utc_iso=None,
                epoch_type="Windows FILETIME (1601-01-01 100ns)",
                precision="100ns (truncated to µs in ISO)",
                source_timezone="UTC (epoch-defined)",
                semantics=semantics,
                parse_error="Zero or non-positive FILETIME",
            )
        us = val_int // 10
        dt = WINDOWS_EPOCH + timedelta(microseconds=us)
        return TimestampField(
            label=label,
            original_value=orig,
            utc_iso=format_utc_iso(dt, "microsecond"),
            epoch_type="Windows FILETIME (1601-01-01 100ns)",
            precision="100ns (stored with µs ISO precision)",
            source_timezone="UTC (epoch-defined)",
            semantics=semantics,
        )
    except Exception as exc:
        return TimestampField(
            label=label,
            original_value=orig,
            utc_iso=None,
            epoch_type="Windows FILETIME (1601-01-01 100ns)",
            precision="unknown",
            source_timezone="UTC (epoch-defined)",
            semantics=semantics,
            parse_error=f"Invalid FILETIME: {exc}",
        )


def normalize_timestamp(
    raw_val: Union[int, float, str, None],
    label: str,
    semantics: str,
    hint: str = "auto",
    assumed_utc_when_naive: bool = False,
) -> TimestampField:
    """
    Identify timestamp format, epoch, unit, precision, and timezone, then normalize to UTC.

    Args:
        raw_val: Raw timestamp from forensic artifact.
        label: Field name (e.g., 'Created0x10', 'TimeCreated', 'visit_time').
        semantics: Forensic meaning of the timestamp.
        hint: 'auto', 'webkit_us', 'unix_us', 'unix_ms', 'unix_s', 'filetime', 'iso_utc', 'mftecmd_utc'.
        assumed_utc_when_naive: True only when artifact specification guarantees UTC without trailing 'Z'
            (e.g., MFTECmd standard UTC CSV output).
    """
    if raw_val is None or str(raw_val).strip() == "":
        return TimestampField(
            label=label,
            original_value="" if raw_val is None else str(raw_val),
            utc_iso=None,
            epoch_type="None",
            precision="none",
            source_timezone="N/A",
            semantics=semantics,
            parse_error="Empty timestamp",
        )

    orig = str(raw_val).strip()

    if hint == "webkit_us":
        return normalize_webkit_microseconds(orig, label, semantics)
    if hint == "unix_us":
        return normalize_unix_microseconds(orig, label, semantics)
    if hint == "filetime":
        return normalize_windows_filetime(orig, label, semantics)

    if hint in {"unix_s", "unix_ms"} or (hint == "auto" and orig.isdigit()):
        try:
            num = int(orig)
            if hint == "unix_ms" or (hint == "auto" and 1_000_000_000_000 <= num < 10_000_000_000_000):
                dt = UNIX_EPOCH + timedelta(milliseconds=num)
                return TimestampField(
                    label=label,
                    original_value=orig,
                    utc_iso=format_utc_iso(dt, "millisecond"),
                    epoch_type="Unix epoch (1970-01-01 ms)",
                    precision="millisecond",
                    source_timezone="UTC (epoch-defined)",
                    semantics=semantics,
                )
            if hint == "unix_s" or (hint == "auto" and 1_000_000_000 <= num < 10_000_000_000):
                dt = UNIX_EPOCH + timedelta(seconds=num)
                return TimestampField(
                    label=label,
                    original_value=orig,
                    utc_iso=format_utc_iso(dt, "second"),
                    epoch_type="Unix epoch (1970-01-01 s)",
                    precision="second",
                    source_timezone="UTC (epoch-defined)",
                    semantics=semantics,
                )
            if hint == "auto" and num >= 10_000_000_000_000_000:
                # 17-18 digits: distinguish Windows FILETIME (~1.3e17) vs WebKit (~1.3e16)
                if num >= 100_000_000_000_000_000:
                    return normalize_windows_filetime(num, label, semantics)
                return normalize_webkit_microseconds(num, label, semantics)
            if hint == "auto" and 1_000_000_000_000_000 <= num < 10_000_000_000_000_000:
                return normalize_unix_microseconds(num, label, semantics)
        except Exception as exc:
            return TimestampField(
                label=label,
                original_value=orig,
                utc_iso=None,
                epoch_type="Numeric",
                precision="unknown",
                source_timezone="Unknown",
                semantics=semantics,
                parse_error=str(exc),
            )

    # ISO-8601 / string timestamps (including MFTECmd 7-digit fractional seconds)
    candidate = orig
    frac_match = _FRAC_RE.search(candidate)
    precision = "second"
    if frac_match:
        frac_digits = frac_match.group(1)
        if len(frac_digits) >= 7:
            precision = "100ns (7-digit fractional; µs in ISO)"
            # Python's fromisoformat in 3.11+ handles up to 6 fractional digits reliably across platforms
            candidate = candidate[: frac_match.start(1)] + frac_digits[:6] + candidate[frac_match.end(1) :]
        elif len(frac_digits) >= 4:
            precision = "microsecond"
        else:
            precision = "millisecond"

    has_tz = bool(_TZ_OFFSET_RE.search(candidate))
    parse_str = candidate
    if parse_str.endswith(("Z", "z")):
        parse_str = parse_str[:-1] + "+00:00"
    # Normalize space separator
    parse_str = parse_str.replace(" ", "T", 1) if " " in parse_str and "T" not in parse_str else parse_str

    dt: Optional[datetime] = None
    for fmt in (None, "%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M:%S.%f", "%Y/%m/%d %H:%M:%S"):
        try:
            if fmt is None:
                dt = datetime.fromisoformat(parse_str)
            else:
                dt = datetime.strptime(candidate, fmt)
            break
        except ValueError:
            continue

    if dt is None:
        return TimestampField(
            label=label,
            original_value=orig,
            utc_iso=None,
            epoch_type="String timestamp",
            precision="unknown",
            source_timezone="Unparsed",
            semantics=semantics,
            parse_error=f"Unrecognized timestamp format: '{orig}'",
        )

    if dt.tzinfo is not None:
        offset = dt.utcoffset()
        tz_label = "UTC (explicit Z/+00:00)" if offset == timedelta(0) else f"Explicit offset ({dt.tzinfo})"
        dt_utc = dt.astimezone(timezone.utc)
        return TimestampField(
            label=label,
            original_value=orig,
            utc_iso=format_utc_iso(dt_utc, "microsecond" if "microsecond" in precision or "100ns" in precision else precision),
            epoch_type="ISO-8601 Calendar",
            precision=precision,
            source_timezone=tz_label,
            semantics=semantics,
        )

    # Naive string timestamp: never assume local time blindly
    if assumed_utc_when_naive or hint == "mftecmd_utc":
        tz_label = "UTC (MFTECmd default UTC output; no explicit offset)"
        dt_utc = dt.replace(tzinfo=timezone.utc)
    else:
        tz_label = "Unspecified / Naive (treated as UTC reference without skew adjustment)"
        dt_utc = dt.replace(tzinfo=timezone.utc)

    return TimestampField(
        label=label,
        original_value=orig,
        utc_iso=format_utc_iso(dt_utc, "microsecond" if "microsecond" in precision or "100ns" in precision else precision),
        epoch_type="Calendar string",
        precision=precision,
        source_timezone=tz_label,
        semantics=semantics,
    )
