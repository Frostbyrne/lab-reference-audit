#!/usr/bin/env python3
"""OpenELIS Global 2: clinlims.result_limits seed -> SPEC rows.

Sources inside a checkout of DIGI-UW/OpenELIS-Global-2 (pinned commit):
  A. db/dbInit/OpenELIS-Global.sql  (pg_dump; COPY blocks, streamed line by line)
     result_limits joined to test (name, description, loinc), unit_of_measure,
     type_of_test_result, sampletype_test->type_of_sample, test_code (LOINC),
     dictionary (normal_dictionary_id).
  B. src/main/resources/liquibase/**/*.xml  INSERT INTO clinlims.result_limits
     (<sql> changesets; tuples parsed with a quote-aware tokenizer) and
     <insert tableName="result_limits"> elements. Test resolved by the
     `(select id from test where description = '...')` subselect, joined to A.
  C. volume/configuration/backend/tests/*.csv  test catalogs (unit + LOINC, no
     ranges) -> unit-only rows.

Age: the dump stores result_limits ages in MONTHS; Liquibase changeset
2.3.x.x/minor_fixes.xml id=3 later rewrites them to DAYS via FLOOR(x/12*365).
age_low/age_high are emitted in years (months/12, or days/365 for rows that
Liquibase inserts after that changeset); raw keeps the stored value.

Rows are written only when at least one bound is finite; fully unbounded
placeholders (-Infinity..Infinity) are counted, not emitted.

Usage: openelis.py --repo DIR --commit SHA --out-dir DIR
"""
import argparse
import csv
import glob
import json
import math
import os
import re
import sys
import xml.etree.ElementTree as ET

sys.path.insert(0, os.path.dirname(__file__))
from common import RowWriter  # noqa: E402

SRC = "OpenELIS-Global-2"
DUMP = "db/dbInit/OpenELIS-Global.sql"
COPY_RE = re.compile(r"^COPY (\S+) \((.*)\) FROM stdin;$")
WANT = {"clinlims.result_limits", "clinlims.test", "clinlims.unit_of_measure",
        "clinlims.type_of_test_result", "clinlims.sampletype_test",
        "clinlims.type_of_sample", "clinlims.test_code", "clinlims.test_code_type",
        "clinlims.dictionary", "clinlims.test_section"}


def unescape(v):
    if v == r"\N":
        return None
    return re.sub(r"\\(.)", lambda m: {"t": "\t", "n": "\n", "\\": "\\"}.get(m.group(1), m.group(1)), v)


def read_dump(path):
    """Stream COPY blocks; returns {table: [ (lineno, {col: val}) ]}."""
    tabs = {t: [] for t in WANT}
    cur = None
    with open(path, encoding="utf-8") as f:
        for ln, line in enumerate(f, 1):
            line = line.rstrip("\n")
            if cur is None:
                m = COPY_RE.match(line)
                if m and m.group(1) in WANT:
                    cur = (m.group(1), [c.strip().strip('"') for c in m.group(2).split(",")])
                continue
            if line == r"\.":
                cur = None
                continue
            vals = [unescape(v) for v in line.split("\t")]
            tabs[cur[0]].append((ln, dict(zip(cur[1], vals))))
    return tabs


def is_finite(v):
    if v is None:
        return False
    try:
        return math.isfinite(float(v))
    except ValueError:
        return False


def b(v):
    """Bound as written, or '' if absent/infinite."""
    return v if is_finite(v) else ""


def years(v, unit):
    if not is_finite(v):
        return ""
    x = float(v) / (12.0 if unit == "months" else 365.0)
    return f"{x:g}"


