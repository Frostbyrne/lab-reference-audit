"""Shared helpers for extract/libs extractors.

Every extractor writes extract/libs/out/<package>.csv with exactly the SPEC.md columns.
Inputs are fetched from URLs pinned to a commit SHA / released version into a scratch
directory (LABREF_SCRATCH, default /tmp/labref-libs/cache) and are never stored in the repo.
"""
import csv
import hashlib
import os
import re
import sys
import urllib.request

COLUMNS = ["source", "artifact", "item_id", "name", "loinc", "kind", "sex", "age_low",
           "age_high", "unit", "low", "high", "factor_from", "factor_to", "factor", "raw", "note"]

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(os.path.dirname(HERE), "out")
SCRATCH = os.environ.get("LABREF_SCRATCH", "/tmp/labref-libs/cache")


def fetch(url, name=None):
    """Download url into the scratch cache (once); return local path."""
    os.makedirs(SCRATCH, exist_ok=True)
    name = name or hashlib.sha1(url.encode()).hexdigest()[:16] + "_" + os.path.basename(url.split("?")[0])
    path = os.path.join(SCRATCH, name)
    if not os.path.exists(path):
        req = urllib.request.Request(url, headers={"User-Agent": "labref-audit-extractor"})
        with urllib.request.urlopen(req, timeout=120) as r, open(path + ".part", "wb") as f:
            while True:
                b = r.read(1 << 16)
                if not b:
                    break
                f.write(b)
        os.replace(path + ".part", path)
    return path


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 16), b""):
            h.update(b)
    return h.hexdigest()


def gh_raw(repo, sha, path):
    return f"https://raw.githubusercontent.com/{repo}/{sha}/{path}"


def gh_blob(repo, sha, path, line=None):
    u = f"https://github.com/{repo}/blob/{sha}/{path}"
    return u + (f"#L{line}" if line else "")


def num(s):
    """Return a clean numeric string or '' (NA/None/empty -> '')."""
    if s is None:
        return ""
    s = str(s).strip()
    if s in ("", "NA", "NaN", "nan", "None", "null", "-"):
        return ""
    try:
        float(s)
        return s
    except ValueError:
        return ""


def fmt(x):
    if x == "" or x is None:
        return ""
    if isinstance(x, str):
        return x
    return repr(float(f"{x:.10g}"))


_MUL = re.compile(r"^\s*(?:x|X)\s*\*\s*([0-9.eE+-]+)\s*$|^\s*([0-9.eE+-]+)\s*\*\s*(?:x|X)\s*$")
_DIV = re.compile(r"^\s*(?:x|X)\s*/\s*([0-9.eE+-]+)\s*$")


def formula_factor(expr):
    """'1.61*x' -> ('1.61', ''), 'x' -> ('1', ''), 'x/38.67' -> ('0.0258...', 'computed as 1/38.67'),
    anything else -> ('', 'formula: ...')."""
    e = (expr or "").strip()
    if e in ("x", "X"):
        return "1", ""
    m = _MUL.match(e)
    if m:
        return (m.group(1) or m.group(2)), ""
    m = _DIV.match(e)
    if m:
        return fmt(1.0 / float(m.group(1))), f"computed as 1/{m.group(1)}"
    return "", f"non-multiplicative formula: {e}" if e else "empty formula"


def row(**kw):
    r = {c: "" for c in COLUMNS}
    for k, v in kw.items():
        if k not in r:
            raise KeyError(k)
        r[k] = "" if v is None else str(v)
    if len(r["raw"]) > 300:
        r["raw"] = r["raw"][:297] + "..."
    return r


def write(package, rows):
    os.makedirs(OUT, exist_ok=True)
    path = os.path.join(OUT, f"{package}.csv")
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNS)
        w.writeheader()
        for r in rows:
            w.writerow(r)
    print(f"{package}: {len(rows)} rows -> {path}", file=sys.stderr)
    return path


def find_line(path, needle, start=1, encoding="utf-8"):
    """1-based line number of first line containing needle (assert it exists)."""
    with open(path, encoding=encoding, errors="replace") as f:
        for i, l in enumerate(f, 1):
            if i >= start and needle in l:
                return i, l.rstrip("\n")
    raise AssertionError(f"{needle!r} not found in {path}")


def safe_arith(expr):
    """Evaluate a numeric literal expression (+-*/ and numbers only) without eval(); else raise."""
    import ast as _ast
    import operator as _op
    ops = {_ast.Add: _op.add, _ast.Sub: _op.sub, _ast.Mult: _op.mul, _ast.Div: _op.truediv}

    def ev(n):
        if isinstance(n, _ast.Expression):
            return ev(n.body)
        if isinstance(n, _ast.Constant) and isinstance(n.value, (int, float)):
            return n.value
        if isinstance(n, _ast.BinOp) and type(n.op) in ops:
            return ops[type(n.op)](ev(n.left), ev(n.right))
        if isinstance(n, _ast.UnaryOp) and isinstance(n.op, _ast.USub):
            return -ev(n.operand)
        raise ValueError(f"unsupported expression: {expr}")
    return ev(_ast.parse(expr.strip(), mode="eval"))
