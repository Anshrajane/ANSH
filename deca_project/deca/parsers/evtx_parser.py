"""Windows Event Log (.evtx binary via python-evtx and .xml export) parser."""

from __future__ import annotations

import os
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any, Dict, List, Tuple

from deca.models import NormalizedRecord
from deca.normalization.timestamps import normalize_timestamp

try:
    from Evtx.Evtx import Evtx  # type: ignore

    HAS_PYTHON_EVTX = True
except ImportError:
    Evtx = None
    HAS_PYTHON_EVTX = False


def _strip_ns(tag: str) -> str:
    if "}" in tag:
        return tag.split("}", 1)[1]
    return tag


def _parse_event_element(
    event_elem: ET.Element,
    file_id: str,
    artifact_name: str,
    idx: int,
) -> NormalizedRecord:
    system_data: Dict[str, Any] = {}
    event_data: Dict[str, Any] = {}
    system_time_raw = ""

    for child in event_elem:
        cname = _strip_ns(child.tag)
        if cname == "System":
            for snode in child:
                sname = _strip_ns(snode.tag)
                if sname == "TimeCreated":
                    system_time_raw = snode.attrib.get("SystemTime", "")
                    system_data["TimeCreated"] = system_time_raw
                elif sname == "Provider":
                    system_data["ProviderName"] = snode.attrib.get("Name", "")
                    system_data["ProviderGuid"] = snode.attrib.get("Guid", "")
                elif sname == "Security":
                    system_data["UserID"] = snode.attrib.get("UserID", "")
                elif sname == "Execution":
                    system_data["ProcessID"] = snode.attrib.get("ProcessID", "")
                    system_data["ThreadID"] = snode.attrib.get("ThreadID", "")
                else:
                    system_data[sname] = (snode.text or "").strip()
        elif cname == "EventData":
            for dnode in child:
                dname = dnode.attrib.get("Name") or _strip_ns(dnode.tag)
                event_data[dname] = (dnode.text or "").strip()
        elif cname == "UserData":
            for uchild in child:
                for sub in uchild.iter():
                    st = _strip_ns(sub.tag)
                    if sub.text and sub.text.strip():
                        event_data[st] = sub.text.strip()

    event_id_raw = str(system_data.get("EventID", "")).strip()
    try:
        event_id = int(event_id_raw) if event_id_raw.isdigit() else event_id_raw
    except Exception:
        event_id = event_id_raw

    record_number = str(system_data.get("EventRecordID", idx))
    ts_field = normalize_timestamp(
        system_time_raw,
        label="System.TimeCreated",
        semantics="Windows Event Log TimeCreated.SystemTime (UTC)",
        hint="iso_utc",
        assumed_utc_when_naive=True,
    )

    # Extract commonly correlated object/process paths
    target_path = (
        event_data.get("ObjectName")
        or event_data.get("TargetFilename")
        or event_data.get("NewProcessName")
        or event_data.get("ProcessName")
        or event_data.get("Image")
        or ""
    )
    filename_only = os.path.basename(target_path.replace("\\", "/")) if target_path else ""

    identifiers = {
        "EventRecordID": record_number,
        "EventID": event_id,
        "Channel": system_data.get("Channel", ""),
        "Computer": system_data.get("Computer", ""),
        "TargetPath": target_path,
        "FileName": filename_only,
        "ProcessID": system_data.get("ProcessID", "") or event_data.get("ProcessId", ""),
    }

    attributes = {
        "Provider": system_data.get("ProviderName", ""),
        "Level": system_data.get("Level", ""),
        "UserID": system_data.get("UserID", "") or event_data.get("SubjectUserName", ""),
        "EventData": event_data,
    }

    return NormalizedRecord(
        record_id=f"{file_id}:EVTX:{record_number}",
        file_id=file_id,
        artifact_name=artifact_name,
        artifact_type="evtx",
        record_type=f"EventID_{event_id}" if event_id != "" else "EventRecord",
        primary_timestamp_utc=ts_field.utc_iso,
        primary_timestamp_original=ts_field.original_value,
        primary_timestamp_semantics=ts_field.semantics,
        timestamps=[ts_field],
        identifiers=identifiers,
        attributes=attributes,
        raw_excerpt={"System": system_data, "EventData": event_data},
    )


def parse_evtx_file(file_path: str | Path, file_id: str, artifact_type: str) -> Tuple[List[NormalizedRecord], List[str], str]:
    """
    Parse a binary .evtx file (using python-evtx) or a Windows Event Log XML export (.xml).
    Returns (records, warnings, parser_used).
    """
    p = Path(file_path)
    warnings: List[str] = []
    records: List[NormalizedRecord] = []

    if artifact_type == "evtx":
        if not HAS_PYTHON_EVTX:
            raise RuntimeError(
                "Binary .evtx parsing requires the 'python-evtx' package, which is not installed in this runtime. "
                "Install dependencies via 'pip install -r requirements.txt' on Windows 11/Python 3.12+, "
                "or export the log from Windows Event Viewer / wevtutil as XML (.xml)."
            )
        with Evtx(str(p)) as evtx_log:
            for idx, rec in enumerate(evtx_log.records(), start=1):
                try:
                    xml_str = rec.xml()
                    elem = ET.fromstring(xml_str)
                    records.append(_parse_event_element(elem, file_id, p.name, idx))
                except Exception as exc:
                    warnings.append(f"Skipped malformed EVTX record #{idx}: {exc}")
        return records, warnings, "python-evtx (binary .evtx)"

    # XML Export path (.xml)
    try:
        tree = ET.parse(str(p))
        root = tree.getroot()
    except ET.ParseError as exc:
        raise ValueError(f"Invalid Windows Event Log XML file '{p.name}': {exc}") from exc

    root_name = _strip_ns(root.tag)
    event_nodes: List[ET.Element] = []
    if root_name == "Event":
        event_nodes = [root]
    else:
        for node in root.iter():
            if _strip_ns(node.tag) == "Event":
                event_nodes.append(node)

    if not event_nodes:
        raise ValueError(f"No <Event> elements found in XML file '{p.name}'.")

    for idx, elem in enumerate(event_nodes, start=1):
        try:
            records.append(_parse_event_element(elem, file_id, p.name, idx))
        except Exception as exc:
            warnings.append(f"Skipped malformed XML Event #{idx}: {exc}")

    return records, warnings, "xml.etree.ElementTree (EVTX XML)"
