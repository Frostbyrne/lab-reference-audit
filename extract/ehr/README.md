# extract/ehr: EHR/LIS dictionary and seed-data extractors

These scripts turn reference ranges, units and LOINC codes from open EHR/LIS artifacts into rows in the `../../SPEC.md` schema. All inputs are pinned to a commit and checked by sha256. Large inputs are streamed: the CIEL zip member (`export.json`, 504 MB) is read twice through `ijson` straight from the zip and is never written to disk. Peak scratch use is about 90 MB, and peak RSS is about 25 MB.

```
./run_all.sh            # fetch pinned inputs -> out/*.csv -> delete scratch
NO_PIN=1 ./run_all.sh   # CI: no nice/taskset
KEEP=1 SCRATCH=/tmp/x ./run_all.sh
```

Requirements: python3, `ijson` (the script creates a venv in `$SCRATCH` if it is missing), git, curl. Re-running the script reproduces `out/` byte-for-byte; this was checked on 2026-12-07.

## Files

| file | what |
|---|---|
| `common.py` | SPEC columns and the CSV writer |
| `ocl_export.py` | Generic streaming OCL export extractor (CIEL, OpenMRS collections, PIH source). Pass 1 reads `concepts.item` and keeps Numeric concepts. Pass 2 reads `mappings.item` and keeps only LOINC and CIEL maps from the kept concepts. `--limit-concepts N` runs a sliced test. |
| `openelis.py` | OpenELIS Global 2: `clinlims.result_limits` joined to test name, LOINC, unit, sample type and section. Also writes the test-catalog CSVs. |
| `run_all.sh` | Pinned fetch, extract and cleanup |

## Pins and counts

| out file | source | pin | rows | items | rows with a bound | items with LOINC |
|---|---|---|---|---|---|---|
| `ciel_bahmni.csv` | CIEL v2024-07-26 as shipped in Bahmni standard-config, `masterdata/configuration/ocl/CIEL_CIEL_v2024-07-26.2024-07-30_020742.zip` | Bahmni/standard-config@`361e8b588ea30c2f39ce23612f85d5888792b946`, zip sha256 `3e83e4d801e9390625f6532834909273f55157fcebef8b808bbc067d37fd61d2` | 1628 (normal 992, absolute 617, critical 19) | 1514 Numeric of 57212 concepts; 233423 mappings scanned | 740 | 314 (87 SAME-AS) |
| `openmrs_basiclabtests.csv` | OpenMRS O3 RefApp demo, `configuration/backend_configuration/ocl/openmrs_BasicLabTests_v25_autoexpand-25.2025-11-19_081008.zip` | openmrs/openmrs-content-referenceapplication-demo@`cd44c6e7f9715222a226f60c91dd1e2aa728013e`, sha256 `8b613aef093b62e92f44713ab76ae2fc5ebb9eab2bbf5816ffa30c282f3ed4f4` | 175 (normal 58, absolute 107, critical 10) | 126 Numeric of 523 | 158 | 100 (36 SAME-AS) |
| `pih_ocl.csv` | PIH EMR OCL source PIH 1.8.78 (2026-12-04), `content/configuration/backend_configuration/ocl/orgs_PIH_sources_PIH_1.8.78_2026-12-04_150530.zip` | PIH/openmrs-config-pihemr@`e0147a37c322706e6134886c273579fcbd1f3ccb`, sha256 `ad9e0ed7801eb3d377f6d0e4b60e8ec6373e82456c9829552473e352bb643aa1` | 575 (normal 235, absolute 318, critical 22) | 456 Numeric of 8920; 47405 mappings | 455 | 186 (84 SAME-AS); 440 rows carry `ciel_same_as=` |
| `openelis_result_limits.csv` | OpenELIS-Global-2: `db/dbInit/OpenELIS-Global.sql` (the pg_dump that `db/Dockerfile` copies into `docker-entrypoint-initdb.d`) and Liquibase `src/main/resources/liquibase/**` | DIGI-UW/OpenELIS-Global-2@`075c003f1ba83011f729802205cc86e789162c06` (develop, 2026-12-07; latest release tag 3.3.0) | 181 (normal 94, absolute 87) | 63 tests | 181 | 11 |
| `openelis_test_catalog.csv` | OpenELIS `volume/configuration/backend/tests/{example,env}-tests.csv` | same | 628 unit-only rows | 600 | 0 | 558 |
| `openelis_ocl_lab_collection.csv` | OpenELIS `volume/configuration/backend/ocl/oclLabCollection.zip` | same | 3 | 1 Numeric of 8 | 3 | 1 |

OpenELIS `result_limits` details:
- The dump holds 111 rows. Liquibase adds 61 INSERT tuples: 2.3.x.x/new_tests.xml, plus 2.7.x.x add_tb_tests, add_hpv_testing and add_recency_testing.
- Of the 172 limits, 78 are fully unbounded placeholders (`-Infinity..Infinity`, mostly Dictionary-type tests). They are counted but not emitted.
- No `<insert tableName="result_limits">` elements exist.
- I found no seed for critical or reporting ranges. The columns are added by 2.6.x.x/2.7.x.x changesets with ±Infinity defaults.

