TITLE: unit_multiplier_map.csv: inverted multipliers for ug/g -> mg/g (L111) and IU/mL -> mIU/mL (L181)

Thanks for publishing the unit-harmonization knowledge assets. While cross-checking unit-conversion tables in several open clinical-data projects, I found two rows in `knowledge_assets/unit_multiplier_map.csv` whose multipliers appear to be inverted. Pinned to `18fbf77`.

The file's semantics are target = source × multiplier (rows [L78](https://github.com/PrecisionHealthIntelligence/loinc_unit_harmonization/blob/18fbf77e82f6cf53c41ea3c54beba919c28fd76c/knowledge_assets/unit_multiplier_map.csv#L78), L80 and L101 confirm the direction).

| Row | Source → target | Multiplier | Expected | Why |
|---|---|---|---|---|
| [L111](https://github.com/PrecisionHealthIntelligence/loinc_unit_harmonization/blob/18fbf77e82f6cf53c41ea3c54beba919c28fd76c/knowledge_assets/unit_multiplier_map.csv#L111) | ug/g → mg/g | 1000 | 0.001 | 1 ug/g = 0.001 mg/g |
| [L181](https://github.com/PrecisionHealthIntelligence/loinc_unit_harmonization/blob/18fbf77e82f6cf53c41ea3c54beba919c28fd76c/knowledge_assets/unit_multiplier_map.csv#L181) | IU/mL → mIU/mL | 0.001 | 1000 | 1 IU/mL = 1000 mIU/mL. L178 (IU/mL → U/L, ×1000) is consistent with this, since U/L = mIU/mL |

Either row makes a candidate value 10^6× off. The reasonable-range gating should reject most of these candidates, but then the correct conversion is missing from the map, so valid results in these units are dropped or relabelled instead of converted.

A smaller observation, possibly intentional: [L207](https://github.com/PrecisionHealthIntelligence/loinc_unit_harmonization/blob/18fbf77e82f6cf53c41ea3c54beba919c28fd76c/knowledge_assets/unit_multiplier_map.csv#L207) labels `10*6/L` → `x10(3)/mcL` (×1) as a `synonym`. Dimensionally 10^6/L = 0.001 × 10^3/µL. If the row is meant as a typo relabel (like L206), the `multiplier_type` would be `unit_typo` rather than `synonym`.

Found by an independent audit (https://github.com/Frostbyrne/lab-reference-audit); prepared by an AI system (Claude, Anthropic) and hand-verified.
