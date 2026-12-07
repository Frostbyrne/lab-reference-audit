# extract/dataq: DQD, Synthea, HL7 FHIR examples, MIMIC-IV demo

These extractors write CSVs in the SPEC row schema (`../../SPEC.md`). There is one file per source in `out/`.
Rebuild everything with `./run.sh`. It needs about 45 MB of scratch in `$SCRATCH`, which defaults to
`/tmp/labref-dataq/dl` and is deleted at the end unless `KEEP=1`. It also needs `curl`, `gh` (only for
read-only tree listings), `python3` (stdlib only) and `sha256sum`. CPU pinning is optional: set `PIN=""` to
disable `nice -n 19 taskset -c 6,7`. Every Python call runs with `-I`.

Built on 2026-12-07.

## Pins

| source | pin |
|---|---|
| OHDSI DataQualityDashboard | tag **v2.9.1** = `321dc449ce201e2dfd446595ff6d8c16fc78f4d1`, `inst/csv/OMOP_CDMv5.4_Concept_Level.csv`. At this tag the file is byte-identical to `main` and to `OMOP_CDMv5.5_Concept_Level.csv`. |
| DQD (historical) | tag **v1.4.1** = `e5c3300f50bf0925d2526302ab230b89f7bbbb4c`, `inst/csv/OMOP_CDMv5.3.1_Concept_Level.csv` |
| OMOP vocabulary used to resolve concept ids | OHDSI/EunomiaDatasets `3d349dcdd79cc346b8e36eb837e49feffe7f7497`, `datasets/Synthea27Nj/Synthea27Nj_5.4.zip` → `CONCEPT.csv`. This is a vocabulary shard of **v5.0 09-APR-22** (per its `VOCABULARY.csv`/`CDM_SOURCE.csv`) and includes all 1,042 UCUM concepts. |
| Synthea | `synthetichealth/synthea` master = `0857400eacbbecc5a67c7d05740efa227d22db39`: 242 module JSONs under `src/main/resources/modules/`, plus `src/main/resources/biometrics.yml` |
| HL7 FHIR build | `HL7/fhir` master = `235434e4c9c6aff80b746d702362e5f742797765`, under `source/**` (see scope below) |
| MIMIC-IV demo | PhysioNet `mimic-iv-demo` **v2.2** (ODbL 1.0), `hosp/{d_labitems,labevents,patients}.csv.gz`. `run.sh` checks the sha256 of each file against PhysioNet's `SHA256SUMS.txt` (labevents `d51a4cf1…6dfc`, d_labitems `72ea5f02…76db`, patients `59dcc6cd…fae`). |

## Outputs (row counts)

| file | rows | with low/high | with LOINC | distinct item_id |
|---|---|---|---|---|
| `out/dqd_v5.4.csv` | 9 | 9 | 0 | 4 |
| `out/dqd_v5.4_units.csv` | 479 | 0 (allowed units only) | 171 | 181 |
| `out/dqd_v1.4.1_historical.csv` | 924 | 924 | 300 | 372 |
| `out/synthea.csv` | 1395 | 957 | 1330 | 1305 |
| `out/fhir_examples.csv` | 431 | 426 | 429 | 427 |
| `out/mimic_iv_demo.csv` | 620 | 283 | 0 | 498 itemids (224 with a range) |

## Per-source notes

