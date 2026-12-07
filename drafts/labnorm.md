TITLE: Unit conversion errors: Total Protein/Globulin g/L (100x), Transferrin g/L & mg/mL (10^4x), Hematocrit L/L (100x), Estradiol pmol/L in mixed units; HbA1c fix not on CRAN

Hi, thanks for labNorm. While cross-checking unit conversions in several open-source lab packages, I found some entries in `data-raw/quantile2feature.csv` that look wrong. They are also in the compiled `UNITS_CONVERSION` in `R/sysdata.rda`, both in CRAN 1.0.1 and at current `main` (e385b95). `ln_normalize()` calls `ln_convert_units()`, so they change the quantiles it returns.

### 1. Total Protein and Total Globulin, `g/L` -> `g/dL` uses `10*x` (should be `0.1*x`)

- Total Protein: [quantile2feature.csv#L50](https://github.com/tanaylab/labNorm/blob/e385b954b52b42122977a47044f187fabb9f351c/data-raw/quantile2feature.csv#L50): `g/L|g/dL|mg/mL` -> `10*x|x|0.1*x`
- Total Globulin: [quantile2feature.csv#L22](https://github.com/tanaylab/labNorm/blob/e385b954b52b42122977a47044f187fabb9f351c/data-raw/quantile2feature.csv#L22): `g/dL|g/L` -> `x|10*x`

1 g/L = 0.1 g/dL. Example: 70 g/L total protein becomes 700 g/dL; it should be 7.0. The same Total Protein row already uses `0.1*x` for `mg/mL` (mg/mL = g/L), and Albumin ([L13](https://github.com/tanaylab/labNorm/blob/e385b954b52b42122977a47044f187fabb9f351c/data-raw/quantile2feature.csv#L13)) uses `0.1*x` for `g/L`.

### 2. Transferrin, `mg/mL` and `g/L` -> `mg/dL` use `0.01*x` (should be `100*x`)

[quantile2feature.csv#L18](https://github.com/tanaylab/labNorm/blob/e385b954b52b42122977a47044f187fabb9f351c/data-raw/quantile2feature.csv#L18): `umol/L|mg/dL|mg/mL|g/L` -> `7.96*x|x|0.01*x|0.01*x`

1 g/L = 1 mg/mL = 100 mg/dL. Example: 2.5 g/L becomes 0.025 mg/dL; it should be 250 mg/dL. That is off by a factor of 10^4. The `umol/L` factor (7.96) is fine.

### 3. Hematocrit, `L/L` and `ratio units` -> `%` use `x` (should be `100*x`)

[quantile2feature.csv#L5](https://github.com/tanaylab/labNorm/blob/e385b954b52b42122977a47044f187fabb9f351c/data-raw/quantile2feature.csv#L5): `|ratio units|L/L|%` -> `x|x|x|x`, default `%`

Example: 0.42 L/L stays 0.42 "%"; it should be 42 %. The default-unit path and `ln_normalize_ukbb` (field 30030 is in %) are not affected.

### 4. Estradiol, default unit `pmol/L` has conversion `1` (constant), which is applied with mixed-unit input

[quantile2feature.csv#L94](https://github.com/tanaylab/labNorm/blob/e385b954b52b42122977a47044f187fabb9f351c/data-raw/quantile2feature.csv#L94): `pmol/L|pg/mL|pg/dL|pg/L|ng/L` -> `1|3.6713*x|...`, so `UNITS_CONVERSION$Estradiol[["pmol/L"]]` is `function(x) 1`.

On its own this would not matter, because the default unit should not be converted. But in [R/convert.R#L46-L50](https://github.com/tanaylab/labNorm/blob/e385b954b52b42122977a47044f187fabb9f351c/R/convert.R#L46-L50) the result of line 47 is discarded:

```r
uniq_units <- unique(units)
uniq_units[uniq_units != lab_info$default_units]   # result not assigned
for (unit in uniq_units) {
```

So when any value is in a non-default unit, the loop also visits `pmol/L`, and every pmol/L estradiol value is replaced by 1. For example, following the code, `ln_convert_units(c(300, 50), c("pmol/L", "pg/mL"), "Estradiol")` should give `300, 183.6` but would give `1, 183.6` (I traced this from the source and the compiled `sysdata.rda`; I did not run it in R). Suggested fix: change the conversion to `x`, and/or change line 47 to `uniq_units <- uniq_units[uniq_units != lab_info$default_units]`. Any other lab with a non-identity default-unit entry would be affected the same way.

### 5. HbA1c `mmol/mol` -> `%`: fixed on GitHub but not released

CRAN 1.0.1 has `10.929 * (x - 2.15)` ([f4ddc40 L61](https://github.com/tanaylab/labNorm/blob/f4ddc40415fe7d3a9a0ed49cabe59e67f26f931b/data-raw/quantile2feature.csv#L61)), so 53 mmol/mol gives 555.7 "%"; it should be 7.0 %. This was fixed in fb26ed32 (NEWS 1.0.2), and `main` correctly has `x / 10.929 + 2.15`. But CRAN still serves 1.0.1 (published 2023-01-15), so anyone who runs `install.packages("labNorm")` gets the old formula. A CRAN release (1.0.4) would ship this fix along with any of the fixes above.

### Expected values summary

| Lab | Unit | Current | Expected |
|---|---|---|---|
| Total Protein | g/L | `10*x` | `0.1*x` |
| Total Globulin | g/L | `10*x` | `0.1*x` |
| Transferrin | mg/mL, g/L | `0.01*x` | `100*x` |
| Hematocrit | L/L, ratio units | `x` | `100*x` |
| Estradiol | pmol/L (default) | `1` | `x` |
| HbA1c (CRAN only) | mmol/mol | `10.929 * (x - 2.15)` | `x / 10.929 + 2.15` |

Found by an independent audit (https://github.com/Frostbyrne/lab-reference-audit); prepared by an AI system (Claude, Anthropic) and hand-verified.