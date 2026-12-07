TITLE: CIEL content: wrong units/normal ranges on Platelets (729), Serum sodium (1132), Serum calcium mmol/L (166038), T3 (161503), plus unit/LOINC mismatches on 161505, 161504, 159733

## Summary

Several numeric lab concepts in the CIEL dictionary have a normal range or unit that doesn't match the analyte or its mapped LOINC code. All values below are unchanged in the latest CIEL release, **v2026-11-25** ([openmrs-contrib-liquibaserunner @91627da, `openmrs_concepts_1_11.zip`](https://github.com/openmrs/openmrs-contrib-liquibaserunner/blob/91627daed96a02abada6a44aca2bb49d9cc7482d/openmrs_concepts_1_11.zip), file `openmrs_schema_1_11_v2026_11_25_202611252126.sql`, table `concept_numeric`). The same values ship downstream in:
- the OpenMRS O3 reference demo ([`openmrs_BasicLabTests_v25` @cd44c6e](https://github.com/openmrs/openmrs-content-referenceapplication-demo/blob/cd44c6e7f9715222a226f60c91dd1e2aa728013e/configuration/backend_configuration/ocl/openmrs_BasicLabTests_v25_autoexpand-25.2025-11-19_081008.zip))
- Bahmni standard-config ([CIEL v2024-07-26 @361e8b5](https://github.com/Bahmni/standard-config/blob/361e8b588ea30c2f39ce23612f85d5888792b946/masterdata/configuration/ocl/CIEL_CIEL_v2024-07-26.2024-07-30_020742.zip))
- PIH ([PIH 1.8.78 @e0147a3](https://github.com/PIH/openmrs-config-pihemr/blob/e0147a37c322706e6134886c273579fcbd1f3ccb/content/configuration/backend_configuration/ocl/orgs_PIH_sources_PIH_1.8.78_2026-12-04_150530.zip))

`concept_numeric` column order: `concept_id, hi_absolute, hi_critical, hi_normal, low_absolute, low_critical, low_normal, units, precise, display_precision`.

## A. Normal range or unit that misflags results

| CIEL | Name | As published (v2026-11-25 SQL line) | Problem | Expected |
|---|---|---|---|---|
| 729 | Platelets | `(729,NULL,NULL,419.0,0.0,49.0,134.0,'10^3/mL',0,NULL)` (L439722) | The numbers are counts in 10^3/**uL**. Read as 10^3/**mL**, 134-419 = 0.134-0.419 x10^9/L, 1000x too low. LOINC 26515-7 example unit is `10*3/uL`. | units `10^3/uL` (or `10^9/L`), values unchanged |
| 1132 | Serum sodium | `(1132,NULL,156.0,151.0,0.0,123.0,142.0,'mmol/L',0,NULL)` (L439707) | Normal 142-151 flags common normal values (135-141) as low and misses 146-151 as high | normal approx. 135-145 mmol/L |
| 166038 | Serum calcium (mmol/L) | `(166038,NULL,NULL,1.4,0.0,NULL,1.1,'mmol/L',1,NULL)` (L439563) | 1.1-1.4 mmol/L is the **ionized** calcium interval. This concept is total serum Ca: NARROWER-THAN LOINC 2000-8, and the PIH 12987 copy says "For mg/dL, use CIEL:159497". Ionized Ca has its own concept, 168216. Every normal total Ca (2.1-2.6) is flagged high. | normal approx. 2.1-2.6 mmol/L (8.5-10.5 mg/dL / 4.008) |
| 161503 | Tri-iodothyronine test | `(161503,NULL,NULL,0.5,0.0,NULL,0.2,'mcg/L',1,NULL)` (L439470) | SAME-AS LOINC 3053-6 (T3 total, Mass/volume). 0.2-0.5 mcg/L = 20-50 ng/dL = 0.31-0.77 nmol/L, while total T3 is approx. 80-200 ng/dL = 0.8-2.0 mcg/L. The values look like a free-T3 interval in ng/dL. | normal approx. 0.8-2.0 mcg/L, or remove the range |

## B. Unit does not match the mapped LOINC property

| CIEL | Name | Unit | Mapping | Note |
|---|---|---|---|---|
| 161505 | Thyroid stimulating hormone test | `mcg/L` (L439467) | SAME-AS 14297-6, Thyrotropin [Moles/volume] (SCnc, DISCOURAGED) | TSH is reported in mIU/L. The usual code is 3016-3 [Units/volume] |
| 161504 | Thyroxine test | `mcg/L` (L439469) | SAME-AS 14921-1, Thyroxine [Moles/volume] (nmol/L) | The mass-concentration code is 3026-2 |
| 159733 | Glucose measurement, quantitative, urine | `mg/dL` (L439607) | SAME-AS 15076-3, Glucose [Moles/volume] in Urine (mmol/L) | The mass-concentration code is 2350-7, Glucose [Mass/volume] in Urine |

LOINC properties are from LOINC 2.83 via tx.fhir.org.

## C. Downstream PIH copies (for PIH dictionary maintainers)

- PIH 729 Platelets: `10^3/mL` with normal 145-500. Same unit issue as A.
- PIH 1132 Serum sodium: 142-151. Same as A.
- PIH 12987 Serum calcium (mmol/L), SAME-AS 2000-8: 1.1-1.4. Same as A.
- PIH 12566 "RBC distribution width (CV)" (RDW-CV), units `%`, is SAME-AS LOINC 21000-5. That code is *Deprecated* Erythrocyte distribution width [Entitic volume] (fL, i.e. RDW-SD). The RDW-CV % code is 788-0.

## Reproduce

```
unzip -p openmrs_concepts_1_11.zip | grep -a -E '^\((729|1132|166038|161503|161505|161504|159733),NULL'
```

Thanks for maintaining CIEL. I'm happy to give more detail if useful.

Found by an independent audit (https://github.com/Frostbyrne/lab-reference-audit); prepared by an AI system (Claude, Anthropic) and hand-verified.