## Column semantics

### OCL extractors (`ocl_export.py`)
- `kind`: `normal` comes from low/hi_normal, `critical` from low/hi_critical, `absolute` from low/hi_absolute. A row is written when at least one bound of that pair is present.
- If a Numeric concept has no range fields at all, it gets one row with `kind=normal`, empty bounds, and `note` starting `unit_only`.
- Bounds are written exactly as in the JSON, e.g. `134.0` (ijson Decimal).
- `raw` holds `key=value` pairs from `extras`.
- `artifact`: pinned blob URL of the zip + `#export.json/concepts/<array index>`.
- `item_id` is the concept id.
- `name` is `display_name`.
- `loinc`: the SAME-AS LOINC maps. If there are none, it falls back to the non-equivalence LOINC maps (`BROADER-THAN`/`NARROWER-THAN`, which is what most CIEL lab concepts have). The map type is always in `note` as `loinc_map_type=`. Filter on `loinc_map_type=SAME-AS` if you need equivalence only.
- `note` may also include:
  - `class=`
  - `retired=true`
  - `allow_decimal=`
  - `loinc_other=`
  - `ciel_same_as=`: for non-CIEL sources such as PIH, the CIEL concept it equals. Useful for propagation analysis.
  - `other_extras=`
  - `version_url=`: the OCL concept version.
- Caveat: this Bahmni CIEL export contains only 956 LOINC mappings in total across all to-sources, so LOINC coverage for CIEL is low (314 of 1514). That limit comes from the export, not from the parser.

### `openelis.py`
- `kind`: `normal` is low_normal/high_normal. `absolute` is OpenELIS **valid** range (low_valid/high_valid: results outside it are rejected as impossible); `note` says `openelis_range=valid`.
- Infinite bounds are written as empty.
- Dump values are written as pg_dump wrote them, i.e. binary-float text like `0.699999999999999956`.
- `sex`: `M`/`F`, or empty.
- `age_low`/`age_high` are in years:
  - The dump stores ages in months. Liquibase `2.3.x.x/minor_fixes.xml` changeSet `csteele:3` later rewrites them to days with `FLOOR(x/12*365)`, and the runtime (`ResultLimitServiceImpl`) compares against age in days.
  - Liquibase-inserted rows run after that changeset, so they are already in days.
  - `note` records `age_stored_in=`. `raw` keeps the stored values.
- `item_id`: the test id for dump rows, or the test `description` for Liquibase rows.
- Test name, LOINC and unit reflect the state **after replaying Liquibase**:
  - Changelog order is walked from `base-changelog.xml` through `<include>`. 665 files; 4 are unreached and are appended, of which only `2.7.x.x/crtical_range.xml` touches result_limits, and it only adds a column.
  - The replay applies test INSERTs (SQL tuples and `<insert>`) and `UPDATE … SET loinc/name/uom_id/is_active … WHERE description|name =|like …` in SQL and XML form, including the `loinc is null OR loinc = ''` guard. 11 updates were applied.
  - Changes are recorded in `note` as `test_history=old->new@file#Lline`.
  - Example: the HIV/HBV/HCV viral-load tests are inserted with LOINC 94500-6 (SARS-CoV-2 RNA) and corrected later in the same file. Their final state is 10351-5, 11011-4 and 29615-2.
  - LOINC is also taken from `test_code` (type LOINC), but none exist for tests that have limits.
- `note` also includes: `description`, `sample_types` (via `sampletype_test`), `section`, `result_type` (N/D/…), `test_active`, `changeset=author:id [context=…]`, and `liquibase_file`. Example context: `ci_TB` for the Côte d'Ivoire TB tests, which only run in that context.
- Test-catalog rows are unit-only (`kind=normal`, no bounds, `note` starts `unit_only`) with `loinc` and `unit` exactly as written in the CSV.

## Leads from the extracted rows (not hand-verified; for the analysis step)

These are in `openelis_result_limits.csv` (dump `db/dbInit/OpenELIS-Global.sql`, about lines 15472–15504):
- Hematology analyzer tests 179–197 appear to have **% and absolute-count ranges swapped**:
  - `Neut %` has normal 1.78–5.38 while `NE#` has 34–67.9. `Lymph %` has 1.32–3.57 while `LY#` has 21.8–53.1. Eo and Mono follow the same pattern.
  - `TCMH` (MCH, pg) has normal 0.05–0.2, which looks copied from the BHCG row.
- Other OpenELIS dump rows:
  - `Albumine recherche miction` (urine) has normal 36–50 g/l, a serum albumin range.
  - The RBC female adult range (4.8–5.5) has a higher low bound than the male range (4.5–6).
  - `CD4 (%)` has a valid range of 0–5000 %.
  - VGM (MCV) for 0–3 months has normal 106–106.
- Side note, outside the row scope: `ResultLimitServiceImpl` age display uses `365 / 12`, which is Java integer division (=30).
- The CIEL leads already in scout/targets.md show up identically in all three OCL distributions:
  - 729 Platelets `10^3/mL`: 134–419 in CIEL and O3, 145–500 in PIH.
  - 1132 Serum sodium: normal 142–151.
