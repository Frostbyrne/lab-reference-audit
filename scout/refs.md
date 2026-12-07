AUTHORITATIVE-REFERENCES REPORT (role: verification basis). Scratch dir /tmp/labref-scout-refs/ was created and then deleted. Nothing was posted.

== 1. CONVERSION FACTORS (conventional -> SI) ==
Method: I derived each factor from the molecular formula using IUPAC/CIAAW standard atomic weights (C 12.011, H 1.008, N 14.007, O 15.999, P 30.974, Ca 40.078, Mg 24.305, Fe 55.845, I 126.90, Co 58.933; https://www.ciaaw.org/atomic-weights.htm). I cross-checked each molar mass live against the PubChem PUG-REST API (https://pubchem.ncbi.nlm.nih.gov/rest/pug/compound/name/<name>/property/MolecularFormula,MolecularWeight/CSV). I compared each factor with the AMA Manual of Style SI calculator table (https://academic.oup.com/amamanualofstyle/si-conversion-calculator). That page has its own footnote: "provided for illustration only ... not definitive". AMA Style Insider also points out that AMA factors are sometimes rounded too much (https://amastyleinsider.com/tag/units-of-measure). Use molar-mass derivation as the primary basis and AMA as the published corroboration.

Format: Analyte | PubChem CID, formula, M (g/mol) | derived factor | AMA factor | inverse
- Glucose | CID 5793 C6H12O6 180.156 | mg/dL x 0.05551 = mmol/L | 0.0555 | x 18.016 (18 is fine)
- Creatinine | CID 588 C4H7N3O 113.120 | mg/dL x 88.40 = umol/L | 88.4 | x 0.011312. 88.42 comes from the older M of 113.10. The difference is 0.02%, so 88.4, 88.42 and 88.5 are all ACCEPTABLE and NOT errors. A real error is a 1000x slip (umol vs mmol) or using 0.0884 with the wrong prefix.
- Urea | CID 1176 CH4N2O 60.056 | urea mg/dL x 0.1665 = mmol/L | not listed by AMA | x 6.006
- BUN (urea nitrogen, N2 = 28.014) | BUN mg/dL x 0.3570 = mmol/L urea | 0.357 | x 2.801. Relationship: urea mg/dL = BUN mg/dL x 2.144 (60.056/28.014). CONFUSION: applying 0.357 to urea mass, or 0.1665 to BUN, gives a 2.14x error.
- Uric acid | CID 1175 C5H4N4O3 168.112 | mg/dL x 0.05948 = mmol/L (x 59.48 = umol/L) | 0.0595 | x 16.81
- Cholesterol (total, HDL, LDL, non-HDL all use the same factor) | CID 5997 C27H46O 386.664 | mg/dL x 0.02586 = mmol/L | 0.0259 | x 38.67
- Triglycerides (as triolein) | CID 5497163 C57H104O6 885.453 | mg/dL x 0.01129 = mmol/L | 0.0113 | x 88.5 (88.57 is also common). CONFUSION: using the cholesterol factor (0.0259) for triglycerides, or the reverse, gives a 2.29x error.
- Bilirubin | CID 5280352 C33H36N4O6 584.673 | mg/dL x 17.104 = umol/L | 17.104 | x 0.05847 (17.1 is fine)
- Calcium | CID 5460341 Ca 40.078 | mg/dL x 0.2495 = mmol/L | 0.25 | x 4.008. Also mmol/L x 2 = mEq/L.
- Magnesium | CID 5462224 Mg 24.305 | mg/dL x 0.4114 = mmol/L | 0.4114 | x 2.431. Also mmol/L x 2 = mEq/L, so mg/dL x 0.8229 = mEq/L.
- Phosphorus (inorganic, expressed as P) | CID 5462309 P 30.974 | mg/dL x 0.3229 = mmol/L | 0.323 | x 3.097. CONFUSION: computing with phosphate PO4(3-) (CID 1061, 94.971) gives a 3.07x error.
- Iron | CID 23925 Fe 55.845 | ug/dL x 0.1791 = umol/L | 0.179 | x 5.585
- Vitamin B12 (cyanocobalamin) | CID 166596686 C63H88CoN14O14P 1355.39 | pg/mL x 0.7378 = pmol/L | 0.7378 | x 1.355
- Folate (folic acid) | CID 135398658 C19H19N7O6 441.404 | ng/mL x 2.266 = nmol/L | 2.266 | x 0.4414
- Cortisol (hydrocortisone) | CID 5754 C21H30O5 362.466 | ug/dL x 27.59 = nmol/L | 27.588 | x 0.03625
- Total T4 | CID 5819 C15H11I4NO4 776.856 | ug/dL x 12.87 = nmol/L | 12.871 | -
- Free T4 | same molecule | ng/dL x 12.87 = pmol/L | 12.871 | -
- Total T3 | CID 5920 C15H12I3NO4 650.964 | ng/dL x 0.01536 = nmol/L | 0.0154 | -
- Free T3 | same molecule | pg/mL x 1.536 = pmol/L; pg/dL x 0.01536 = pmol/L | AMA lists it per pg/dL: 0.0154 | -. CONFUSION: mixing pg/mL and pg/dL gives a 100x error.
- TSH | mIU/L = uIU/mL (factor 1). UCUM codes: m[IU]/L, u[IU]/mL.
- Testosterone | CID 6013 C19H28O2 288.431 | ng/dL x 0.03467 = nmol/L | 0.0347 | x 28.84
- Estradiol | CID 5757 C18H24O2 272.388 | pg/mL x 3.671 = pmol/L | 3.671 | x 0.2724
- Lactate | lactic acid CID 612 C3H6O3 90.078 | mg/dL x 0.1110 = mmol/L | 0.111 | x 9.008. Using the lactate anion (89.07) gives 0.1123. That is a 1% difference and is NOT an error.
- Ammonia | NH3 CID 222, 17.031 | ug/dL x 0.5872 = umol/L | AMA lists "ammonia (as nitrogen)" 0.714 | x 1.703. The 0.714 factor is for N (14.007) and applies only when results are reported as NH3-N. Labcorp uses 0.59 for ammonia (https://www.labcorp.com/resource/si-unit-conversion-table) and GlobalRPh uses 0.587 for NH3 (https://globalrph.com/medcalcs/conventional-and-si-unit-converter-updated/). This is a known confusion that produces a 1.22x error. Treat it as needing context, not as a definite error, unless the label says NH3.
- Albumin | g/dL x 10 = g/L (AMA 10). Molar form (about 66.5 kDa) is rarely used. CONFUSION: a 10x slip between g/dL and g/L.
- Ferritin | ng/mL = ug/L (factor 1, AMA 1).
- Hemoglobin | g/dL x 10 = g/L. For mmol/L there are two bases:
  - per monomer (Fe, about 16,114 g/mol): g/dL x 0.6206
  - per tetramer (about 64,458 g/mol): g/dL x 0.1551
  The two differ by exactly 4. Clinical mmol/L Hb (for example in the Netherlands) uses the monomer basis, about 7.5-11 mmol/L. Sources: https://www.medicalalgorithms.com/hemoglobin-unit-conversion and https://pmc.ncbi.nlm.nih.gov/articles/PMC7149715/table/cetable1. A 4x mismatch between factor and range is a definite error. The g/dL vs g/L 10x slip is a frequent error.
- HbA1c | IFCC/NGSP master equation:
  - IFCC (mmol/mol) = 10.93 x NGSP(%) - 23.50
  - NGSP = 0.09148 x IFCC + 2.152
  - Source: NGSP, https://ngsp.org/ifccngsp.asp. Also https://guidelines.diabetes.ca/appendices/appendix15 (7.0% = 53 mmol/mol).
  - The NGSP PDF (https://ngsp.org/docs/IFCCstd.pdf) reportedly misprints 0.9148 in one place. Use 0.09148.
  - CONFUSION: treating the conversion as a simple ratio (for example x10) instead of affine, or storing % as a fraction (0.07). In UCUM, "%" and "mmol/mol" are both valid but are not interchangeable through the equation, because the master equation is not a unit conversion.
- Insulin (bonus confusion case) | uIU/mL x 6.00 = pmol/L is correct per Knopp et al., J Diabetes Sci Technol 2019 (https://pmc.ncbi.nlm.nih.gov/articles/PMC6501531). 6.945 is a legacy factor that some vendors (Roche) still use, a 15.7% difference (https://core.ac.uk/download/269284967.pdf). Classify as "known contested", not as a definite error.
- CRP | mg/dL x 10 = mg/L. The hs-CRP cut-offs (<1, 1-3, >3) are in mg/L. A 10x slip is the classic error.
- Troponin | ng/mL x 1000 = ng/L. hs-cTn assays report in ng/L, per AACC/IFCC consensus on units (https://pubmed.ncbi.nlm.nih.gov/29343532/). Upper reference limits are assay-specific 99th percentiles. CONFUSION: a 1000x slip (for example "14 ng/mL"). Ranges differ legitimately between assays and by sex (for example TnI vs TnT). I did NOT find an explicit IFCC whole-number reporting rule in the sources checked.
- Secondary corroboration tables: Young DS, Ann Intern Med 1987;106:114-129 is the classic SI table, but I could not open the full text. Its reprints in Diabetes Care (https://ada.silverchair.com/care/article-pdf/21/6/1034/586192/21-6-1034.pdf) returned 403 to me, so that is not verified. NIDDK DIA conversions: https://www.niddk.nih.gov/-/media/Files/Strategic-Plans/Diabetes-in-America-3rd-Edition/DIA_Conversions.pdf (not opened).

== 2. UCUM AUTHORITY ==
- Spec: https://ucum.org (unitsofmeasure.org).
  - FHIR requires case-sensitive UCUM when system=http://unitsofmeasure.org (invariant qty-3; https://build.fhir.org/ig/HL7/UTG/en/UCUM.html).
  - {annotations} do not affect meaning or conversion.
  - Arbitrary units use brackets, for example [IU].
  - Common-units list: https://ucum.org/docs/common-units and https://terminology.hl7.org/en/ValueSet-ucum-common.html.
- NLM ucum-lhc (JS library): https://github.com/lhncbc/ucum-lhc, npm package @lhncbc/ucum-lhc, repo last pushed 2026-10-29. GitHub reports the license as NOASSERTION, so check the LICENSE file. API:
  - validateUnitString(u, suggest)
  - convertUnitTo(from, val, to, {molecularWeight, charge}). Mass<->mol conversion needs molecularWeight. Errors returned include 'incommensurable' and 'missing-molecular-weight'.
  - convertToBaseUnits
  - commensurablesList
  - checkSynonyms
  - Demo: https://ucum.nlm.nih.gov/ucum-lhc/demo.html
- NLM REST service (tested live today):
  - https://ucum.nlm.nih.gov/ucum-service/v1/ucumtransform/100/from/mg%2FdL/to/mmol%2FL/MOLWEIGHT/180.156 returned 5.5507449.
  - 1 ng/mL returned 1000 ng/L.
  - isValidUCUM results: "mcg/dL" false; "ug/dL" true; "IU/L" false; "[IU]/L" true; "U/L" true; "mEq/L" false; "meq/L" true; "uIU/mL" false; "u[IU]/mL" true; "cells/uL" false; "{cells}/uL" true; "10*9/L" true; "mm[Hg]" true; "%" true; "mmol/mol" true.
  - Usage: the service can mechanically check every (value, from, to, MW) factor found in audited code. Invalid UCUM strings in FHIR or terminology resources are a separate, lower-severity finding class.
- LOINC: reported units must be consistent with the term's Property, though LOINC does not mandate specific units (https://loinc.org/kb/users-guide/major-parts-of-a-loinc-term). Each term has an EXAMPLE_UCUM_UNITS column (https://cdn.loinc.org/kb/users-guide/loinc-database-structure). Mechanical rule: MCnc needs mass/volume, SCnc needs mol/volume, CCnc needs catalytic (U/L or ukat/L), NCnc needs count/volume. A mismatch is a definite mapping error.

== 3. REFERENCE-RANGE AUTHORITIES (open) ==
- CALIPER (paediatric; age- and sex-specific; more than 100 analytes; open papers):
  - Web database: https://caliper.research.sickkids.ca/ (from the 2018 SickKids announcement). Older URLs caliperproject.ca, .com and caliperdatabase.com may be stale. Not checked live.
  - Overview: https://pmc.ncbi.nlm.nih.gov/articles/PMC4922338
  - 2017 white paper: https://informahealthcare.com/doi/full/10.1080/10408363.2017.1379945
- AACB/RCPA Harmonised adult reference intervals (Australasia):
  - Table: https://pmc.ncbi.nlm.nih.gov/articles/PMC5111244 and update https://www.degruyterbrill.com/document/doi/10.1515/cclm-2017-0920/html
  - Examples: Na 135-145 mmol/L; K 3.5-5.2; Ca 2.10-2.60; creatinine M 60-110, F 45-90 umol/L (ages 18-60).
- NORIP (Nordic Reference Interval Project 2000; 25 analytes; 102 labs; n=3036): Scand J Clin Lab Invest 2004;64:271-84 (https://www.lunduniversity.lu.se/lup/publication/3c22c448-1e1f-4ae8-b947-39dacdfe9e49). Site: furst.no/norip (not checked live).
- Irish harmonisation project: https://hse.ie/eng/about/who/cspd/lsr/resources/the-irish-reference-interval-harmonisation-project.pdf
- Merck/MSD Manual Professional, Normal Laboratory Values (conventional units; tells readers to defer to the local lab): https://www.msdmanuals.com/professional/resources/normal-laboratory-values/laboratory-reference-ranges
- MedlinePlus (patient-level; states that labs legitimately use different ranges): https://medlineplus.gov/lab-tests/how-to-understand-your-lab-results/. Usable as a sanity check only, not as a numeric authority.
- CLSI EP28-A3c (paywalled) defines a reference interval as the central 95% of a healthy reference population. Labs can verify a transferred interval with 20 samples: accept if 2 or fewer fall outside. Sources: https://clsi.org/shop/standards/ep28/ and the implementation-guide sample https://shop.clsi.org/media/lcamspj3/ep28ed3ige_sample.pdf. EP28 implies about 5% of healthy results fall outside, and that inter-lab differences are expected.
- hs-troponin: 99th-percentile upper limits are assay-specific (IFCC C-CB guidance, https://openaccess.sgul.ac.uk/id/eprint/116185/1/10.1515_cclm-2022-1270.pdf).

== 4. PROPOSED CLASSIFICATION RULE ==
These are my synthesis, not taken from a single source.

DEFINITE ERROR (headline-eligible after hand verification):
- (a) Structural: low > high; a negative bound on a concentration; NaN or empty where a number is required; low equal to high where no cut-off is intended.
- (b) Unit invalid or incommensurable: not valid UCUM, or not commensurable with the LOINC Property (for example an SCnc term with mg/dL).
- (c) Range/unit mismatch: the range's ratio to the authoritative range (same units) is within about 10% of a known slip ratio and the authority's interval is reproduced after correction. Slip ratios: 10^±1, 10^±3, the analyte's conversion factor or its inverse, 4 (Hb monomer/tetramer), 2.14 (urea/BUN), 2.29 (cholesterol/TG factor), 3.07 (P/PO4), 100 (pg/mL vs pg/dL). Example: glucose "70-100 mmol/L".
- (d) Bad conversion factor: deviates from the molar-mass factor by more than the rounding tolerance (half a unit in the last published digit, and at least 0.5%). Also counts if it equals another analyte's factor or is applied in the wrong direction (x instead of /).
- (e) Physiologically impossible: the bound lies outside survivable or measurable limits. Examples: K upper > 10 mmol/L; Na range not near 135-145; Hb normal > 25 g/dL; glucose normal > 30 mmol/L.
- (f) Swapped sex-specific ranges: female and male labels are inverted for analytes where every authority puts males higher, namely Hb, haematocrit, RBC, creatinine, ferritin, uric acid, and testosterone (by orders of magnitude). Evidence must be the full pair exactly swapped relative to the authority.

PROBABLE (needs context; not headline material without corroboration):
- a range off by 20-50% from all authorities with no slip ratio
- adult intervals applied to paediatric age bands, or the reverse
- the ammonia NH3 vs N basis
- insulin 6.945 vs 6.00
- lactate anion vs acid basis
- creatinine Jaffe vs enzymatic method
- enzymes measured at 30 vs 37 C

LEGITIMATE VARIATION (do not flag):
- bounds within the spread of authoritative harmonised sets (AACB, NORIP, CALIPER, Merck), or within about ±15-20%
- method- or assay-specific intervals: TSH, free T4, troponin 99th percentiles, immunoassay vs LC-MS for testosterone or estradiol, vitamin B12
- population-specific intervals
- rounding differences such as 88.4 vs 88.42 vs 88.5, 18 vs 18.016, or 0.111 vs 0.1123

Not found or unverified:
- The full Young 1987 table (paywalled).
- The Diabetes Care reprint (returned 403).
- Explicit IFCC wording on whole-number troponin reporting.
- Whether the current CALIPER and NORIP URLs are live.
- The Merck "Unit of Measure Conversions" page contents.