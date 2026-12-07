"""Synthea module JSON -> SPEC rows (kind=generated).

Usage: python3 synthea.py --modules-dir DIR --sha COMMIT --out OUT.csv

Emits one row per Observation (top-level state, or nested inside
DiagnosticReport/MultiObservation `observations`) and per VitalSign state:
  * range {low,high}                       -> low/high
  * distribution UNIFORM {low,high}        -> low/high
  * distribution TRIANGULAR {min,max}      -> low/high (mode in note)
  * distribution GAUSSIAN {mean,sd[,min,max]} -> low=min, high=max if given; mean/sd in note
  * exact {quantity}                       -> low=high=quantity
  * attribute X                            -> one row per SetAttribute state in the same module that
                                              sets X with a range/distribution/value (else unit only)
  * vital_sign X                           -> unit only, note names the vital sign
Observations with value_code (coded results) are skipped.
"""
import argparse, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import write_rows, num

BASE = "https://github.com/synthetichealth/synthea/blob/{sha}/src/main/resources/modules/{rel}"


def esc(k):
    return str(k).replace("~", "~0").replace("/", "~1")


def bounds(spec):
    """spec: dict that has range/distribution/exact/value -> (low, high, note)."""
    if "range" in spec:
        r = spec["range"]
        n = f"decimals={r['decimals']}" if "decimals" in r else ""
        return num(r.get("low")), num(r.get("high")), ("range" + (f" {n}" if n else ""))
    if "distribution" in spec:
        d = spec["distribution"]; k = d.get("kind", ""); p = d.get("parameters", {})
        if k == "UNIFORM":
            return num(p.get("low")), num(p.get("high")), "distribution UNIFORM"
        if k == "TRIANGULAR":
            return num(p.get("min")), num(p.get("max")), f"distribution TRIANGULAR mode={num(p.get('mode'))}"
        if k == "GAUSSIAN":
            return (num(p.get("min")), num(p.get("max")),
                    f"distribution GAUSSIAN mean={num(p.get('mean'))} sd={num(p.get('standardDeviation'))}"
                    + ("" if ("min" in p or "max" in p) else " (unbounded)"))
        if k == "EXACT":
            v = num(p.get("value")); return v, v, "distribution EXACT"
        if k == "EXPONENTIAL":
            return "", "", f"distribution EXPONENTIAL mean={num(p.get('mean'))}"
        return "", "", f"distribution {k} {json.dumps(p)}"
    if "exact" in spec:
        q = spec["exact"].get("quantity")
        if isinstance(q, (int, float)) and not isinstance(q, bool):
            v = num(q); return v, v, "exact"
        return "", "", f"exact non-numeric value {json.dumps(q)}"
    if "value" in spec and isinstance(spec["value"], (int, float)) and not isinstance(spec["value"], bool):
        v = num(spec["value"]); return v, v, "SetAttribute value"
    return None


def loinc_and_name(codes):
    loinc, names, other = "", [], []
    for c in codes or []:
        names.append(c.get("display", ""))
        if (c.get("system") or "").upper() in ("LOINC", "HTTP://LOINC.ORG") and not loinc:
            loinc = str(c.get("code", ""))
        else:
            other.append(f"{c.get('system')}:{c.get('code')}")
    return loinc, " | ".join(n for n in names if n), other


UNIT_HINT = {"mEq/L": "mEq/L", "mmol/L": "mmol/L", "mg/dL": "mg/dL", "mg/g": "mg/g",
             "mmHg": "mmHg", "ml/min/BSA": "ml/min/BSA"}


