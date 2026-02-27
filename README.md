# ehr-fhir-pipeline

**EHR → EDC Integration Pipeline using FHIR R4**

A demonstration of clinical data acquisition and integration — extracting Electronic Health Record (EHR) data in FHIR R4 format, mapping it to EDC-ready tabular output, and running automated data quality checks prior to submission.

This project reflects real-world data engineering patterns used in clinical trial data management and real-world evidence (RWE) studies.

---

## What this pipeline does

```
EHR System (FHIR R4 Bundles)
        │
        ▼
 [1] Generate / acquire synthetic FHIR R4 patient bundles
        │   Patient · Condition · Observation · MedicationRequest
        ▼
 [2] Parse & flatten FHIR resources → EDC-ready CSV tables
        │   SNOMED · LOINC · RxNorm coded data mapped to EDC field names
        ▼
 [3] Data quality checks → DQ report
        │   Edit checks: missing fields, out-of-range labs, duplicate detection
        ▼
 outputs/edc_ready.csv   ← ready for EDC import (Medidata Rave / Veeva Vault)
 outputs/dq_report.csv  ← issues flagged for DM review
```

---

## Project structure

```
ehr-fhir-pipeline/
├── run_pipeline.py              ← end-to-end runner
├── src/
│   ├── generate_synthetic_fhir.py   ← FHIR R4 bundle generator
│   ├── fhir_parser.py               ← FHIR → flat tables extractor
│   └── data_quality.py              ← EDC edit checks & DQ report
├── data/
│   └── synthetic/               ← generated FHIR R4 JSON bundles
├── outputs/                     ← parsed CSVs + DQ report
├── docs/
│   └── integration_spec.md      ← full integration specification document
└── requirements.txt
```

---

## Quickstart

```bash
git clone https://github.com/maitnnguyen/ehr-fhir-pipeline.git
cd ehr-fhir-pipeline
pip install -r requirements.txt

# Run the full pipeline (generates 25 synthetic patients)
python run_pipeline.py

# Or specify patient count
python run_pipeline.py --patients 50
```

**Output:**
```
outputs/
├── patients.csv        ← demographics
├── conditions.csv      ← SNOMED-coded diagnoses
├── observations.csv    ← LOINC-coded lab values (long format)
├── medications.csv     ← RxNorm-coded prescriptions
├── edc_ready.csv       ← one row per patient, all fields (EDC import format)
└── dq_report.csv       ← data quality issues flagged for review
```

---

## FHIR R4 resources covered

| Resource | Coding System | Key fields extracted |
|---|---|---|
| `Patient` | — | demographics, DOB, gender, country |
| `Condition` | SNOMED CT | diagnosis code, display, onset date, clinical status |
| `Observation` | LOINC | HbA1c, eGFR, systolic BP — value, unit, effective date |
| `MedicationRequest` | RxNorm | medication code, display, authored date |

---

## EDC field mapping (sample)

| FHIR / LOINC | EDC Field | Form | Valid Range |
|---|---|---|---|
| `Patient.gender` | `SEX` | Demographics | M / F |
| `Patient.birthDate` | `BRTHDTC` | Demographics | valid ISO date |
| LOINC `4548-4` HbA1c | `HBAC1_PCT` | Lab | 4.0 – 15.0 % |
| LOINC `33914-3` eGFR | `EGFR_ML_MIN` | Lab | 5.0 – 150.0 mL/min |
| LOINC `8480-6` Systolic BP | `SYSBP_MMHG` | Vitals | 60 – 220 mmHg |

See [`docs/integration_spec.md`](docs/integration_spec.md) for the full integration specification.

---

## Data quality checks

The pipeline applies 8 edit checks before EDC submission:

| Rule | Severity | Description |
|---|---|---|
| DQ-001 to DQ-003 | ERROR | Required demographic fields must be present and valid |
| DQ-004 to DQ-006 | ERROR | Lab values must be within physiologically plausible ranges |
| DQ-007 | WARNING | Missing lab values flagged for manual review |
| DQ-008 | WARNING | Potential duplicate patients (same name + DOB) |

ERRORs block submission; WARNINGs are routed to data management review.

---

## Requirements

```
pandas>=2.0
```

No external FHIR library required — all parsing uses standard Python + pandas.

---

## Notes

- Synthetic data is generated entirely in Python with no external data sources — safe to share and reproduce.
- In a production setting, FHIR bundles would be acquired from a hospital EHR via a FHIR R4 REST endpoint with SMART on FHIR (OAuth 2.0) authentication.
- Direct EDC API submission (Medidata Rave, Veeva Vault) would be the next integration layer beyond this demo.

---

*Built by [Mai Nguyen](https://linkedin.com/in/mai-n-347a1331) · [github.com/maitnnguyen](https://github.com/maitnnguyen)*
