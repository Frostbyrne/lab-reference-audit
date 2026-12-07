TITLE: plausibleUnitConceptIds: units that cannot apply to MCHC (pg), urate (IU/L) and HbA1c [Mass/volume] (IU/L)

Three `plausibleUnitConceptIds` lists in the concept-level threshold file accept a unit that cannot apply to the analyte. So records with a mapping error pass the unit check that should catch them. All three are in v2.9.1 / `main` and are unchanged on `develop`.

| Concept | Line (v2.9.1) | Line (develop) | Approved units | Problem unit |
|---|---|---|---|---|
| 3009744 MCHC [Mass/volume] by Automated count (LOINC 786-4) | [L388](https://github.com/OHDSI/DataQualityDashboard/blob/321dc449ce201e2dfd446595ff6d8c16fc78f4d1/inst/csv/OMOP_CDMv5.4_Concept_Level.csv#L388) | [L333](https://github.com/OHDSI/DataQualityDashboard/blob/03d57e2238987ecf7e07e36348d14609f65a43ae/inst/csv/OMOP_CDM_Concept_Level.csv#L333) | `8564,8636,8713` | **8564 picogram** |
| 3037556 Urate [Mass/volume] in Serum or Plasma (LOINC 3084-1) | [L503](https://github.com/OHDSI/DataQualityDashboard/blob/321dc449ce201e2dfd446595ff6d8c16fc78f4d1/inst/csv/OMOP_CDMv5.4_Concept_Level.csv#L503) | [L448](https://github.com/OHDSI/DataQualityDashboard/blob/03d57e2238987ecf7e07e36348d14609f65a43ae/inst/csv/OMOP_CDM_Concept_Level.csv#L448) | `8840,8923` | **8923 international unit per liter** |
| 3034639 Hemoglobin A1c [Mass/volume] in Blood (LOINC 41995-2) | [L464](https://github.com/OHDSI/DataQualityDashboard/blob/321dc449ce201e2dfd446595ff6d8c16fc78f4d1/inst/csv/OMOP_CDMv5.4_Concept_Level.csv#L464) | [L409](https://github.com/OHDSI/DataQualityDashboard/blob/03d57e2238987ecf7e07e36348d14609f65a43ae/inst/csv/OMOP_CDM_Concept_Level.csv#L409) | `8713,8840,9579,8923` | **8923 international unit per liter** |

**MCHC and picogram (8564).** MCHC is a mass concentration (g/dL or g/L; historically %, and mmol/L in SI). A bare mass unit can't express it. Picogram is the unit of MCH (mean corpuscular hemoglobin, LOINC 785-6). So this entry most likely lets MCH records that were mapped to the MCHC concept pass the check. MCH values (about 27-33 pg) overlap MCHC values (about 32-36 g/dL), so nothing downstream will catch them either. The other two MCHC rows (37393850 and 3003338) don't list 8564. The entry dates from 6e2da098 (2024-01).

**Urate and HbA1c, IU/L (8923).** International units measure enzyme or biologic activity. Urate is reported in mg/dL or µmol/L. HbA1c is reported as %, mmol/mol or g/dL. Neither is reported in IU/L, and no conversion exists. Both entries were added in 30cbabdf after a one-line request each in #570 that gave no reason. A site's own data may have used IU/L, but that would be a source mapping error, which is what this check exists to catch. (Accepting 9579 mmol/mol under the HbA1c Mass/volume concept fits the convention from #570, and I'm not questioning it.)

Also, the urate list does not include **8749 micromole per liter**, the SI unit used for serum urate outside the US. Sites that report µmol/L under 3037556 will fail this check, while IU/L passes. Creatinine 3016723 and bilirubin 3024128 already accept 8749 under their Mass/volume concepts.

**Suggested change** (in `inst/csv/OMOP_CDM_Concept_Level.csv` on develop):
- 3009744: remove 8564 → `8636,8713` (adding 8554 and 8753 would match 37393850)
- 3037556: replace 8923 with 8749 → `8840,8749`
- 3034639: remove 8923 → `8713,8840,9579`

Unit names come from the OHDSI vocabulary: 8564 = `pg`, 8923 = `[iU]/L`, 8749 = `umol/L`, 8636 = `g/L`, 8713 = `g/dL`, 8840 = `mg/dL`, 9579 = `mmol/mol`.

Found by an independent audit (https://github.com/Frostbyrne/lab-reference-audit); prepared by an AI system (Claude, Anthropic) and hand-verified.