class Catalog:
    def __init__(self, tabs):
        r = lambda t: [d for _, d in tabs[t]]  # noqa: E731
        self.uom = {d["id"]: d["name"] for d in r("clinlims.unit_of_measure")}
        self.rtype = {d["id"]: d["test_result_type"] for d in r("clinlims.type_of_test_result")}
        self.sampletype = {d["id"]: d["description"] for d in r("clinlims.type_of_sample")}
        self.section = {d["id"]: d["name"] for d in r("clinlims.test_section")}
        self.dic = {d["id"]: d["dict_entry"] for d in r("clinlims.dictionary")}
        ctype = {d["id"]: d["schema_name"] for d in r("clinlims.test_code_type")}
        self.code_loinc = {}
        for d in r("clinlims.test_code"):
            if ctype.get(d["code_type_id"]) == "LOINC":
                self.code_loinc.setdefault(d["test_id"], set()).add(d["value"])
        self.st = {}
        for d in r("clinlims.sampletype_test"):
            self.st.setdefault(d["test_id"], set()).add(self.sampletype.get(d["sample_type_id"], d["sample_type_id"]))
        self.test = {d["id"]: d for d in r("clinlims.test")}
        self.by_desc = {}
        for d in r("clinlims.test"):
            self.by_desc.setdefault(d["description"], []).append(d["id"])

    def info(self, tid):
        t = self.test.get(tid) or {}
        loinc = set(filter(None, [t.get("loinc")])) | self.code_loinc.get(tid, set())
        return {
            "name": t.get("name") or t.get("description") or "",
            "desc": t.get("description") or "",
            "loinc": ";".join(sorted(loinc)),
            "unit": self.uom.get(t.get("uom_id"), "") if t.get("uom_id") else "",
            "sample": "|".join(sorted(self.st.get(tid, set()))),
            "section": self.section.get(t.get("test_section_id"), ""),
            "active": t.get("is_active"),
        }


def emit_limit(w, art, item_id, info, lim, age_unit, raw, extra_note, stats):
    lo_n, hi_n, lo_v, hi_v = (lim.get(k) for k in ("low_normal", "high_normal", "low_valid", "high_valid"))
    sex = (lim.get("gender") or "").strip()
    base = dict(source=SRC, artifact=art, item_id=item_id, name=info["name"], loinc=info["loinc"],
                sex=sex, age_low=years(lim.get("min_age"), age_unit),
                age_high=years(lim.get("max_age"), age_unit), unit=info["unit"], raw=raw)
    notes = [f"description={info['desc']}", f"sample_types={info['sample']}",
             f"section={info['section']}", f"result_type={lim.get('_rtype', '')}",
             f"age_stored_in={age_unit}", f"test_active={info['active']}"] + extra_note
    if lim.get("normal_dictionary_id"):
        notes.append(f"normal_dictionary={lim['normal_dictionary_id']}:{lim.get('_dict', '')}")
    any_row = False
    for kind, lo, hi, label in (("normal", lo_n, hi_n, "normal"), ("absolute", lo_v, hi_v, "valid")):
        if is_finite(lo) or is_finite(hi):
            w.write(**base, kind=kind, low=b(lo), high=b(hi),
                    note="; ".join([f"openelis_range={label}"] + notes))
            any_row = True
    stats["limits"] += 1
    if not any_row:
        stats["unbounded_placeholders"] += 1


# ---------- SQL tuple tokenizer for Liquibase <sql> INSERTs ----------
def split_top(s, sep=","):
    out, depth, q, cur = [], 0, False, []
    i = 0
    while i < len(s):
        ch = s[i]
        if q:
            cur.append(ch)
            if ch == "'":
                if i + 1 < len(s) and s[i + 1] == "'":
                    cur.append("'")
                    i += 1
                else:
                    q = False
        elif ch == "'":
            q = True
            cur.append(ch)
        elif ch == "(":
            depth += 1
            cur.append(ch)
        elif ch == ")":
            depth -= 1
            cur.append(ch)
        elif ch == sep and depth == 0:
            out.append("".join(cur).strip())
            cur = []
        else:
            cur.append(ch)
        i += 1
    if "".join(cur).strip():
        out.append("".join(cur).strip())
    return out


def sql_val(tok):
    t = tok.strip()
    if t.lower() == "null":
        return None
    if t.startswith("'") and t.endswith("'"):
        return t[1:-1].replace("''", "'")
    return t


INS_RE = re.compile(r"INSERT\s+INTO\s+(?:clinlims\.)?{table}\s*\((.*?)\)\s*VALUES\s*(.*?)(?:;|\Z)",
                    re.I | re.S)
DESC_RE = re.compile(r"description\s*=\s*'((?:[^']|'')*)'", re.I)
NAME_RE = re.compile(r"name\s*=\s*'((?:[^']|'')*)'", re.I)


def iter_inserts(text, table):
    """Yield (line, raw_tuple, {col: raw_token}) for each VALUES tuple."""
    rx = re.compile(INS_RE.pattern.replace("{table}", re.escape(table)), re.I | re.S)
    for m in rx.finditer(text):
        cols = [c.strip().strip('"') for c in m.group(1).split(",")]
        body_start = m.start(2)
        pos = 0
        for tup in split_top(m.group(2)):
            off = m.group(2).find(tup, pos)
            pos = max(off, pos)
            line = text.count("\n", 0, body_start + max(off, 0)) + 1
            if not (tup.startswith("(") and tup.endswith(")")):
                continue
            yield line, tup, dict(zip(cols, split_top(tup[1:-1])))


