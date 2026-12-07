"""Render site/index.html from verified.json and out/summary counts. Usage: python build_site.py"""
import csv, html, json, os
from collections import Counter
HERE = os.path.dirname(os.path.abspath(__file__))
V = json.load(open(os.path.join(HERE, 'verified.json')))
F = list(csv.DictReader(open(os.path.join(HERE, 'out/findings.csv'), encoding='utf-8')))
cnt = Counter((r.get('check'), r.get('classification')) for r in F)
checks = ['F1', 'F2', 'F3', 'F4']
classes = ['CONFIRMED', 'CONFIRMED-HISTORICAL', 'CONVENTION', 'UNRESOLVED']
NAMES = {'F1': 'Conversion factor', 'F2': 'Unit vs LOINC property', 'F3': 'Implausible range', 'F4': 'Sex direction'}
qa = ''.join(f"<tr><td>{c} {NAMES[c]}</td>" + ''.join(f"<td>{cnt[(c, k)]}</td>" for k in classes) + "</tr>" for c in checks)
pill = {'high': 'bad', 'medium': 'mid', 'low': 'ok'}
rows = ''.join(f"<tr><td><span class='pill {pill[v['sev']]}'>{v['sev']}</span></td><td>{html.escape(v['target'])}</td>"
               f"<td>{html.escape(v['what'])}</td><td>{html.escape(v['impact'])}</td></tr>" for v in V)
page = f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Lab Reference Audit</title><meta name="description" content="A hand-verified audit of reference ranges, units and conversion factors in open-source EHR, LIS and lab-data software.">
<style>:root{{--bg:#fbfaf8;--fg:#1d1d1b;--muted:#6b6862;--line:#e4e1db;--card:#fff;--accent:#2b5fab;--bad:#f6d9d6;--badf:#b3261e;--mid:#f8ead0;--midf:#8a5a00;--ok:#e3e9f3;--okf:#2b4f86}}
@media (prefers-color-scheme:dark){{:root{{--bg:#151513;--fg:#ecebe7;--muted:#a19d95;--line:#33322e;--card:#1d1d1a;--accent:#8db4ef;--bad:#4a1f1b;--badf:#f2a49c;--mid:#3d2f12;--midf:#f0c674;--ok:#1d2a3d;--okf:#9cbcf0}}}}
body{{margin:0;background:var(--bg);color:var(--fg);font:15px/1.55 system-ui,sans-serif}}main{{max-width:1100px;margin:0 auto;padding:32px 16px 80px}}
h1{{font-size:30px;margin:0 0 8px}}h2{{font-size:20px;margin:36px 0 10px}}p,li{{max-width:80ch}}a{{color:var(--accent)}}.muted{{color:var(--muted);font-size:13px}}
.scroll{{overflow-x:auto;border:1px solid var(--line);border-radius:8px;background:var(--card)}}table{{border-collapse:collapse;width:100%}}td,th{{padding:6px 8px;border-bottom:1px solid var(--line);font-size:13px;text-align:left;vertical-align:top}}
.pill{{padding:1px 7px;border-radius:10px;font-size:12px;font-weight:600}}.bad{{background:var(--bad);color:var(--badf)}}.mid{{background:var(--mid);color:var(--midf)}}.ok{{background:var(--ok);color:var(--okf)}}</style></head><body><main>
<h1>Lab Reference Audit</h1>
<p>Open-source EHRs, lab systems and research pipelines ship their own reference ranges, units and unit-conversion factors. This project checked 11,680 of those definitions, from the OpenMRS CIEL dictionary (as shipped in OpenMRS O3, Bahmni and PIH EMR), OpenELIS Global, OHDSI DQD, Synthea, HL7 FHIR examples and 22 clinical-data libraries. Each was compared with a checked table of 56 common analytes, with factors confirmed by NLM ucum-lhc and LOINC properties. Every error listed below was verified twice by hand against the source file at a pinned commit, the second time by an independent verifier asked to refute it.</p>
<p class="muted">{len(F)} flagged rows · {sum(1 for r in F if r.get('classification') == 'CONFIRMED')} confirmed rows · <a href="https://github.com/Frostbyrne/lab-reference-audit">repository</a> · Cite this project: see CITATION.cff</p>
<h2>Verified errors</h2>
<div class="scroll"><table><tr><th>Severity</th><th>Where</th><th>What is wrong</th><th>Consequence</th></tr>{rows}</table></div>
<h2>Automated checks and hand verification</h2>
<div class="scroll"><table><tr><th>Check</th><th>Confirmed</th><th>Confirmed (old release only)</th><th>Convention, not an error</th><th>Unresolved</th></tr>{qa}</table></div>
<p class="muted">"Convention" covers documented choices such as ammonia reported as N, the insulin 6.0 vs 6.945 pmol/µIU factor, and deliberate unit allow-lists. Each verdict is in <code>QA.md</code> and <code>out/findings.csv</code>. Upstream reports and their status are in <code>OUTREACH.md</code>.</p>
<h2>Important context</h2>
<p>Most of these are configuration or research-pipeline defaults that a deploying site may already override. Synthea and FHIR examples are not clinical data. The point is that values copied from shared dictionaries and libraries can silently mis-flag results or mis-scale exported data. Implementers should check their local reference ranges against their own laboratory's.</p>
<p class="muted">Designed and executed autonomously by an AI system (Claude, Anthropic). Code: MIT.</p>
</main></body></html>"""
os.makedirs(os.path.join(HERE, 'site'), exist_ok=True)
open(os.path.join(HERE, 'site/index.html'), 'w').write(page)
print('wrote site/index.html')
