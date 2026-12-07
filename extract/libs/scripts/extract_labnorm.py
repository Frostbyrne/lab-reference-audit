"""labNorm (CRAN, tanaylab): conversion formulas + sex-specific reference ranges.

Two artifacts:
  * CRAN 1.0.1 (current CRAN release, 2023-01-15): the shipped table is R/sysdata.rda (compiled
    closures). Its human-readable source is data-raw/quantile2feature.csv at git f4ddc404
    (2023-01-11, the last change before the 1.0.1 release). We verify that the HbA1c formula
    string in the shipped sysdata.rda matches that CSV.
  * GitHub HEAD e385b954 (DESCRIPTION Version 1.0.4, not on CRAN).
Direction (R/convert.R ln_convert_units): value_in_default_units = formula(value_in_listed_unit).
"""
import csv
import lzma
import tarfile

from common import fetch, formula_factor, gh_blob, gh_raw, num, row, sha256, write

REPO = "tanaylab/labNorm"
HEAD = "e385b954b52b42122977a47044f187fabb9f351c"
OLD = "f4ddc40415fe7d3a9a0ed49cabe59e67f26f931b"
CRAN_URL = "https://cran.r-project.org/src/contrib/labNorm_1.0.1.tar.gz"
PATH = "data-raw/quantile2feature.csv"


def parse(path, source, artifact_for_line, extra_note="", name_notes=None):
    rows = []
    with open(path, newline="", encoding="utf-8") as f:
        for i, r in enumerate(csv.DictReader(f)):
            line = i + 2
            art = artifact_for_line(line)
            units = [u.strip().strip('"') for u in r["units"].split("|")]
            convs = r["conversion"].split("|")
            default = r["default_units"]
            name = r["full_name"]
            item = f'{r["quantile_file"]}/{r["lab"]}'
            if len(units) != len(convs):
                rows.append(row(source=source, artifact=art, item_id=item, name=name, kind="factor",
                                factor_to=default, raw=f'units={r["units"]} conversion={r["conversion"]}',
                                note=f"unit list ({len(units)}) and formula list ({len(convs)}) lengths differ; " + extra_note))
                continue
            for u, c in zip(units, convs):
                if u == default and c.strip() in ("x", ""):
                    continue
                fac, fnote = formula_factor(c)
                notes = [n for n in (fnote, extra_note, (name_notes or {}).get(r["short_name"], "") if u != default else "") if n]
                if u == "":
                    notes.append("empty source-unit string in units list")
                if c.strip() and not ("x" in c or "X" in c):
                    notes.append("formula does not reference x (returns a constant)")
                rows.append(row(source=source, artifact=art, item_id=item, name=name, kind="factor",
                                unit=default, factor_from=u, factor_to=default, factor=fac,
                                raw=f"{u} -> {default}: {c.strip()}", note="; ".join(notes)))
            for sex, lo, hi in (("M", r["low_male"], r["high_male"]), ("F", r["low_female"], r["high_female"])):
                if num(lo) == "" and num(hi) == "":
                    continue
                nt = "reference range from labNorm data-raw/reference-ranges.csv (ABIM normal values per prepare-metadata.R)"
                if r.get("ukbb_units"):
                    nt += f'; ukbb_units={r["ukbb_units"]}'
                rows.append(row(source=source, artifact=art, item_id=item, name=name, kind="normal", sex=sex,
                                unit=default, low=num(lo), high=num(hi),
                                raw=f"low_{sex}={lo} high_{sex}={hi} default_units={default}",
                                note="; ".join(x for x in (nt, extra_note) if x)))
    return rows


def main():
    rows = []
    # CRAN 1.0.1
    tgz = fetch(CRAN_URL, "labNorm_1.0.1.tar.gz")
    tsha = sha256(tgz)
    with tarfile.open(tgz) as t:
        raw = lzma.decompress(t.extractfile("labNorm/R/sysdata.rda").read())
    assert b"10.929 * (x - 2.15)" in raw, "CRAN sysdata HbA1c formula changed"
    old = fetch(gh_raw(REPO, OLD, PATH), "labNorm_q2f_f4ddc404.csv")
    rows += parse(old, "labNorm 1.0.1 (CRAN)",
                  lambda ln: f"{CRAN_URL} (sha256 {tsha[:16]}) R/sysdata.rda; readable source {gh_blob(REPO, OLD, PATH, ln)}",
                  "values read from git source CSV of the CRAN 1.0.1 build",
                  {"Hemoglobin A1c": "shipped CRAN 1.0.1 sysdata.rda verified to contain closure 'function(x)  10.929 * (x - 2.15)' for mmol/mol->%; GitHub fixed it to 'x / 10.929 + 2.15' on 2023-03-02 (fb26ed32) but no CRAN release since"})
    # GitHub HEAD
    head = fetch(gh_raw(REPO, HEAD, PATH), "labNorm_q2f_e385b954.csv")
    rows += parse(head, "labNorm GitHub HEAD (1.0.4, unreleased)", lambda ln: gh_blob(REPO, HEAD, PATH, ln))
    write("labNorm", rows)


if __name__ == "__main__":
    main()
