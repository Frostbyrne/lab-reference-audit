"""Extractors for packages that ship their factors / bounds as data tables (CSV/TSV/JSON).

  N3C                     National-Clinical-Cohort-Collaborative/Data-Ingestion-and-Harmonization
                          (unit_harmonization_conversion.csv + cannonical_unit_of_measure.csv)
  N3C-UH-DQD              jhajagos/ConvertUnitHarmonization2DQD (N3C harmonisation bounds as OHDSI DQD thresholds)
  loinc_unit_harmonization PrecisionHealthIntelligence/loinc_unit_harmonization knowledge_assets
  mimic3-benchmarks       YerevaNN/mimic3-benchmarks resources/variable_ranges.csv
  MIMIC_Extract           MLforHealth/MIMIC_Extract resources/variable_ranges.csv
  HIRID-ICU-Benchmark     ratschlab/HIRID-ICU-Benchmark preprocessing/resources/varref.tsv
  labunits                PyPI labunits 0.5.1 wheel, labunits/data/analytes.json
"""
import csv
import io
import json
import re
import zipfile

from common import fetch, fmt, gh_blob, gh_raw, num, row, sha256, write

N3C = ("National-Clinical-Cohort-Collaborative/Data-Ingestion-and-Harmonization",
       "f57bf2ca5b9dad32d3e7984cfa2b9572740da4c5")
N3C_DIR = "pipeline_logic/v2/unit-harmonization-and-inference/UHI-tool-for-sites/pipeline-input"


def read_csv(path, encoding="utf-8-sig", delimiter=","):
    with open(path, newline="", encoding=encoding) as f:
        return list(csv.DictReader(f, delimiter=delimiter))


def n3c():
    repo, sha = N3C
    rows = []
    p = f"{N3C_DIR}/unit_harmonization_conversion.csv"
    for i, r in enumerate(read_csv(fetch(gh_raw(repo, sha, p), "n3c_conv.csv"))):
        f = (r["conversion_formula"] or "").strip()
        fac, notes = "", []
        m = re.fullmatch(r"x\s*\*\s*([0-9.eE+-]+)", f)
        if f == "x":
            fac = "1"
        elif m:
            fac = m.group(1)
        elif f in ("", "None"):
            notes.append("conversion_formula is None (unit not convertible / dropped)")
        else:
            notes.append(f"non-multiplicative formula: {f}")
        notes.append(f'measurement_concept_name="{r["measurement_concept_name"]}"')
        rows.append(row(source="N3C unit harmonization (Data-Ingestion-and-Harmonization@f57bf2c)",
                        artifact=gh_blob(repo, sha, p, i + 2), item_id=r["codeset_id"],
                        name=r["measured_variable"], kind="factor", unit=r["harmonized_unit"],
                        factor_from=r["unit"], factor_to=r["harmonized_unit"], factor=fac,
                        raw=f'{r["unit"]} -> {r["harmonized_unit"]}: {f}', note="; ".join(notes)))
    p = f"{N3C_DIR}/cannonical_unit_of_measure.csv"
    for i, r in enumerate(read_csv(fetch(gh_raw(repo, sha, p), "n3c_canon.csv"))):
        rows.append(row(source="N3C unit harmonization (Data-Ingestion-and-Harmonization@f57bf2c)",
                        artifact=gh_blob(repo, sha, p, i + 2), item_id=r["codeset_id"], name=r["measured_variable"],
                        kind="plausible", unit=r["omop_unit_concept_name"], low=num(r["min_acceptable_value"]),
                        high=num(r["max_acceptable_value"]),
                        raw=f'min_acceptable_value={r["min_acceptable_value"]} max_acceptable_value={r["max_acceptable_value"]}',
                        note=f'canonical unit concept {r["omop_unit_concept_id"]}; values outside acceptable range are rejected by the N3C UHI pipeline'))
    write("N3C-unit-harmonization", rows)


