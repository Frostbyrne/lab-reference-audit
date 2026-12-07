#!/usr/bin/env python3
"""Look up every LOINC code that appears in extract/*/out/*.csv on tx.fhir.org (same method as
truth/loinc_lookup.py) and cache PROPERTY/SYSTEM/COMPONENT in cache/loinc_rows.json. Resumable."""
import re, csv, glob, json, os, sys, time
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, 'truth'))
from loinc_lookup import lookup
out = os.path.join(HERE, 'cache', 'loinc_rows.json')
res = json.load(open(out)) if os.path.exists(out) else {}
codes = set()
for f in glob.glob(os.path.join(HERE, 'extract/*/out/*.csv')):
    for r in csv.DictReader(open(f, encoding='utf-8')):
        txt = r['loinc'] + ' ' + ' '.join(m for m in re.findall(r'loinc_other=([^;]*)', r['note']))
        codes.update(re.findall(r'(?<![\w-])(\d{1,6}-\d)(?![\w-])', txt))
todo = sorted(c for c in codes if c not in res or (not res[c].get('found') and 'error' in res[c] and 'HTTP 4' not in res[c]['error']))
print(len(codes), 'codes,', len(todo), 'to fetch', flush=True)
for i, c in enumerate(todo):
    try:
        res[c] = lookup(c)
    except Exception as e:
        res[c] = {'code': c, 'found': False, 'error': repr(e)[:200]}
    if i % 50 == 0:
        json.dump(res, open(out, 'w'), indent=0); print(i, flush=True)
    time.sleep(0.25)
res['_meta'] = {'server': 'https://tx.fhir.org/r4', 'retrieved': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())}
json.dump(res, open(out, 'w'), indent=0)
print('done')
