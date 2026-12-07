#!/bin/sh
# Rebuild extract/dataq/out/*.csv from pinned sources.
# Scratch: $SCRATCH (default /tmp/labref-dataq/dl), ~45 MB, deleted at the end unless KEEP=1.
# CPU pinning is optional: set PIN="" to disable (e.g. in CI).
set -eu
HERE=$(cd "$(dirname "$0")" && pwd)
OUT="$HERE/out"; mkdir -p "$OUT"
S=${SCRATCH:-/tmp/labref-dataq/dl}; mkdir -p "$S"
PIN=${PIN-"nice -n 19 taskset -c 6,7"}
PY="$PIN python3 -I"

DQD_SHA=321dc449ce201e2dfd446595ff6d8c16fc78f4d1      # tag v2.9.1
DQD_OLD_SHA=e5c3300f50bf0925d2526302ab230b89f7bbbb4c  # tag v1.4.1
EUN_SHA=3d349dcdd79cc346b8e36eb837e49feffe7f7497      # OHDSI/EunomiaDatasets main
SYN_SHA=0857400eacbbecc5a67c7d05740efa227d22db39      # synthetichealth/synthea master
FHIR_SHA=235434e4c9c6aff80b746d702362e5f742797765     # HL7/fhir master
RAW=https://raw.githubusercontent.com
get() { [ -s "$2" ] || curl -sfL --retry 3 -o "$2" "$1"; }

# --- DQD ---
get $RAW/OHDSI/DataQualityDashboard/$DQD_SHA/inst/csv/OMOP_CDMv5.4_Concept_Level.csv "$S/dqd.csv"
get $RAW/OHDSI/DataQualityDashboard/$DQD_OLD_SHA/inst/csv/OMOP_CDMv5.3.1_Concept_Level.csv "$S/old_v1.4.1.csv"
mkdir -p "$S/eunomia"
get $RAW/OHDSI/EunomiaDatasets/$EUN_SHA/datasets/Synthea27Nj/Synthea27Nj_5.4.zip "$S/eunomia/Synthea27Nj_5.4.zip"
$PY "$HERE/dqd.py" --csv "$S/dqd.csv" --source "DQD v2.9.1 (CDM v5.4)" \
  --artifact-base https://github.com/OHDSI/DataQualityDashboard/blob/$DQD_SHA/inst/csv/OMOP_CDMv5.4_Concept_Level.csv \
  --vocab-zip "$S/eunomia/Synthea27Nj_5.4.zip" --out-ranges "$OUT/dqd_v5.4.csv" --out-units "$OUT/dqd_v5.4_units.csv"
$PY "$HERE/dqd.py" --csv "$S/old_v1.4.1.csv" --source "DQD v1.4.1 (CDM v5.3.1, historical)" \
  --artifact-base https://github.com/OHDSI/DataQualityDashboard/blob/$DQD_OLD_SHA/inst/csv/OMOP_CDMv5.3.1_Concept_Level.csv \
  --vocab-zip "$S/eunomia/Synthea27Nj_5.4.zip" --out-ranges "$OUT/dqd_v1.4.1_historical.csv"

# --- Synthea ---
mkdir -p "$S/synthea"
gh api "repos/synthetichealth/synthea/git/trees/$SYN_SHA?recursive=1" \
  --jq '.tree[]|select(.type=="blob" and (.path|startswith("src/main/resources/modules/")) and (.path|endswith(".json")))|.path' |
while IFS= read -r p; do o="$S/synthea/${p#src/main/resources/modules/}"; mkdir -p "$(dirname "$o")"; get "$RAW/synthetichealth/synthea/$SYN_SHA/$p" "$o"; done
get $RAW/synthetichealth/synthea/$SYN_SHA/src/main/resources/biometrics.yml "$S/biometrics.yml"
$PY "$HERE/synthea.py" --modules-dir "$S/synthea" --sha $SYN_SHA --biometrics "$S/biometrics.yml" --out "$OUT/synthea.csv"

# --- HL7 FHIR build examples ---
# Fetch every source/** XML/JSON whose name contains "example", plus non-conformance files
# (excludes codesystem/valueset/structuredefinition/searchparameter/IG/opdef/conceptmap/list/notes/intro/header/footer, invariant-tests).
gh api "repos/HL7/fhir/git/trees/$FHIR_SHA?recursive=1" > "$S/fhirtree.json"
python3 -I - "$S/fhirtree.json" > "$S/fhir_paths.txt" <<'PY'
import json, re, sys
t = json.load(open(sys.argv[1])); assert not t["truncated"]
skip = re.compile(r'(codesystem|valueset|structuredefinition|searchparameter|implementationguide|operationdefinition|conceptmap|bundle-.*-search-params|.*-spreadsheet|.*-notes|.*-introduction|.*-header|.*-footer|list-)')
for x in t["tree"]:
    p = x["path"]; b = p.split("/")[-1]
    if x["type"] != "blob" or not p.startswith("source/") or not p.endswith((".xml", ".json")):
        continue
    if "example" in p.lower() or ("/invariant-tests/" not in p and not skip.match(b)):
        print(p)
PY
while IFS= read -r p; do o="$S/fhirsrc/$p"; mkdir -p "$(dirname "$o")"; get "$RAW/HL7/fhir/$FHIR_SHA/$(printf '%s' "$p" | sed 's/ /%20/g')" "$o" || echo "FAIL $p" >&2; done < "$S/fhir_paths.txt"
$PY "$HERE/fhir_examples.py" --root "$S/fhirsrc" --sha $FHIR_SHA --out "$OUT/fhir_examples.csv"

# --- MIMIC-IV demo 2.2 (ODbL) ---
mkdir -p "$S/mimic"
for f in d_labitems labevents patients; do get https://physionet.org/files/mimic-iv-demo/2.2/hosp/$f.csv.gz "$S/mimic/$f.csv.gz"; done
(cd "$S/mimic" && sha256sum -c - <<'SUMS'
72ea5f020469fd24543bd98ab3bd0a4f645a5a4b7802d9d52af20d736f9d76db  d_labitems.csv.gz
d51a4cf1ea63245abe7d544b0d50a928e9ee2ec5eb9a5ce85500aed0bd6c6dfc  labevents.csv.gz
59dcc6cd8450ddf03ad32cc7d76e41caa4c9633541715987f590c74835cf6fae  patients.csv.gz
SUMS
)
$PY "$HERE/mimic_demo.py" --labevents "$S/mimic/labevents.csv.gz" --d-labitems "$S/mimic/d_labitems.csv.gz" \
  --patients "$S/mimic/patients.csv.gz" --out "$OUT/mimic_iv_demo.csv"

[ "${KEEP:-0}" = 1 ] || rm -rf "$S"