LB_PREFIX = "src/main/resources"


def changelog_order(repo):
    """Liquibase files in execution order (walk <include> from base-changelog.xml).
    Files never reached are appended (sorted) and reported."""
    res = os.path.join(repo, LB_PREFIX)
    seen, order = set(), []

    def walk(path, ctx):
        path = os.path.normpath(path)
        if path in seen or not os.path.exists(path):
            return
        seen.add(path)
        order.append((path, ctx))
        text = open(path, encoding="utf-8").read()
        for m in re.finditer(r"<include\b([^>]*)/?>", text):
            attrs = dict(re.findall(r'(\w+)="([^"]*)"', m.group(1)))
            f = attrs.get("file")
            if not f:
                continue
            if attrs.get("relativeToChangelogFile") == "true":
                nxt = os.path.join(os.path.dirname(path), f)
            else:
                nxt = os.path.join(res, f)
            walk(nxt, attrs.get("context") or ctx)

    walk(os.path.join(res, "liquibase/base-changelog.xml"), "")
    reached = set(seen)
    rest = [(p, "UNREACHED") for p in sorted(glob.glob(os.path.join(res, "liquibase/**/*.xml"), recursive=True))
            if os.path.normpath(p) not in reached]
    return order + rest


CS_RE = re.compile(r"<changeSet\b([^>]*)>", re.I)
SQL_UPD_RE = re.compile(r"UPDATE\s+(?:clinlims\.)?test\s+SET\s+(\w+)\s*=\s*'((?:[^']|'')*)'\s+WHERE\s+(\w+)\s+(=|like)\s*'((?:[^']|'')*)'",
                        re.I | re.S)
XML_UPD_RE = re.compile(r"<update\b[^>]*tableName=\"test\"[^>]*>(.*?)</update>", re.I | re.S)
XML_INS_RE = re.compile(r"<insert\b[^>]*tableName=\"(test|result_limits)\"[^>]*>(.*?)</insert>", re.I | re.S)
COL_RE = re.compile(r'<column\s+name="(\w+)"\s+(value|valueNumeric|valueComputed|valueBoolean)="([^"]*)"', re.I)
WHERE_RE = re.compile(r"<where>(.*?)</where>", re.I | re.S)


def changeset_at(text, off):
    last = None
    for m in CS_RE.finditer(text, 0, off):
        last = m
    if not last:
        return ""
    a = dict(re.findall(r'(\w+)="([^"]*)"', last.group(1)))
    return f"{a.get('author', '')}:{a.get('id', '')}" + (f" context={a['context']}" if a.get("context") else "")


def like_match(pattern, value):
    rx = "^" + re.escape(pattern).replace("%", ".*").replace("_", ".") + "$"
    return re.match(rx, value or "") is not None


class TestState:
    """Simulated clinlims.test after the dump + Liquibase (fields we need)."""

    def __init__(self, cat):
        self.cat = cat
        self.rows = []
        for tid, t in cat.test.items():
            self.rows.append({"id": tid, "description": t.get("description") or "", "name": t.get("name") or "",
                              "loinc": t.get("loinc") or "", "uom_id": t.get("uom_id") or "",
                              "unit": cat.uom.get(t.get("uom_id"), "") if t.get("uom_id") else "",
                              "is_active": t.get("is_active"), "origin": "dump", "hist": []})

    def add(self, d, where):
        uom_tok = (d.get("uom_id") or "").strip()
        if uom_tok.isdigit():
            unit = self.cat.uom.get(uom_tok, "")
        else:
            nm = NAME_RE.search(uom_tok)
            unit = nm.group(1) if nm else ""
        self.rows.append({"id": d.get("id") if (d.get("id") or "").isdigit() else "",
                          "description": d.get("description") or "", "name": d.get("name") or "",
                          "loinc": d.get("loinc") or "", "uom_id": uom_tok, "unit": unit,
                          "is_active": d.get("is_active"), "origin": where, "hist": []})

    def update(self, col, val, wcol, op, wval, only_if_loinc_empty, where):
        n = 0
        for r in self.rows:
            cur = r.get(wcol, "")
            ok = like_match(wval, cur) if op.lower() == "like" else cur == wval
            if not ok or (only_if_loinc_empty and r.get("loinc")):
                continue
            if col in r:
                r["hist"].append(f"{col}:{r[col]}->{val}@{where}")
                r[col] = val
                n += 1
        return n

    def find(self, desc):
        for r in self.rows:
            if r["description"] == desc:
                return r
        return None

    def info(self, r):
        tid = r["id"]
        loinc = set(filter(None, [r["loinc"]])) | (self.cat.code_loinc.get(tid, set()) if tid else set())
        return {"name": r["name"] or r["description"], "desc": r["description"], "loinc": ";".join(sorted(loinc)),
                "unit": r["unit"], "sample": "|".join(sorted(self.cat.st.get(tid, set()))) if tid else "",
                "section": self.cat.section.get(self.cat.test.get(tid, {}).get("test_section_id"), "") if tid else "",
                "active": r["is_active"], "origin": r["origin"], "hist": r["hist"]}


