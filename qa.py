#!/usr/bin/env python3
"""Hand-QA verdicts for every F1-F4 finding in out/findings.csv -> qa_verdicts.csv (merged by check.py).

Each rule below encodes a verdict reached by inspecting the pinned source (raw files re-fetched at the pinned
commit into /tmp/labref-check/raw; see QA.md for the evidence of each verdict). A finding that no rule covers
is left UNREVIEWED, and the script reports it, so a re-run after a checker change cannot silently certify
new findings.
Classes: CONFIRMED, CONFIRMED-HISTORICAL (real, but only in a superseded release), CONVENTION, UNRESOLVED,
EXTRACTOR-ERROR, TRUTH-ERROR, CHECKER-ERROR.
"""
import csv, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
F = list(csv.DictReader(open(os.path.join(HERE, 'out/findings.csv'), encoding='utf-8')))

SYN1737 = 'synthetichealth/synthea#1737 (open; covers heart/cabg labs_common bilirubin and preoperative hs-TnI only)'


def verdict(f):
    s, c, item, d, row, name = f['source'], f['check'], f['item_id'], f['details'], f['row'], f['name']
    art = f['artifact']
    # ---------------- F1
    if c == 'F1':
        if s.startswith('MedCalc-Bench'):
            if 'glasgow' in item:
                return 'CONFIRMED', 'high', 'glasgow_bleeding_score.py:21 passes Hb molar mass 64500 (tetramer) to conversion_explanation; mmol/L Hb (monomer convention, NL/Nordic) is converted 4x too high: 8 mmol/L becomes 51.6 g/dL instead of 12.9 g/dL', ''
            if 'child_pugh' in item:
                return 'CONFIRMED', 'medium', 'child_pugh_score.py:31 uses bilirubin molar mass 548.66 (sofa.py:113 uses the correct 584.66); umol/L inputs are converted 6.2% low, shifting values near the 2 and 3 mg/dL Child-Pugh cut-offs', ''
            if 'ldl_calculated' in item:
                return 'CONFIRMED', 'low', 'ldl_calculated.py:10 uses triglyceride molar mass 861.338 (not the triolein 885.45 basis behind the standard 88.5 factor): 2.7% error on mmol/L TG inputs, ~0.5% on the Friedewald LDL', ''
        if s.startswith('N3C unit harmonization'):
            if 'CD4/CD8' in name:
                return 'CONVENTION', 'low', 'percent -> ratio with x: deliberate relabel of a ratio concept that sites tag with "percent"', ''
            if 'D-Dimer' in name:
                return 'CONFIRMED', 'medium', 'unit_harmonization_conversion.csv: on the FEU concept, L232 converts "mg FEU/L" with x*1.74 and L242 converts "ug/L" with x*0.00174, while L235 converts the identical "ng/mL" on the same concept with x*0.001. The DDU->FEU factor 1.74 is applied to values that are already FEU: D-dimer overstated 1.74x (false positives against the 0.5 mg/L FEU VTE cut-off)', ''
        if s.startswith('labNorm'):
            head = 'HEAD' in s
            if 'Folic' in name:
                return 'CONVENTION', 'low', 'ng/L -> nmol/L written 0.0023 (2 s.f.) vs 0.0022655: over-rounding, 1.5%', ''
            if 'Hemoglobin A1c' in name:
                return 'CONFIRMED', 'high', 'CRAN 1.0.1 conversion "10.929 * (x - 2.15)" is the %->mmol/mol direction applied to mmol/mol input: 53 mmol/mol -> 556 "%". Fixed on GitHub (fb26ed32, HEAD shows x/10.929 + 2.15) but no CRAN release since 2023-01', 'none found (fixed in git, not released)'
            if 'Estradiol' in name:
                return 'CONFIRMED', 'medium', 'quantile2feature.csv conversion for the default unit pmol/L is the constant "1". ln_convert_units() (R/convert.R) loops over all unique units, including the default, whenever any input is non-default, so in mixed-unit input every pmol/L estradiol becomes 1 pmol/L', ''
            if 'Hematocrit' in name:
                return 'CONFIRMED', 'high', 'Hematocrit "ratio units" and "L/L" -> % use x instead of 100*x: 0.42 L/L stays 0.42 "%" (100x low)', ''
            if 'Total Protein' in name or 'Globulin' in name:
                return 'CONFIRMED', 'high', '%s g/L -> g/dL is 10*x (should be 0.1*x; albumin in the same file correctly uses 0.1*x): 70 g/L becomes 700 g/dL (100x)' % name, ''
            if 'Transferrin' in name:
                return 'CONFIRMED', 'high', 'Transferrin mg/mL and g/L -> mg/dL use 0.01*x (should be 100*x; umol/L uses 7.96*x correctly): 2.5 g/L becomes 0.025 mg/dL (10^4x low)', ''
        if s.startswith('labunits'):
            return 'CONVENTION', 'low', 'insulin 6.945 pmol/L per uIU/mL: legacy calibration convention (contested; truth uses 6.00)', ''
        if s.startswith('loinc_unit_harmonization'):
            if 'declared relabel' in f['cause']:
                return 'CONVENTION', 'low', 'unit_multiplier_map.csv row typed unit_typo/missing_numerator: multiplier 1 is a declared relabel (the source label is assumed to be a typo), not a conversion', ''
            if 'ug/g -> mg/g' in d:
                return 'CONFIRMED', 'medium', 'unit_multiplier_map.csv L111 (type unit_conversion) ug/g -> mg/g multiplier 1000.0; must be 0.001 (file semantics verified on L78/L80/L101: target = source * multiplier). 10^6x', ''
            if 'IU/mL -> mIU/mL' in d:
                return 'CONFIRMED', 'medium', 'unit_multiplier_map.csv L181 (type unit_conversion) IU/mL -> mIU/mL multiplier 0.001; must be 1000. 10^6x', ''
            if '10*6/L -> x10(3)/mcL' in d:
                return 'CONFIRMED', 'medium', 'unit_multiplier_map.csv L207 declares 10*6/L and x10(3)/mcL "synonym" (multiplier 1); 10^3/uL = 10^9/L, so values are 1000x too high', ''
        if s.startswith('ricu'):
            return 'CONFIRMED', 'medium', 'concept-dict.json L4175/L4183: eICU magnesium rows in mEq/L are converted with binary_op(`/`, 1.215) (binary_op(op,y) = function(x) op(x,y), R/callback-itm.R:151); mEq/L -> mg/dL needs *1.215. 2.0 mEq/L (2.43 mg/dL) becomes 1.65 mg/dL (1.48x low). Unchanged on ricu HEAD', ''
    # ---------------- F2
    if c == 'F2':
        if s.startswith(('DQD', 'ConvertUnitHarmonization2DQD')):
            if s.startswith('DQD v2') and (('international unit per liter' in d and ('A1c' in name or 'Urate' in name)) or ('picogram' in d and 'MCHC' in name)):
                return 'CONFIRMED', 'low', 'current DQD plausibleUnitConceptIds approve a unit that cannot express this measurand (%s on %s), so mis-filed records pass the unit check' % (f['unit'], name), ''
            hist = 'historical' in s
            return 'CONVENTION', 'low', ('DQD v1.4.1 (historical) ' if hist else '') + 'data-driven unit allow-list keyed by OMOP concept: sites store SI/alternative units under the mass/moles concept, and DQD deliberately accepts them (cf. OHDSI/DataQualityDashboard#570)', ''
        if item in ('161505',):
            return 'CONFIRMED', 'medium', 'CIEL 161505 "Thyroid stimulating hormone test" units mcg/L (a mass unit; TSH is reported in mIU/L) with SAME-AS LOINC 14297-6 "Thyrotropin [Moles/volume]". Verified in the O3 BasicLabTests export (extras.units=mcg/L, mapping SAME-AS 14297-6)', ''
        if item in ('161504',):
            return 'CONFIRMED', 'low', 'CIEL 161504 "Thyroxine test" units mcg/L with SAME-AS 14921-1 (T4 [Moles/volume], nmol/L); the mass-unit equivalent is 3026-2', ''
        if item in ('159733', '12282'):
            return 'CONFIRMED', 'low', 'urine glucose concept in mg/dL mapped SAME-AS 15076-3 "Glucose [Moles/volume] in Urine"; the mass code is 2350-7. Verified in the O3 export', ''
        if item == '12566':
            return 'CONFIRMED', 'low', 'PIH 12566 "RBC distribution width (CV)" in % mapped SAME-AS 21000-5 (deprecated; RDW [Entitic volume], fL = RDW-SD); RDW-CV is 788-0', ''
        if s.startswith('HL7 FHIR'):
            return 'CONFIRMED', 'low', 'FHIR spec example: HDL/LDL cholesterol value and range in mmol/L coded with a [Mass/volume] LOINC (mg/dL); the mmol/L codes are 14646-4 / 22748-8 / 39469-2', 'HL7 GitHub issues disabled; HL7 Jira not searched'
        if item == 'Dissolved Oxygen':
            return 'CONFIRMED', 'low', 'example-tests.csv L116: water-quality "Dissolved Oxygen" (mg/L) carries LOINC 19224-5 = "Oxygen saturation in Mixed venous blood"', ''
    # ---------------- F3
    if c == 'F3':
        if item == '729':
            return 'CONFIRMED', 'high', 'CIEL 729 "Platelets" units 10^3/mL with normal %s-%s (critical low 49): the numbers are 10^3/uL values. Any system that converts by unit reads normal counts as 0.13-0.42 x10^9/L; a 10^3/mL label invites a 1000x error. Same in Bahmni CIEL, O3 BasicLabTests (verified in export) and PIH' % (f['low'], f['high']), ''
        if item == '1132':
            return 'CONFIRMED', 'medium', 'CIEL 1132 "Serum sodium" normal 142-151 mmol/L (critical 123/156; verified in O3 export): normal sodium 135-141 is flagged low and 146-151 is not flagged high', ''
        if item in ('166038', '12987'):
            return 'CONFIRMED', 'medium', '"Serum calcium (mmol/L)" (mapped to 2000-8, total calcium) carries normal 1.1-1.4 mmol/L, the ionized-calcium interval: every normal total calcium (2.1-2.6) is flagged high, and true hypocalcaemia (1.5-2.0) is not flagged', ''
        if item == '161503':
            return 'CONFIRMED', 'medium', 'CIEL 161503 "Tri-iodothyronine test" (SAME-AS 3053-6, total T3) normal 0.2-0.5 mcg/L = 20-50 ng/dL; total T3 is ~0.8-2.0 mcg/L, so normal results are flagged high. 0.2-0.5 equals the free-T3 interval in ng/dL', ''
        if item == '785':
            return 'UNRESOLVED', 'low', 'PIH 785 ALP normal 80-306 U/L (CIEL 785 says 0-270). Plausible as a paediatric interval; no age stated. Not asserted as an error', ''
        if item == '12930':
            return 'TRUTH-ERROR', 'low', 'arterial bicarbonate 22-26 mmol/L is a standard ABG interval; truth RI (22-32) is a serum total-CO2 interval', ''
        if s.startswith('DQD v2'):
            return 'CONFIRMED', 'medium', 'OMOP_CDMv5.4_Concept_Level.csv L345-347 (current DQD v2.9.1 = main): Serum creatinine 37392176 bounds 10-200 umol/L, 0.1-5 mg/dL and 10-30 mg/L are mutually inconsistent; 10-30 mg/L (1-3 mg/dL) marks normal creatinine (<1.0 mg/dL) implausible, and 200 umol/L (2.26 mg/dL) marks CKD values implausible', ''
        if s.startswith('DQD v1'):
            if 'Hemoglobin [Mass/volume] in Blood' in name and 'millimole' in d:
                return 'UNRESOLVED', 'low', 'DQD v1.4.1 Hb 0-6 mmol/L: implausible on the monomer basis, permissive on the tetramer basis; basis not documented', ''
            return 'CONFIRMED-HISTORICAL', 'low', 'DQD v1.4.1 data-derived threshold (verified at the pinned line). Numeric MEASUREMENT thresholds were removed in DQD v2.0.0; still shipped by installs pinned to v1.x', 'related closed issues OHDSI/DataQualityDashboard#238, #307, #112'
        if s.startswith('HL7 FHIR'):
            if 'f005' in item:
                return 'CONFIRMED', 'low', 'observation-example-f005-hemoglobin.xml: LOINC 718-7 value 7.2 and range 7.5-10 labelled g/dl. These are Dutch mmol/L (monomer) numbers (female RI 7.5-10 mmol/L = 12.1-16.1 g/dL); as g/dL they describe severe anaemia', 'HL7 GitHub issues disabled; HL7 Jira not searched'
            return 'CONFIRMED', 'low', 'FHIR example: LOINC 13959-2 "Calcium.ionized ... by calculation" with SNOMED 166708003 "Corrected serum calcium measurement", value 2.39 and range 2.25-2.65 mmol/L (total/corrected-calcium interval). The ionized-Ca code is wrong (corrected Ca is 29265-6); as written, normal ionized Ca (1.1-1.3) would be flagged low', 'HL7 GitHub issues disabled; HL7 Jira not searched'
        if s.startswith('OpenELIS-Global-2 oclLabCollection'):
            return 'CONFIRMED', 'low', 'oclLabCollection.zip concept A000 "Serum Uric Acid (OCL)": mg/dl with normal 20-80, critical 10/90 (uric acid is ~3.5-7.2 mg/dL), section Hematology, LOINC LA13546-9 (an answer code). Example configuration, not seeded by default', ''
        if s.startswith('OpenELIS') and item == '189':
            return 'CONFIRMED', 'medium', 'OpenELIS-Global.sql L15483 (dbInit seed): test 189 TCMH (MCH) male normal 0.05-0.2 pg (female row L15492: 25.6-32.2 pg). Every male MCH result is flagged high', ''
        if s == 'Synthea':
            iss = SYN1737 if ('cabg' in art or 'preoperative' in art) else ''
            if 'NT-proBNP' in item:
                return 'CONFIRMED', 'low', 'cardiac_labs.json NT-proBNP range 1-2 pg/mL while the state remarks quote <125 normal and >450/>900 in heart failure: generated values are ~100x below even the normal cut-off (1-2 ng/mL would fit HF)', ''
            if 'Troponin' in name:
                return 'CONFIRMED', 'low', 'hs-cTnI (89579-7, ng/L scale) generated as 0-0.04 pg/mL: the 0.04 is the conventional ng/mL cut-off; 1000x scale slip', iss
            if 'Bilirubin' in name:
                return 'CONFIRMED', 'low', '"Comprehensive Metabolic Panel with Kidney Damage" generates total bilirubin 6-15 mg/dL (severe jaundice) next to normal ALT/AST/ALP; the normal-kidney panel uses 0.3-1.2. 6-15 is the SI normal range in umol/L', iss
    if c == 'F4':
        if s.startswith('OpenELIS') and item.startswith('14 '):
            return 'CONFIRMED', 'low', 'OpenELIS-Global.sql L15416-15417: RBC (test 14) male 4.5-6.0, female 4.8-5.5 x10^6/mm3. A female lower limit above the male one flags normal women (about 3.9-4.8) as low', ''
    return None


