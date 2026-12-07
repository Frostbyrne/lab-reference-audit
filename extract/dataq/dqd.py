"""OHDSI DataQualityDashboard Concept_Level CSV -> SPEC rows.

Usage: python3 dqd.py --csv FILE --source LABEL --artifact-base URL#path
                      --vocab-zip Synthea27Nj_5.4.zip --vocab-member CONCEPT.csv
                      --out-ranges OUT.csv [--out-units OUT_UNITS.csv]

Concept ids are resolved with the OMOP CONCEPT table shipped inside
OHDSI/EunomiaDatasets (Synthea27Nj_5.4.zip, vocabulary shard v5.0 09-APR-22).
For UCUM concepts, OMOP concept_code == UCUM code.
"""
import argparse, csv, io, os, sys, zipfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import write_rows


def load_vocab(zpath, member, wanted):
    out = {}
    with zipfile.ZipFile(zpath) as z:
        with z.open(member) as fh:
            for r in csv.DictReader(io.TextIOWrapper(fh, encoding="utf-8-sig")):
                r = {k.lower(): v for k, v in r.items()}
                if r["concept_id"] in wanted:
                    out[r["concept_id"]] = r
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv", required=True)
    ap.add_argument("--source", required=True)
    ap.add_argument("--artifact-base", required=True, help="pinned blob URL of the CSV")
    ap.add_argument("--vocab-zip", required=True)
    ap.add_argument("--vocab-member", default="CONCEPT.csv")
    ap.add_argument("--out-ranges", required=True)
    ap.add_argument("--out-units")
    a = ap.parse_args()

    with open(a.csv, encoding="utf-8-sig", newline="") as fh:
        rd = csv.DictReader(fh)
        recs = []
        for r in rd:
            recs.append((rd.line_num, r))
    wanted = set()
    for _, r in recs:
        wanted.add(r["conceptId"])
        if r.get("unitConceptId"):
            wanted.add(r["unitConceptId"])
        for u in (r.get("plausibleUnitConceptIds") or "").split(","):
            if u.strip():
                wanted.add(u.strip())
    voc = load_vocab(a.vocab_zip, a.vocab_member, wanted)

    def unit_note(uid):
        v = voc.get(uid)
        if uid == "-1":
            return "unit_concept_id=-1 (DQD sentinel: NULL unit_concept_id accepted)"
        if uid == "0":
            return "unit_concept_id=0 (OMOP 'No matching concept')"
        if v is None:
            return f"unit_concept_id={uid} ucum=? (not in vocab shard)"
        if v["vocabulary_id"] != "UCUM":
            return f"unit_concept_id={uid} vocab={v['vocabulary_id']} code={v['concept_code']}"
        return f"unit_concept_id={uid} ucum={v['concept_code']} omop_name={v['concept_name']}"

    def loinc_of(cid):
        v = voc.get(cid)
        return v["concept_code"] if v and v["vocabulary_id"] == "LOINC" else ""

    def concept_note(cid):
        v = voc.get(cid)
        if v is None:
            return "concept vocab=? (not in shard)"
        return f"concept vocab={v['vocabulary_id']} code={v['concept_code']}"

    ranges, units = [], []
    for ln, r in recs:
        art = f"{a.artifact_base}#L{ln}"
        lo, hi = r.get("plausibleValueLow", ""), r.get("plausibleValueHigh", "")
        if lo or hi:
            uid = r.get("unitConceptId", "")
            thr = f"thresholds low={r.get('plausibleValueLowThreshold','')}% high={r.get('plausibleValueHighThreshold','')}%"
            extra = "; ".join(x for x in (r.get("plausibleValueLowNotes"), r.get("plausibleValueHighNotes")) if x)
            ranges.append(dict(
                source=a.source, artifact=art, item_id=r["conceptId"], name=r["conceptName"],
                loinc=loinc_of(r["conceptId"]), kind="plausible",
                sex={"MALE": "M", "FEMALE": "F", "Male": "M", "Female": "F"}.get(r.get("plausibleGender") or "", ""),
                unit=r.get("unitConceptName", ""), low=lo, high=hi,
                raw=f"{r['cdmTableName']}.{r['cdmFieldName']},{r['conceptId']},{r['conceptName']},{uid},{r.get('unitConceptName','')},{lo},{hi}",
                note="; ".join(x for x in (unit_note(uid) if uid else "no unit_concept_id",
                                            concept_note(r["conceptId"]), thr, extra) if x)))
        pu = r.get("plausibleUnitConceptIds") or ""
        if pu:
            for uid in [u.strip() for u in pu.split(",") if u.strip()]:
                v = voc.get(uid)
                units.append(dict(
                    source=a.source, artifact=art, item_id=r["conceptId"], name=r["conceptName"],
                    loinc=loinc_of(r["conceptId"]), kind="plausible",
                    unit=(v["concept_name"] if v else ("(none: -1 sentinel)" if uid == "-1" else ("No matching concept" if uid == "0" else ""))),
                    raw=f"{r['cdmTableName']}.{r['cdmFieldName']},{r['conceptId']},plausibleUnitConceptIds={pu}",
                    note=f"allowed unit (plausibleUnitConceptIds; no numeric bounds); {unit_note(uid)}; {concept_note(r['conceptId'])}"))
    n = write_rows(a.out_ranges, ranges)
    print(f"{a.out_ranges}: {n} rows", file=sys.stderr)
    if a.out_units:
        n = write_rows(a.out_units, units)
        print(f"{a.out_units}: {n} rows", file=sys.stderr)


if __name__ == "__main__":
    main()
