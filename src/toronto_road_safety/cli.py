"""Command-line interface for Toronto Road Safety Analytics."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .config import load_settings
from .db_pipeline import run_explain_benchmarks, run_postgis_pipeline
from .manifest import verify_raw_datasets
from .offline_processor import build_verified_exports
from .validators import validate_processed_exports


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="toronto-road-safety",
        description="Toronto Road Safety Analytics — Spatial ETL, QA Validation & Portfolio Export CLI",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_verify = sub.add_parser("verify-raw", help="Verify raw dataset SHA-256 checksums against data/manifest.json")
    p_verify.add_argument("--raw-dir", type=Path, default=None)

    sub.add_parser("run-db", help="Execute full PostgreSQL/PostGIS ETL, QA checks, and exports")
    sub.add_parser("benchmark", help="Run EXPLAIN (ANALYZE, BUFFERS) spatial & relational benchmarks")

    p_build = sub.add_parser(
        "build-exports",
        help="Recalculate from raw DBF/CSV + verified PostGIS spatial outputs and write CSV/JSON/GeoJSON",
    )
    p_build.add_argument("--raw-dir", type=Path, required=True)
    p_build.add_argument("--verified-spatial-dir", type=Path, required=True)
    p_build.add_argument("--verified-subq-dir", type=Path, required=True)
    p_build.add_argument("--processed-dir", type=Path, default=None)

    p_val = sub.add_parser("validate", help="Run automated data-quality checks on data/processed/")
    p_val.add_argument("--processed-dir", type=Path, default=None)

    args = parser.parse_args(argv)
    settings = load_settings()

    if args.command == "verify-raw":
        raw_dir = args.raw_dir or settings.raw_data_dir
        results = verify_raw_datasets(raw_dir, settings.manifest_path)
        all_ok = True
        for res in results:
            status = "PASS" if res.passed else "FAIL"
            print(f"[{status}] {res.filename} (exists={res.exists}, bytes={res.actual_bytes}/{res.expected_bytes}, sha256_ok={res.sha256_ok})")
            if not res.passed:
                all_ok = False
        return 0 if all_ok else 1

    if args.command == "run-db":
        summary = run_postgis_pipeline(settings)
        print(json.dumps(summary, indent=2))
        return 0

    if args.command == "benchmark":
        results = run_explain_benchmarks(settings)
        print(json.dumps(results, indent=2))
        return 0

    if args.command == "build-exports":
        out_dir = args.processed_dir or settings.processed_dir
        stats = build_verified_exports(
            raw_dir=args.raw_dir,
            verified_spatial_dir=args.verified_spatial_dir,
            verified_subq_dir=args.verified_subq_dir,
            processed_dir=out_dir,
        )
        print(json.dumps(stats, indent=2))
        return 0

    if args.command == "validate":
        out_dir = args.processed_dir or settings.processed_dir
        findings = validate_processed_exports(out_dir)
        failed = 0
        for item in findings:
            tag = "PASS" if item.passed else "FAIL"
            print(f"[{tag}] {item.name}: {item.detail}")
            if not item.passed:
                failed += 1
        print(f"\nSummary: {len(findings) - failed}/{len(findings)} checks passed.")
        return 0 if failed == 0 else 1

    return 1


if __name__ == "__main__":
    sys.exit(main())
