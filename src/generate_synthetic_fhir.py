"""
generate_synthetic_fhir.py
--------------------------
Generates synthetic FHIR R4 Patient Bundles with realistic clinical data.
No external dependencies beyond the Python standard library.

FHIR R4 resources generated per patient:
  - Patient
  - Condition  (diagnosis)
  - Observation (lab values: HbA1c, eGFR, systolic BP)
  - MedicationRequest

Usage:
    python src/generate_synthetic_fhir.py --patients 20 --out data/synthetic
"""

import json
import uuid
import random
import argparse
from datetime import datetime, timedelta
from pathlib import Path

random.seed(42)

# ── Reference data ────────────────────────────────────────────────────────────

FIRST_NAMES_M = ["James", "Oliver", "Noah", "Liam", "Ethan", "Lucas", "Henry", "Leo"]
FIRST_NAMES_F = ["Emma", "Sofia", "Olivia", "Ava", "Mia", "Isabella", "Amelia", "Ella"]
LAST_NAMES    = ["Smith", "Johnson", "Williams", "Brown", "Jones", "Garcia",
                 "Miller", "Davis", "Martinez", "Wilson", "Anderson", "Taylor"]
GENDERS       = ["male", "female"]

CONDITIONS = [
    {"code": "44054006",  "display": "Diabetes mellitus type 2",    "system": "http://snomed.info/sct"},
    {"code": "73211009",  "display": "Diabetes mellitus",            "system": "http://snomed.info/sct"},
    {"code": "38341003",  "display": "Hypertensive disorder",        "system": "http://snomed.info/sct"},
    {"code": "195967001", "display": "Asthma",                       "system": "http://snomed.info/sct"},
    {"code": "22298006",  "display": "Myocardial infarction",        "system": "http://snomed.info/sct"},
    {"code": "13645005",  "display": "Chronic obstructive lung disease","system": "http://snomed.info/sct"},
]

MEDICATIONS = [
    {"code": "860975",  "display": "Metformin 500 MG",      "system": "http://www.nlm.nih.gov/research/umls/rxnorm"},
    {"code": "314076",  "display": "Lisinopril 10 MG",      "system": "http://www.nlm.nih.gov/research/umls/rxnorm"},
    {"code": "197361",  "display": "Amlodipine 5 MG",       "system": "http://www.nlm.nih.gov/research/umls/rxnorm"},
    {"code": "896188",  "display": "Atorvastatin 40 MG",    "system": "http://www.nlm.nih.gov/research/umls/rxnorm"},
    {"code": "308460",  "display": "Salbutamol 100 MCG",    "system": "http://www.nlm.nih.gov/research/umls/rxnorm"},
]

OBSERVATIONS = [
    {
        "code": "4548-4",
        "display": "Hemoglobin A1c/Hemoglobin.total in Blood",
        "system": "http://loinc.org",
        "unit": "%",
        "low": 4.5, "high": 12.0,
    },
    {
        "code": "33914-3",
        "display": "Glomerular filtration rate/1.73 sq M.predicted",
        "system": "http://loinc.org",
        "unit": "mL/min/{1.73_m2}",
        "low": 20.0, "high": 120.0,
    },
    {
        "code": "8480-6",
        "display": "Systolic blood pressure",
        "system": "http://loinc.org",
        "unit": "mm[Hg]",
        "low": 90.0, "high": 180.0,
    },
]

# ── Helpers ───────────────────────────────────────────────────────────────────

def rand_date(start_year=1940, end_year=1995) -> str:
    start = datetime(start_year, 1, 1)
    end   = datetime(end_year, 12, 31)
    delta = end - start
    return (start + timedelta(days=random.randint(0, delta.days))).strftime("%Y-%m-%d")

def rand_date_recent(years_back=5) -> str:
    end   = datetime.now()
    start = end - timedelta(days=years_back * 365)
    delta = end - start
    return (start + timedelta(days=random.randint(0, delta.days))).strftime("%Y-%m-%d")

def fhir_id() -> str:
    return str(uuid.uuid4())

# ── FHIR resource builders ────────────────────────────────────────────────────

def build_patient(patient_id: str, gender: str, dob: str, first: str, last: str) -> dict:
    return {
        "resourceType": "Patient",
        "id": patient_id,
        "meta": {"profile": ["http://hl7.org/fhir/StructureDefinition/Patient"]},
        "identifier": [{"system": "urn:oid:2.16.840.1.113883.4.1", "value": patient_id}],
        "name": [{"use": "official", "family": last, "given": [first]}],
        "gender": gender,
        "birthDate": dob,
        "address": [{"use": "home", "city": "Helsinki", "country": "FI"}],
    }


