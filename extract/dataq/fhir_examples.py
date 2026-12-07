"""HL7 FHIR build-repo examples (source/**/*example*.xml|json) -> SPEC rows.

Usage: python3 fhir_examples.py --root CHECKOUT_DIR --sha COMMIT --out OUT.csv

CHECKOUT_DIR is a directory whose `source/` subtree mirrors github.com/HL7/fhir at COMMIT
(only example files are needed). Emits one row per Observation(.component).referenceRange and
per ObservationDefinition(.component).qualifiedValue that has a range/low/high, plus rows for
range-less referenceRange entries (text only). Non-FHIR XML (e.g. HL7 v3 POLB samples) is skipped.
"""
import argparse, json, os, sys
import xml.etree.ElementTree as ET
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import write_rows

NS = "{http://hl7.org/fhir}"
RESOURCES = {"Observation", "ObservationDefinition"}
AGE_TO_YEARS = {"a": 1.0, "yr": 1.0, "year": 1.0, "years": 1.0, "mo": 1 / 12, "month": 1 / 12,
                "months": 1 / 12, "wk": 7 / 365.25, "d": 1 / 365.25}


def parse_with_lines(path):
    """Build an ElementTree with a .line attribute on every element (expat, namespace-aware)."""
    from xml.parsers import expat
    p = expat.ParserCreate(namespace_separator="}")
    stack, root = [], [None]

    def start(name, attrs):
        tagname = "{" + name if "}" in name else name
        el = ET.Element(tagname, {k.split("}")[-1]: v for k, v in attrs.items()})
        el.set("__line", str(p.CurrentLineNumber))
        if stack:
            stack[-1].append(el)
        else:
            root[0] = el
        stack.append(el)

    def end(name):
        stack.pop()

    p.StartElementHandler, p.EndElementHandler = start, end
    with open(path, "rb") as fh:
        try:
            p.ParseFile(fh)
        except expat.ExpatError as e:
            raise ET.ParseError(str(e))
    return root[0]


def tag(el):
    return el.tag[len(NS):] if el.tag.startswith(NS) else None


def val(el, *path):
    cur = el
    for p in path:
        if cur is None:
            return ""
        cur = cur.find(NS + p)
    return "" if cur is None else cur.get("value", "")


def qty(el):
    if el is None:
        return {}
    return {k: val(el, k) for k in ("value", "unit", "system", "code", "comparator")}


def codings(el):
    out = []
    if el is None:
        return out
    for c in el.findall(NS + "coding"):
        out.append((val(c, "system"), val(c, "code"), val(c, "display")))
    return out


