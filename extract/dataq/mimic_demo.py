"""MIMIC-IV Clinical Database Demo (v2.2, ODbL) hosp labevents -> distinct reference ranges.

Usage: python3 mimic_demo.py --labevents labevents.csv.gz --d-labitems d_labitems.csv.gz
                             [--patients patients.csv.gz] --out OUT.csv

Streams labevents (gzip) and keeps only per-(itemid, valueuom, ref_range_lower, ref_range_upper)
aggregates; no event-level data is written. One output row per distinct combination.
sex is set only when every event of the combination is from one sex AND the same itemid/unit has
another combination whose events are all from the other sex (i.e. a sex-specific range); otherwise
blank, with counts in note.
"""
import argparse, csv, gzip, io, os, sys
from collections import defaultdict
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import write_rows

ART = "https://physionet.org/content/mimic-iv-demo/2.2/hosp/labevents.csv.gz"


def fnum(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--labevents", required=True)
    ap.add_argument("--d-labitems", required=True)
    ap.add_argument("--patients")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()

    items = {}
    with gzip.open(a.d_labitems, "rt", encoding="utf-8", newline="") as fh:
        for r in csv.DictReader(fh):
            items[r["itemid"]] = r
    sex_of = {}
    if a.patients:
        with gzip.open(a.patients, "rt", encoding="utf-8", newline="") as fh:
            for r in csv.DictReader(fh):
                sex_of[r["subject_id"]] = r.get("gender", "")

    agg = defaultdict(lambda: dict(n=0, nnum=0, M=0, F=0, vmin=None, vmax=None, below=0, above=0,
                                   flag=0, flag_in=0, out_noflag=0, subj=set()))
    total = 0
    with gzip.open(a.labevents, "rt", encoding="utf-8", newline="") as fh:
        for r in csv.DictReader(fh):
            total += 1
            k = (r["itemid"], r["valueuom"], r["ref_range_lower"], r["ref_range_upper"])
            g = agg[k]
            g["n"] += 1
            g["subj"].add(r["subject_id"])
            s = sex_of.get(r["subject_id"], "")
            if s in ("M", "F"):
                g[s] += 1
            v = fnum(r["valuenum"])
            lo, hi = fnum(r["ref_range_lower"]), fnum(r["ref_range_upper"])
            flagged = r.get("flag", "") == "abnormal"
            g["flag"] += flagged
            if v is not None:
                g["nnum"] += 1
                g["vmin"] = v if g["vmin"] is None else min(g["vmin"], v)
                g["vmax"] = v if g["vmax"] is None else max(g["vmax"], v)
                out = (lo is not None and v < lo) or (hi is not None and v > hi)
                g["below"] += lo is not None and v < lo
                g["above"] += hi is not None and v > hi
                if flagged and not out and (lo is not None or hi is not None):
                    g["flag_in"] += 1
                if out and not flagged:
                    g["out_noflag"] += 1

    # sex-specific detection
    by_item_unit = defaultdict(list)
    for k, g in agg.items():
        by_item_unit[(k[0], k[1])].append((k, g))
    rows = []
    for k in sorted(agg, key=lambda k: (int(k[0]), k[1], fnum(k[2]) or 0, fnum(k[3]) or 0)):
        g = agg[k]
        itemid, uom, lo, hi = k
        it = items.get(itemid, {})
        pure = "M" if g["M"] and not g["F"] else ("F" if g["F"] and not g["M"] else "")
        sex = ""
        if pure and (lo or hi):
            other = "F" if pure == "M" else "M"
            for k2, g2 in by_item_unit[(itemid, uom)]:
                if k2 != k and (k2[2] or k2[3]) and g2[other] and not g2[pure]:
                    sex = pure
                    break
        fmt = lambda x: "" if x is None else (str(int(x)) if float(x).is_integer() else f"{x:g}")
        note = (f"fluid={it.get('fluid','')}; category={it.get('category','')}; n_events={g['n']}; "
                f"n_subjects={len(g['subj'])}; nM={g['M']} nF={g['F']}; n_numeric={g['nnum']}; "
                f"valuenum_min={fmt(g['vmin'])} max={fmt(g['vmax'])}; n_below={g['below']} n_above={g['above']}; "
                f"n_flag_abnormal={g['flag']}; n_flagged_within_range={g['flag_in']}; n_out_of_range_unflagged={g['out_noflag']}")
        if not (lo or hi):
            note = "no ref range in source; " + note
        rows.append(dict(source="MIMIC-IV demo 2.2 (hosp)", artifact=f"{ART} (itemid={itemid})",
                         item_id=itemid, name=it.get("label", ""), loinc="", kind="normal", sex=sex,
                         unit=uom, low=lo, high=hi,
                         raw=f"itemid={itemid},valueuom={uom},ref_range_lower={lo},ref_range_upper={hi}",
                         note=note))
    n = write_rows(a.out, rows)
    print(f"{a.out}: {n} rows from {total} labevents, {len(items)} d_labitems", file=sys.stderr)


if __name__ == "__main__":
    main()