def n3c_dqd():
    repo, sha = "jhajagos/ConvertUnitHarmonization2DQD", "542c5a4ff8d768679ed13c7ac2f831f36dea6b7c"
    p = "unit_harmonization_dqd_measurement_thresholds.csv"
    rows = []
    for i, r in enumerate(read_csv(fetch(gh_raw(repo, sha, p), "n3c_dqd.csv"))):
        lo, hi = num(r["plausibleValueLow"]), num(r["plausibleValueHigh"])
        if lo == "" and hi == "":
            continue
        uid = r["unitConceptId"].replace(".0", "")
        rows.append(row(source="ConvertUnitHarmonization2DQD@542c5a4 (N3C-derived DQD thresholds)",
                        artifact=gh_blob(repo, sha, p, i + 2), item_id=f'{r["conceptId"]}/unit{uid}',
                        name=r["conceptName"], kind="plausible", unit=r["unitConceptName"], low=lo, high=hi,
                        raw=f'plausibleValueLow={r["plausibleValueLow"]} plausibleValueHigh={r["plausibleValueHigh"]}',
                        note=f'OMOP {r["cdmTableName"]}.{r["cdmFieldName"]}; unitConceptId={uid}; '
                             f'lowNotes="{r["plausibleValueLowNotes"]}" highNotes="{r["plausibleValueHighNotes"]}"'))
    write("N3C-UH-DQD-thresholds", rows)


def phi():
    repo, sha = "PrecisionHealthIntelligence/loinc_unit_harmonization", "18fbf77e82f6cf53c41ea3c54beba919c28fd76c"
    rows = []
    src = "loinc_unit_harmonization@18fbf77"
    p = "knowledge_assets/unit_multiplier_map.csv"
    for i, r in enumerate(read_csv(fetch(gh_raw(repo, sha, p), "phi_umm.csv"))):
        sc = r["scalar_constant"]
        notes = [f'multiplier_type={r["multiplier_type"]}', f'unit codes {r["incorrect_unit_code"]} -> {r["correct_unit_code"]}']
        if sc and float(sc) != 0:
            notes.append(f"scalar_constant={sc} (additive; order of operations relative to multiplier not specified in data_dictionary.csv)")
        rows.append(row(source=src, artifact=gh_blob(repo, sha, p, i + 2), item_id=f'{r["incorrect_unit_code"]}->{r["correct_unit_code"]}',
                        name="(unit-level, analyte-agnostic)", kind="factor", unit=r["correct_unit_name"],
                        factor_from=r["incorrect_unit_name"], factor_to=r["correct_unit_name"], factor=r["multiplier"],
                        raw=",".join(r.values()), note="; ".join(notes)))
    p = "knowledge_assets/lab_reasonable_ranges.csv"
    for i, r in enumerate(read_csv(fetch(gh_raw(repo, sha, p), "phi_lrr.csv"))):
        rows.append(row(source=src, artifact=gh_blob(repo, sha, p, i + 2), item_id=r["loinc_code"], name=r["loinc_name"],
                        loinc=r["loinc_code"], kind="plausible", unit=r["unit_name"], low=num(r["min_reasonable"]),
                        high=num(r["max_reasonable"]), raw=",".join(r.values()),
                        note=f'"reasonable range" (mean +/- 5 SD per data_dictionary.csv); unit_code(SNOMED)={r["unit_code"]}; mean={r["mean"]}; median={r["median"]}'))
    write("loinc_unit_harmonization", rows)


def mimic_ranges(pkg, repo, sha, p):
    rows = []
    for i, r in enumerate(read_csv(fetch(gh_raw(repo, sha, p), pkg + "_variable_ranges.csv"))):
        name = r["LEVEL2"] + (f' / {r["LEVEL1"]}' if r["LEVEL1"] else "")
        base = dict(source=f"{pkg}@{sha[:7]}", artifact=gh_blob(repo, sha, p, i + 2), item_id=r["LEVEL2"], name=name, kind="plausible")
        if num(r["OUTLIER LOW"]) == "" and num(r["OUTLIER HIGH"]) == "":
            continue
        raw = ",".join(r.values())
        rows.append(row(**base, low=num(r["OUTLIER LOW"]), high=num(r["OUTLIER HIGH"]), raw=raw,
                        note="OUTLIER LOW/HIGH: values outside are set to NaN; unit not stated in file (MIMIC-III native units implied); "
                             f'IMPUTE (normal value)={r["IMPUTE"]}'))
        rows.append(row(**base, low=num(r["VALID LOW"]), high=num(r["VALID HIGH"]), raw=raw,
                        note="VALID LOW/HIGH: values clipped to this interval; unit not stated in file (MIMIC-III native units implied)"))
    write(pkg, rows)