def biometrics_rows(path, sha):
    """Minimal indentation-path parser for `key: [n, n, ...] # comment` lines of biometrics.yml.
    Only the metabolic/cardiovascular/respiratory sections (lab-like values) are emitted."""
    import re
    art = f"https://github.com/synthetichealth/synthea/blob/{sha}/src/main/resources/biometrics.yml"
    stack, out = [], []
    pat = re.compile(r"^(\s*)([A-Za-z0-9_]+):\s*(.*)$")
    with open(path, encoding="utf-8") as fh:
        for ln, line in enumerate(fh, 1):
            if line.lstrip().startswith("#") or not line.strip():
                continue
            m = pat.match(line.rstrip("\n"))
            if not m:
                continue
            ind, key, rest = len(m.group(1)), m.group(2), m.group(3)
            while stack and stack[-1][0] >= ind:
                stack.pop()
            stack.append((ind, key))
            val, _, comment = rest.partition("#")
            val = val.strip()
            if not (val.startswith("[") and val.endswith("]")):
                continue
            keys = [k for _, k in stack]
            if keys[0] not in ("metabolic", "cardiovascular", "respiratory"):
                continue
            nums = [x.strip() for x in val[1:-1].split(",")]
            comment = comment.strip()
            unit = comment.split()[0] if comment and comment.split()[0] in UNIT_HINT else ""
            fl = [float(x) for x in nums]
            lo, hi = (nums[0], nums[-1]) if len(nums) <= 2 else (nums[fl.index(min(fl))], nums[fl.index(max(fl))])
            sex = {"male": "M", "female": "F"}.get(keys[-1], "")
            note = "biometrics.yml (Java-side generator parameters, not a module state)"
            if len(nums) > 2:
                note += f"; list has {len(nums)} values (low=min, high=max): {val}"
            if comment and not unit:
                note += f"; comment: {comment[:120]}"
            out.append(dict(source="Synthea", artifact=f"{art}#L{ln}", item_id="biometrics.yml::" + ".".join(keys),
                            name=".".join(keys[1:]), kind="generated", sex=sex, unit=unit,
                            low=lo, high=hi, raw=line.strip()[:200], note=note))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--modules-dir", required=True)
    ap.add_argument("--sha", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--biometrics", help="src/main/resources/biometrics.yml (optional)")
    a = ap.parse_args()
    rows = []
    if a.biometrics:
        rows.extend(biometrics_rows(a.biometrics, a.sha))
    files = []
    for root, _, fs in os.walk(a.modules_dir):
        for f in fs:
            if f.endswith(".json"):
                files.append(os.path.join(root, f))
    for path in sorted(files):
        rel = os.path.relpath(path, a.modules_dir).replace(os.sep, "/")
        with open(path, encoding="utf-8") as fh:
            mod = json.load(fh)
        states = mod.get("states", {})
        setattr_by = {}
        for sn, st in states.items():
            if isinstance(st, dict) and st.get("type") == "SetAttribute" and st.get("attribute"):
                setattr_by.setdefault(st["attribute"], []).append((sn, st))
        art = BASE.format(sha=a.sha, rel=rel)

        def emit(obs, ptr, state_name, parent=None):
            loinc, name, other = loinc_and_name(obs.get("codes"))
            unit = obs.get("unit", "")
            base = dict(source="Synthea", artifact=f"{art}#{ptr}",
                        item_id=f"{rel}::{state_name}" + (f"::{parent}" if parent else ""),
                        name=name, loinc=loinc, kind="generated", unit=unit)
            extra = [f"module={mod.get('name','')}"]
            if other:
                extra.append("other codes " + ",".join(other))
            b = bounds(obs)
            if b is not None:
                lo, hi, how = b
                raw = {k: obs[k] for k in ("range", "distribution", "exact") if k in obs}
                rows.append(dict(base, low=lo, high=hi,
                                 raw=json.dumps(dict(raw, unit=unit), separators=(",", ":"))[:300],
                                 note="; ".join([how] + extra)))
                return
            if "attribute" in obs:
                att = obs["attribute"]
                srcs = [(sn, st) for sn, st in setattr_by.get(att, []) if bounds(st) is not None]
                if not srcs:
                    rows.append(dict(base, raw=json.dumps({"attribute": att, "unit": unit}),
                                     note="; ".join([f"value from attribute '{att}' (no numeric SetAttribute in module)"] + extra)))
                for sn, st in srcs:
                    lo, hi, how = bounds(st)
                    raw = {k: st[k] for k in ("range", "distribution", "value") if k in st}
                    rows.append(dict(base, low=lo, high=hi,
                                     raw=json.dumps(dict(raw, attribute=att, unit=unit), separators=(",", ":"))[:300],
                                     note="; ".join([f"{how} via SetAttribute state '{sn}' (#/states/{esc(sn)})"] + extra)))
                return
            if "vital_sign" in obs:
                rows.append(dict(base, raw=json.dumps({"vital_sign": obs["vital_sign"], "unit": unit}),
                                 note="; ".join([f"value from vital sign '{obs['vital_sign']}' (see VitalSign rows)"] + extra)))
                return
            # value_code / attachment / sampled_data: not numeric -> skip

        for sn, st in states.items():
            if not isinstance(st, dict):
                continue
            t = st.get("type")
            ptr = f"/states/{esc(sn)}"
            if t == "Observation":
                emit(st, ptr, sn)
            elif t in ("DiagnosticReport", "MultiObservation"):
                if t == "MultiObservation" and st.get("codes"):
                    pass  # panel code only; components below
                for i, o in enumerate(st.get("observations", []) or []):
                    if isinstance(o, dict):
                        emit(o, f"{ptr}/observations/{i}", sn, parent=f"obs[{i}]")
            elif t == "VitalSign":
                b = bounds(st)
                if b:
                    lo, hi, how = b
                    raw = {k: st[k] for k in ("range", "distribution", "exact") if k in st}
                    rows.append(dict(source="Synthea", artifact=f"{art}#{ptr}", item_id=f"{rel}::{sn}",
                                     name=f"VitalSign {st.get('vital_sign','')}", kind="generated",
                                     unit=st.get("unit", ""), low=lo, high=hi,
                                     raw=json.dumps(dict(raw, vital_sign=st.get("vital_sign"), unit=st.get("unit")), separators=(",", ":"))[:300],
                                     note=f"{how}; VitalSign state (no code; sets vital sign '{st.get('vital_sign','')}'); module={mod.get('name','')}"))
    n = write_rows(a.out, rows)
    print(f"{a.out}: {n} rows from {len(files)} modules", file=sys.stderr)


if __name__ == "__main__":
    main()
