#!/usr/bin/env node
// Cross-check every conversion factor in truth/analytes.csv with NLM's ucum-lhc (@lhncbc/ucum-lhc).
//
// Usage:  node check_factors.js [path/to/analytes.csv] [--write]
//   ucum-lhc is resolved normally (NODE_PATH works), or from $UCUM_LHC_DIR, e.g.
//   UCUM_LHC_DIR=/tmp/labref-truth/node_modules/@lhncbc/ucum-lhc node check_factors.js --write
// For each row it checks the primary conversion (conv_ucum -> si_ucum, factor_conv_to_si, using
// molar_mass_g_mol as molecularWeight when factor_type is molar, and `charge` for eq<->mol) and every
// entry in extra_conversions ("from>to=factor[@mw][#charge] [label]"). Also validates all UCUM codes.
// Arbitrary units ([IU]) cannot be converted by ucum-lhc; when both sides carry the same arbitrary
// unit it is replaced by `mol` (prefix arithmetic only) and the result is marked "surrogate".
// HbA1c (affine) is checked against the IFCC-NGSP master equation instead, and the script records
// what a naive UCUM %->mmol/mol conversion would (wrongly) give.
// With --write, fills columns ucum_lhc_factor and ucum_lhc_check in place. Exit code 1 on any FAIL.
'use strict';
const fs = require('fs');
const path = require('path');

function loadUcum() {
  const dir = process.env.UCUM_LHC_DIR;
  const mod = dir ? require(path.resolve(dir)) : require('@lhncbc/ucum-lhc');
  let version = '?';
  try {
    const pj = dir ? path.join(path.resolve(dir), 'package.json') : require.resolve('@lhncbc/ucum-lhc/package.json');
    version = JSON.parse(fs.readFileSync(pj, 'utf8')).version;
  } catch (e) { /* ignore */ }
  return { utils: mod.UcumLhcUtils.getInstance(), version };
}

