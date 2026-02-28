"""
data_quality.py
---------------
Validates extracted clinical data against EDC submission rules.
Produces a DQ report flagging missing values, out-of-range lab results,
and incomplete patient records — mimicking pre-submission QC checks
required before loading data into an EDC system.

Usage:
    python src/data_quality.py --input outputs --report outputs/dq_report.csv
"""

import argparse
from pathlib import Path

import pandas as pd


# ── Validation rules (mirrors typical EDC edit checks) ───────────────────────

OBS_RANGES = {
    "hba1c_pct":        (4.0,  15.0),
    "egfr_ml_min":      (5.0,  150.0),
    "systolic_bp_mmhg": (60.0, 220.0),
}

REQUIRED_PATIENT_FIELDS = ["patient_id", "gender", "birth_date"]
REQUIRED_EDC_FIELDS     = list(OBS_RANGES.keys())


# ── Check functions ───────────────────────────────────────────────────────────

def check_missing_demographics(patients_df: pd.DataFrame) -> pd.DataFrame:
    issues = []
    for _, row in patients_df.iterrows():
        for field in REQUIRED_PATIENT_FIELDS:
            if pd.isna(row.get(field)) or str(row.get(field, "")).strip() == "":
                issues.append({
                    "patient_id": row["patient_id"],
                    "check":      "MISSING_REQUIRED_FIELD",
                    "field":      field,
                    "value":      None,
                    "severity":   "ERROR",
                    "message":    f"Required demographic field '{field}' is missing",
                })
    return pd.DataFrame(issues)


def check_lab_ranges(edc_df: pd.DataFrame) -> pd.DataFrame:
    issues = []
    for _, row in edc_df.iterrows():
        for field, (lo, hi) in OBS_RANGES.items():
            val = row.get(field)
            if pd.isna(val):
                issues.append({
                    "patient_id": row["patient_id"],
                    "check":      "MISSING_LAB_VALUE",
                    "field":      field,
                    "value":      None,
                    "severity":   "WARNING",
                    "message":    f"Lab value '{field}' not recorded for this patient",
                })
            elif not (lo <= float(val) <= hi):
                issues.append({
                    "patient_id": row["patient_id"],
                    "check":      "OUT_OF_RANGE",
                    "field":      field,
                    "value":      val,
                    "severity":   "ERROR",
                    "message":    f"'{field}' value {val} outside expected range [{lo}, {hi}]",
                })
    return pd.DataFrame(issues)


def check_duplicate_patients(patients_df: pd.DataFrame) -> pd.DataFrame:
    issues = []
    dupes = patients_df[patients_df.duplicated(subset=["given_name", "family_name", "birth_date"], keep=False)]
    for _, row in dupes.iterrows():
        issues.append({
            "patient_id": row["patient_id"],
            "check":      "POTENTIAL_DUPLICATE",
            "field":      "name + birth_date",
            "value":      f"{row['given_name']} {row['family_name']} / {row['birth_date']}",
            "severity":   "WARNING",
            "message":    "Possible duplicate patient record (same name + DOB)",
        })
    return pd.DataFrame(issues)


# ── Summary printer ───────────────────────────────────────────────────────────

def print_summary(report_df: pd.DataFrame, n_patients: int):
    print("=" * 60)
    print("DATA QUALITY REPORT")
    print("=" * 60)
    print(f"Patients assessed : {n_patients}")
    print(f"Total issues found: {len(report_df)}")
    print()

    if report_df.empty:
        print("No issues found. Data is EDC-ready.")
        return

    for severity in ["ERROR", "WARNING"]:
        subset = report_df[report_df["severity"] == severity]
        if not subset.empty:
            print(f"  {severity}S ({len(subset)}):")
            for check, grp in subset.groupby("check"):
                print(f"    [{check}] — {len(grp)} occurrence(s)")
    print()

    error_count   = len(report_df[report_df["severity"] == "ERROR"])
    warning_count = len(report_df[report_df["severity"] == "WARNING"])
    status = "FAIL" if error_count > 0 else "PASS (with warnings)" if warning_count > 0 else "PASS"
    print(f"  Overall status: {status}")
    print("=" * 60)


# ── Main ─────────────────────────────────────────────────────────────────────

def run_dq(input_dir: str, report_path: str):
    in_path = Path(input_dir)

    patients_df = pd.read_csv(in_path / "patients.csv")
    edc_df      = pd.read_csv(in_path / "edc_ready.csv")

    frames = [
        check_missing_demographics(patients_df),
        check_lab_ranges(edc_df),
        check_duplicate_patients(patients_df),
    ]
    non_empty = [f for f in frames if not f.empty]
    report_df = pd.concat(non_empty, ignore_index=True) if non_empty else pd.DataFrame()

    print_summary(report_df, n_patients=len(patients_df))

    if not report_df.empty:
        out = Path(report_path)
        out.parent.mkdir(parents=True, exist_ok=True)
        report_df.to_csv(out, index=False)
        print(f"\nFull report saved to: {report_path}")

    return report_df


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run data quality checks on extracted clinical data")
    parser.add_argument("--input",  default="outputs",                help="Directory with parsed CSVs")
    parser.add_argument("--report", default="outputs/dq_report.csv", help="Output path for DQ report CSV")
    args = parser.parse_args()
    run_dq(args.input, args.report)
