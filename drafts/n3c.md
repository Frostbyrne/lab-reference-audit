TITLE: D-dimer FEU: DDU->FEU factor 1.74 applied to values already in FEU (unit_harmonization_conversion.csv L232, L242)

Two rows for the **D-Dimer, mg/L FEU** variable (codeset 475972797) convert values that are already in FEU with the DDU->FEU factor 1.74. Values from these rows come out 1.74x too high.

Pinned to `f57bf2c`, which is the current `master`:

| Row | Concept | Source unit | Formula | Expected |
|---|---|---|---|---|
| [unit_harmonization_conversion.csv L232](https://github.com/National-Clinical-Cohort-Collaborative/Data-Ingestion-and-Harmonization/blob/f57bf2ca5b9dad32d3e7984cfa2b9572740da4c5/pipeline_logic/v2/unit-harmonization-and-inference/UHI-tool-for-sites/pipeline-input/unit_harmonization_conversion.csv#L232) ([conversionsDictionary.py L400](https://github.com/National-Clinical-Cohort-Collaborative/Data-Ingestion-and-Harmonization/blob/f57bf2ca5b9dad32d3e7984cfa2b9572740da4c5/pipeline_logic/v2/unit-harmonization-and-inference/UHI-tool-for-sites/pipeline-input/code-to-update-input/conversionsLib/unitConversions/conversionsDictionary.py#L400)) | Fibrin D-dimer **FEU** [Mass/volume] in Platelet poor plasma by Immunoassay | milligram of fibrinogen equivalent unit per liter | `x*1.74` | `x` |
| [unit_harmonization_conversion.csv L242](https://github.com/National-Clinical-Cohort-Collaborative/Data-Ingestion-and-Harmonization/blob/f57bf2ca5b9dad32d3e7984cfa2b9572740da4c5/pipeline_logic/v2/unit-harmonization-and-inference/UHI-tool-for-sites/pipeline-input/unit_harmonization_conversion.csv#L242) ([conversionsDictionary.py L293](https://github.com/National-Clinical-Cohort-Collaborative/Data-Ingestion-and-Harmonization/blob/f57bf2ca5b9dad32d3e7984cfa2b9572740da4c5/pipeline_logic/v2/unit-harmonization-and-inference/UHI-tool-for-sites/pipeline-input/code-to-update-input/conversionsLib/unitConversions/conversionsDictionary.py#L293)) | Fibrin D-dimer **FEU** [Mass/volume] in Platelet poor plasma | microgram per liter | `x*0.00174` | `x*0.001` |

Why these look wrong, using the file's own rows:

- **L232:** the source unit is explicitly mg FEU/L and the target is mg/L FEU, so no conversion is needed. The same unit pair is mapped with `x` on the sibling FEU concept ([L239](https://github.com/National-Clinical-Cohort-Collaborative/Data-Ingestion-and-Harmonization/blob/f57bf2ca5b9dad32d3e7984cfa2b9572740da4c5/pipeline_logic/v2/unit-harmonization-and-inference/UHI-tool-for-sites/pipeline-input/unit_harmonization_conversion.csv#L239)) and even on the DDU concept (L254).
- **L242:** 1 ug/L = 1 ng/mL. On the same FEU concept, ng/mL is converted with `x*0.001` ([L235](https://github.com/National-Clinical-Cohort-Collaborative/Data-Ingestion-and-Harmonization/blob/f57bf2ca5b9dad32d3e7984cfa2b9572740da4c5/pipeline_logic/v2/unit-harmonization-and-inference/UHI-tool-for-sites/pipeline-input/unit_harmonization_conversion.csv#L235)). The `x*0.00174` / `x*1.74` factors otherwise appear only on the **DDU** concepts (L247-L255), where they belong.

Effect: an FEU D-dimer of 0.5 mg/L (L232), or 500 ug/L (L242), is harmonized to 0.87 mg/L FEU instead of 0.5. That crosses the commonly used 0.5 mg/L FEU cut-off.

Suggested fix: in `conversionsDictionary.py`, change L400 to `lambda x_col: x_col` and L293 to `lambda x_col: x_col*0.001`, then regenerate `unit_harmonization_conversion.csv`. If either row was a deliberate, data-driven choice (for example, a site sending DDU values under an FEU LOINC), a comment in the dictionary would help. Otherwise it reads as a copy of a DDU row.

Found by an independent audit (https://github.com/Frostbyrne/lab-reference-audit); prepared by an AI system (Claude, Anthropic) and hand-verified.