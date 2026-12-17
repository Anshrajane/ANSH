# DECA – Digital Evidence Consistency Analyser

DECA is a deterministic, rule-based digital forensic framework for automated cross-artifact consistency analysis across Windows Event Logs (`.evtx` / `.xml`), Browser History SQLite databases (`.sqlite` / `.db`), NTFS Master File Table CSV exports (`MFTECmd`), and NTFS USN Journal CSV exports (`MFTECmd`).

> **Investigative Notice:** DECA findings represent deterministic cross-artifact inconsistencies and investigative leads requiring examiner verification. They are not proof of tampering, intent, or malicious activity.

---

## Project Structure

```text
deca_project/
├── app.py                              # Streamlit forensic dashboard
├── requirements.txt                    # Python 3.12+ dependencies
├── README.md
├── deca/
│   ├── __init__.py
│   ├── cli.py                          # Headless CLI & JSON bridge
│   ├── hashing.py                      # SHA-256 verification & file validation
│   ├── models.py                       # Canonical forensic data models
│   ├── pipeline.py                     # End-to-end analysis pipeline
│   ├── correlation/
│   │   └── correlator.py               # FRN, filename & temporal window correlator
│   ├── normalization/
│   │   └── timestamps.py               # UTC normalization (WebKit, Unix, FILETIME, ISO-8601)
│   ├── parsers/
│   │   ├── browser_parser.py           # Read-only SQLite3 Chromium & Firefox parser
│   │   ├── evtx_parser.py              # python-evtx binary & EVTX XML parser
│   │   ├── mft_parser.py               # MFTECmd $MFT CSV parser
│   │   └── usn_parser.py               # MFTECmd $UsnJrnl CSV parser
│   ├── reporting/
│   │   ├── csv_report.py               # Findings & UTC timeline CSV export
│   │   └── pdf_report.py               # ReportLab & pure-Python PDF export
│   ├── rules/
│   │   ├── base.py                     # Classifications & BaseRule
│   │   ├── temporal_rules.py           # DECA-R001, DECA-R002, DECA-R003
│   │   ├── filesystem_rules.py         # DECA-R004, DECA-R005
│   │   ├── activity_rules.py           # DECA-R006
│   │   ├── attribute_rules.py          # DECA-R007
│   │   └── engine.py                   # RuleEngine orchestrator
│   └── sample_data/
│       ├── generator.py                # Clean & Controlled Inconsistent synthetic datasets
│       └── templates.py                # MFTECmd MFT & USN CSV templates
└── tests/
    ├── test_timestamps.py
    ├── test_parsers.py
    ├── test_rules_and_correlation.py
    └── test_reporting.py
```

---

## Windows 11 Installation & Run Commands

Ensure **Python 3.12+** is installed and on `PATH`:

```powershell
cd deca_project
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

Launch the Streamlit forensic dashboard:

```powershell
streamlit run app.py
```

Run the automated test suite:

```powershell
pytest -v
# or using Python stdlib unittest:
python -m unittest discover -s tests -v
```

Generate synthetic datasets or run CLI analysis:

```powershell
python -m deca.cli sample --scenario inconsistent > inconsistent_analysis.json
python -m deca.cli sample --scenario clean > clean_analysis.json
```

---

## Known Limitations

1. **No Automatic Clock-Skew Compensation**: DECA preserves raw timestamps and normalizes them strictly based on artifact epoch/offset rules. Without an independent NTP/DC time anchor, clock skew is not silently rewritten.
2. **MFTECmd Naive Timestamps**: MFTECmd outputs UTC timestamps without trailing `Z` by default; DECA treats MFTECmd CSV timestamps as UTC per MFTECmd specification and records `source_timezone` transparently.
3. **USN Journal Rollover**: `$UsnJrnl` is a circular buffer; missing `RenameNewName` or `FileCreate` entries may reflect normal journal wrapping rather than manipulation.
4. **Binary `.evtx` Parsing**: Requires `python-evtx` (included in `requirements.txt`). When running without third-party dependencies, Windows Event Log XML exports (`.xml`) are supported via Python's built-in `xml.etree.ElementTree`.
5. **Browser Support**: Chromium/Edge (`History` SQLite) visits & downloads and Firefox (`places.sqlite`) visits are supported. Firefox `moz_annos` legacy downloads are not yet parsed.
