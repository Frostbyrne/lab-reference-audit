#!/usr/bin/env bash
# Re-run every extract/libs extractor. Inputs are fetched (pinned URLs) into $LABREF_SCRATCH
# (default /tmp/labref-libs/cache, < 10 MB total) and deleted afterwards unless KEEP_CACHE=1.
# CPU pinning is optional: set LABREF_PIN="" to disable (e.g. in CI).
set -euo pipefail
cd "$(dirname "$0")"
export LABREF_SCRATCH="${LABREF_SCRATCH:-/tmp/labref-libs/cache}"
PIN="${LABREF_PIN-nice -n 19 taskset -c 6,7}"
if [ -n "$PIN" ] && ! command -v taskset >/dev/null 2>&1; then PIN="nice -n 19"; fi
for s in extract_labnorm.py extract_ricu.py extract_tables.py extract_code.py; do
  $PIN python3 "$s"
done
python3 validate.py
if [ "${KEEP_CACHE:-0}" != "1" ]; then rm -rf "$LABREF_SCRATCH"; fi
