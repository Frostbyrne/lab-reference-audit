# truth/ — sources, pins and method

Built 2026-12-07 by the truth role. Files:

| file | what |
|---|---|
| `analytes.csv` | ground truth, 56 analytes (one row per measurand) |
| `build_analytes.py` | curated table + computations → `analytes.csv` (stdlib Python) |
| `loinc_lookup.py` / `loinc_lookup.json` | LOINC verification against tx.fhir.org (cached result, 150 codes) |
| `check_factors.js` | NLM ucum-lhc cross-check of every factor; fills `ucum_lhc_factor`, `ucum_lhc_check` |

Rebuild:
```
python3 truth/loinc_lookup.py            # optional, network; refreshes loinc_lookup.json
python3 truth/build_analytes.py
npm install --prefix /tmp/x @lhncbc/ucum-lhc@8.0.1
UCUM_LHC_DIR=/tmp/x/node_modules/@lhncbc/ucum-lhc node truth/check_factors.js truth/analytes.csv --write   # exit 1 on any FAIL
```
CPU pinning (`nice -n 19 taskset -c 6,7 ...`) was applied when run here, but the scripts do not need it.

## Pinned sources

| key | source | pin / version | used for |
|---|---|---|---|
| LOINC | HL7 FHIR terminology server `https://tx.fhir.org/r4/CodeSystem/$lookup` | LOINC **2.83** (as reported by the server), retrieved 2026-12-07T15:2xZ; raw results in `loinc_lookup.json` | code existence, display, PROPERTY, SYSTEM, STATUS, EXAMPLE_UCUM_UNITS |
| UCUM-LHC | NLM `@lhncbc/ucum-lhc` (npm) | **8.0.1**, gitHead `bdaece5d9bc0c2b624c305a6b22e21edce8dc5b6`, tarball shasum `ecffd2a068f8399e952947b98599b216e030d1b4` | independent re-derivation of every factor (`convertUnitTo` with `molecularWeight` and `charge`), UCUM validity |
| PubChem | PUG-REST `compound/cid/<cids>/property/Title,MolecularFormula,MolecularWeight/CSV` | retrieved 2026-12-07 (values copied into `PUBCHEM` in `build_analytes.py`) | formula + CID per analyte; PubChem's rounded MW recorded in `pubchem_mw` |
| CIAAW | CIAAW abridged standard atomic weights, https://www.ciaaw.org/abridged-atomic-weights.htm | the 4–5 significant digit conventional values (H 1.008, C 12.011, N 14.007, O 15.999, Na 22.990, Mg 24.305, P 30.974, S 32.06, Cl 35.45, K 39.098, Ca 40.078, Fe 55.845, Co 58.933, I 126.90) | `molar_mass_g_mol` is computed from the formula with these values. Every result is within 0.2% of PubChem's MW; the build asserts this. |
| AACB | Koerbin G et al., "Harmonising Adult Reference Intervals in Australia and New Zealand – the Continuing Story", Clin Biochem Rev 2016;37(3):121-9, https://pmc.ncbi.nlm.nih.gov/articles/PMC5111244/ Table 1 | fetched 2026-12-07, HTML sha256 prefix `c01fadb4d902ad31` | adult RIs: Na, K, Cl, HCO3, creatinine, Ca, PO4, Mg, LD, ALP, TP, bilirubin, CK, ALT, AST, GGT, lipase |
| WP | Wikipedia, "Reference ranges for blood tests", **oldid=1374126566** (2026-09-10T00:48:33Z), https://en.wikipedia.org/w/index.php?oldid=1374126566 | revision-pinned | the remaining RIs, used only for order-of-magnitude checks. Where WP lists several candidate limits, `ri_detail` keeps all of them. |
| NGSP | https://ngsp.org/ifccngsp.asp | fetched 2026-12-07, sha256 prefix `f6047bf850230797` | master equation NGSP = 0.09148·IFCC(mmol/mol) + 2.152. The older IFCC-% form is NGSP = 0.9148·IFCC% + 2.152. |
| DC | Diabetes Canada CPG Appendix 15, https://guidelines.diabetes.ca/appendices/appendix15 | fetched 2026-12-07, sha256 prefix `f5df5721ec2fc471` | IFCC = 10.93·NGSP − 23.50 (7.0% = 53 mmol/mol) |
| LC | Labcorp "SI Unit Conversion Table", https://www.labcorp.com/resource/si-unit-conversion-table | page is unversioned; fetched 2026-12-07, sha256 prefix `55cfb681bd68c3b9` | published-factor comparison (`published_factors`) |
| AMA | AMA Manual of Style SI conversion calculator, https://academic.oup.com/amamanualofstyle/si-conversion-calculator | NOT re-fetched by this role. Values are taken from `scout/refs.md`. | published-factor comparison |
| ICSH | ICSH 1995 haemoglobinometry standard, J Clin Pathol 1996;49:271-4, PMC500441 (PMID 8655699) | cited but not text-verified (scanned PDF only) | Hb molar mass convention: monomer 16,114.5 g/mol, tetramer 64,458 |
| UniProt | P02768 (ALBU_HUMAN), sequence version 2, entry version 299 | retrieved 2026-12-07 | albumin M = 66,438 g/mol, computed from mature chain 25-609 with 17 disulfides. Average residue masses; molar albumin units are rarely used. |
| Knopp | Knopp JL et al., J Diabetes Sci Technol 2019, PMC6501531 | taken from `scout/refs.md`, not re-fetched | insulin 1 µIU/mL = 6.00 pmol/L. The legacy factor 6.945 is contested, not an error. |

