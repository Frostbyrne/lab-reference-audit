#!/usr/bin/env python3
"""Verify candidate LOINC codes against the HL7 FHIR terminology server (tx.fhir.org, R4 $lookup).
Writes truth/loinc_lookup.json with display, COMPONENT, PROPERTY, SYSTEM, SCALE_TYP, STATUS,
EXAMPLE_UCUM_UNITS and the LOINC version reported by the server. Stdlib only."""
import json, sys, time, urllib.request, urllib.parse, os

CODES = """2951-2 2947-0 2823-3 6298-4 2075-0 2069-3 1963-8 2028-9 1959-6
2345-7 2339-0 41653-7 14749-6 15074-8 1558-6 3091-6 22664-7 14937-7 3094-0 6299-2
2160-0 14682-9 38483-4 59826-8 3084-1 14933-6 17861-6 2000-8 49765-1 1994-3 1995-0 17863-2
19123-9 2601-3 2593-2 2777-1 14879-1 1751-7 61151-7 61152-5 2862-1 2885-2
1975-2 14631-6 42719-5 1968-7 14629-0 15152-2 1742-6 1743-4 1744-2 1920-8 30239-8 6768-6 2324-2
2532-0 14804-9 2157-6 3040-3 2093-3 14647-2 2085-9 14646-4 13457-7 18262-6 2089-1 22748-8 39469-2
2571-8 14927-8 718-7 59260-0 20509-6 30313-1 4544-3 20570-8 31100-1 789-8 26453-1 6690-2 26464-8 804-5
777-3 26515-7 787-2 30428-7 785-6 28539-5 786-4 28540-3 4548-4 17856-6 59261-8 62388-4 41995-2
2524-7 32693-4 2518-9 59032-3 14118-4 16362-6 1841-6 22763-7 3016-3 11580-8 11579-0
3024-7 14920-3 3026-2 14921-1 3051-0 14928-6 3053-6 14930-2 2143-6 14675-3 2986-8 14913-8 49041-7
2243-4 14715-7 2132-9 14685-2 2284-8 14732-2 2276-4 20567-4 2498-4 14798-3 2500-7 14800-7
1988-5 30522-7 71426-1 10839-9 89579-7 42757-5 49563-0 6598-7 67151-1 48425-3 33762-6 71425-3 83107-3
20448-7 14796-7 2571-8""".split()

WANT = {"COMPONENT", "PROPERTY", "SYSTEM", "SCALE_TYP", "STATUS", "EXAMPLE_UCUM_UNITS", "CLASS"}

def lookup(code):
    q = urllib.parse.urlencode({"system": "http://loinc.org", "code": code, "_format": "json"})
    req = urllib.request.Request("https://tx.fhir.org/r4/CodeSystem/$lookup?" + q,
                                 headers={"Accept": "application/fhir+json", "User-Agent": "labref-audit/0.1"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            d = json.load(r)
    except urllib.error.HTTPError as e:
        return {"code": code, "found": False, "error": f"HTTP {e.code}"}
    out = {"code": code, "found": True}
    for p in d.get("parameter", []):
        n = p.get("name")
        if n in ("display", "version"):
            out[n] = p.get("valueString")
        elif n == "property":
            parts = {x["name"]: x for x in p.get("part", [])}
            c = parts.get("code", {}).get("valueCode")
            if c in WANT:
                v = parts.get("value", {})
                val = v.get("valueString") or v.get("valueCode")
                desc = parts.get("description", {}).get("valueString")
                out[c] = desc or val
    return out

def main(path):
    res = {}
    for c in dict.fromkeys(CODES):
        res[c] = lookup(c)
        time.sleep(0.3)
    res["_meta"] = {"server": "https://tx.fhir.org/r4", "retrieved": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
    json.dump(res, open(path, "w"), indent=1, ensure_ascii=False)

if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "loinc_lookup.json"))
