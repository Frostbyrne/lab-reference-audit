"""Extractors for packages whose factors / thresholds are hard-coded in source code.

Every row's `raw` is the exact source line/fragment found in the pinned file; rows are produced
by regex/AST parsing (no code from the downloaded packages is executed).

  MedCalc-Bench            ncbi-nlp/MedCalc-Bench calculator_implementations (molar masses / valences
                           passed to unit_converter_new.conversion_explanation)
  reprodICU                CUB-CORR/reprodICU src/reprodICU/helpers/helper_conversions.py
  biolearn                 bio-learn/biolearn clinical/registry.py (HEAD, unreleased) + load.py (v0.9.1)
  admiral                  pharmaverse/admiral v1.5.0: compute_kidney.R + CTCAE v4/v5/v6 and DAIDS
                           grading metadata (data-raw/adlb_grading/*.json, SI and US-conventional)
  kidney.epi, nephro, transplantr, clinPK, egfr   CRAN tarballs: creatinine/bilirubin/urea factors
  pydexcom, cgm-remote-monitor, AndroidAPS, oref0  glucose mg/dL <-> mmol/L constants
"""
import ast
import json
import os
import re
import tarfile

from common import fetch, find_line, fmt, gh_blob, gh_raw, row, safe_arith, sha256, write


# ----------------------------------------------------------------------------- MedCalc-Bench
def medcalc():
    repo, sha = "ncbi-nlp/MedCalc-Bench", "20b10f9d66a8c3b0356ae3138533f5ec91666b6a"
    files = ["sofa.py", "creatinine_clearance.py", "anion_gap.py", "homa_ir.py", "sOsm.py", "framingham_risk_score.py",
             "sodium_correction_hyperglycemia.py", "ldl_calculated.py", "psi_score.py", "mdrd_gfr.py",
             "free_water_deficit.py", "meldna.py", "glasgow_bleeding_score.py", "delta_ratio.py",
             "child_pugh_score.py", "curb_65.py", "cardiac_risk_index.py", "calcium_correction.py", "apache_ii.py",
             "albumin_delta_ratio.py", "compute_fena.py", "ckd-epi_2021_creatinine.py", "albumin_corrected_anion.py"]
    call = re.compile(r"conversion_explanation\((?P<args>.*)\)\s*$")
    rows = []
    for fn in files:
        p = f"calculator_implementations/{fn}"
        local = fetch(gh_raw(repo, sha, p), "medcalc_" + fn)
        with open(local, encoding="utf-8") as f:
            for ln, line in enumerate(f, 1):
                m = call.search(line.rstrip())
                if not m or "def " in line:
                    continue
                args = [a.strip() for a in re.split(r",(?![^\[]*\])", m.group("args"))]
                if len(args) < 6:
                    continue
                comp, mw, val, tgt = args[1].strip("'\""), args[2], args[3], args[5].strip("'\" ")
                base = dict(source="MedCalc-Bench@20b10f9", artifact=gh_blob(repo, sha, p, ln),
                            item_id=f"{fn[:-3]}:{comp}", name=comp, kind="factor", raw=line.strip())
                try:
                    mwf = float(mw)
                except ValueError:
                    rows.append(row(**base, factor_to=tgt,
                                    note=f"molar_mass argument is {mw!r} (not numeric); compound argument is {args[1]!r}"
                                         " - positional arguments (compound, molar_mass) appear swapped; mass<->mole conversion would fail"
                                    if re.fullmatch(r"[0-9.]+", args[1]) else f"no molar mass given (molar_mass={mw}); only same-dimension conversions possible"))
                    continue
                vf = None if val == "None" else float(val)
                derived = []
                if tgt == "mg/dL":
                    derived = [("mmol/L", mwf / 10), ("umol/L", mwf / 10000)]
                elif tgt == "g/dL":
                    derived = [("mmol/L", mwf / 10000), ("umol/L", mwf / 1e7)]
                elif tgt == "mEq/L" and vf:
                    derived = [("mmol/L", vf), ("mg/dL", 10 * vf / mwf)]
                elif tgt == "mmol/L":
                    derived = [("mg/dL", 10 / mwf)] + ([("mEq/L", 1 / vf)] if vf else [])
                for frm, fac in derived:
                    rows.append(row(**base, unit=tgt, factor_from=frm, factor_to=tgt, factor=fmt(fac),
                                    note=f"factor derived by extractor from molar_mass={mw} g/mol, valence={val} as used by "
                                         "unit_converter_new.conversion_explanation (input unit chosen at runtime)"))
    write("MedCalc-Bench", rows)


