"""Shared helpers: SPEC row schema writer."""
import csv

COLUMNS = ["source", "artifact", "item_id", "name", "loinc", "kind", "sex",
           "age_low", "age_high", "unit", "low", "high",
           "factor_from", "factor_to", "factor", "raw", "note"]


def num(x):
    """Render a number as written-ish: keep strings, drop trailing .0 on ints from JSON."""
    if x is None or x == "":
        return ""
    if isinstance(x, bool):
        return str(x)
    if isinstance(x, float) and x.is_integer():
        return str(int(x))
    return str(x)


def write_rows(path, rows):
    rows = list(rows)
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=COLUMNS, extrasaction="raise",
                           lineterminator="\n")
        w.writeheader()
        for r in rows:
            w.writerow({c: ("" if r.get(c) is None else r.get(c)) for c in COLUMNS})
    return len(rows)
