"""Shared row schema (see ../../SPEC.md) and CSV writer."""
import csv
import os

COLUMNS = [
    "source", "artifact", "item_id", "name", "loinc", "kind", "sex",
    "age_low", "age_high", "unit", "low", "high",
    "factor_from", "factor_to", "factor", "raw", "note",
]


def fmt(v):
    """Render a value 'as written': Decimal/str unchanged, None -> ''."""
    if v is None:
        return ""
    if isinstance(v, bool):
        return "true" if v else "false"
    return str(v)


class RowWriter:
    def __init__(self, path):
        os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
        self._f = open(path, "w", newline="", encoding="utf-8")
        self._w = csv.DictWriter(self._f, fieldnames=COLUMNS, lineterminator="\n")
        self._w.writeheader()
        self.n = 0

    def write(self, **row):
        bad = set(row) - set(COLUMNS)
        if bad:
            raise KeyError(f"unknown columns {bad}")
        self._w.writerow({c: fmt(row.get(c)) for c in COLUMNS})
        self.n += 1

    def close(self):
        self._f.close()

    def __enter__(self):
        return self

    def __exit__(self, *a):
        self.close()
