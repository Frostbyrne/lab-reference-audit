PRIOR ART + CROWDING REPORT (lab reference ranges and unit conversions)

Summary: there is plenty of prior work, but it all studies institutional data, meaning mapping errors or unit harmonisation inside an EHR, PCORnet, N3C or a vendor dataset. I found no published or open-source audit that checks conversion factors and reference ranges across the published open-source code, config and terminology artifacts as such. Crowding is moderate and fragmented. Since late 2025 a steady trickle of one-off GitHub issues has appeared in exactly the target repos, apparently from other independent or automated auditors. Each reports one instance; none is a systematic campaign. Searches used web search and `gh` (read-only). Nothing was downloaded and nothing was posted.

A. Peer-reviewed studies (institutional data, not code)
1. LOINC mapping correctness in PCORnet (McDonald et al., JAMIA 2023):
   - Scale: 179.5M results across 3,029 quantitative tests. 95.4% were mapped correctly, a 4.6% error rate.
   - By area: chemistry 0.4%, hematology 7.5%.
   - About 50% of errors were in the LOINC "property" axis (for example mass vs moles), which is exactly the unit/LOINC mismatch class.
   - Automatic detection and correction brought errors down to 0.1%.
   - Sources: https://pmc.ncbi.nlm.nih.gov/articles/PMC9846663 and https://www.pubmed.gov/36343113/
   - Earlier NLM paper on producer-to-LOINC mismappings plus a correction algorithm: https://lhncbc.nlm.nih.gov/LHC-publications/pubs/MismappingsbetweenaproducersquantitativetestcodesandLOINCcodesandanalgorithmforcorrectingthem.html
2. Lin et al. (AMIA 2010), three institutions: 9,027 tests mapped. In a review of 884, 36 had axis errors and 4 were mapped to unrelated codes. https://lhncbc.nlm.nih.gov/LHC-publications/PDF/pub2010042.pdf and https://www.rti.org/publication/correctness-voluntary-loinc-mapping-laboratory-tests-three-large-institutions
3. Korean study across 7 hospitals that cites prior mapping inaccuracies of up to 41%: https://pmc.ncbi.nlm.nih.gov/articles/PMC11707657
4. N3C OMOP unit harmonisation (Bradwell et al., JAMIA 2022):
   - 55 sites and 52 variables, with canonical units and clinically reviewed conversion formulas.
   - 41% of records lacked units. 88.1% of values were harmonised.
   - https://pmc.ncbi.nlm.nih.gov/articles/PMC9196692
5. LOINC code plus unit correction framework (JMIR Med Inform 2026, e81254): correct unit assignment rose from 73.1% to 99.7% on ConcertAI oncology data. https://medinform.jmir.org/2026/1/e81254/XML
6. Scalable unit harmonisation by matching against a conversion-factor reference database (arXiv 2505.00810). It is a methods paper. https://arxiv.org/html/2505.00810v2
7. Incidents and case reports:
   - 2026 case: an LIS alarm code disrupted automatic unit conversion of a 24h urine protein result. https://public-pages-files-2025.frontiersin.org/journals/medicine/articles/10.3389/fmed.2026.1763851/pdf
   - Sex value "X" made the LIS silently return no reference range, so abnormal results went unflagged in the EHR. https://pmc.ncbi.nlm.nih.gov/articles/PMC11655151 and doi 10.1055/s-0044-1791488
   - Pennsylvania Patient Safety Advisory: 775 health-IT-related lab events (2016-17), with no breakdown by unit. https://patientsafety.pa.gov/ADVISORIES/Pages/201810_HealthITandLaboratory.aspx
8. Reference-interval harmonisation (lab-medicine side, about variation between labs, not software errors):
   - EFLM harmonisation survey covering units, RIs and nomenclature (CCLM 2024): https://www.degruyterbrill.com/document/doi/10.1515/cclm-2024-0308/pdf
   - Ferritin RI inconsistency across 52 labs: https://research.utwente.nl/en/publications/inconsistency-in-ferritin-reference-intervals-across-laboratories/
   - Big-data indirect RIs: https://www.ncbi.nlm.nih.gov/pmc/articles/PMC10197285/
9. Software or calculator accuracy:
   - Bierbrier et al., JMIR 2014: 14 medical calculator apps, 17 errors in 1,240 tests, 47% of them clinically significant. It did not specifically test unit conversion. https://www.jmir.org/2014/2/e32
   - LLM medical-calculation error taxonomy that includes wrong conversion factor or direction: https://arxiv.org/pdf/2509.16584
10. FHIR examples: I found no peer-reviewed study of the quality of FHIR example or test data with respect to units or LOINC.
    - HL7 publishes per-release QA reports: https://hl7.org/fhir/R4B/qa.html
    - Grahame Grieve (2014) noted wrong LOINC codes and unit mismatches in the examples: https://healthintersections.com.au/2014/02/17/terminology-derived-invariants-in-fhir.html

