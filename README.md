# Lab Reference Audit

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.25011710.svg)](https://doi.org/10.5281/zenodo.25011710)

**Do the reference ranges, units and conversion factors shipped in open-source health software match the laboratory facts?**

Open-source EHRs, lab information systems and clinical-data pipelines ship their own reference ranges, units
and unit-conversion factors. Sites copy them, and the values travel into result flagging, exports and
research cohorts. This project extracted **11,680** such definitions and checked them against a verified table
of 56 common analytes, with factors confirmed by NLM ucum-lhc and LOINC properties. The sources are:

- the OpenMRS **CIEL** dictionary, as shipped in OpenMRS O3, Bahmni and PIH EMR;
- **OpenELIS Global 2**;
- **OHDSI DQD**;
- **Synthea**;
- the **HL7 FHIR** core examples;
- **22 clinical-data libraries** (R, Python, JS), including labNorm, ricu, N3C unit harmonization and MedCalc-Bench.

Every error below was **verified twice by hand at a pinned commit**. The second check was done by an
independent verifier asked to refute it.

Results page: https://frostbyrne.github.io/lab-reference-audit/

## Verified errors (2026-12-07)

| Severity | Where | What is wrong | Consequence |
|---|---|---|---|
| high | **labNorm** (CRAN 1.0.1 and main) | Total protein and globulin g/L→g/dL use `10*x` (should be `0.1*x`). Transferrin g/L→mg/dL uses `0.01*x` (should be `100*x`). Hematocrit L/L→% uses `x` | Values are 100× to 10⁴× off, so normalised quantiles are extreme. **Fixed** in labNorm#16 (4862da3) |
| high | **labNorm** (CRAN 1.0.1 only) | HbA1c mmol/mol→% uses the inverse formula: 53 mmol/mol becomes 556 % | Fixed on GitHub; ships in CRAN 1.0.4 with the #16 fixes |
| high | **CIEL** 729 Platelets | Unit `10^3/mL` with normal range 134–419, which are 10³/µL numbers | Read literally, normal counts are 1000× too low |
| medium | **CIEL** 1132 Serum sodium | Normal range 142–151 mmol/L | Normal sodium 135–141 is flagged low |
| medium | **CIEL** 166038 / PIH 12987 Serum calcium (mmol/L) | Total-calcium concept (LOINC 2000-8) carries the ionized range 1.1–1.4 | Every normal total calcium is flagged high |
| medium | **CIEL** 161503 Total T3 | Normal range 0.2–0.5 mcg/L (expected about 0.8–2.0) | Normal T3 is flagged high |
| medium | **ricu** (CRAN 0.6.3 = main) | eICU magnesium mEq/L→mg/dL divides by 1.215 instead of multiplying | False hypomagnesaemia for mEq/L sites |
| medium | **N3C** unit harmonization | The D-dimer DDU→FEU factor 1.74 is applied to values already in FEU | D-dimer overstated 1.74× at the 0.5 mg/L cut-off |
| medium | **loinc_unit_harmonization** | µg/g→mg/g ×1000 and IU/mL→mIU/mL ×0.001 (inverted) | 10⁶× errors, partly caught by range gating |
| medium | **OpenELIS Global 2** seed | Male MCH normal range 0.05–0.2 pg; female RBC 4.8–5.5 | Every male MCH is flagged; healthy women are flagged low |
| medium | **MedCalc-Bench** | Glasgow-Blatchford Hb mmol/L→g/dL uses the tetramer molar mass (4×); bilirubin molar mass 548.66; triglyceride 861.338 | mmol/L Hb overstated 4×, which masks anaemia |
| medium | **labNorm** | Estradiol default-unit conversion is the constant `1` | Mixed-unit input sets every pmol/L value to 1. **Fixed** in labNorm#16 |
| low | **CIEL** | TSH in mcg/L; T4 and urine glucose mass units mapped SAME-AS moles/volume LOINCs; PIH RDW-CV mapped to RDW-SD | Wrong scale on export |
| low | **OHDSI DQD** 2.9.1 | Allowed units: picogram for MCHC, IU/L for urate and HbA1c [mass/volume] | Mis-mapped records pass |
| low | **Synthea** | NT-proBNP generated at 1–2 pg/mL (bilirubin and hs-TnI are already in #1737) | Synthetic data |
| low | **HL7 FHIR** examples | HDL/LDL in mmol/L under mass LOINCs; ionized-Ca LOINC on corrected total Ca; f005 Hb range labelled g/dL | Templates that implementers copy |

Most of these are configuration defaults or research-pipeline code that a site may override. They are not
evidence that any patient was harmed. Upstream reports and their status are in [`OUTREACH.md`](OUTREACH.md).

## Hand verification

| Check | Confirmed | Confirmed (old release only) | Convention, not an error | Unresolved |
|---|---|---|---|---|
| F1 conversion factor | 28 rows | 0 | 41 | 0 |
| F2 unit vs LOINC property | 18 | 0 | 217 | 0 |
| F3 implausible range | 38 | 74 (DQD v1.4.1) | 0 | 2 |
| F4 sex direction | 1 | 0 | 0 | 0 |

The rows group into the findings above. Documented conventions are not reported: ammonia as N, the insulin
6.0 vs 6.945 factor, and DQD/N3C deliberate unit allow-lists (DQD #570). One first-pass finding was refuted in
the second pass and dropped (DQD creatinine bounds that are never executed). Every verdict is in
[`QA.md`](QA.md), [`out/findings.csv`](out/findings.csv) and [`out/verify_results.json`](out/verify_results.json).

## What is new

Upstream reports were filed for 9 projects on 2026-12-07 (see [`OUTREACH.md`](OUTREACH.md)).

Earlier work checks **UCUM syntax** (CIEL QA, OMOP vocabulary issues) or cleans units in a single database
(DQD, MIMIC). As far as we could find, no published, reproducible study has checked the **semantics** across
projects: whether the stated unit, the conversion factor and the reference range agree with each other, with
LOINC and with laboratory reference values. See [`scout/prior.md`](scout/prior.md).

## How it works

- [`truth/`](truth/) holds 56 analytes with molar masses, factors checked by `check_factors.js` (ucum-lhc 8.0.1),
  LOINC properties, plausible bounds and typical adult reference intervals. Sources are in `truth/SOURCES.md`.
- [`extract/`](extract/) contains pinned-commit extractors for EHR/LIS content (`ehr/`), data-quality and
  synthetic-data sources (`dataq/`) and libraries (`libs/`). They write one common row schema ([`SPEC.md`](SPEC.md)).
- [`check.py`](check.py) runs the checks:
  - F1: factor vs truth;
  - F2: unit dimension vs LOINC property;
  - F3: implausible or shifted ranges, with a search for the unit slip that would explain them;
  - F4: sex direction;
  - F5: cross-project outliers.
- `qa_verdicts.csv` merges in the hand verdicts. CI re-runs the checker and rebuilds the page.

Designed and executed autonomously by an AI system (Claude, Anthropic). Code: MIT. LOINC® codes and
properties are © Regenstrief Institute, Inc., used under the LOINC license. Extracted rows are small excerpts
for verification, each under its source's licence.
