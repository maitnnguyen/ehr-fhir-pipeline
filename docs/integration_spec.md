# Integration Specification Document
**Project:** EHR → EDC Data Integration  
**Version:** 1.0  
**Author:** Mai Nguyen  
**Date:** 2026-02-27  
**Status:** Draft

---

## 1. Purpose

This document specifies the data integration design for acquiring Electronic Health Record (EHR) data in FHIR R4 format and mapping it to an Electronic Data Capture (EDC) system for automated eCRF population in a clinical trial context.

---

## 2. Scope

| In Scope | Out of Scope |
|---|---|
| FHIR R4 Patient, Condition, Observation, MedicationRequest resources | FHIR DSTU2/STU3 formats |
| SNOMED CT, LOINC, RxNorm coded data | Free-text/unstructured clinical notes |
| Flat EDC-ready output (CSV/JSON) | Direct EDC API submission |
| Data quality validation report | EDC user interface configuration |

---

## 3. Source System: EHR / FHIR R4

### 3.1 Connection Details

| Parameter | Value |
|---|---|
| Format | FHIR R4 Bundle (JSON) |
| Transport | REST API / file export |
| Authentication | OAuth 2.0 / SMART on FHIR |
| Encoding | UTF-8 |

### 3.2 FHIR Resources Used

| Resource | Purpose | Key Fields |
|---|---|---|
| `Patient` | Subject demographics | `id`, `name`, `gender`, `birthDate`, `address` |
| `Condition` | Medical history / diagnoses | `code` (SNOMED), `onsetDateTime`, `clinicalStatus` |
| `Observation` | Lab results | `code` (LOINC), `valueQuantity`, `effectiveDateTime` |
| `MedicationRequest` | Active prescriptions | `medicationCodeableConcept` (RxNorm), `authoredOn` |

---

## 4. Target System: EDC (eCRF Field Mapping)

### 4.1 Demographic Mapping

| FHIR Field | EDC Form | EDC Field | Transformation |
|---|---|---|---|
| `Patient.id` | Demographics | `SUBJID` | Direct map |
| `Patient.name.given[0]` | Demographics | `FIRST_NAME` | Direct map |
| `Patient.name.family` | Demographics | `LAST_NAME` | Direct map |
| `Patient.gender` | Demographics | `SEX` | `male→M`, `female→F` |
| `Patient.birthDate` | Demographics | `BRTHDTC` | ISO 8601 → `DD-MON-YYYY` |
| `Patient.address.country` | Demographics | `COUNTRY` | ISO 3166 code |

### 4.2 Laboratory Observation Mapping

| LOINC Code | LOINC Display | EDC Form | EDC Field | Unit | Valid Range |
|---|---|---|---|---|---|
| `4548-4` | Hemoglobin A1c | Lab | `HBAC1_PCT` | % | 4.0 – 15.0 |
| `33914-3` | eGFR | Lab | `EGFR_ML_MIN` | mL/min/1.73m² | 5.0 – 150.0 |
| `8480-6` | Systolic BP | Vitals | `SYSBP_MMHG` | mmHg | 60 – 220 |

**Selection rule:** Most recent observation per patient per LOINC code is used.

### 4.3 Condition Mapping

| SNOMED Code | Display | EDC Form | EDC Field |
|---|---|---|---|
| `44054006` | Diabetes mellitus type 2 | MedHistory | `MH_DIABETES` |
| `38341003` | Hypertensive disorder | MedHistory | `MH_HYPERTENSION` |
| `195967001` | Asthma | MedHistory | `MH_ASTHMA` |
| `22298006` | Myocardial infarction | MedHistory | `MH_MI` |
| `13645005` | COPD | MedHistory | `MH_COPD` |

---

## 5. Data Quality Rules (Edit Checks)

| Rule ID | Severity | Field | Check | Action |
|---|---|---|---|---|
| DQ-001 | ERROR | `SUBJID` | Must not be null | Block submission |
| DQ-002 | ERROR | `SEX` | Must be M or F | Block submission |
| DQ-003 | ERROR | `BRTHDTC` | Must be valid date, not future | Block submission |
| DQ-004 | ERROR | `HBAC1_PCT` | Must be 4.0–15.0 | Block submission |
| DQ-005 | ERROR | `EGFR_ML_MIN` | Must be 5.0–150.0 | Block submission |
| DQ-006 | ERROR | `SYSBP_MMHG` | Must be 60–220 | Block submission |
| DQ-007 | WARNING | All lab fields | Missing lab value | Flag for manual review |
| DQ-008 | WARNING | `name + birthDate` | Duplicate check | Flag for manual review |

---

## 6. Pipeline Architecture

```
EHR System (FHIR R4)
       │
       │  FHIR Bundle JSON (per patient)
       ▼
┌─────────────────────┐
│  fhir_parser.py     │  Extract & flatten FHIR resources
│  - Patient          │  Map coding systems (SNOMED/LOINC/RxNorm)
│  - Condition        │  Pivot obs → wide EDC format
│  - Observation      │
│  - MedicationReq    │
└────────┬────────────┘
         │  patients.csv / conditions.csv /
         │  observations.csv / edc_ready.csv
         ▼
┌─────────────────────┐
│  data_quality.py    │  Apply edit checks (DQ-001 to DQ-008)
│                     │  Generate dq_report.csv
└────────┬────────────┘
         │  edc_ready.csv (validated)
         ▼
  EDC System (eCRF population)
```

---

## 7. File Outputs

| File | Description | Destination |
|---|---|---|
| `outputs/patients.csv` | Flat demographics | EDC Demographics form |
| `outputs/conditions.csv` | Normalised diagnoses | EDC Medical History form |
| `outputs/observations.csv` | All lab observations (long) | EDC Lab / Vitals form |
| `outputs/edc_ready.csv` | **One row per patient, all fields** | Primary EDC import file |
| `outputs/dq_report.csv` | Data quality issues | DM review / query resolution |

---

## 8. Assumptions & Limitations

- Synthetic data generated via `generate_synthetic_fhir.py`; real EHR data would be acquired via a FHIR R4 REST endpoint with SMART on FHIR authentication.
- Only the most recent observation per LOINC code per patient is used for EDC population; longitudinal obs are preserved in `observations.csv`.
- Direct EDC API submission (Medidata Rave, Veeva Vault) is out of scope for this demo but would be the next integration layer.

---

## 9. Change History

| Version | Date | Author | Change |
|---|---|---|---|
| 1.0 | 2026-02-27 | Mai Nguyen | Initial draft |
