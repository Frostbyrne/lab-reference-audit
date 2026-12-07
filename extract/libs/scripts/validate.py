"""Check every out/*.csv has exactly the SPEC columns, allowed kinds, numeric bounds/factors."""
import csv
import glob
import os
import sys

from common import COLUMNS, OUT

KINDS = {"normal", "critical", "absolute", "plausible", "generated", "factor"}
bad = 0
total = 0
for p in sorted(glob.glob(os.path.join(OUT, "*.csv"))):
    with open(p, newline="", encoding="utf-8") as f:
        r = csv.DictReader(f)
        if r.fieldnames != COLUMNS:
            print(f"{p}: bad header {r.fieldnames}"); bad += 1; continue
        n = 0
        for i, row in enumerate(r, 2):
            n += 1
            if row["kind"] not in KINDS:
                print(f"{p}:{i}: bad kind {row['kind']}"); bad += 1
            if row["sex"] not in ("", "M", "F"):
                print(f"{p}:{i}: bad sex {row['sex']}"); bad += 1
            for c in ("low", "high", "factor", "age_low", "age_high"):
                if row[c]:
                    try:
                        float(row[c])
                    except ValueError:
                        print(f"{p}:{i}: non-numeric {c}={row[c]!r}"); bad += 1
            if not row["artifact"] or not row["source"]:
                print(f"{p}:{i}: missing source/artifact"); bad += 1
            if row["kind"] == "factor" and not (row["factor"] or row["note"]):
                print(f"{p}:{i}: factor row without factor or note"); bad += 1
        total += n
        print(f"{os.path.basename(p)}: {n} rows")
print(f"TOTAL {total} rows; {bad} problems")
sys.exit(1 if bad else 0)
