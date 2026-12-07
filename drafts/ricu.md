TITLE: eICU magnesium: mEq/L values are divided by 1.215 instead of multiplied when converting to mg/dL

The `mg` (magnesium) concept targets `mg/dL`. For the `eicu` and `eicu_demo` sources, rows whose unit matches `mEq/L` are converted with:

```
"callback": "convert_unit(binary_op(`/`, 1.215), 'mg/dL', 'mEq/L')"
```

- https://github.com/eth-mds/ricu/blob/c0efac720dbe72caaf63b361b6978a24383835bf/inst/extdata/config/concept-dict.json#L4175 (eicu)
- https://github.com/eth-mds/ricu/blob/c0efac720dbe72caaf63b361b6978a24383835bf/inst/extdata/config/concept-dict.json#L4183 (eicu_demo)
- https://github.com/eth-mds/ricu/blob/c0efac720dbe72caaf63b361b6978a24383835bf/inst/extdata/config/concept-dict.R#L1115 (generator)

The same lines ship in CRAN ricu 0.6.3.

`binary_op(op, y)` is `function(x) op(x, y)` ([R/callback-itm.R#L151](https://github.com/eth-mds/ricu/blob/c0efac720dbe72caaf63b361b6978a24383835bf/R/callback-itm.R#L151)), so matching rows become `value / 1.215` and are relabelled `mg/dL`.

**Expected:** Mg is divalent with M = 24.305 g/mol, so 1 mEq/L = 0.5 mmol/L = 1.215 mg/dL. Converting mEq/L to mg/dL means **multiplying** by 1.215. Dividing does the reverse conversion (mg/dL to mEq/L).

| input | expected (mg/dL) | current output |
|---|---|---|
| 1.6 mEq/L | 1.94 | 1.32 |
| 2.0 mEq/L | 2.43 | 1.65 |

Converted values come out at 1/1.215² ≈ 0.68 of the correct value, about 32% low. That is enough to push normal results into the hypomagnesemia range. The other sources in the same concept already go the right way: AUMC and HiRID use `binary_op(`*`, 2.431)` for mmol/L to mg/dL.

**Suggested fix** (both JSON entries and `concept-dict.R`):

```
"callback": "convert_unit(binary_op(`*`, 1.215), 'mg/dL', 'mEq/L')"
```

**Scope:** only rows labelled `mEq/L` are affected. In the public eICU-CRD demo (v2.0.1) every numeric magnesium row is `mg/dL`, so `eicu_demo` output doesn't change in practice. I haven't been able to check how many full-eICU rows use `mEq/L`.

Found by an independent audit (https://github.com/Frostbyrne/lab-reference-audit); prepared by an AI system (Claude, Anthropic) and hand-verified.