def hirid():
    repo, sha = "ratschlab/HIRID-ICU-Benchmark", "bee770094bf8389920bc09823895b87e09a563dd"
    p = "preprocessing/resources/varref.tsv"
    rows = []
    for i, r in enumerate(read_csv(fetch(gh_raw(repo, sha, p), "hirid_varref.tsv"), encoding="latin-1", delimiter="\t")):
        if r["type"] not in ("lab", "monitored", "observed"):
            continue
        lo, hi = num(r["lowerbound"]), num(r["upperbound"])
        if lo == "" and hi == "":
            continue
        rows.append(row(source=f"HIRID-ICU-Benchmark@{sha[:7]}", artifact=gh_blob(repo, sha, p, i + 2),
                        item_id=r["variableid"].replace(".0", ""), name=f'{r["variablename"]} ({r["metavariablename"]})',
                        kind="plausible", unit=r["variableunit"] or r["metavariableunit"], low=lo, high=hi,
                        raw="\t".join([r["variableid"], r["variablename"], r["lowerbound"], r["upperbound"], r["normalvalue"], r["variableunit"]]),
                        note=f'type={r["type"]}; metavariableunit={r["metavariableunit"]}; normalvalue={r["normalvalue"]}; '
                             f'unitconversionfactor={r["unitconversionfactor"]}; file is latin-1 (unit glyphs may be mangled)'))
    write("HIRID-ICU-Benchmark", rows)


def labunits():
    url = ("https://files.pythonhosted.org/packages/27/66/1dfca26245c0dd26a9658d6898e179d994b7057953c74889bc78f5a10930/"
           "labunits-0.5.1-py3-none-any.whl")
    whl = fetch(url, "labunits-0.5.1-py3-none-any.whl")
    h = sha256(whl)
    assert h.startswith("e83f33578e363484"), h
    with zipfile.ZipFile(whl) as z:
        text = z.read("labunits/data/analytes.json").decode("utf-8")
    d = json.loads(text)
    lines = text.splitlines()
    rows = []
    for key, v in d.items():
        ln = next((i for i, l in enumerate(lines, 1) if l.strip().startswith(f'"{key}"')), None)
        rows.append(row(source="labunits 0.5.1 (PyPI)", artifact=f"{url} (sha256 {h[:16]}) labunits/data/analytes.json line {ln}",
                        item_id=key, name=v["name"], loinc=key, kind="factor", unit=v["si_units"],
                        factor_from=v["traditional_units"], factor_to=v["si_units"], factor=fmt(v["conversion_factor"]) if not isinstance(v["conversion_factor"], str) else v["conversion_factor"],
                        raw=json.dumps(v, ensure_ascii=False),
                        note=f'si_value = traditional_value * factor (converters.py); loinc column = key LOINC (traditional-unit term); SI-unit LOINC {v["si_loinc_num"]}; specimen={"/".join(v["specimen"])}'))
    write("labunits", rows)


def main():
    n3c()
    n3c_dqd()
    phi()
    mimic_ranges("mimic3-benchmarks", "YerevaNN/mimic3-benchmarks", "ea0314c7cbd369f62e2237ace6f683740f867e3a",
                 "mimic3benchmark/resources/variable_ranges.csv")
    mimic_ranges("MIMIC_Extract", "MLforHealth/MIMIC_Extract", "d8d2dea551283bea449b8495bfc1b5a41b90d837",
                 "resources/variable_ranges.csv")
    hirid()
    labunits()


if __name__ == "__main__":
    main()