def liquibase(repo, cat, ts, stats):
    """Replay test INSERT/UPDATEs in changelog order; collect result_limits inserts.
    Returns list of pending result_limits records (resolved after replay)."""
    pending = []
    files = changelog_order(repo)
    stats["liquibase_files"] = len(files)
    stats["liquibase_unreached"] = sum(1 for _, c in files if c == "UNREACHED")
    mf_idx = next((i for i, (p, _) in enumerate(files) if p.endswith("2.3.x.x/minor_fixes.xml")), -1)
    for fi, (path, ctx) in enumerate(files):
        text = open(path, encoding="utf-8").read()
        rel = os.path.relpath(path, repo)
        if "test" not in text:
            continue
        events = []
        for line, tup, d in iter_inserts(text, "test"):
            events.append((text.find(tup), "ins", line, {k: sql_val(v) for k, v in d.items()}))
        for m in XML_INS_RE.finditer(text):
            d = {c: v for c, _, v in COL_RE.findall(m.group(2))}
            events.append((m.start(), "xins_" + m.group(1), text.count("\n", 0, m.start()) + 1, d))
        for m in SQL_UPD_RE.finditer(text):
            events.append((m.start(), "upd", text.count("\n", 0, m.start()) + 1,
                           (m.group(1).lower(), m.group(2), m.group(3).lower(), m.group(4), m.group(5), False)))
        for m in XML_UPD_RE.finditer(text):
            w = WHERE_RE.search(m.group(1))
            wtxt = w.group(1) if w else ""
            wm = re.match(r"\s*(\w+)\s*(=|like)\s*'((?:[^']|'')*)'", wtxt, re.I)
            if not wm:
                continue
            cond = bool(re.search(r"loinc\s+is\s+null\s+or\s+loinc\s*=\s*''", wtxt, re.I))
            for c, _, v in COL_RE.findall(m.group(1)):
                events.append((m.start(), "upd", text.count("\n", 0, m.start()) + 1,
                               (c.lower(), v, wm.group(1).lower(), wm.group(2), wm.group(3), cond)))
        for line, tup, d in iter_inserts(text, "result_limits"):
            events.append((text.find(tup), "rl", line, (tup, d)))
        for off, kind, line, data in sorted(events, key=lambda e: e[0]):
            where = f"{rel}#L{line}"
            cs = changeset_at(text, off)
            if kind == "ins" or kind == "xins_test":
                ts.add(data, where)
            elif kind == "upd":
                col, val, wcol, op, wval, cond = data
                if col in ("loinc", "name", "uom_id", "is_active", "description"):
                    stats["test_updates_applied"] += 1 if ts.update(col, val, wcol, op, wval, cond, where) else 0
            elif kind == "rl":
                tup, d = data
                pending.append({"tup": tup, "d": d, "where": where, "rel": rel, "cs": cs, "ctx": ctx,
                                "age_unit": "days" if fi > mf_idx else "months"})
            elif kind == "xins_result_limits":
                stats["liquibase_insert_elements"] += 1
                pending.append({"tup": json.dumps(data), "d": data, "where": where, "rel": rel, "cs": cs,
                                "ctx": ctx, "age_unit": "days" if fi > mf_idx else "months", "xml": True})
    return pending