B. Terminology and code QA already happening (main crowding risk)
1. CIEL/OCL launched a QA programme in 2026:
   - "CIEL QA checks foundation" (https://github.com/OpenConceptLab/ocl_issues/issues/2401), a bulk deterministic validation of CIEL HEAD (https://github.com/OpenConceptLab/ocl_issues/issues/2414), and an AI concept QA check (https://github.com/OpenConceptLab/ocl_issues/issues/2331).
   - Its rule FR-21 checks UCUM validity of units and whether the unit in the name matches `properties.units`.
   - None of its listed rules checks numeric range plausibility (hi/low absolute, critical, normal), LOINC-property vs unit consistency, or 10x/1000x slips. Range fields only got editor support in Sept 2026 (https://github.com/OpenConceptLab/ocl_issues/issues/2738).
   - So syntax-level unit checks of CIEL are crowded, but semantic and range checks are open.
2. OMOP Vocabulary: a validation of all 1,128 UCUM concepts with the NLM tool found 120 standard concepts that fail UCUM syntax (2025, still open). https://github.com/OHDSI/Vocabulary-v5.0/issues/1129. UCUM syntax in OMOP is covered.
3. OHDSI DataQualityDashboard concept-level plausible value and unit thresholds:
   - Known wrong ranges were fixed one by one: https://github.com/OHDSI/DataQualityDashboard/issues/66 , /issues/238 (calcium in mmol/L), /issues/307 (Hb g/dL).
   - Missing-unit reports keep coming: /issues/471, /issues/570, /issues/698 (2026-09, /uL missing for absolute neutrophil count).
   - The release notes admit that thresholds were "occasionally set to illogical levels": https://cran.r-project.org/web/packages/DataQualityDashboard/news/news.html
   - No systematic audit of OMOP_CDMv5.4_Concept_Level.csv against UCUM or molecular-weight conversions was found. This is a good target, partly worked over.
4. MIMIC: piecemeal issues only.
   - Wrong LOINC codes in d_labitems: https://github.com/MIT-LCP/mimic-code/issues/938 and /issues/593
   - Mixed valueuom for one itemid (g/dL vs %): /issues/1922 (2025)
   - Range audit of implausible values (2026-09): /issues/2168
   - The ricu package handles unit conversion: https://eth-mds.github.io/ricu/articles/uom.html
   - No systematic MIMIC unit-normalisation audit was found.
5. Synthea: LOINC vs unit mismatch (lactate 59032-3 coded with mmol/L) was fixed after https://github.com/synthetichealth/synthea/issues/1198. Implausible CABG lab ranges were reported 2026-10 (https://github.com/synthetichealth/synthea/issues/1737, open). Synthea module JSON is a fertile, lightly audited target, but someone is already poking at it.
6. OpenELIS Global 2:
   - A 2026-12-02 issue on reference ranges not applied to multi-part tests: https://github.com/DIGI-UW/OpenELIS-Global-2/issues/5363
   - Agent-benchmark paper found the OpenELIS seed data was hardcoded despite comments claiming WHO/CDC ranges: https://arxiv.org/pdf/2604.06126
7. FHIR tooling: the IG Publisher had no UCUM service, so unit-aware range comparisons failed (fixed 2026-11): https://github.com/HL7/fhir-ig-publisher/issues/1463
8. New small 2026 open-source projects in adjacent space (0 stars, no cross-codebase auditing):
   - caraulani/lifefrom-units, "every analyte factor sourced", created 2026-11-25: https://github.com/caraulani/lifefrom-units
   - OpenMed typed reference-range provenance, which explicitly does no conversion: https://openmed.life/docs/clinical/lab-reference-ranges/
   - Assorted app issues adding cited per-analyte factors, e.g. https://github.com/bloodf/vezuna/issues/39 and https://github.com/aks129/HealthClawGuardrails/issues/54
   - A pydexcom glucose factor precision issue: https://github.com/gagebenne/pydexcom/issues/94
9. Not found:
   - Any published CIEL/OpenMRS dictionary range audit.
   - Any study of Bahmni default-config or SENAITE reference ranges. GitHub search of their issues returned nothing relevant.
   - Any cross-library study of conversion-factor correctness checked against molecular weight.

C. Crowding assessment
- High (avoid as headline): LOINC mapping-error rates in institutional data; OMOP and N3C unit harmonisation methods; UCUM syntax validity in OMOP and CIEL; LLM unit-conversion benchmarks.
- Moderate (lone bug reports exist, so check for duplicates before filing): DQD thresholds, MIMIC units, Synthea ranges, OpenELIS range logic.
- Several 2026 single-instance reports look like outputs from similar audit efforts: DQD #698, mimic #2168, synthea #1737, OpenELIS #5363, ig-publisher #1463. Expect competition and dedupe every finding against open issues.

D. What would be new
1. A cross-ecosystem, artifact-level audit treating ranges and conversion factors as code or data: CIEL hi/low/critical ranges, Bahmni/OpenELIS/SENAITE seed configs, DQD Concept_Level thresholds, Synthea modules, FHIR example Observations, and conversion tables in Python/R/JS/Java/.NET packages and clinical NLP normalisers.
2. Semantic checks against independent ground truth, which no one does systematically. CIEL QA and the OMOP UCUM work check syntax only. The checks:
   - Molecular-weight-derived factors (mg/dL to mmol/L, etc.).
   - Commensurability of UCUM dimensions with the LOINC PROPERTY axis.
   - Range-versus-unit plausibility (10x/1000x slips, low > high, impossible bounds).
   - Male/female swaps.
   - The same analyte's range compared across projects, so outliers show up.
3. A quantified "how often does open infrastructure ship wrong factors or ranges" figure with provenance and a hand-verified error taxonomy. It would sit as the code-side complement to McDonald 2023 (data side) and N3C 2022 (harmonisation side).
4. Propagation analysis: tracing copy-paste lineage of a wrong factor or range across forks and derived configs (e.g. CIEL into Bahmni into deployments). Not found anywhere.