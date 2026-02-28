"""
run_pipeline.py
---------------
End-to-end runner for the EHR → EDC integration pipeline:

  Step 1: Generate synthetic FHIR R4 patient bundles
  Step 2: Parse bundles → EDC-ready flat tables
  Step 3: Run data quality checks → DQ report

Usage:
    python run_pipeline.py                  # defaults: 20 patients
    python run_pipeline.py --patients 50   # generate 50 patients
"""

import argparse
import sys
from pathlib import Path

# Add src/ to path so we can import modules directly
sys.path.insert(0, str(Path(__file__).parent / "src"))

from generate_synthetic_fhir import main as generate
from fhir_parser import parse_all
from data_quality import run_dq


def main(n_patients: int):
    print("=" * 60)
    print("EHR → EDC INTEGRATION PIPELINE")
    print("=" * 60)

    print(f"\n[Step 1/3] Generating {n_patients} synthetic FHIR R4 patient bundles...")
    generate(n_patients=n_patients, out_dir="data/synthetic")

    print("\n[Step 2/3] Parsing FHIR bundles → EDC-ready tables...")
    parse_all(input_dir="data/synthetic", output_dir="outputs")

    print("\n[Step 3/3] Running data quality checks...")
    run_dq(input_dir="outputs", report_path="outputs/dq_report.csv")

    print("\nPipeline complete.")
    print("  outputs/edc_ready.csv   ← ready for EDC import")
    print("  outputs/dq_report.csv   ← data quality issues to resolve")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run the full EHR → EDC pipeline")
    parser.add_argument("--patients", type=int, default=20)
    args = parser.parse_args()
    main(args.patients)
