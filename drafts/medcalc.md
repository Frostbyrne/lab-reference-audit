TITLE: Unit conversion molar masses: hemoglobin 64500 (4x error for mmol/L) in GBS, triglyceride 861.338 in LDL Calculated

Two molar-mass constants passed to `unit_converter_new.conversion_explanation` look wrong. Both are present at current HEAD (801592132bfd833f049b517a4e013e00a5fc40fa).

### 1. Glasgow-Blatchford: hemoglobin molar mass 64500 (mmol/L inputs come out 4x too high)

https://github.com/nikhilk7153/MedCalc-Bench-Verified/blob/801592132bfd833f049b517a4e013e00a5fc40fa/calculator_implementations/glasgow_bleeding_score.py#L21

```python
hemoglobin_exp, hemoglobin = unit_converter_new.conversion_explanation(input_parameters["hemoglobin"][0], "hemoglobin", 64500, None, input_parameters["hemoglobin"][1], "g/dL")
```

Labs that report hemoglobin in mmol/L (e.g. the Netherlands and Nordic countries) use the monomer (per-haem) basis, M = 16114.5 g/mol, so 1 mmol/L = 1.611 g/dL. 64500 is the tetramer mass, so the conversion comes out 4x too high:

| input | current output | expected |
|---|---|---|
| 8 mmol/L | 51.6 g/dL | 12.9 g/dL |
| 5 mmol/L | 32.25 g/dL (0 GBS Hb points) | 8.06 g/dL (+6 points) |

Impact on the current data: none. All GBS rows in `datasets/test_data.csv` (20) and `train_data.csv` (78) give hemoglobin in g/dL. This only affects new notes or anyone reusing the calculator. Suggested fix: use `16114.5`, or treat Hb mmol/L as a fixed factor of 1.611.

### 2. LDL Calculated: triglyceride molar mass 861.338 (2.7% low)

https://github.com/nikhilk7153/MedCalc-Bench-Verified/blob/801592132bfd833f049b517a4e013e00a5fc40fa/calculator_implementations/ldl_calculated.py#L10

The standard clinical triglyceride conversion is 88.5-88.6 mg/dL per mmol/L (triolein basis, M ~885.4 g/mol). 861.338 gives 86.13 mg/dL per mmol/L, which is 2.7% low. Ten dataset rows use mmol/L triglycerides, and their stored answers reproduce exactly with 861.338. Recomputing with 885.45:

| split / Row Number | stored answer | with 885.45 | change |
|---|---|---|---|
| test 582 | 125.0588 | 124.5325 | -0.42% |
| test 590 | 92.2464 | 90.8676 | -1.50% |
| train 6348 | 100.71 | 100.3149 | -0.39% |
| train 6351 | 80.359 | 79.6217 | -0.92% |
| train 6353 | 49.267 | 48.1672 | -2.23% |
| train 6355 | 303.62 | 302.2699 | -0.44% |
| train 6376 | 88.827 | 88.1428 | -0.77% |
| train 6378 | 79.7446 | 77.8634 | -2.36% |
| train 6383 | 227.2154 | 226.6269 | -0.26% |
| train 6385 | 394.9964 | 394.1044 | -0.23% |

Every corrected value still falls inside the stored Lower/Upper Limits (±5%), so grading is unaffected. The point answers and the explanation text would change slightly.

### Note: Child-Pugh bilirubin (already fixed here)

This repo already uses 584.66 for bilirubin in `child_pugh_score.py`. The legacy `ncbi-nlp/MedCalc-Bench` main branch still has the transposed `548.66` ([child_pugh_score.py#L31](https://github.com/ncbi-nlp/MedCalc-Bench/blob/20b10f9d66a8c3b0356ae3138533f5ec91666b6a/calculator_implementations/child_pugh_score.py#L31)), which makes µmol/L inputs 6.2% low (34.2 µmol/L becomes 1.876 mg/dL instead of 2.0). It might be worth a note in that README for people still using v1.2. None of its dataset rows use µmol/L.

Found by an independent audit (https://github.com/Frostbyrne/lab-reference-audit); prepared by an AI system (Claude, Anthropic) and hand-verified.