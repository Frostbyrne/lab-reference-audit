#!/usr/bin/env python3
"""Stream an OCL export zip (OpenMRS/CIEL-style) into SPEC rows.

Never extracts the JSON member to disk: the zip member is streamed through
ijson twice (pass 1: Numeric concepts -> kept in memory as small dicts;
pass 2: mappings, kept only if from a kept concept and pointing to LOINC or
CIEL). Works for full source exports (CIEL 504 MB JSON) and collections.

Usage:
  ocl_export.py --zip X.zip --source LABEL --artifact URL --out out.csv
                [--member export.json] [--limit-concepts N]
"""
import argparse
import json
import sys
import zipfile

import ijson

sys.path.insert(0, __import__("os").path.dirname(__file__))
from common import RowWriter  # noqa: E402

RANGE_KEYS = {
    "normal": ("low_normal", "hi_normal"),
    "critical": ("low_critical", "hi_critical"),
    "absolute": ("low_absolute", "hi_absolute"),
}
KNOWN_EXTRAS = {"units", "allow_decimal", "display_precision", "precise"} | {
    k for pair in RANGE_KEYS.values() for k in pair
}


def _raw(d):
    """Compact 'key=value' rendering; numbers exactly as written in the JSON."""
    return "; ".join(f"{k}={v}" for k, v in d.items())


def _name(c):
    if c.get("display_name"):
        return c["display_name"]
    for n in c.get("names") or []:
        if n.get("locale") == "en" and n.get("name_type") == "FULLY_SPECIFIED":
            return n.get("name")
    return ""


def _is_loinc(src_name, src_url):
    return (src_name or "").upper() == "LOINC" or "/LOINC/" in (src_url or "")


def _is_ciel(src_name, src_url):
    return (src_name or "").upper() == "CIEL" or "/sources/CIEL/" in (src_url or "")


def _add_map(keep, m):
    if m.get("retired"):
        return
    url = m.get("from_concept_url")
    if url not in keep:
        return
    to_name, to_url = m.get("to_source_name"), m.get("to_source_url")
    code = m.get("to_concept_code")
    mt = m.get("map_type") or ""
    rec = keep[url]
    if _is_loinc(to_name, to_url):
        rec["loinc"].add((mt, code))
    elif _is_ciel(to_name, to_url) and not _is_ciel(rec["src"], rec["src_url"]) and mt == "SAME-AS":
        rec["ciel"].add(code)


def stream(zpath, member, prefix):
    zf = zipfile.ZipFile(zpath)
    return zf, ijson.items(zf.open(member), prefix)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--zip", required=True)
    ap.add_argument("--member", default="export.json")
    ap.add_argument("--source", required=True, help="value for the 'source' column")
    ap.add_argument("--artifact", required=True, help="pinned URL of the zip")
    ap.add_argument("--out", required=True)
    ap.add_argument("--limit-concepts", type=int, default=0, help="stop after N concepts (testing)")
    a = ap.parse_args(argv)

    keep = {}  # concept url -> record
    order = []
    zf, it = stream(a.zip, a.member, "concepts.item")
    n_concepts = 0
    for i, c in enumerate(it):
        n_concepts += 1
        if a.limit_concepts and i >= a.limit_concepts:
            break
        if (c.get("datatype") or "").lower() != "numeric":
            continue
        url = c.get("url") or f"#{c.get('id')}"
        rec = {
            "idx": i, "id": c.get("id"), "name": _name(c), "cls": c.get("concept_class"),
            "retired": bool(c.get("retired")), "extras": c.get("extras") or {},
            "src": c.get("source"), "src_url": c.get("source_url"),
            "version_url": c.get("version_url"), "loinc": set(), "ciel": set(),
        }
        if rec["id"] in (None, ""):
            continue
        keep[url] = rec
        order.append(url)
        for m in c.get("mappings") or []:  # inline mappings, if export has them
            _add_map(keep, m)
    zf.close()

    n_maps = 0
    if not a.limit_concepts:
        zf, it = stream(a.zip, a.member, "mappings.item")
        for m in it:
            n_maps += 1
            _add_map(keep, m)
        zf.close()

    with RowWriter(a.out) as w:
        for url in order:
            r = keep[url]
            ex = r["extras"]
            same = sorted({c for t, c in r["loinc"] if t == "SAME-AS"})
            other = sorted(f"{t}:{c}" for t, c in r["loinc"] if t != "SAME-AS")
            if same:
                loinc, lmt = same, "SAME-AS"
            else:  # fall back to non-equivalence maps; flagged in note
                loinc = sorted({c for t, c in r["loinc"]})
                lmt = "|".join(sorted({t for t, c in r["loinc"]}))
            notes = [f"class={r['cls']}"]
            if r["retired"]:
                notes.append("retired=true")
            if "allow_decimal" in ex:
                notes.append(f"allow_decimal={ex['allow_decimal']}")
            if loinc:
                notes.append(f"loinc_map_type={lmt}")
            if other:
                notes.append("loinc_other=" + "|".join(other))
            if r["ciel"]:
                notes.append("ciel_same_as=" + "|".join(sorted(r["ciel"])))
            unk = sorted(set(ex) - KNOWN_EXTRAS)
            if unk:
                notes.append("other_extras=" + "|".join(unk))
            if r["version_url"]:
                notes.append(f"version_url={r['version_url']}")
            base = dict(
                source=a.source, artifact=f"{a.artifact}#{a.member}/concepts/{r['idx']}",
                item_id=r["id"], name=r["name"], loinc=";".join(loinc),
                unit=ex.get("units") if ex.get("units") is not None else "",
            )
            wrote = False
            for kind, (lo_k, hi_k) in RANGE_KEYS.items():
                lo, hi = ex.get(lo_k), ex.get(hi_k)
                if lo is None and hi is None:
                    continue
                raw = _raw({k: ex[k] for k in ("units", lo_k, hi_k) if k in ex})
                w.write(**base, kind=kind, low=lo, high=hi, raw=raw, note="; ".join(notes))
                wrote = True
            if not wrote:
                raw = _raw(ex)
                w.write(**base, kind="normal", raw=raw, note="; ".join(["unit_only (no range fields)"] + notes))
        rows = w.n
    print(json.dumps({"out": a.out, "concepts_seen": n_concepts, "numeric": len(order),
                      "mappings_seen": n_maps, "rows": rows,
                      "with_loinc": sum(1 for u in order if keep[u]["loinc"])}))


if __name__ == "__main__":
    main()