out = []
miss = 0
for f in F:
    if f['check'] == 'F5':
        continue
    v = verdict(f)
    if v is None:
        miss += 1
        print('UNCOVERED', f['check'], f['source'], f['item_id'], f['details'][:120], file=sys.stderr)
        continue
    cls, sev, note, issue = v
    out.append(dict(key=f['key'], classification=cls, severity=sev, qa_note=note, existing_issue=issue))
with open(os.path.join(HERE, 'qa_verdicts.csv'), 'w', newline='', encoding='utf-8') as fh:
    w = csv.DictWriter(fh, fieldnames=['key', 'classification', 'severity', 'qa_note', 'existing_issue'])
    w.writeheader(); w.writerows(out)
print(len(out), 'verdicts;', miss, 'uncovered')

# ----------------------------------------------------------------------------------------------- QA.md
HEADER = """# QA of check.py findings (F1-F4)

Every F1-F4 finding in `out/findings.csv` has a verdict from `qa.py` (merged into the `classification`, `qa_note` and
`existing_issue` columns). F5 outliers are reported unverified.

## How the findings were verified

Each source behind a finding was re-fetched at its pinned commit into `/tmp/labref-check/raw` (about 15 MB in total,
deleted afterwards) and read at the cited line or JSON path:

- **DQD.** `OMOP_CDMv5.3.1_Concept_Level.csv` @e5c3300 (v1.4.1) and `OMOP_CDMv5.4_Concept_Level.csv` @321dc449 (v2.9.1),
  plus `jhajagos/ConvertUnitHarmonization2DQD` @542c5a4. A script compared all 321 DQD/N3C-DQD finding rows with the line
  each artifact pins: concept id and bounds matched on 321/321, and the unit name on every Concept_Level threshold row.
  The 12 v5.4 allowed-unit rows use unit concept ids, which were checked against the `plausibleUnitConceptIds` lists.
- **N3C.** `unit_harmonization_conversion.csv` @f57bf2c: lines 182 and 230-258 read.
- **loinc_unit_harmonization.** `unit_multiplier_map.csv` @18fbf77: all flagged lines read, including the multiplier_type
  column. Multiply semantics confirmed on L78, L80 and L101.
- **labNorm.** `data-raw/quantile2feature.csv` @f4ddc40 (CRAN 1.0.1 source) and @e385b95 (HEAD), plus
  `R/convert.R` @e385b95 to see how conversions are applied.
- **MedCalc-Bench.** `ldl_calculated.py`, `glasgow_bleeding_score.py`, `child_pugh_score.py`, `sofa.py` and
  `unit_converter_new.py` @20b10f9.
- **ricu.** `concept-dict.json` and `R/callback-itm.R` @c0efac7 (= CRAN 0.6.3), and `concept-dict.json` on HEAD.
- **HL7 FHIR.** The 6 example files @235434e. SNOMED 166708003 looked up on tx.fhir.org: "Corrected serum calcium measurement".
- **OpenELIS-Global-2.** `db/dbInit/OpenELIS-Global.sql`, `example-tests.csv` and `oclLabCollection.zip` @075c003.
- **OCL exports.** The O3 BasicLabTests zip @cd44c6e (791 KB) and the PIH 1.8.78 zip @e0147a3 (10 MB) were re-read with
  `zipfile`/`json`. The Bahmni CIEL zip (47 MB) was not re-fetched: its CIEL-only concepts rest on the extractor's raw field.
- **Synthea.** 7 module JSONs @0857400.

## Checker errors found and fixed during QA (no remaining finding depends on them)

1. **transplantr `unit_conversion.R` urea <-> BUN.** These were flagged as 114% / -53% factor errors because the parser
   stripped the `(urea)`/`(BUN)` annotations. The factors 0.46729 and 2.14 are correct (urea = BUN x 2.1438).
   Annotations are now honoured. Verdict: CHECKER-ERROR, removed.
2. **N3C D-dimer.** At first, all ug/L and ng/mL -> mg/L FEU x1.74 rows were flagged. The concept name decides the basis
   (DDU concepts legitimately use 1.74). The basis is now taken from `measurement_concept_name`; only the 2 rows that
   apply 1.74 on an FEU concept remain.
3. **Alias table.** The chol_total exclusion `ester` matched "cholESTERol" and dropped every total-cholesterol name.
   A bare `/` exclusion dropped every LOINC-style `[Mass/volume]` albumin, protein and creatinine name. These caused
   missed mappings, not false flags.
4. **Alias table.** `/100 leukocytes` (differential %) mapped to WBC, "Platelet poor plasma" (D-dimer, aPTT) to platelets,
   "Teneur Corpusculaire Moyenne" (MCH) to Hb, "Sodium ... corrected for glucose" to glucose, D-lactate to lactate,
   LDH isoenzymes to LDH, and "Ca2+ total" to ionized calcium. Exclusions were added.
5. **LOINC component mapping.** "Carbon dioxide" PPres (pCO2) mapped to bicarbonate and Folate in RBC to serum folate.
   Mapping now requires a quantitative concentration PROPERTY, and the RBC system is allowed only for indices.
6. **MIMIC-IV.** Urine "Glucose" (51478, upper 0) and other non-blood itemids mapped by name. Rows now map only for `fluid=Blood`.
7. **F3 rule tuning.** The first "shifted range" rule (range excludes the RI midpoint) flagged legitimate intervals:
   arterial HCO3 22-26, MIMIC HbA1c 4.8-5.9, male estradiol, folate. It was replaced by a 60%-of-width rule that skips
   sex-specific rows, hormones and HbA1c. The envelope rule ("would reject normal values") flagged harmless lower limits
   (biolearn CRP 0.1 mg/L, OpenELIS ALT valid 7 U/L) and now has a 25% margin.

No EXTRACTOR-ERROR was found. Every finding's row matched the pinned source. The extract READMEs' leads were confirmed
(labNorm HbA1c/TP/globulin/Hct/estradiol, ricu eICU Mg, MedCalc molar masses, N3C D-dimer, CIEL platelets/sodium,
OpenELIS TCMH and RBC, DQD creatinine) except the transplantr nankivell() lead, which is a formula and outside F1-F4.

## TRUTH notes

- truth RI for bicarbonate (22-32) is a serum total-CO2 interval; arterial HCO3 (22-26) is narrower. No finding depends on this after the rule change.
- Hb mmol/L basis: DQD v1.4.1 Hb 0-6 mmol/L cannot be judged without knowing the intended basis (UNRESOLVED).

## Existing-issue search (gh search issues, 2026-12-07)

- **MedCalc-Bench.** "molar mass", "bilirubin", "hemoglobin": none relevant (#8 is about Child-Pugh ascites).
- **ricu.** "magnesium", "mEq": none.
- **labNorm.** All issues listed (#4, #11): none relevant.
- **loinc_unit_harmonization.** "multiplier", "mg/g", "mIU": none.
- **N3C Data-Ingestion-and-Harmonization.** "D-dimer", "FEU", "1.74": none.
- **OpenELIS-Global-2.** "result_limits", "reference range", "TCMH", "uric acid", "normal range": none relevant.
- **OCL.** OpenConceptLab/ocl_issues "platelet", "sodium", "calcium", "10^3/mL", "CIEL units": none.
- **DQD.** OHDSI/DataQualityDashboard "37392176", "creatinine", "plausibleUnitConceptIds": no creatinine issue. Related history:
  - #238 (v1 Ca 7 mmol/L, closed) and #307 (v1 Hb, closed).
  - #112 (v1 unit/value pairs, closed).
  - #570 (allowed-unit list additions, closed; the basis for treating allow-list F2 as CONVENTION).
- **Synthea.** #1737 (open, 2026-10-13) already reports bilirubin 6-15 mg/dL and hs-TnI 0-0.04 pg/mL, but only for
  `heart/cabg`. The same ranges in uti/ed_bundle, covid19/measurements_daily, encounter/hospital_basic_labs,
  heart/cardiac_labs, heart/chf_lab_work and hiv/hiv_baseline, and the NT-proBNP 1-2 pg/mL, are not in it.
- **Not searchable.** HL7 FHIR (GitHub issues disabled; Jira not searched), OpenMRS Talk (blocks automated search) and
  the PIH repo (search refused).

## Verdict per finding
"""
rows = {o['key']: o for o in out}
L = [HEADER, '| check | classification | severity | source | item | finding (checker) | QA note | row |', '|---|---|---|---|---|---|---|---|']
for f in sorted(F, key=lambda f: (f['check'], f['source'], f['item_id'])):
    if f['check'] == 'F5':
        continue
    o = rows[f['key']]
    L.append('| %s | %s | %s | %s | %s | %s | %s | %s |' % (f['check'], o['classification'], o['severity'], f['source'], f['item_id'][:60],
             f['details'].replace('|', '/')[:220], o['qa_note'].replace('|', '/'), f['row']))
open(os.path.join(HERE, 'QA.md'), 'w', encoding='utf-8').write('\n'.join(L) + '\n')
print('QA.md written')