def build_condition(patient_id: str, cond: dict, onset: str) -> dict:
    return {
        "resourceType": "Condition",
        "id": fhir_id(),
        "subject": {"reference": f"Patient/{patient_id}"},
        "code": {
            "coding": [cond],
            "text": cond["display"],
        },
        "clinicalStatus": {
            "coding": [{"system": "http://terminology.hl7.org/CodeSystem/condition-clinical",
                        "code": "active"}]
        },
        "verificationStatus": {
            "coding": [{"system": "http://terminology.hl7.org/CodeSystem/condition-ver-status",
                        "code": "confirmed"}]
        },
        "onsetDateTime": onset,
    }


def build_observation(patient_id: str, obs_def: dict, date: str) -> dict:
    value = round(random.uniform(obs_def["low"], obs_def["high"]), 1)
    return {
        "resourceType": "Observation",
        "id": fhir_id(),
        "status": "final",
        "subject": {"reference": f"Patient/{patient_id}"},
        "code": {
            "coding": [{"system": obs_def["system"],
                        "code": obs_def["code"],
                        "display": obs_def["display"]}],
            "text": obs_def["display"],
        },
        "effectiveDateTime": date,
        "valueQuantity": {
            "value": value,
            "unit": obs_def["unit"],
            "system": "http://unitsofmeasure.org",
        },
    }


def build_medication_request(patient_id: str, med: dict, date: str) -> dict:
    return {
        "resourceType": "MedicationRequest",
        "id": fhir_id(),
        "status": "active",
        "intent": "order",
        "subject": {"reference": f"Patient/{patient_id}"},
        "medicationCodeableConcept": {
            "coding": [med],
            "text": med["display"],
        },
        "authoredOn": date,
        "dosageInstruction": [{"text": "Take as directed"}],
    }


def build_bundle(resources: list, patient_id: str) -> dict:
    return {
        "resourceType": "Bundle",
        "id": fhir_id(),
        "type": "collection",
        "meta": {"lastUpdated": datetime.now().strftime("%Y-%m-%dT%H:%M:%SZ")},
        "entry": [
            {"fullUrl": f"urn:uuid:{r['id']}", "resource": r}
            for r in resources
        ],
    }


# ── Main generator ────────────────────────────────────────────────────────────

def generate_patient_bundle() -> tuple[str, dict]:
    gender    = random.choice(GENDERS)
    first     = random.choice(FIRST_NAMES_M if gender == "male" else FIRST_NAMES_F)
    last      = random.choice(LAST_NAMES)
    dob       = rand_date()
    patient_id = fhir_id()

    patient   = build_patient(patient_id, gender, dob, first, last)

    # 1-3 conditions
    n_conds   = random.randint(1, 3)
    conditions = [
        build_condition(patient_id, cond, rand_date_recent(10))
        for cond in random.sample(CONDITIONS, n_conds)
    ]

    # All three lab observations, each on a different recent date
    observations = [
        build_observation(patient_id, obs, rand_date_recent(2))
        for obs in OBSERVATIONS
    ]

    # 1-2 medications
    n_meds    = random.randint(1, 2)
    meds      = [
        build_medication_request(patient_id, med, rand_date_recent(3))
        for med in random.sample(MEDICATIONS, n_meds)
    ]

    resources = [patient] + conditions + observations + meds
    bundle    = build_bundle(resources, patient_id)
    return patient_id, bundle


def main(n_patients: int, out_dir: str):
    out_path = Path(out_dir)
    out_path.mkdir(parents=True, exist_ok=True)

    manifest = []
    for i in range(n_patients):
        pid, bundle = generate_patient_bundle()
        fname = out_path / f"patient_{i+1:03d}_{pid[:8]}.json"
        with open(fname, "w") as f:
            json.dump(bundle, f, indent=2)
        manifest.append({"file": fname.name, "patient_id": pid})
        print(f"  Generated {fname.name}")

    # Save manifest
    with open(out_path / "manifest.json", "w") as f:
        json.dump(manifest, f, indent=2)

    print(f"\nDone — {n_patients} FHIR R4 bundles written to {out_dir}/")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Generate synthetic FHIR R4 patient bundles")
    parser.add_argument("--patients", type=int, default=20, help="Number of patients")
    parser.add_argument("--out", type=str, default="data/synthetic", help="Output directory")
    args = parser.parse_args()
    main(args.patients, args.out)
