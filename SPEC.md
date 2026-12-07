# Common row schema (all extractors write CSV with exactly these columns)

| column | meaning |
|---|---|
| source | project, e.g. `CIEL(Bahmni standard-config)`, `OpenELIS-Global-2`, `DQD v5.4`, `Synthea`, `labNorm` |
| artifact | URL pinned to a commit/tag/version + path inside it (and JSON pointer / line where possible) |
| item_id | the item's own id (concept id, test id, itemid, module/state name) |
| name | display name as written |
| loinc | LOINC code if mapped (else empty) |
| kind | `normal` / `critical` / `absolute` / `plausible` (DQD-style) / `generated` (Synthea) / `factor` (conversion) |
| sex | `M` / `F` / `` (both) |
| age_low, age_high | age bounds if stated (years) |
| unit | unit exactly as written |
| low, high | numeric bounds as written (empty if absent) |
| factor_from, factor_to, factor | for conversions: from-unit, to-unit, multiplier (or formula text in `note`) |
| raw | the raw source line/fragment (short) |
| note | anything else |

Ground truth (`truth/analytes.csv`): analyte, LOINC codes, LOINC property (MCnc/SCnc/CCnc/...), canonical
conventional and SI units, molar mass (g/mol, PubChem CID cited), conventional->SI factor, plausible adult
bounds in each unit (physiologically possible range, NOT a reference interval), typical adult reference
interval (for order-of-magnitude checks only), citations.
