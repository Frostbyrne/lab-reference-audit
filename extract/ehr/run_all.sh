#!/usr/bin/env bash
# Fetch pinned EHR/LIS artifacts into a scratch dir, stream-extract SPEC rows
# into ./out/, then delete the scratch downloads.
#   SCRATCH=/tmp/labref-ehr  (default)   KEEP=1 keeps downloads
#   NO_PIN=1 disables `nice -n 19 taskset -c 6,7` (e.g. on CI)
# Peak scratch use ~70 MB (CIEL zip 47 MB; its 504 MB JSON is never written).
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
SCRATCH="${SCRATCH:-/tmp/labref-ehr}"
DL="$SCRATCH/dl"; OE="$SCRATCH/oe"
mkdir -p "$DL" "$HERE/out"

if [[ -z "${NO_PIN:-}" ]] && command -v taskset >/dev/null; then RUN=(nice -n 19 taskset -c 6,7); else RUN=(); fi
PY="${PYTHON:-python3}"
if ! "$PY" -c 'import ijson' 2>/dev/null; then
  [[ -x "$SCRATCH/venv/bin/python" ]] || { python3 -m venv "$SCRATCH/venv"; "$SCRATCH/venv/bin/pip" -q install ijson; }
  PY="$SCRATCH/venv/bin/python"
fi

BAHMNI=361e8b588ea30c2f39ce23612f85d5888792b946
O3=cd44c6e7f9715222a226f60c91dd1e2aa728013e
PIH=e0147a37c322706e6134886c273579fcbd1f3ccb
OEC=075c003f1ba83011f729802205cc86e789162c06

CIEL_P=masterdata/configuration/ocl/CIEL_CIEL_v2024-07-26.2024-07-30_020742.zip
O3_P=configuration/backend_configuration/ocl/openmrs_BasicLabTests_v25_autoexpand-25.2025-11-19_081008.zip
PIH_P=content/configuration/backend_configuration/ocl/orgs_PIH_sources_PIH_1.8.78_2026-12-04_150530.zip

fetch() { # repo sha path out sha256
  local f="$DL/$4"
  if [[ -f "$f" ]] && echo "$5  $f" | sha256sum -c --quiet 2>/dev/null; then return; fi
  curl -sSfL -o "$f" "https://raw.githubusercontent.com/$1/$2/$3"
  echo "$5  $f" | sha256sum -c --quiet
}
fetch Bahmni/standard-config "$BAHMNI" "$CIEL_P" ciel.zip 3e83e4d801e9390625f6532834909273f55157fcebef8b808bbc067d37fd61d2
fetch openmrs/openmrs-content-referenceapplication-demo "$O3" "$O3_P" basiclab.zip 8b613aef093b62e92f44713ab76ae2fc5ebb9eab2bbf5816ffa30c282f3ed4f4
fetch PIH/openmrs-config-pihemr "$PIH" "$PIH_P" pih.zip ad9e0ed7801eb3d377f6d0e4b60e8ec6373e82456c9829552473e352bb643aa1

if [[ ! -d "$OE/.git" ]]; then
  git clone -q --filter=blob:none --no-checkout --depth 1 https://github.com/DIGI-UW/OpenELIS-Global-2.git "$OE"
fi
git -C "$OE" fetch -q --depth 1 origin "$OEC"
git -C "$OE" sparse-checkout set --no-cone /src/main/resources/liquibase/ /volume/configuration/backend/ /db/dbInit/
git -C "$OE" checkout -q "$OEC"

cd "$HERE"
GH=https://github.com
"${RUN[@]}" "$PY" -I ocl_export.py --zip "$DL/ciel.zip" --source "CIEL v2024-07-26 (Bahmni standard-config)" \
  --artifact "$GH/Bahmni/standard-config/blob/$BAHMNI/$CIEL_P" --out out/ciel_bahmni.csv
"${RUN[@]}" "$PY" -I ocl_export.py --zip "$DL/basiclab.zip" --source "OpenMRS O3 RefApp BasicLabTests v25" \
  --artifact "$GH/openmrs/openmrs-content-referenceapplication-demo/blob/$O3/$O3_P" --out out/openmrs_basiclabtests.csv
"${RUN[@]}" "$PY" -I ocl_export.py --zip "$DL/pih.zip" --source "PIH openmrs-config-pihemr OCL PIH 1.8.78" \
  --artifact "$GH/PIH/openmrs-config-pihemr/blob/$PIH/$PIH_P" --out out/pih_ocl.csv
"${RUN[@]}" "$PY" -I ocl_export.py --zip "$OE/volume/configuration/backend/ocl/oclLabCollection.zip" \
  --source "OpenELIS-Global-2 oclLabCollection" \
  --artifact "$GH/DIGI-UW/OpenELIS-Global-2/blob/$OEC/volume/configuration/backend/ocl/oclLabCollection.zip" \
  --out out/openelis_ocl_lab_collection.csv
"${RUN[@]}" "$PY" -I openelis.py --repo "$OE" --commit "$OEC" --out-dir out

if [[ -z "${KEEP:-}" ]]; then rm -rf "$DL" "$OE"; fi