// --- minimal RFC 4180 CSV ---
function parseCSV(text) {
  const rows = []; let row = []; let f = ''; let q = false;
  for (let i = 0; i < text.length; i++) {
    const c = text[i];
    if (q) {
      if (c === '"') { if (text[i + 1] === '"') { f += '"'; i++; } else q = false; }
      else f += c;
    } else if (c === '"') q = true;
    else if (c === ',') { row.push(f); f = ''; }
    else if (c === '\n') { row.push(f); rows.push(row); row = []; f = ''; }
    else if (c === '\r') { /* skip */ }
    else f += c;
  }
  if (f !== '' || row.length) { row.push(f); rows.push(row); }
  return rows;
}
const enc = (v) => (/[",\n\r]/.test(v) ? '"' + v.replace(/"/g, '""') + '"' : v);

function relErr(a, b) { return Math.abs(a - b) / Math.abs(b); }
const TOL = 1e-6; // both sides use the same M, so agreement must be essentially exact

function convert(U, from, to, mw, charge) {
  let f = from, t = to, surrogate = false;
  const arb = /\[[A-Za-z_]+\]/g;
  const fa = from.match(arb), ta = to.match(arb);
  if (fa && ta && fa.join() === ta.join()) { f = from.replace(arb, 'mol'); t = to.replace(arb, 'mol'); surrogate = true; }
  const opts = {};
  if (mw) opts.molecularWeight = mw;
  if (charge) opts.charge = charge;
  const r = U.convertUnitTo(f, 1, t, opts);
  return { status: r.status, val: r.toVal, msg: (r.msg || []).join(' '), surrogate };
}

function main() {
  const args = process.argv.slice(2);
  const write = args.includes('--write');
  const file = args.find((a) => !a.startsWith('--')) || path.join(__dirname, 'analytes.csv');
  const { utils: U, version } = loadUcum();
  const rows = parseCSV(fs.readFileSync(file, 'utf8'));
  const hdr = rows[0];
  const ix = Object.fromEntries(hdr.map((h, i) => [h, i]));
  let fails = 0, checks = 0;
  const report = [];

  for (const r of rows.slice(1)) {
    if (r.length < hdr.length) continue;
    const g = (k) => r[ix[k]];
    const id = g('analyte_id');
    const ftype = g('factor_type');
    const results = [];
    let primaryVal = '';

    // UCUM validity of all codes in the row
    const codes = new Set([g('conv_ucum'), g('si_ucum')]);
    for (const e of g('extra_conversions').split(';').map((s) => s.trim()).filter(Boolean)) {
      const m = e.match(/^(\S+?)>(\S+?)=/); if (m) { codes.add(m[1]); codes.add(m[2]); }
    }
    const invalid = [...codes].filter((c) => c && U.validateUnitString(c).status !== 'valid');
    if (invalid.length) results.push({ ok: false, txt: `invalid UCUM: ${invalid.join(',')}` });

    if (ftype.startsWith('affine')) {
      // IFCC-NGSP master equation; Diabetes Canada form and NGSP form must be mutual inverses.
      const toIFCC = (p) => 10.93 * p - 23.5;
      const toNGSP = (m) => 0.09148 * m + 2.152;
      let maxErr = 0;
      for (let p = 4; p <= 15.0001; p += 0.1) maxErr = Math.max(maxErr, Math.abs(toNGSP(toIFCC(p)) - p));
      const at7 = toIFCC(7);
      const naive = U.convertUnitTo('%', 7, 'mmol/mol');
      const ok = maxErr < 0.01 && Math.round(at7) === 53;
      results.push({ ok, txt: `AFFINE master-eq: 7.0% -> ${at7.toFixed(2)} mmol/mol (expect 53); round-trip max err ${maxErr.toFixed(4)} %-points over 4-15%; ucum-lhc naive %->mmol/mol gives 7% -> ${naive.toVal} (WRONG for HbA1c, shows it is not a unit conversion)` });
      const fr = U.convertUnitTo('%', 1, '1');
      results.push({ ok: Math.abs(fr.toVal - 0.01) < 1e-12, txt: `%->1 (fraction) = ${fr.toVal}` });
      primaryVal = 'affine';
    } else if (/calibration/.test(ftype)) {
      const r1 = convert(U, g('conv_ucum'), g('si_ucum'), Number(g('molar_mass_g_mol')) || undefined);
      results.push({ ok: true, txt: `N/A: ${g('conv_ucum')}->${g('si_ucum')} is an assay calibration convention (factor ${g('factor_conv_to_si')}), not a UCUM conversion; ucum-lhc says: ${r1.status}${r1.msg ? ' (' + r1.msg + ')' : ''}` });
      primaryVal = 'n/a';
    } else {
      const f = Number(g('factor_conv_to_si'));
      const molar = /molar/.test(ftype);
      const mw = molar ? Number(g('molar_mass_g_mol')) : undefined;
      const charge = g('charge') ? Number(g('charge')) : undefined;
      const c = convert(U, g('conv_ucum'), g('si_ucum'), mw, charge);
      checks++;
      if (c.status !== 'succeeded') results.push({ ok: false, txt: `primary ${g('conv_ucum')}->${g('si_ucum')}: ${c.status} ${c.msg}` });
      else {
        const e = relErr(c.val, f); primaryVal = c.val.toPrecision(8);
        results.push({ ok: e < TOL, txt: `primary ${g('conv_ucum')}->${g('si_ucum')}${mw ? ' @MW ' + mw : ''}${charge ? ' #' + charge : ''}: ucum ${c.val.toPrecision(8)} vs table ${f} (rel ${e.toExponential(1)})${c.surrogate ? ' [surrogate [IU]->mol]' : ''}` });
      }
    }

    for (const e of g('extra_conversions').split(';').map((s) => s.trim()).filter(Boolean)) {
      const m = e.match(/^(\S+?)>(\S+?)=([0-9.eE+-]+)(?:@([0-9.eE+-]+))?(?:#(\d+))?\s*(?:\[(.*)\])?$/);
      if (!m) { results.push({ ok: false, txt: `unparsable extra: ${e}` }); continue; }
      const [, from, to, fs_, mw, ch, label] = m;
      if (/no UCUM check/.test(label || '')) { results.push({ ok: true, txt: `skip ${from}->${to} (${label})` }); continue; }
      const c = convert(U, from, to, mw ? Number(mw) : undefined, ch ? Number(ch) : undefined);
      checks++;
      if (c.status !== 'succeeded') { results.push({ ok: false, txt: `extra ${from}->${to}: ${c.status} ${c.msg}` }); continue; }
      const er = relErr(c.val, Number(fs_));
      results.push({ ok: er < TOL, txt: `extra ${from}->${to}${mw ? ' @MW ' + mw : ''}${ch ? ' #' + ch : ''}: ucum ${c.val.toPrecision(8)} vs ${fs_} (rel ${er.toExponential(1)})` });
    }

    const nFail = results.filter((x) => !x.ok).length;
    fails += nFail;
    const verdict = `${nFail ? 'FAIL' : 'PASS'} [ucum-lhc ${version}] ` + results.map((x) => (x.ok ? '' : '!! ') + x.txt).join(' | ');
    report.push(`${id}: ${verdict}`);
    if (write) { r[ix['ucum_lhc_factor']] = String(primaryVal); r[ix['ucum_lhc_check']] = verdict; }
  }

  for (const line of report) console.log(line);
  console.log(`\n${checks} numeric conversions checked; ${fails} failing assertion(s).`);
  if (write) fs.writeFileSync(file, rows.map((r) => r.map(enc).join(',')).join('\n') + '\n');
  process.exit(fails ? 1 : 0);
}

main();
