# extract/libs: conversion-factor and range tables hard-coded in open-source libraries

Owner: the `libs` extractor. These are extraction outputs only. Nothing here has been checked against
`truth/analytes.csv`. The "leads" section lists things noticed during extraction that the verification
stage still has to confirm. Nothing was posted, filed or committed anywhere.

## Layout

- `out/<package>.csv`: one file per package. Each has exactly the SPEC.md columns. 4,632 rows in total.
- `scripts/`: the extractors.
  - `common.py`: shared helpers.
  - `extract_labnorm.py`, `extract_ricu.py`: one package each.
  - `extract_tables.py`: packages that ship data tables.
  - `extract_code.py`: packages with factors hard-coded in source.
  - `validate.py`: schema check.
  - `run_all.sh`: runs everything.
- Re-run with `scripts/run_all.sh`.
  - Inputs are fetched from pinned URLs into `$LABREF_SCRATCH` (default `/tmp/labref-libs/cache`, about 6 MB) and deleted at the end. Set `KEEP_CACHE=1` to keep them.
  - CPU pinning is optional. `LABREF_PIN=""` disables `nice -n 19 taskset -c 6,7`.
  - The scripts need only the Python standard library. No downloaded code is executed: parsing uses regex, `ast` and `json`, and arithmetic like `1 / 88.4` goes through a literal-only evaluator.
  - Two clean runs gave byte-identical outputs.

## Row conventions (on top of SPEC.md)

- `kind=factor` means `value_in(factor_to) = value_in(factor_from) * factor`.
  - Division in the source (`x / 38.67`) is stored as the computed reciprocal. `note` then says `computed as 1/38.67`.
  - Non-multiplicative formulas (affine HbA1c, temperature, `10**x`, constants) leave `factor` empty. The formula text goes in `note`.
  - `unit` is set to the target (canonical) unit.
- `kind=plausible` is for package-level acceptance or outlier bounds, i.e. values outside are dropped, clipped or warned on. These are not reference intervals.
- `kind=normal` is for reference intervals, which only labNorm ships.
- `kind=critical` is used for admiral's CTCAE/DAIDS **toxicity-grade thresholds**, because the SPEC has no `grade` kind.
  - Every such row's `note` starts with "toxicity grade N threshold (not a reference/critical range)".
  - Only thresholds with a fixed number are extracted. Thresholds given as multiples of ULN/LLN/baseline are skipped.
- Inferred values are always labelled as inference in `note`:
  - source units implied but not stated in ricu;
  - from/to inferred from the operator for the CRAN kidney packages;
  - MedCalc-Bench factors derived from the molar mass passed in code.
- `artifact` takes one of two forms:
  - A GitHub blob URL at a commit SHA with `#L<line>`.
  - For CRAN/PyPI artifacts: the release tarball or wheel URL, then a sha256 prefix, then the member path and line. Where a GitHub mirror is byte-identical, its pinned blob URL is added.

## Packages examined (usage figures fetched 2026-12-07)

Usage sources:
- CRAN: cranlogs, 2026-11-06..2026-12-05.
- PyPI: pypistats, last month.
- GitHub stars: GitHub API.
- MedCalc-Bench: Hugging Face dataset downloads.