### DQD (`dqd.py`)
- **Which rows.** The current v5.4 Concept_Level file has plausibleValueLow/High in only **9 rows**. All are OBSERVATION SNOMED concepts: total cholesterol in three concepts × {mg/dL, mmol/L}, and serum creatinine × {µmol/L, mg/dL, mg/L}. DQD v2.0.0 removed the roughly 900 MEASUREMENT thresholds that v1.x had.
- **Historical file.** I also extracted v1.4.1 (`dqd_v1.4.1_historical.csv`, 924 rows) because older DQD installs still run it, and earlier GitHub issues (#238, #307) refer to those values. Its `source` label says "historical".
- **Units file.** `dqd_v5.4_units.csv` has one row per (MEASUREMENT concept, allowed unit) from `plausibleUnitConceptIds`. It has no numeric bounds and is meant for LOINC-property vs unit checks.
- **Unit resolution.** The `unit` column is DQD's `unitConceptName`, exactly as written. The `note` column carries `unit_concept_id=… ucum=<OMOP concept_code> omop_name=…`. For UCUM concepts, OMOP concept_code is the UCUM code. Every unit id used resolved, except two sentinels: `-1` (DQD: NULL unit accepted) and `0` (No matching concept).
- **LOINC.** The `loinc` column is filled only when the measurement concept is in the vocabulary shard as vocabulary LOINC. That covers 64 of 181 v5.4 measurement concepts and 80 of 372 v1.4.1 concepts. For the rest, `name` is the LOINC long common name as DQD wrote it, but there is no code. I found no Athena-free full LOINC concept table.
- **Pointers.** `artifact` includes `#L<line>` into the pinned blob.
- **Thresholds.** The allowed-failure thresholds (%) are in `note`.

### Synthea (`synthea.py`, kind=`generated`)
- **Which states.** Rows come from top-level `Observation` states, observations nested in `DiagnosticReport`/`MultiObservation`, and `VitalSign` states.
- **How bounds are filled:**
  - `range{low,high}` and `distribution UNIFORM` map directly to low/high.
  - TRIANGULAR uses min/max.
  - GAUSSIAN uses min/max if present, otherwise blank; mean and sd go in `note`.
  - `exact` sets low = high. Non-numeric `exact` (21 text-valued observations) is kept with blank bounds.
  - An `attribute` observation gets one row per numeric `SetAttribute` state in the same module that sets that attribute.
  - A `vital_sign` observation gets a unit-only row. In Synthea, the values for those vital signs (Glucose, Sodium, Calcium, …) come from Java plus `biometrics.yml`, so I also parse that file's metabolic, cardiovascular and respiratory lists into 29 rows (`item_id=biometrics.yml::…`, `#L<line>`). For lists longer than two values, low = min and high = max, and the full list is in `note`.
- **What is not captured.** Coded `value_code` observations are skipped. Age and sex gating lives in module transitions and is not resolved, so `item_id` is `<module path>::<state>[::obs[i]]` and the module context has to be read at the pointer.
- **Pointers.** `artifact` uses a JSON pointer (`#/states/<state>[/observations/i]`).

### HL7 FHIR build examples (`fhir_examples.py`)
- **Scope.** The extractor scans every fetched XML under `source/`. That set is (a) all 1,368 `source/**` XML/JSON files with "example" in the path and (b) other non-conformance resource files, which excludes codesystem, valueset, structuredefinition, searchparameter, IG, operationdefinition, conceptmap, list, notes, intro, header, footer and invariant-tests. In total it fetched 1,931 files, of which 1,475 parse as FHIR-namespace XML.
- **Skipped files.** HL7 v3 samples (e.g. `diagnosticreport/Lloyd's examples/`) and xhtml fragments are not FHIR namespace and are skipped. No JSON file at this commit contains `referenceRange`.
- **What becomes a row.** Each Observation(.component).referenceRange and each ObservationDefinition(.component).qualifiedValue with a `range` gives one row.
  - `rangeCategory` maps to kind: reference→normal, critical, absolute.
  - referenceRange `type` codes other than normal are kept as kind `normal` and flagged in `note`.
- **Columns.**
  - `unit` is the Quantity `unit` as written. The UCUM `code` is in `note` as `ucum=`.
  - The observation's own `valueQuantity` (value/unit/code) and `interpretation` are in `note`, for flag-consistency checks.
  - Age is converted to years when the unit is a/yr/mo/wk/d.
- **Unitless ranges.** Two ranges carry no unit at all: `observation-example-f203-bicarbonate`, and `f204-creatinine` at 64–104 with valueQuantity in umol/L. Both are noted.
- **Pointers.** `artifact` has `#L<line>` of the `referenceRange` or `qualifiedValue` element. About 80% of rows come from the `diagnosticreport-examples-general.xml` bundle.

### MIMIC-IV demo (`mimic_demo.py`)
- **Processing.** The script streams `labevents.csv.gz` (107,727 events) and keeps only aggregates per distinct (itemid, valueuom, ref_range_lower, ref_range_upper). It writes no event-level data, and `run.sh` deletes the raw files afterwards.
- **What a row means.** Each row is one distinct combination, including those with no range (`note` starts "no ref range in source"). `name` is the `d_labitems.label`.
- **Note counts.** `note` gives fluid and category, n_events, n_subjects, n by sex (from `patients.csv.gz`), valuenum min/max, n below/above the range, n flagged abnormal, n flagged but within range, and n out of range but unflagged.
- **Sex column.** Set only for sex-specific ranges: every event in the combination is from one sex, and the same itemid/unit has another ranged combination whose events are all from the other sex (43 rows). This is inferred, not stated by MIMIC.
- **Gaps.** v2.2 `d_labitems` has no LOINC column, so `loinc` is empty. `artifact` is the PhysioNet file URL plus the itemid, because there are no line pointers in the aggregate.
- **Licence.** The data is ODbL 1.0. These outputs are a derived database, so attribute MIMIC-IV demo v2.2 (Johnson et al., PhysioNet) when sharing.

## Things noticed while extracting (unverified, for the analysis stage)
- **DQD v5.4 serum creatinine (37392176).** The three units give mutually inconsistent bounds: 10–200 µmol/L (≈0.11–2.26 mg/dL), 0.1–5 mg/dL, and 10–30 mg/L (= 1–3 mg/dL). The scout already flagged this.
- **DQD v1.4.1 (historical).** Some thresholds look like unit slips, e.g. Bilirubin total (2212226) at 1–34 **g/dL** and direct at 1–37 g/dL.
- **Synthea `heart/cardiac_labs.json` NT-proBNP (71425-3).** The range is 1–2 pg/mL, as the scout flagged. It is present at this pin.
- **FHIR `diagnosticreport-example-lipid-panel` cholesterol.** The range unit is written `mmol/l` with code `mmol/L`. This is cosmetic only.
