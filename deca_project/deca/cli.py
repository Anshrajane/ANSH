"""CLI entry point for DECA Python forensic engine.

Supports:
  python -m deca.cli analyze --files <path1> <path2> ...
  python -m deca.cli sample --scenario <clean|inconsistent>
  python -m deca.cli export-pdf --input <analysis.json> --output <report.pdf>
  python -m deca.cli export-csv --input <analysis.json> --output <findings.csv>
  python -m deca.cli export-project-zip --output <deca_project.zip>
"""

from __future__ import annotations

import argparse
import json
import sys
import tempfile
import zipfile
from pathlib import Path

from deca.pipeline import run_analysis
from deca.reporting import generate_findings_csv, generate_forensic_pdf
from deca.sample_data import create_sample_dataset


def main() -> int:
    parser = argparse.ArgumentParser(prog="deca.cli")
    sub = parser.add_subparsers(dest="command", required=True)

    p_analyze = sub.add_parser("analyze")
    p_analyze.add_argument("--files", nargs="+", required=True)

    p_sample = sub.add_parser("sample")
    p_sample.add_argument("--scenario", choices=["clean", "inconsistent"], default="inconsistent")

    p_pdf = sub.add_parser("export-pdf")
    p_pdf.add_argument("--input", required=True)
    p_pdf.add_argument("--output", required=True)

    p_csv = sub.add_parser("export-csv")
    p_csv.add_argument("--input", required=True)
    p_csv.add_argument("--output", required=True)

    p_zip = sub.add_parser("export-project-zip")
    p_zip.add_argument("--output", required=True)

    args = parser.parse_args()

    if args.command == "analyze":
        result = run_analysis(args.files)
        sys.stdout.write(json.dumps(result, ensure_ascii=False))
        return 0

    if args.command == "sample":
        with tempfile.TemporaryDirectory(prefix="deca_sample_") as tmp:
            paths = create_sample_dataset(tmp, scenario=args.scenario)
            result = run_analysis(paths)
            result["scenario"] = args.scenario
            result["synthetic_notice"] = (
                f"SYNTHETIC DATASET ({args.scenario.upper()}): All records in this run were generated "
                "deterministically for testing and demonstration. Never fabricate real forensic findings."
            )
            sys.stdout.write(json.dumps(result, ensure_ascii=False))
        return 0

    if args.command == "export-pdf":
        data = json.loads(Path(args.input).read_text(encoding="utf-8"))
        pdf_bytes = generate_forensic_pdf(data)
        Path(args.output).write_bytes(pdf_bytes)
        return 0

    if args.command == "export-csv":
        data = json.loads(Path(args.input).read_text(encoding="utf-8"))
        csv_text = generate_findings_csv(data.get("findings", []))
        Path(args.output).write_text(csv_text, encoding="utf-8")
        return 0

    if args.command == "export-project-zip":
        project_root = Path(__file__).resolve().parent.parent
        out_zip = Path(args.output)
        with zipfile.ZipFile(out_zip, "w", zipfile.ZIP_DEFLATED) as zf:
            for item in sorted(project_root.rglob("*")):
                if item.is_dir():
                    continue
                if "__pycache__" in item.parts or ".pytest_cache" in item.parts:
                    continue
                arcname = Path("deca_project") / item.relative_to(project_root)
                zf.write(item, arcname)
        return 0

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