| out file | package @ pin | rows | what was extracted | usage | channel and AI policy |
|---|---|---|---|---|---|
| `labNorm.csv` | labNorm **1.0.1 (CRAN)**, tarball sha256 `bd5f8bc4…`. Values come from its git source CSV at `f4ddc404`. The shipped `R/sysdata.rda` was checked to contain the same HbA1c closure. Also **GitHub HEAD `e385b95`** (DESCRIPTION 1.0.4, not on CRAN). | 768 | `data-raw/quantile2feature.csv`: every unit→default-unit formula, plus male/female reference ranges (ABIM-derived) | CRAN 518/month; 4 stars | GitHub issues enabled (0 open). No CONTRIBUTING or AI policy file. CRAN DESCRIPTION has no BugReports. Maintainer is A. Lifshitz (Weizmann). |
| `ricu.csv` | ricu **0.6.3 (CRAN)**, tarball sha256 `c2fb9a46…`. Identical to `eth-mds/ricu@c0efac7`. | 134 | `concept-dict.json`: per-concept target unit and min/max acceptance bounds (74), plus every `convert_unit`/`binary_op` callback per data source (MIMIC, eICU, HiRID, AUMCdb, SICdb) | CRAN 790/month; 66 stars | Issues (BugReports) and Discussions enabled. No AI policy file. |
| `N3C-unit-harmonization.csv` | `National-Clinical-Cohort-Collaborative/Data-Ingestion-and-Harmonization@f57bf2c` | 1014 | `unit_harmonization_conversion.csv`: 959 (variable, codeset, unit→harmonized unit, formula) rows, plus `cannonical_unit_of_measure.csv` min/max acceptable values (55) | 48 stars. This is the N3C enclave harmonization; Bradwell et al. 2022 covered 55 sites. | Issues enabled (34 open). No AI policy file. |
| `N3C-UH-DQD-thresholds.csv` | `jhajagos/ConvertUnitHarmonization2DQD@542c5a4` | 556 | N3C harmonization bounds re-expressed as OHDSI DQD `plausibleValueLow/High` per concept and unit | 0 stars | Issues enabled. No policy. |
| `loinc_unit_harmonization.csv` | `PrecisionHealthIntelligence/loinc_unit_harmonization@18fbf77` | 474 | `unit_multiplier_map.csv` (328 unit→unit multipliers with an additive constant) and `lab_reasonable_ranges.csv` (146 LOINC/unit "reasonable" ranges, mean ± 5 SD) | 0 stars. It is the code release for the JMIR Med Inform 2026 e81254 paper cited in scout/prior.md. | Issues enabled. No policy. |
| `labunits.csv` | **labunits 0.5.1 (PyPI wheel)**, sha256 `e83f3357…` | 363 | `labunits/data/analytes.json`: traditional→SI factor per LOINC | PyPI 581/month; 0 stars | Issues enabled. CLAUDE.md is a developer guide with no contribution restriction. |
| `MedCalc-Bench.csv` | `ncbi-nlp/MedCalc-Bench@20b10f9` | 85 | Every `unit_converter_new.conversion_explanation(...)` call in `calculator_implementations/*.py` (molar mass and valence per analyte), with derived factors | 97 stars; HF dataset `ncbi/MedCalc-Bench-v1.0` 410 downloads | Issues enabled (2 open). No policy. |
| `reprodICU.csv` | `CUB-CORR/reprodICU@1dfb0c2` | 37 | `helpers/helper_conversions.py`: every `convert_*` factor. The comments cite the Labcorp SI table as the source. | 21 stars | Issues enabled. No policy. |
| `biolearn.csv` | `bio-learn/biolearn` HEAD `0d714f5` for `clinical/registry.py` (**not in PyPI 0.9.1**). Tag `v0.9.1` for the `load.py` glucose constant. | 24 | Biomarker registry units, ranges and conversion lambdas; FHS glucose factor | PyPI 1,506/month; 96 stars | Issues enabled. No policy. |
| `admiral.csv` | **admiral 1.5.0 (CRAN; tag v1.5.0 `3d82115`)** | 800 | `compute_egfr` creatinine factor, plus fixed-value grade thresholds from CTCAE v4/v5/v6 and DAIDS grading metadata (`data-raw/adlb_grading/*.json`) in both the SI and the `_uscv` (US conventional) tables | CRAN 3,195/month; 328 stars | Issues and Discussions enabled. `.github/CONTRIBUTING.md`: "We welcome the use of AI for contributions, but it must also follow the same steps as the humans". AGENTS.md is a coding guide for AI assistants. |
| `kidney.epi.csv` | kidney.epi 1.4.0 (CRAN) | 8 | Creatinine 88.4 factors in R sources | CRAN 740/month | No BugReports URL. Maintainer email (B. Bikbov). |
| `nephro.csv` | nephro 1.5 (CRAN) | 6 | Creatinine 88.4/88.42 and BUN 0.357 factors | CRAN 544/month | No BugReports URL. Maintainer email (C. Pattaro). |
| `transplantr.csv` | transplantr 0.2.0 (CRAN) | 28 | Creatinine, bilirubin and urea/BUN factors (`unit_conversion.R`, `liver.R`, `egfr.R`, `nankivell_walser.R`, ...) | CRAN 513/month; 4 stars; repo last pushed 2022 | GitHub issues enabled (`johnasher/transplantr`). No policy. |
| `clinPK.csv` | clinPK 0.13.0 (CRAN) | 4 | Creatinine factors in `calc_egfr.R` / `calc_kgfr.R` | CRAN 584/month; 34 stars | Issues enabled. AGENTS.md is a harness-agnostic guide for AI coding agents with no restriction. |
| `egfr.csv` | egfr 2.0.0 (CRAN) | 4 | Creatinine 88.4 factors | CRAN 376/month; 2 stars | Issues enabled. CONTRIBUTING has no AI text. |
| `pydexcom.csv` | `gagebenne/pydexcom@3447aa0` | 1 | `MMOL_L_CONVERSION_FACTOR = 0.0555` | PyPI 28,964/month; 264 stars | Issues enabled. A precision issue (#94) already exists (scout/prior.md). |
| `cgm-remote-monitor.csv` | `nightscout/cgm-remote-monitor@c6a0d8e` | 1 | `MMOL_TO_MGDL: 18.01559` | 2,868 stars | Issues enabled (118 open). CONTRIBUTING has no AI text. |
| `AndroidAPS.csv` | `nightscout/AndroidAPS@9c8787b` | 1 | `MMOLL_TO_MGDL = 18.01559` | 1,274 stars | CONTRIBUTING.md: **"AI-generated pull requests are not welcome"** (safety-critical). AI-assisted analysis is accepted only as an Issue, and the fix is left to maintainers. |
| `oref0.csv` | `openaps/oref0@88cf032` | 1 | `convert_bg`: `value / 18` | 488 stars | Issues enabled (93 open). CONTRIBUTING has no AI text. |
| `mimic3-benchmarks.csv` | `YerevaNN/mimic3-benchmarks@ea0314c` | 94 | `variable_ranges.csv` outlier bounds (values set to NaN) and valid bounds (values clipped). The file states no units. | 895 stars | Issues enabled (37 open). No policy. |
| `MIMIC_Extract.csv` | `MLforHealth/MIMIC_Extract@d8d2dea` | 94 | The same `variable_ranges.csv`, byte-identical to mimic3-benchmarks | 493 stars | Issues enabled (36 open). No policy. |
| `HIRID-ICU-Benchmark.csv` | `ratschlab/HIRID-ICU-Benchmark@bee7700` | 135 | `varref.tsv` lower/upper bounds for lab, monitored and observed variables. Its `unitconversionfactor` column is empty for every row. | 62 stars | Issues enabled. No policy. |

The AI-policy column reflects only files present in the repo root or `.github/`, grepped for AI/LLM/agent
text on 2026-12-07. "No policy" means no such text was found.

### Examined, nothing extracted

- **OHDSI**:
  - `ETL-Synthea@9ee6eb1`: `insert_measurement.sql` maps unit strings but does no numeric conversion.
  - `Vocabulary-v5.0`: GitHub code search for unit-conversion or `conversion_factor` in the OHDSI org found only drug-strength SQL.
  - No concept-level measurement conversion table was found, which agrees with scout/targets.md.
- **`kbradwell/N3C-units`** (2021, 6 stars): an older copy of the N3C pipeline scripts, superseded by the official N3C repo above.
- **MedCalc-Bench**: the vital-sign converters (height, weight, temperature, mmHg/kPa) were skipped as non-lab.
- **Vitals conversions in mimic3-benchmarks and MIMIC_Extract**: skipped, because they cover vitals only (weight oz/lb, temperature, height, FiO2/SpO2 fraction). In mimic3-benchmarks they are the `clean_*` functions in `preprocessing.py`; in MIMIC_Extract they are the `UNIT_CONVERSIONS` list in `mimic_direct_extract.py`.
- **PyHealth** (1,720 stars; PyPI 3,627/month): code search found no lab conversion table, only test fixtures.
- **npm**: `npm search` for lab/SI/clinical unit converters returned nothing relevant. ucum-lhc is an oracle, not a target (see scout/refs.md).
- **Many 0–1-star GitHub apps** with ad-hoc factor tables turned up in code search, e.g. `Justine11289/Clinical-Decision-Calculator-Platform`, `Lusnaker0730/MEDCALCEHR`, `carlos-emr/carlos`, `epam/acuity`. They were not extracted because of their low usage; they can be added if needed.

## Leads noticed during extraction (UNVERIFIED; verify against truth/ before any use)

1. **labNorm, CRAN 1.0.1, HbA1c mmol/mol → %.**
   - The shipped closure is `10.929 * (x - 2.15)`. That is the %→mmol/mol direction, applied in reverse: 53 mmol/mol becomes 556 "%".
   - GitHub fixed it on 2023-03-02 (`fb26ed32`). CRAN still serves 1.0.1 (2023-01-15).
2. **labNorm, CRAN and HEAD, Total Protein and Total Globulin `g/L → g/dL` factor 10.** Albumin's 0.1 is correct, so these two are 100x off.
3. **labNorm, Hematocrit.** `ratio units`/`L/L` → % uses factor 1 instead of 100 (the known scout lead).
4. **labNorm, Estradiol.** `pmol/L → pmol/L` is the formula `1`, a constant, so every value becomes 1.
5. **labNorm, other oddities.**
   - Urine specific gravity has default unit `fL`; urine pH has `/uL`.
   - The Vitamin D range 30–60 is labelled nmol/L (possibly ng/mL values).
   - The CRP nmol/L factor implies about 105 kDa; biolearn uses the same value (x/95.24).
6. **ricu, eICU magnesium.** `convert_unit(binary_op('/', 1.215), 'mg/dL', 'mEq/L')`. mEq/L→mg/dL should multiply by 1.215, so this is about 1.48x low.
7. **ricu, AUMCdb MCH.** `* 0.016113` to pg. If the source is fmol, this is 1000x low (16.114 expected). Needs an AUMCdb unit check.
8. **ricu, HiRID MCHC and AUMC etCO2.**
   - HiRID MCHC `* 0.16114` to `%`. Needs a HiRID unit check.
   - AUMC etCO2 kPa→mmHg uses 7.6 against 7.50 (1.3% off).
9. **MedCalc-Bench, calculator inputs.**
   - `child_pugh_score.py` bilirubin molar mass is 548.66; `sofa.py` uses 584.66. That is a 6.2% error on µmol/L inputs.
   - In `framingham_risk_score.py`, `(compound, molar_mass)` are swapped for total cholesterol.
   - `glasgow_bleeding_score.py` takes Hb molar mass as 64,500 (tetramer). For clinical mmol/L Hb on the monomer basis that is 4x.
   - The triglyceride molar mass is 861.338 (2.7% from triolein).
10. **transplantr, `nankivell()`.**
    - The formula is `6.7 / (SCr * 88.42) + ... - 100 / Height ^ 2`, with SCr in µmol/L by default and height in cm. The creatinine term is about 10^4 too small and the height term is in the wrong units.
    - In the US branch, SCr is multiplied by 88.4 and then by 88.42 again.
    - The package's own example output (44.55) shows this.
11. **reprodICU, CK-MB.** ng/mL → U/L with factor 1, i.e. a mass concentration relabelled as catalytic activity.
12. **N3C, D-dimer.**
    - "Fibrin D-dimer **FEU**" in µg/L → mg/L FEU uses `x*0.00174`, the DDU→FEU factor. The same unit pair on FEU concepts elsewhere uses 0.001.
    - The bilirubin "milliequivalent per liter" ×58.467 treats mEq as mmol.
    - Variable labels "Lactate, U/L" and "Fibrinogen, pg/mL" disagree with their harmonized units.
13. **loinc_unit_harmonization, contradictory multipliers.**
    - `uL → x10(3)/mcL` and `cells/uL → x10(3)/mcL` each appear with both 0.001 and 1.0.
    - °F→°C is `multiplier 0.556, scalar -32`, and the order of operations is undocumented.

## Housekeeping

- The scratch area `/tmp/labref-libs` (venv, downloads, cache) was deleted after the run.
- Nothing was written outside `extract/libs/`.