# ----------------------------------------------------------------------------- reprodICU
UNIT_TOKENS = {"mg_dL": "mg/dL", "umol_L": "umol/L", "mmol_L": "mmol/L", "nmol_L": "nmol/L", "pmol_L": "pmol/L",
               "ug_dL": "ug/dL", "ng_mL": "ng/mL", "ng_dL": "ng/dL", "pg_mL": "pg/mL", "U_L": "U/L", "g_dL": "g/dL",
               "g_L": "g/L", "mg_L": "mg/L", "ng_L": "ng/L", "ug_L": "ug/L", "mEq_L": "mEq/L"}


def split_units(s):
    for tok in sorted(UNIT_TOKENS, key=len, reverse=True):
        if s.endswith("_" + tok) or s == tok:
            return s[: -len(tok)].rstrip("_"), UNIT_TOKENS[tok]
    return s, ""


def reprodicu():
    repo, sha = "CUB-CORR/reprodICU", "1dfb0c2bf5ce020ecb3d9f863ff82530c583e974"
    p = "src/reprodICU/helpers/helper_conversions.py"
    local = fetch(gh_raw(repo, sha, p), "reprodicu_helper_conversions.py")
    lines = open(local, encoding="utf-8").read().splitlines()
    rows = []
    for i, l in enumerate(lines):
        m = re.match(r"\s*def convert_(\w+)\(", l)
        if not m:
            continue
        fname = m.group(1)
        body = []
        for j in range(i + 1, min(i + 60, len(lines))):
            if re.match(r"\s*def ", lines[j]):
                break
            body.append((j + 1, lines[j]))
        fac_line = next(((n, t) for n, t in body if re.search(r"\bfactor\s*=\s*[^,)]+", t) and "factor: float" not in t), None)
        doc = next((t.strip().strip('"') for n, t in body if '"""' in t), "")
        if fname == "temperature_F_to_C":
            n, t = next((n, t) for n, t in body if "- 32" in t)
            rows.append(row(source="reprodICU@1dfb0c2", artifact=gh_blob(repo, sha, p, n), item_id=fname, name="temperature",
                            kind="factor", unit="Cel", factor_from="[degF]", factor_to="Cel", raw=t.strip(),
                            note="formula: (x - 32) * 5 / 9"))
            continue
        if fname == "FEU_to_DDU":
            n, t = next((n, t) for n, t in body if "/ 2" in t)
            rows.append(row(source="reprodICU@1dfb0c2", artifact=gh_blob(repo, sha, p, n), item_id=fname, name="D-dimer",
                            kind="factor", factor_from="FEU", factor_to="DDU", factor="0.5", raw=t.strip(),
                            note="D-dimer FEU -> DDU by dividing by 2 (label FEU replaced by DDU)"))
            continue
        if not fac_line:
            continue
        n, t = fac_line
        expr = re.search(r"\bfactor\s*=\s*([^,)]+(?:\)[^,)]*)?)", t).group(1).strip()
        try:
            fac = fmt(safe_arith(expr))
        except Exception:
            fac = ""
        if "_to_" not in fname:
            continue
        left, right = fname.split("_to_", 1)
        analyte, frm = split_units(left)
        _, to = split_units(right)
        if fname.startswith("T4_"):
            analyte, frm, to = "T4", "ug/dL (or ng/dL)", "nmol/L (or pmol/L)"
        if fname == "urea_nitrogen_from_urea":
            analyte, frm, to = "urea nitrogen", "urea (mass)", "urea nitrogen (mass)"
        notes = [f"docstring: {doc}"] if doc else []
        if fname.startswith("CKMB"):
            notes.append("mass concentration (ng/mL) relabelled as catalytic activity (U/L) with factor 1 - incommensurable units")
        if fname == "mEq_L_to_mmol_L":
            notes.append("factor = 1/ions (charge) supplied by caller")
        rows.append(row(source="reprodICU@1dfb0c2", artifact=gh_blob(repo, sha, p, n), item_id=fname,
                        name=analyte or "(generic)", kind="factor", unit=to, factor_from=frm, factor_to=to, factor=fac,
                        raw=t.strip(), note="; ".join(notes)))
    write("reprodICU", rows)