def age_years(q):
    if not q.get("value"):
        return ""
    u = (q.get("code") or q.get("unit") or "").lower()
    f = AGE_TO_YEARS.get(u)
    if f is None:
        return None
    v = float(q["value"]) * f
    return str(int(v)) if v.is_integer() else f"{v:.4g}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", required=True)
    ap.add_argument("--sha", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    rows, nfiles, nfhir, skipped_json = [], 0, 0, 0
    src = os.path.join(a.root, "source")
    for dp, _, fs in os.walk(src):
        for f in sorted(fs):
            path = os.path.join(dp, f)
            rel = os.path.relpath(path, a.root).replace(os.sep, "/")
            if f.endswith(".json"):
                with open(path, encoding="utf-8", errors="replace") as fh:
                    if "referenceRange" in fh.read() or False:
                        skipped_json += 1  # none at the pinned commit; reported if this changes
                continue
            if not f.endswith(".xml"):
                continue
            nfiles += 1
            try:
                root = parse_with_lines(path)
            except ET.ParseError as e:
                print(f"parse error {rel}: {e}", file=sys.stderr)
                continue
            if not root.tag.startswith(NS):
                continue
            nfhir += 1
            parent = {c: p for p in root.iter() for c in p}
            for el in root.iter():
                t = tag(el)
                if t not in ("referenceRange", "qualifiedValue"):
                    continue
                owner = parent.get(el)
                res = owner
                while res is not None and tag(res) not in RESOURCES:
                    res = parent.get(res)
                if res is None:
                    continue
                rtype, rid = tag(res), val(res, "id")
                comp_idx = ""
                if tag(owner) == "component":
                    sibs = [c for c in parent[owner] if tag(c) == "component"]
                    comp_idx = f".component[{sibs.index(owner)}]"
                cods = codings(owner.find(NS + "code"))
                loinc = next((c for s, c, _ in cods if s == "http://loinc.org"), "")
                name = val(owner, "code", "text") or next((d for _, _, d in cods if d), "")
                notes = [f"{rtype}/{rid}{comp_idx}"]
                if t == "referenceRange":
                    rng = el
                    typ = codings(el.find(NS + "type"))
                    kind = "normal"
                    if typ:
                        notes.append("type=" + ",".join(c for _, c, _ in typ))
                        if any(c not in ("normal",) for _, c, _ in typ):
                            notes.append("non-normal range type (kept as kind=normal; see type)")
                    vq = qty(owner.find(NS + "valueQuantity"))
                    if vq.get("value"):
                        notes.append(f"valueQuantity={vq['value']} unit='{vq['unit']}' code='{vq['code']}'")
                    interp = codings(owner.find(NS + "interpretation"))
                    if interp:
                        notes.append("interpretation=" + ",".join(c for _, c, _ in interp))
                    applies = [c for at in el.findall(NS + "appliesTo") for c in codings(at)]
                    gender = ""
                    for s, c, d in applies:
                        cl = (c + " " + d).lower()
                        if "female" in cl or c in ("248152002", "F"):
                            gender = "F"
                        elif "male" in cl or c in ("248153007", "M"):
                            gender = gender or "M"
                    if applies:
                        notes.append("appliesTo=" + ",".join(f"{c}:{d}" for _, c, d in applies))
                else:
                    rng = el.find(NS + "range")
                    cat = val(el, "rangeCategory")
                    kind = {"reference": "normal", "critical": "critical", "absolute": "absolute"}.get(cat, "normal")
                    notes.append(f"rangeCategory={cat}")
                    ctx = codings(el.find(NS + "context"))
                    if ctx:
                        notes.append("context=" + ",".join(c for _, c, _ in ctx))
                    cond = val(el, "condition")
                    if cond:
                        notes.append(f"condition={cond}")
                    gender = {"male": "M", "female": "F"}.get(val(el, "gender"), "")
                    pu = owner.find(NS + "permittedUnit")
                    if pu is not None:
                        notes.append(f"permittedUnit={val(pu,'code')}")
                    if rng is None:
                        continue  # qualifiedValue without numeric range (coded value sets)
                lo, hi = qty(rng.find(NS + "low")), qty(rng.find(NS + "high"))
                unit = lo.get("unit") or hi.get("unit") or ""
                ucum = lo.get("code") or hi.get("code") or ""
                if lo.get("unit") and hi.get("unit") and lo["unit"] != hi["unit"]:
                    notes.append(f"low/high units differ: '{lo['unit']}' vs '{hi['unit']}'")
                if not unit and not ucum and (lo.get("value") or hi.get("value")):
                    notes.append("range low/high carry no unit (unit column empty; see valueQuantity)")
                if ucum:
                    notes.append(f"ucum={ucum}" + ("" if (lo.get("system") or hi.get("system")) == "http://unitsofmeasure.org" else f" system={lo.get('system') or hi.get('system')}"))
                age = el.find(NS + "age")
                age_lo = age_hi = ""
                if age is not None:
                    al, ah = qty(age.find(NS + "low")), qty(age.find(NS + "high"))
                    age_lo, age_hi = age_years(al), age_years(ah)
                    if age_lo is None or age_hi is None:
                        notes.append(f"age unit not convertible: {al} {ah}")
                        age_lo = age_lo or ""; age_hi = age_hi or ""
                txt = val(el, "text")
                if txt:
                    notes.append(f"text={txt}")
                raw = f"{t}: low={lo.get('value','')} {lo.get('unit','')} high={hi.get('value','')} {hi.get('unit','')}" + (f" text={txt}" if txt else "")
                rows.append(dict(source="HL7 FHIR build (examples)",
                                 artifact=f"https://github.com/HL7/fhir/blob/{a.sha}/{rel}#L{el.get("__line")}",
                                 item_id=f"{rel.split('/')[-1]}::{rtype}/{rid}{comp_idx}", name=name, loinc=loinc,
                                 kind=kind, sex=gender, age_low=age_lo, age_high=age_hi, unit=unit,
                                 low=lo.get("value", ""), high=hi.get("value", ""), raw=raw[:300],
                                 note="; ".join(notes)))
    n = write_rows(a.out, rows)
    print(f"{a.out}: {n} rows; {nfiles} XML files, {nfhir} FHIR-namespace; json files with referenceRange: {skipped_json}", file=sys.stderr)


if __name__ == "__main__":
    main()
