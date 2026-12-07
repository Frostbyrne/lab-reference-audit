"""ricu (CRAN 0.6.3, eth-mds): concept dictionary target units, plausibility bounds (min/max, values
outside are dropped), and per-data-source unit-conversion callbacks.

Artifact: CRAN tarball ricu_0.6.3.tar.gz -> ricu/inst/extdata/config/concept-dict.json (identical to
GitHub eth-mds/ricu@c0efac72). Callback semantics (R/callback-itm.R):
  convert_unit(fun, new, rgx): rows whose unit matches regex `rgx` (case-insensitive; all rows if
  absent) get value <- fun(value) and unit <- new.  binary_op(`*`, y) = x*y; binary_op(`/`, y) = x/y.
  transform_fun(f) changes the value only (unit untouched).
"""
import json
import re
import tarfile

from common import fetch, fmt, gh_blob, row, sha256, write

CRAN = "https://cran.r-project.org/src/contrib/ricu_0.6.3.tar.gz"
REPO, SHA = "eth-mds/ricu", "c0efac720dbe72caaf63b361b6978a24383835bf"
PATH = "inst/extdata/config/concept-dict.json"

# Source unit implied by the factor when the callback has no unit regex. These are the
# extractor's inference (stated in `note`), not text from ricu.
IMPLIED = {
    ("glu", "*", "18.016"): "mmol/L", ("bili", "*", "0.058467"): "umol/L", ("bili_dir", "*", "0.058467"): "umol/L",
    ("crea", "*", "0.011309"): "umol/L", ("crea", "*", "0.011312"): "umol/L", ("bun", "*", "2.8"): "mmol/L (urea)",
    ("bun", "*", "0.467"): "mg/dL urea (urea mass -> urea nitrogen)", ("ca", "*", "4.008"): "mmol/L",
    ("mg", "*", "2.431"): "mmol/L", ("phos", "*", "3.097521"): "mmol/L", ("alb", "*", "0.1"): "g/L",
    ("fgn", "*", "100"): "g/L", ("hgb", "*", "1.611344"): "mmol/L", ("mchc", "*", "1.611"): "mmol/L",
    ("tnt", "/", "1000"): "ng/L", ("etco2", "*", "7.6"): "kPa", ("weight", "/", "1000"): "g",
    ("hct", "*", "100"): "L/L (fraction)", ("o2sat", "*", "100"): "fraction", ("sao2", "*", "100"): "fraction",
}

RX = re.compile(r"(convert_unit|transform_fun)\(\s*(binary_op\(`(.)`,\s*([0-9.eE+-]+)\)|fahr_to_cels|set_val\(NA\))"
                r"\s*(?:,\s*'([^']*)'\s*(?:,\s*'([^']*)')?)?\s*\)")


def main():
    tgz = fetch(CRAN, "ricu_0.6.3.tar.gz")
    tsha = sha256(tgz)
    with tarfile.open(tgz) as t:
        text = t.extractfile("ricu/" + PATH).read().decode("utf-8")
    d = json.loads(text)
    lines = text.splitlines()

    def concept_line(key):
        pat = f'  "{key}": {{'
        for i, l in enumerate(lines, 1):
            if l.startswith(pat):
                return i
        return None

    def line_after(start, needle):
        for i in range(start - 1, len(lines)):
            if needle in lines[i]:
                return i + 1
        return start

    art0 = f"{CRAN} (sha256 {tsha[:16]}) ricu/{PATH}"
    rows = []
    for key, c in d.items():
        cl = concept_line(key)
        art = f"{art0} = {gh_blob(REPO, SHA, PATH, cl)}"
        unit = c.get("unit")
        unit_s = "|".join(unit) if isinstance(unit, list) else (unit or "")
        if "min" in c or "max" in c:
            rows.append(row(source="ricu 0.6.3 (CRAN)", artifact=art, item_id=key, name=c.get("description", ""),
                            kind="plausible", unit=unit_s, low=c.get("min", ""), high=c.get("max", ""),
                            raw=f'unit={unit} min={c.get("min")} max={c.get("max")}',
                            note=f'ricu concept bounds (values outside are removed); category={c.get("category","")}; omopid={c.get("omopid","")}'))
        for src, items in (c.get("sources") or {}).items():
            cursor = line_after(cl or 1, f'"{src}": [')
            for it in items:
                cb = it.get("callback") or ""
                if not cb:
                    continue
                ln = line_after(cursor, cb.splitlines()[0].strip()[:40])
                cursor = ln + 1
                if not RX.search(cb):
                    continue
                cart = f"{art0} = {gh_blob(REPO, SHA, PATH, ln)}"
                for m in RX.finditer(cb):
                    wrapper, fun, op, val, new, rgx = m.groups()
                    notes = [f"data source={src}; ids={it.get('ids')}; table={it.get('table','')}"]
                    factor = ""
                    if fun == "fahr_to_cels":
                        notes.append("formula: (x - 32) * 5 / 9")
                    elif fun.startswith("set_val"):
                        notes.append("values set to NA (unit rejected)")
                    elif op == "*":
                        factor = val
                    elif op == "/":
                        factor = fmt(1 / float(val))
                        notes.append(f"computed as 1/{val}")
                    else:
                        notes.append(f"binary_op {op} {val}")
                    to = new if wrapper == "convert_unit" else unit_s
                    frm = rgx or ""
                    if rgx:
                        notes.append("factor_from is a case-insensitive regex on the source unit column")
                    elif wrapper == "transform_fun":
                        notes.append("transform_fun: value transformed, unit label not changed")
                    imp = IMPLIED.get((key, op, val))
                    if not rgx and imp:
                        notes.append(f"source unit not stated; implied by factor (extractor inference): {imp}")
                    elif not rgx:
                        notes.append("source unit not stated (applies to every row of these ids)")
                    rows.append(row(source="ricu 0.6.3 (CRAN)", artifact=cart, item_id=f"{key}/{src}",
                                    name=c.get("description", ""), kind="factor", unit=unit_s,
                                    factor_from=frm, factor_to=to, factor=factor,
                                    raw=" ".join(m.group(0).split()), note="; ".join(notes)))
    write("ricu", rows)


if __name__ == "__main__":
    main()