## Method

**Factors.** `factor_conv_to_si = scale / M`, where `scale` is the decimal ratio of the unit pair, written by hand (for example mg/dL→µmol/L = 10 000) and `M` is computed from the formula. `check_factors.js` then asks ucum-lhc for the same conversion, passing the row's `molar_mass_g_mol` (and `charge` for eq↔mol). It records PASS when the relative difference is below 1e-6. This independently checks the scale and prefix arithmetic and the UCUM codes.

**Molar mass.** M is checked separately against PubChem's MW. The build aborts with "PROBLEM" if the difference exceeds 0.2%.

**Latest run.** 74 numeric conversions checked, 0 failures. Every UCUM code in the table is valid per ucum-lhc.

**Special cases.**
- **Arbitrary units** (TSH `u[IU]/mL`→`m[IU]/L`): ucum-lhc refuses to convert arbitrary units, so `[IU]` is replaced by `mol` to check the prefix arithmetic. These rows are marked `[surrogate]`.
- **Insulin** (`u[IU]/mL`→`pmol/L` = 6.00): this is an assay-calibration convention, not a unit conversion. It is reported as N/A, and ucum-lhc's refusal is recorded.
- **HbA1c**: the conversion is affine. The check verifies 7.0% → 53 mmol/mol and that the DC and NGSP equations invert each other (max round-trip error 0.0017 %-points over 4–15%). It also records that a naive UCUM `%`→`mmol/mol` conversion gives 7% → 70, which is wrong for HbA1c.

**Plausible bounds.** These are deliberately wide envelopes of survivable or measurable values, chosen by author judgment from documented extremes; `plausible_basis` gives the reasoning. They are meant to catch 10×/1000×/factor slips, not to judge pathology. The bounds are set in one unit (SI unless the basis says otherwise) and converted with the factor, rounded to 3 significant figures.

**Reference intervals.** These are for order-of-magnitude checks only.
- Where the source gives only one unit, the other unit is derived with the factor; `ri_detail` says "derived".
- Where sexes differ, `ri_low_*`/`ri_high_*` span both sexes, and `ri_sex_specific` gives the split.
- **HbA1c**: the SI RI is computed with the master equation.

**LOINC.** Every listed code was looked up on tx.fhir.org.
- `loinc_codes` = `code(PROPERTY,SYSTEM,EXAMPLE_UCUM_UNITS)`.
- `loinc_verified` gives the found count and any non-ACTIVE status. Discouraged codes: **2532-0** (LD) and **1841-6** (ammonia, serum).
- All 150 looked-up codes exist, but the first candidate for total-T3 SCnc (**14932-8**) turned out to be "Urate [Presence] in Stone". It was replaced by **14930-2**, which was verified.

## Points a checker must know (pitfalls encoded in `slip_ratios`/`note`)

- **Hb mmol/L**
  - The clinical convention (NL/Nordic) uses the monomer basis: g/dL × 0.6206. The tetramer basis gives g/dL × 0.1551, exactly 4× smaller.
  - The pinned Wikipedia revision itself lists Hb 2.0–2.7 mmol/L on the tetramer basis. It also lists MCH 0.39–0.54 fmol and MCHC 4.8–5.6 mmol/L, both tetramer-basis; the monomer equivalents are ~1.7–2.1 fmol and ~19–22 mmol/L.
  - A table that mixes these bases is internally inconsistent by 4×.