def emit_liquibase(pending, cat, ts, w, art_base, stats):
    for p in pending:
        d = p["d"]
        if p.get("xml"):
            lim = dict(d)
            desc = ""
        else:
            dm = DESC_RE.search(d.get("test_id", ""))
            desc = dm.group(1).replace("''", "'") if dm else ""
            lim = {k: sql_val(v) for k, v in d.items()}
        lim["_rtype"] = cat.rtype.get(lim.get("test_result_type_id"), lim.get("test_result_type_id"))
        if lim.get("normal_dictionary_id"):
            lim["_dict"] = cat.dic.get(lim["normal_dictionary_id"], "")
        r = ts.find(desc) if desc else None
        if r:
            info = ts.info(r)
        else:
            info = {"name": desc, "desc": desc, "loinc": "", "unit": "", "sample": "", "section": "",
                    "active": "", "origin": "unresolved", "hist": []}
        extra = [f"liquibase_file={p['rel']}", f"changeset={p['cs']}", f"test_origin={info['origin']}"]
        if p["ctx"]:
            extra.append(f"include_context={p['ctx']}")
        if info["hist"]:
            extra.append("test_history=" + " | ".join(info["hist"]))
        emit_limit(w, f"{art_base}/{p['where']}", desc or lim.get("test_id", ""), info, lim, p["age_unit"],
                   re.sub(r"\s+", " ", p["tup"])[:300], extra, stats)
        stats["liquibase_tuples"] += 1


def catalogs(repo, w, art_base, stats):
    for path in sorted(glob.glob(os.path.join(repo, "volume/configuration/backend/tests/*.csv"))):
        rel = os.path.relpath(path, repo)
        with open(path, encoding="utf-8") as f:
            lines = list(enumerate(f, 1))
        data = [(n, l) for n, l in lines if not l.lstrip().startswith("#") and l.strip()]
        rd = csv.DictReader([l for _, l in data])
        for (n, l), row in zip(data[1:], rd):
            unit = (row.get("unitOfMeasure") or "").strip()
            if not unit and not (row.get("loinc") or "").strip():
                continue
            w.write(source=SRC, artifact=f"{art_base}/{rel}#L{n}", item_id=row.get("testName"),
                    name=row.get("localization:en") or row.get("testName"), loinc=(row.get("loinc") or "").strip(),
                    kind="normal", unit=unit, raw=l.strip()[:300],
                    note=f"unit_only (test catalog, no range); sample_types={row.get('sampleType')}; "
                         f"section={row.get('testSection')}; active={row.get('isActive')}")
            stats["catalog_rows"] += 1


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", required=True)
    ap.add_argument("--commit", required=True)
    ap.add_argument("--out-dir", required=True)
    a = ap.parse_args(argv)
    art_base = f"https://github.com/DIGI-UW/OpenELIS-Global-2/blob/{a.commit}"
    tabs = read_dump(os.path.join(a.repo, DUMP))
    cat = Catalog(tabs)
    stats = {k: 0 for k in ("limits", "unbounded_placeholders", "liquibase_tuples",
                            "liquibase_insert_elements", "test_updates_applied", "catalog_rows")}
    ts = TestState(cat)
    pending = liquibase(a.repo, cat, ts, stats)
    by_id = {r["id"]: r for r in ts.rows if r["origin"] == "dump"}
    out = os.path.join(a.out_dir, "openelis_result_limits.csv")
    with RowWriter(out) as w:
        for ln, lim in tabs["clinlims.result_limits"]:
            lim = dict(lim)
            lim["_rtype"] = cat.rtype.get(lim.get("test_result_type_id"), lim.get("test_result_type_id"))
            if lim.get("normal_dictionary_id"):
                lim["_dict"] = cat.dic.get(lim["normal_dictionary_id"], "")
            r = by_id.get(lim["test_id"])
            info = ts.info(r) if r else cat.info(lim["test_id"])
            hist = ["test_history=" + " | ".join(info["hist"])] if info.get("hist") else []
            raw = "\t".join("" if lim.get(k) is None else lim[k] for k in
                            ("id", "test_id", "test_result_type_id", "min_age", "max_age", "gender",
                             "low_normal", "high_normal", "low_valid", "high_valid"))
            emit_limit(w, f"{art_base}/{DUMP}#L{ln}", lim["test_id"], info, lim, "months",
                       raw, [f"result_limits.id={lim['id']}"] + hist, stats)
        stats["dump_result_limits"] = len(tabs["clinlims.result_limits"])
        emit_liquibase(pending, cat, ts, w, art_base, stats)
        stats["rows"] = w.n
    out2 = os.path.join(a.out_dir, "openelis_test_catalog.csv")
    with RowWriter(out2) as w2:
        catalogs(a.repo, w2, art_base, stats)
    print(json.dumps(stats))


if __name__ == "__main__":
    main()
