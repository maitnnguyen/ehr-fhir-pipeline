"""
fhir_parser.py
--------------
Parses FHIR R4 Patient Bundles and extracts structured clinical data
into flat, EDC-ready tabular format (mimicking what Medidata Rave / Veeva
Vault EDC systems expect for eCRF population).

Extracted tables:
  - patients       : demographics
  - conditions     : diagnoses with SNOMED codes
  - observations   : lab values (HbA1c, eGFR, systolic BP) with LOINC codes
  - medications    : active prescriptions with RxNorm codes

Usage:
    python src/fhir_parser.py --input data/synthetic --output outputs
"""

import json
import argparse
from pathlib import Path
from datetime import datetime

import pandas as pd


# ── LOINC code → short EDC field name mapping ─────────────────────────────────
LOINC_MAP = {
    "4548-4":  "hba1c_pct",
    "33914-3": "egfr_ml_min",
    "8480-6":  "systolic_bp_mmhg",
}

# ── Helpers ───────────────────────────────────────────────────────────────────

def load_bundle(path: Path) -> dict:
    with open(path) as f:
        return json.load(f)

def get_resources(bundle: dict, resource_type: str) -> list[dict]:
    return [
        e["resource"]
        for e in bundle.get("entry", [])
        if e["resource"]["resourceType"] == resource_type
    ]

def safe_get(d: dict, *keys, default=None):
    """Safely navigate nested dict keys."""
    for k in keys:
        if not isinstance(d, dict):
            return default
        d = d.get(k, default)
        if d is None:
            return default
    return d

def coding_first(concept: dict) -> tuple[str, str]:
    """Return (code, display) from first coding in a CodeableConcept."""
    codings = safe_get(concept, "coding", default=[])
    if codings:
        return codings[0].get("code", ""), codings[0].get("display", "")
    return "", concept.get("text", "")


# ── Per-resource extractors ───────────────────────────────────────────────────

def extract_patient(resource: dict) -> dict:
    name  = safe_get(resource, "name", default=[{}])[0]
    given = name.get("given", [""])[0]
    family = name.get("family", "")
    return {
        "patient_id":  resource.get("id"),
        "given_name":  given,
        "family_name": family,
        "gender":      resource.get("gender"),
        "birth_date":  resource.get("birthDate"),
        "country":     safe_get(resource, "address", default=[{}])[0].get("country"),
    }


def extract_conditions(patient_id: str, resources: list[dict]) -> list[dict]:
    rows = []
    for r in resources:
        code, display = coding_first(r.get("code", {}))
        clin_code, _  = coding_first(r.get("clinicalStatus", {}))
        rows.append({
            "patient_id":        patient_id,
            "condition_id":      r.get("id"),
            "snomed_code":       code,
            "condition_display": display,
            "clinical_status":   clin_code,
            "onset_date":        r.get("onsetDateTime", ""),
        })
    return rows


def extract_observations(patient_id: str, resources: list[dict]) -> list[dict]:
    rows = []
    for r in resources:
        code, display = coding_first(r.get("code", {}))
        vq = r.get("valueQuantity", {})
        rows.append({
            "patient_id":      patient_id,
            "observation_id":  r.get("id"),
            "loinc_code":      code,
            "obs_display":     display,
            "edc_field":       LOINC_MAP.get(code, code),   # mapped EDC field name
            "value":           vq.get("value"),
            "unit":            vq.get("unit"),
            "effective_date":  r.get("effectiveDateTime", ""),
            "status":          r.get("status"),
        })
    return rows


def extract_medications(patient_id: str, resources: list[dict]) -> list[dict]:
    rows = []
    for r in resources:
        code, display = coding_first(r.get("medicationCodeableConcept", {}))
        rows.append({
            "patient_id":    patient_id,
            "medication_id": r.get("id"),
            "rxnorm_code":   code,
            "med_display":   display,
            "status":        r.get("status"),
            "authored_on":   r.get("authoredOn", ""),
        })
    return rows


# ── Wide EDC pivot: one row per patient with all lab values as columns ─────────

def build_edc_ready(patients_df: pd.DataFrame, obs_df: pd.DataFrame) -> pd.DataFrame:
    """
    Pivot observations into wide format so each patient has one row
    with columns: hba1c_pct, egfr_ml_min, systolic_bp_mmhg
    This matches the flat eCRF structure expected by EDC systems.
    """
    # Take most recent observation per patient per field
    obs_sorted = obs_df.sort_values("effective_date", ascending=False)
    latest_obs = (
        obs_sorted
        .dropna(subset=["edc_field", "value"])
        .groupby(["patient_id", "edc_field"])
        .first()
        .reset_index()[["patient_id", "edc_field", "value", "effective_date"]]
    )
    pivoted = latest_obs.pivot(index="patient_id", columns="edc_field", values="value").reset_index()
    pivoted.columns.name = None

    # Merge with demographics
    edc = patients_df.merge(pivoted, on="patient_id", how="left")

    # Add condition flags
    return edc


# ── Main ─────────────────────────────────────────────────────────────────────

def parse_all(input_dir: str, output_dir: str):
    in_path  = Path(input_dir)
    out_path = Path(output_dir)
    out_path.mkdir(parents=True, exist_ok=True)

    bundle_files = sorted(in_path.glob("patient_*.json"))
    if not bundle_files:
        print(f"No bundle files found in {input_dir}")
        return

    all_patients   = []
    all_conditions = []
    all_obs        = []
    all_meds       = []

    for bf in bundle_files:
        bundle     = load_bundle(bf)
        patients   = get_resources(bundle, "Patient")
        conditions = get_resources(bundle, "Condition")
        obs        = get_resources(bundle, "Observation")
        meds       = get_resources(bundle, "MedicationRequest")

        if not patients:
            continue

        patient    = patients[0]
        patient_id = patient["id"]

        all_patients.append(extract_patient(patient))
        all_conditions.extend(extract_conditions(patient_id, conditions))
        all_obs.extend(extract_observations(patient_id, obs))
        all_meds.extend(extract_medications(patient_id, meds))

    # Build DataFrames
    patients_df   = pd.DataFrame(all_patients)
    conditions_df = pd.DataFrame(all_conditions)
    obs_df        = pd.DataFrame(all_obs)
    meds_df       = pd.DataFrame(all_meds)
    edc_df        = build_edc_ready(patients_df, obs_df)

    # Save CSVs
    patients_df  .to_csv(out_path / "patients.csv",    index=False)
    conditions_df.to_csv(out_path / "conditions.csv",  index=False)
    obs_df       .to_csv(out_path / "observations.csv",index=False)
    meds_df      .to_csv(out_path / "medications.csv", index=False)
    edc_df       .to_csv(out_path / "edc_ready.csv",   index=False)

    print(f"Parsed {len(patients_df)} patients from {len(bundle_files)} bundles")
    print(f"\nOutput files written to {output_dir}/")
    print(f"  patients.csv       — {len(patients_df)} rows")
    print(f"  conditions.csv     — {len(conditions_df)} rows")
    print(f"  observations.csv   — {len(obs_df)} rows")
    print(f"  medications.csv    — {len(meds_df)} rows")
    print(f"  edc_ready.csv      — {len(edc_df)} rows  ← EDC-ready flat format")

    return patients_df, conditions_df, obs_df, meds_df, edc_df


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Parse FHIR R4 bundles into EDC-ready CSVs")
    parser.add_argument("--input",  default="data/synthetic", help="Directory with FHIR JSON bundles")
    parser.add_argument("--output", default="outputs",        help="Output directory for CSVs")
    args = parser.parse_args()
    parse_all(args.input, args.output)
