TITLE: heart/cardiac_labs: NT-proBNP generated as 1-2 pg/mL, below the module's own normal threshold (<125 pg/mL)

### What happened?

The `NT-proBNP` state in `heart/cardiac_labs.json` produces values between 1 and 2 pg/mL:

https://github.com/synthetichealth/synthea/blob/0857400eacbbecc5a67c7d05740efa227d22db39/src/main/resources/modules/heart/cardiac_labs.json#L342-L366

```json
"NT-proBNP": {
  "type": "Observation",
  "category": "vital-signs",
  "unit": "pg/mL",
  "codes": [{ "system": "LOINC", "code": "71425-3", ... }],
  "range": { "low": 1, "high": 2 },
  "remarks": [
    "A normal level of NT-proBNP, based on Cleveland Clinic's Reference Range is:",
    "Less than 125 pg/mL for patients aged 0-74 years",
    "Less than 450 pg/mL for patients aged 75-99 years",
    "If you have heart failure, ... Higher than 450 pg/mL for patients under age 50",
    "Higher than 900 pg/mL for patients age 50 and older"
  ]
}
```

- The state's own remarks put the normal upper limit at 125 pg/mL. Generated values are 60-125 times lower than that. They are also below the detection limit of common NT-proBNP assays (about 5 pg/mL).
- Other modules use 200-2000 pg/mL for NT-proBNP (`heart/chf_lab_work.json`, `heart/cabg/preoperative.json`, LOINC 33762-6).
- This is not a rare branch. The state sits on the linear chain `PTT -> NT-proBNP -> Terminal`, so every run of `heart/cardiac_labs` records it. That submodule is called from `myocardial_infarction.json` and `heart/avrr/preoperative.json`.
- `1-2` looks like a value meant in ng/mL (1000-2000 pg/mL), with the unit label left as pg/mL. That fits the remarks' heart-failure thresholds.

Minor: the observation's category is `vital-signs`. Other lab observations in this file use `laboratory`.

**Expected:** a range in pg/mL that matches the remarks. Which one depends on the intended population. For example, about 20-125 pg/mL for a non-HF baseline, or several hundred to a few thousand pg/mL if these patients are meant to have elevated values (as in `chf_lab_work.json`).

This is still the case at current master (0857400).

Related: #1737 / #1747 fix copied lab ranges in the same modules (bilirubin 6-15 mg/dL, hs-troponin I 0-0.04 pg/mL). The `cardiac_labs.json` change in #1747 covers bilirubin only, so this NT-proBNP range could be folded into that PR if the authors prefer.

### Environment

- Found by reading the module JSON at commit 0857400eacbbecc5a67c7d05740efa227d22db39. Not OS- or Java-specific.

---
Found by an independent audit (https://github.com/Frostbyrne/lab-reference-audit); prepared by an AI system (Claude, Anthropic) and hand-verified.