# ----------------------------------------------------------------------------- biolearn
def biolearn():
    repo = "bio-learn/biolearn"
    head, rel = "0d714f5a0c0ad5743b6315f3edab1f86112d394f", "2bc00d55bac6eac2f95600e4d118103942a98277"
    p = "biolearn/clinical/registry.py"
    local = fetch(gh_raw(repo, head, p), "biolearn_registry.py")
    src = open(local, encoding="utf-8").read()
    tree = ast.parse(src)
    rows = []
    reg = next(n for n in tree.body if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") == "_REGISTRY")
    S = "biolearn GitHub HEAD@0d714f5 (clinical registry, not in PyPI 0.9.1)"
    for k, v in zip(reg.value.keys, reg.value.values):
        key = k.value
        ent = {kk.value: vv for kk, vv in zip(v.keys, v.values)}
        unit = ent["unit"].value
        desc = ent["description"].value if "description" in ent else ""
        rng = ent.get("range")
        if rng is not None:
            lo, hi = [e.value for e in rng.elts]
            rows.append(row(source=S, artifact=gh_blob(repo, head, p, rng.lineno), item_id=key, name=desc, kind="plausible",
                            unit=unit, low=lo, high=hi, raw=ast.get_source_segment(src, rng),
                            note="registry 'range' (validate_ranges warns on values outside)"))
        conv = ent.get("conversions")
        for ck, cv in zip(conv.keys, conv.values):
            seg = ast.get_source_segment(src, cv)
            body = seg.split(":", 1)[1].strip()
            fac = ""
            m = re.fullmatch(r"x\s*\*\s*([0-9.]+)", body)
            m2 = re.fullmatch(r"x\s*/\s*([0-9.]+)", body)
            note = "converts registry source unit -> canonical unit (convert.py)"
            if m:
                fac = m.group(1)
            elif m2:
                fac = fmt(1 / float(m2.group(1)))
                note += f"; computed as 1/{m2.group(1)}"
            if key == "c_reactive_protein" and ck.value == "nmol/L":
                note += "; implies CRP molar mass ~105 kDa (x/95.24 nmol/L->mg/dL)"
            rows.append(row(source=S, artifact=gh_blob(repo, head, p, cv.lineno), item_id=key, name=desc, kind="factor",
                            unit=unit, factor_from=ck.value, factor_to=unit, factor=fac, raw=f'"{ck.value}": {seg}', note=note))
    p2 = "biolearn/load.py"
    local2 = fetch(gh_raw(repo, rel, p2), "biolearn_load_v091.py")
    ln, t = find_line(local2, "MG_PER_DL_TO_MMOL_PER_L =")
    rows.append(row(source="biolearn 0.9.1 (PyPI, tag v0.9.1)", artifact=gh_blob(repo, rel, p2, ln), item_id="MG_PER_DL_TO_MMOL_PER_L",
                    name="glucose (Framingham loader)", kind="factor", unit="mmol/L", factor_from="mg/dL", factor_to="mmol/L",
                    factor=t.split("=")[1].strip(), raw=t.strip(), note="applied to FHS glucose in load_fhs"))
    write("biolearn", rows)


# ----------------------------------------------------------------------------- admiral
def admiral():
    repo, sha = "pharmaverse/admiral", "3d82115b59ffc8ed1b1e15a39f0a96021ec85f4a"
    S = "admiral 1.5.0 (CRAN; git tag v1.5.0)"
    rows = []
    p = "R/compute_kidney.R"
    local = fetch(gh_raw(repo, sha, p), "admiral_compute_kidney.R")
    ln, t = find_line(local, "creat / 88.42")
    rows.append(row(source=S, artifact=gh_blob(repo, sha, p, ln), item_id="compute_egfr", name="creatinine", kind="factor",
                    unit="mg/dL", factor_from="umol/L", factor_to="mg/dL", factor=fmt(1 / 88.42), raw=t.strip(),
                    note="computed as 1/88.42; used when creatu is 'SI'/'umol/L'"))
    for fn in ["ncictcaev4", "ncictcaev4_uscv", "ncictcaev5", "ncictcaev5_uscv", "ncictcaev6", "ncictcaev6_uscv",
               "DAIDS", "DAIDS_uscv"]:
        p = f"data-raw/adlb_grading/{fn}.json"
        local = fetch(gh_raw(repo, sha, p), f"admiral_{fn}.json")
        text = open(local, encoding="utf-8").read()
        lines = text.splitlines()
        data = json.loads(text)
        cursor = 0
        for ent in data:
            term = ent.get("TERM", "")
            # locate this entry's TERM line for a line anchor
            for i in range(cursor, len(lines)):
                if f'"TERM": {json.dumps(term, ensure_ascii=False)}' in lines[i] or f'"TERM": {json.dumps(term)}' in lines[i]:
                    cursor = i + 1
                    break
            for g in ("1", "2", "3", "4"):
                code = ent.get(f"GRADE_{g}_CODE") or ""
                for clause in re.findall(r"\s*(.*?~\s*(?:\"[^\"]*\"|NA_character_))\s*(?:,|$)", code):
                    if any(v in clause for v in ("ANRLO", "ANRHI", "BASE")):
                        continue
                    gm = re.search(r'~\s*"(\d)"', clause)
                    cmps = re.findall(r"signif\(AVAL,\s*signif_dig\)\s*(<=|>=|<|>)\s*([0-9.]+)(?![0-9.]*\s*\*)", clause)
                    if not gm or not cmps:
                        continue
                    grade = gm.group(1)
                    lo = next((v for o, v in cmps if o in (">", ">=")), "")
                    hi = next((v for o, v in cmps if o in ("<", "<=")), "")
                    cond = " & ".join(f"AVAL {o} {v}" for o, v in cmps)
                    extra = re.sub(r"signif\(AVAL,\s*signif_dig\)\s*(<=|>=|<|>)\s*[0-9.]+", "", clause.split("~")[0]).strip(" &|,")
                    notes = [f"toxicity grade {grade} threshold (not a reference/critical range): grade {grade} if {cond}",
                             f'GRADE_{g} text: "{ent.get(f"GRADE_{g}", "")}"', f'DIRECTION={ent.get("DIRECTION","")}']
                    if extra:
                        notes.append(f"additional condition: {extra}")
                    for k in ("FILTER", "SUBGROUP"):
                        if ent.get(k):
                            notes.append(f"{k}={ent[k]}")
                    notes.append("US-conventional-unit table" if fn.endswith("_uscv") else "SI-unit table")
                    rows.append(row(source=S, artifact=gh_blob(repo, sha, p, cursor), item_id=f"{fn}:{term}:G{g}", name=term,
                                    kind="critical", unit=ent.get("UNIT_CHECK", ""), low=lo, high=hi,
                                    raw=" ".join(clause.split()), note="; ".join(notes)))
    write("admiral", rows)


# ----------------------------------------------------------------------------- CRAN kidney packages
KIDNEY = {"kidney.epi": "1.4.0", "nephro": "1.5", "transplantr": "0.2.0", "clinPK": "0.13.0", "egfr": "2.0.0"}
FACTORS = [  # (regex on the constant, analyte, unit_A, unit_B): "* c" = A->B, "/ c" = B->A
    (r"88\.42?", "creatinine", "mg/dL", "umol/L"),
    (r"17\.1", "bilirubin", "mg/dL", "umol/L"),
    (r"0\.3571?", "BUN / urea", "mg/dL (BUN)", "mmol/L (urea)"),
    (r"2\.14", "urea vs BUN", "mg/dL (BUN)", "mg/dL (urea)"),
]


def kidney():
    for pkg, ver in KIDNEY.items():
        url = f"https://cran.r-project.org/src/contrib/{pkg}_{ver}.tar.gz"
        try:
            tgz = fetch(url, f"{pkg}_{ver}.tar.gz")
        except Exception:
            url = f"https://cran.r-project.org/src/contrib/Archive/{pkg}/{pkg}_{ver}.tar.gz"
            tgz = fetch(url, f"{pkg}_{ver}.tar.gz")
        h = sha256(tgz)
        rows = []
        with tarfile.open(tgz) as t:
            for mem in sorted(t.getmembers(), key=lambda m: m.name):
                if not (mem.isfile() and re.fullmatch(rf"{re.escape(pkg)}/R/[^/]+\.R", mem.name)):
                    continue
                for ln, line in enumerate(t.extractfile(mem).read().decode("utf-8", "replace").splitlines(), 1):
                    code = line.split("#")[0]
                    for rx, analyte, a, b in FACTORS:
                        for m in re.finditer(rf"([*/])\s*\(?\s*({rx})\b(?!\d)", code):
                            op, c = m.group(1), m.group(2)
                            frm, to, fac = (a, b, c) if op == "*" else (b, a, fmt(1 / float(c)))
                            rows.append(row(source=f"{pkg} {ver} (CRAN)", artifact=f"{url} (sha256 {h[:16]}) {mem.name}#L{ln}",
                                            item_id=f"{os.path.basename(mem.name)}:{ln}", name=analyte, kind="factor",
                                            unit=to, factor_from=frm, factor_to=to, factor=fac, raw=line.strip(),
                                            note="from/to inferred by extractor from operator ('* c' = A->B, '/ c' = B->A); "
                                                 "check context (constant may sit inside a formula)" + ("" if op == "*" else f"; computed as 1/{c}")
                                                 + ("; line also applies a 1000x scaling (mmol/L variant) - effective factor differs"
                                                    if re.search(r"1000\s*\*|/\s*1000\b", code) else "")))
        write(pkg, rows)


# ----------------------------------------------------------------------------- CGM / diabetes apps
def cgm():
    specs = [
        ("pydexcom", "gagebenne/pydexcom", "3447aa0809888439ab148df56bf3fed035e79471", "pydexcom/const.py",
         "MMOL_L_CONVERSION_FACTOR", "mg/dL", "mmol/L", lambda t: re.search(r"=\s*([0-9.]+)", t).group(1), ""),
        ("cgm-remote-monitor", "nightscout/cgm-remote-monitor", "c6a0d8ed65637bc90d3090e6e7a0f752041c57fd", "lib/constants.json",
         '"MMOL_TO_MGDL"', "mmol/L", "mg/dL", lambda t: re.search(r":\s*([0-9.]+)", t).group(1), "lib/units.js divides by it for mg/dL->mmol/L"),
        ("AndroidAPS", "nightscout/AndroidAPS", "9c8787bc00cd6c82cdd8bce87135f9073fd05c6f",
         "core/data/src/commonMain/kotlin/app/aaps/core/data/configuration/Constants.kt",
         "MMOLL_TO_MGDL =", "mmol/L", "mg/dL", lambda t: re.search(r"=\s*([0-9.]+)", t).group(1), "MGDL_TO_MMOLL = 1 / MMOLL_TO_MGDL"),
        ("oref0", "openaps/oref0", "88cf032aa74ff25f69464a7d9cd601ee3940c0b3", "lib/determine-basal/determine-basal.js",
         "value / 18", "mg/dL", "mmol/L", lambda t: fmt(1 / 18), "convert_bg display helper; computed as 1/18"),
    ]
    for pkg, repo, sha, p, needle, frm, to, fx, note in specs:
        local = fetch(gh_raw(repo, sha, p), f"cgm_{pkg}_{os.path.basename(p)}")
        ln, t = find_line(local, needle)
        write(pkg, [row(source=f"{pkg}@{sha[:7]}", artifact=gh_blob(repo, sha, p, ln), item_id=needle.strip('"= '),
                        name="glucose", kind="factor", unit=to, factor_from=frm, factor_to=to, factor=fx(t), raw=t.strip(), note=note)])


def main():
    medcalc()
    reprodicu()
    biolearn()
    admiral()
    kidney()
    cgm()


if __name__ == "__main__":
    main()