- **HbA1c.** The conversion is affine; there is no single multiplier. 0.9148 is not a misprint: it is the slope for the old IFCC-% scale, while 0.09148 applies to mmol/mol. LOINC 41995-2 is HbA1c **mass concentration** (g/dL), not a fraction. In LOINC 2.83 the display for 59261-8 reads "...standardized per IFCC-RMP for CDT..." (sic); its PROPERTY is SFr with unit mmol/mol.
- **Urea vs BUN.** Urea mg/dL = BUN mg/dL × 2.1438. The factors are 0.1665 (urea) and 0.3570 (BUN), and both give mmol/L of urea. LOINC 14937-7 "Urea nitrogen [Moles/volume]" is ambiguous: read literally as mmol N/L it would be 2× the urea value.
- **Phosphate.** LOINC 2777-1 is named "Phosphate [Mass/volume]", but mg/dL is reported as P (M 30.974, factor 0.3229). Using PO4 (94.971) gives 0.1053, a 3.07× error.
- **Ammonia.** 0.5872 uses the NH3 basis. AMA's 0.714 is "as N", and 0.554 would be the NH4+ basis. Labcorp uses 0.59.
- **Lactate.** 0.1110 uses the lactic-acid basis, while the anion basis gives 0.1123. The 1.2% difference is acceptable.
- **Free T3.** pg/mL × 1.536 vs pg/dL × 0.01536 (AMA tabulates pg/dL). Mixing the two gives a 100× error. Wikipedia quotes FT3 in ng/dL.
- **Enzymes.** U/L → µkat/L × 1/60. Labcorp keeps U/L as "SI". `IU/L` is not valid UCUM; use `U/L`.
- **Albumin.** Wikipedia oldid 1374126566 labels the conventional albumin unit "U/L" (3.5–5.5); the unit is g/dL. This is a source-side error, noted in `ri_detail`.

## Published factor tables that disagree (column `published_factor_disagreement`)

All comparisons are against the molar-mass-derived factor. Classes:
- **rounding-level** (<0.5%): not an error.
- **over-rounded** (≥0.5% but equal to the derived factor rounded to the published number of significant figures): not an error.
- **MATERIAL**: a different basis or convention.

**Rounding-level only (do not flag):**
- creatinine: 88.4 (AMA, LC) vs derived 88.402. 88.42 implies M = 113.10, an older value; −0.02%.
- creatinine inverse: 0.0113 (LC) vs 0.011312.
- cholesterol: 0.0259 (AMA, LC) vs 0.025862 (+0.15%). Inverse 38.61 (LC) vs 38.67 (= 1/0.02586) vs derived 38.666. LC's 38.61 is the reciprocal of the rounded 0.0259, a −0.15% round-trip artifact.
- triglycerides: 0.0113 vs 0.011294. 88.5 (LC) vs 88.57 (common) vs derived 88.545. 88.5 is the reciprocal of 0.0113; 88.57 implies M = 885.7.
- glucose: 18.02 (LC) vs 18.016.
- BUN: 2.80 vs 2.8014.
- bilirubin: 17.1 vs 17.104.
- magnesium: 2.43 vs 2.4305.
- phosphate: 3.10 vs 3.0974.
- iron: 5.587 vs 5.5845.
- B12: 1.355 vs 1.3554.
- estradiol: 0.272 vs 0.27239.
- testosterone: 28.8 vs 28.843.
- T4 (total and free): 12.9 (LC) vs 12.871 (AMA) vs derived 12.872; 0.0775 vs 0.07769.
- total T3: 64.9 (LC) vs 65.096 (−0.30%).
- folate: 2.266 (AMA) vs 2.265 (LC) vs derived 2.26550. Both are roundings of 2.2655; 2.265 is the correct 4-s.f. rounding.

**Over-rounded (≥0.5%, same basis; not an error, but outside a 0.5% tolerance):**
- uric acid: LC 0.059 mmol/L per mg/dL vs 0.059484 (−0.81%).
- cortisol: LC inverse 0.036 vs 0.036247 (−0.68%). The forward factor, 27.6, is fine.
- Labcorp ammonia 0.59 is +0.48% and its inverse 1.69 is −0.77%, both 2-s.f. rounding. The ammonia row's classification is driven by the AMA "as N" value below, so it lands in MATERIAL.

**MATERIAL (different basis or convention; needs context and must not be flagged blindly):**
- ammonia: 0.714 (AMA, "as N") vs 0.587 (NH3), +21.6%.
- insulin: 6.945 (legacy/Roche) vs 6.00 (Knopp 2019), +15.75%. This is a known contested value.
- lactate: 0.1123 (anion basis) vs 0.1110 (acid basis), +1.16%. Clinically negligible.

## Not verified / limitations

- AMA values are from `scout/refs.md`; the OUP page was not re-fetched.
- The NT-proBNP molar mass of 8457 g/mol (pg/mL × 0.1182 = pmol/L) is a manufacturer convention that was **not verified** against a primary source. It is used only in an `extra_conversions` entry.
- Hb monomer 16,114.5 g/mol: the ICSH paper is cited but its text was not machine-verified (the PMC copy is a scan). The value matches the monomer/tetramer ratio used by the clinical mmol/L ranges in WP (8.0–10.8 monomer vs 2.0–2.7 tetramer).
- Insulin has no open RI in the fetched sources, so its RI columns are empty.
- Troponin, TSH, free T4, B12, testosterone (in women) and estradiol RIs are assay-, method- and population-specific; use them only for order-of-magnitude checks.
- Plausible bounds are author judgment and are not taken from a single authority.
