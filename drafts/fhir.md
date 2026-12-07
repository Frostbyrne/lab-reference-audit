TITLE: Core examples: unit/LOINC mismatches in lipid, calcium and hemoglobin Observation examples (HDL/LDL mmol/L on mass LOINCs; 13959-2 ionized Ca used for corrected Ca; f005 Hb range 7.5-10 g/dL)

Several core spec examples pair a LOINC code with units or values that don't match it. All locations are at HL7/fhir commit `235434e4c9c6aff80b746d702362e5f742797765` (current `master`). The same content is on build.fhir.org and in the published R5 (and in R4 where the file exists).

### 1. HDL/LDL cholesterol reported in mmol/L but coded with [Mass/volume] LOINCs

| File | Observation | LOINC (property) | Value / range as published |
|---|---|---|---|
| [bundle-lipids.xml#L158-L181](https://github.com/HL7/fhir/blob/235434e4c9c6aff80b746d702362e5f742797765/source/diagnosticreport/bundle-lipids.xml#L158-L181) | hdlcholesterol | 2085-9 Cholesterol in HDL [Mass/volume] | 1.3 mmol/L, low 1.5 mmol/L |
| [bundle-lipids.xml#L196-L219](https://github.com/HL7/fhir/blob/235434e4c9c6aff80b746d702362e5f742797765/source/diagnosticreport/bundle-lipids.xml#L196-L219) | ldlcholesterol | 13457-7 Cholesterol in LDL [Mass/volume] by calculation | 4.6 mmol/L, high 3.0 mmol/L |
| [diagnosticreport-example-lipid-panel.xml#L145-L178](https://github.com/HL7/fhir/blob/235434e4c9c6aff80b746d702362e5f742797765/source/diagnosticreport/diagnosticreport-example-lipid-panel.xml#L145-L178) | hdlcholesterol | 2085-9 | 1.3 mmol/L, >1.5 mmol/L |
| [diagnosticreport-example-lipid-panel.xml#L197-L230](https://github.com/HL7/fhir/blob/235434e4c9c6aff80b746d702362e5f742797765/source/diagnosticreport/diagnosticreport-example-lipid-panel.xml#L197-L230) | ldlcholesterol | 13457-7 | 4.6 mmol/L, <3.0 mmol/L |
| [diagnosticreport-example-lipid-profile.xml#L289](https://github.com/HL7/fhir/blob/235434e4c9c6aff80b746d702362e5f742797765/source/diagnosticreport/diagnosticreport-example-lipid-profile.xml#L289) | hdl | 2085-9 | 0.9 mmol/L, >1.0 mmol/L |
| [diagnosticreport-example-lipid-profile.xml#L335](https://github.com/HL7/fhir/blob/235434e4c9c6aff80b746d702362e5f742797765/source/diagnosticreport/diagnosticreport-example-lipid-profile.xml#L335) | ldl | 18262-6 Cholesterol in LDL [Mass/volume] by Direct assay | 4.6 mmol/L, <3.0 mmol/L |
| [diagnosticreport-examples-general.xml#L1371](https://github.com/HL7/fhir/blob/235434e4c9c6aff80b746d702362e5f742797765/source/diagnosticreport/diagnosticreport-examples-general.xml#L1371) | o26-3 | 2085-9 | 1.0 mmol/L, 1.0-2.0 mmol/L |

mmol/L is a substance (molar) concentration, but these codes are mass concentrations (mg/dL). The numbers are reasonable SI values (1.3 mmol/L HDL is about 50 mg/dL), so the codes are what's wrong. In the same examples, total cholesterol and triglyceride use the "Mass or Moles/volume" codes (35200-5, 35217-9), so only HDL/LDL are affected.

**Suggested fix:** use the [Moles/volume] codes: 14646-4 (HDL), 39469-2 (LDL by calculation) and 22748-8 (LDL; or the molar direct-assay code). Alternatively, convert the values to mg/dL.

### 2. LOINC 13959-2 "Calcium.ionized ... by calculation" used for a corrected total calcium

In [diagnosticreport-examples-general.xml](https://github.com/HL7/fhir/blob/235434e4c9c6aff80b746d702362e5f742797765/source/diagnosticreport/diagnosticreport-examples-general.xml#L1037), Observations o18-3, o18-4, o18-5, o18-6, o17-7, o17-8, o17-9, o18-15, o18-16, o18-17, o18-18, o17-19, o17-20 and o17-21 (14 occurrences, e.g. L1037, L2257, L3424 ...) and [diagnosticreport-example-ghp.xml#L1942-L1968](https://github.com/HL7/fhir/blob/235434e4c9c6aff80b746d702362e5f742797765/source/diagnosticreport/diagnosticreport-example-ghp.xml#L1942-L1968) all have:

- LOINC 13959-2 *Calcium.ionized [Moles/volume] in Serum or Plasma by calculation*, together with
- SNOMED CT 166708003 *Corrected serum calcium measurement*,
- value 2.39 mmol/L, reference range 2.25-2.65 mmol/L.

The two codings contradict each other. The value and range belong to a total/albumin-corrected calcium; the preceding total calcium (2000-8) is 2.38 mmol/L with the same 2.25-2.65 range. Ionized calcium is normally about 1.1-1.3 mmol/L, so a system keying on the LOINC would see 2.39 mmol/L ionized calcium (markedly high) and a reference range that marks normal ionized values as low.

**Suggested fix:** replace 13959-2 with 29265-6 *Calcium [Moles/volume] corrected for albumin in Serum or Plasma*.

### 3. observation-example-f005-hemoglobin: reference range 7.5-10 g/dL

[observation-example-f005-hemoglobin.xml#L9-L51](https://github.com/HL7/fhir/blob/235434e4c9c6aff80b746d702362e5f742797765/source/observation/observation-example-f005-hemoglobin.xml#L9-L51): LOINC 718-7 *Hemoglobin [Mass/volume] in Blood*, value 7.2 g/dL, interpretation L, reference range 7.5-10 g/dL. The patient (Patient/f001) is an adult male.

The adult Hb reference interval is about 13-17.5 g/dL (130-175 g/L). In g/dL, 7.5-10 is not a reference range, and 7.2 g/dL would be severe anaemia, not a mild "Low". The numbers look like Dutch mmol/L Hb values (1 mmol/L = 1.611 g/dL, so 7.5-10 mmol/L = 12.1-16.1 g/dL), which fits the Dutch source of this example.

**Suggested fix:** either
- keep 718-7 and convert to g/dL (7.2 mmol/L = 11.6 g/dL; range 12.1-16.1 g/dL, or a male range), or
- switch to 59260-0 *Hemoglobin [Moles/volume] in Blood* with unit mmol/L.

Implementers often copy these files as templates and validators use them as test fixtures, so they should be internally consistent.

Found by an independent audit (https://github.com/Frostbyrne/lab-reference-audit); prepared by an AI system (Claude, Anthropic) and hand-verified.