#!/usr/bin/env python3
"""labref-audit checker: map every extracted row (extract/*/out/*.csv, SPEC.md schema) to a truth analyte
(truth/analytes.csv) and flag

  F1 conversion factors that differ from the truth factor by >1% (with a likely cause)
  F2 units not commensurate with the LOINC PROPERTY
  F3 implausible range bounds for the stated unit (scale slip, low>high, negative, excludes normal values)
  F4 sex-specific ranges whose M/F direction is reversed
  F5 cross-project outliers for the same analyte+unit+kind (lower severity)

Outputs: out/findings.csv, out/summary.md, out/mapping.csv (every row -> analyte + method), out/unmatched.csv.
Stdlib only. Unit parsing: units.py (table-driven; factors cross-checked against ucum-lhc via truth/).
LOINC PROPERTY/SYSTEM/COMPONENT for codes outside truth/: cache/loinc_rows.json (cache_loinc.py, tx.fhir.org).
Hand-QA verdicts are kept in qa_verdicts.csv (key -> classification) and merged into findings.csv.
"""
import csv, glob, json, math, os, re, statistics, sys, collections
from units import parse_unit, KAT_PER_U

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, 'out')
SKIP_FILES = set()

# ----------------------------------------------------------------------------------------------- truth
CHARGE = {'sodium': 1, 'potassium': 1, 'chloride': 1, 'bicarbonate': 1, 'calcium': 2, 'calcium_ion': 2, 'magnesium': 2}
IU_ANALYTES = {'tsh', 'insulin'}
CAT_ANALYTES = {'alt', 'ast', 'alp', 'ggt', 'ldh', 'ck', 'lipase'}
# analytes where a negative value is impossible: all 56 truth analytes are concentrations/counts/fractions
INSULIN_PMOL_PER_UIU_ML = 6.0  # truth (Knopp 2019); 6.945 legacy = convention


def fnum(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def load_truth():
    T = {}
    for r in csv.DictReader(open(os.path.join(HERE, 'truth/analytes.csv'), encoding='utf-8')):
        a = r['analyte_id']
        loincs = {}
        for m in re.finditer(r'([\d]+-\d)\(([^,]+),([^,]+),', r['loinc_codes']):
            loincs[m.group(1)] = (m.group(2), m.group(3))
        sexdir = None
        ss = r['ri_sex_specific']
        mm = re.search(r'M[^:]*:\s*<?([\d.]+)(?:-([\d.]+))?', ss)
        ff = re.search(r'F[^:]*:\s*<?([\d.]+)(?:-([\d.]+))?', ss)
        if mm and ff:
            mh = float(mm.group(2) or mm.group(1)); fh = float(ff.group(2) or ff.group(1))
            ml = float(mm.group(1)) if mm.group(2) else None; fl = float(ff.group(1)) if ff.group(2) else None
            if mh > fh * 1.05 or (ml and fl and ml > fl * 1.05 and mh >= fh):
                sexdir = 'M>F'
            elif fh > mh * 1.05 or (ml and fl and fl > ml * 1.05 and fh >= mh):
                sexdir = 'F>M'
        T[a] = dict(
            id=a, name=r['analyte'], conv=parse_unit(r['conv_ucum']), si=parse_unit(r['si_ucum']),
            conv_label=r['conv_unit'], si_label=r['si_unit'],
            M=fnum(r['molar_mass_g_mol']), factor=fnum(r['factor_conv_to_si']),
            pl=fnum(r['plausible_low_si']), ph=fnum(r['plausible_high_si']),
            rl=fnum(r['ri_low_si']), rh=fnum(r['ri_high_si']), sexdir=sexdir, sex_text=ss, loincs=loincs,
            slip=r['slip_ratios'])
    # ldh: ri 120-250 OK; hba1c conv/si units special
    return T


T = load_truth()
TRUTH_LOINC = {c: (a, p, s) for a, d in T.items() for c, (p, s) in d['loincs'].items()}
LOINC_CACHE = {}
for p in (os.path.join(HERE, 'truth/loinc_lookup.json'), os.path.join(HERE, 'cache/loinc_rows.json')):
    if os.path.exists(p):
        for k, v in json.load(open(p, encoding='utf-8')).items():
            if isinstance(v, dict) and v.get('found'):
                LOINC_CACHE[k] = v

# ----------------------------------------------------------------------------------------------- units per analyte
HB_IDS = {'hb', 'mch', 'mchc'}


def base(aid, u):
    """Express unit u for analyte aid in a common base: returns (kind, multiplier) or None."""
    if u is None:
        return None
    d = T.get(aid, {}) if aid else {}
    M = d.get('M')
    if aid in HB_IDS:
        M = 16114.5
    if u.dim == 'mass/vol':
        if aid == 'albumin' or aid == 'total_protein' or M is None or aid in ('ntprobnp',):
            return ('massc', u.scale) if not (aid == 'albumin' and False) else None
        return ('molc', u.scale / M)
    if u.dim == 'mol/vol':
        if aid == 'albumin' and M:
            return ('massc', u.scale * M)
        if aid == 'ntprobnp' and M:
            return ('massc', u.scale * M)
        return ('molc', u.scale)
    if u.dim == 'eq/vol':
        z = CHARGE.get(aid)
        return ('molc', u.scale / z) if z else None
    if u.dim == 'cat/vol':
        if aid in IU_ANALYTES:
            return ('iu', u.scale / KAT_PER_U)
        return ('cat', u.scale)
    if u.dim == 'iu/vol':
        if aid in CAT_ANALYTES:
            return ('cat', u.scale * KAT_PER_U)
        if aid == 'insulin':      # convention: 1 uIU/mL = 6.00 pmol/L -> 1 IU/L = 6e-9 mol/L
            return ('molc', u.scale * INSULIN_PMOL_PER_UIU_ML * 1e-9)
        return ('iu', u.scale)
    if u.dim == 'num/vol':
        return ('num', u.scale)
    if u.dim == 'frac':
        return ('frac', u.scale)
    if u.dim == 'mol/mol':
        return ('molfrac', u.scale)
    if u.dim == 'vol':
        return ('vol', u.scale)
    if u.dim == 'mass':
        return ('amt', u.scale / M) if M else ('mass', u.scale)
    if u.dim == 'mol':
        return ('amt', u.scale)
    if u.dim == 'pressure':
        return ('pressure', u.scale)
    return None


def conv_factor(aid, uf, ut):
    """Multiplier taking a value in uf to ut for analyte aid (None if not commensurate)."""
    if uf is None or ut is None:
        return None
    if uf.dim == ut.dim and not (uf.dim in ('cat/vol', 'iu/vol')):
        return uf.scale / ut.scale
    bf, bt = base(aid, uf), base(aid, ut)
    if bf and bt and bf[0] == bt[0]:
        return bf[1] / bt[1]
    return None


def hba1c_to_ifcc(v, u):
    """HbA1c value in unit u -> IFCC mmol/mol (master equation)."""
    if u is None:
        return None
    if u.dim == 'mol/mol':
        return v * u.scale * 1000
    if u.dim == 'frac':
        ngsp = v * u.scale * 100
        return (ngsp - 2.152) / 0.09148
    return None


def to_si(aid, v, u):
    if v is None:
        return None
    if aid == 'hba1c':
        return hba1c_to_ifcc(v, u)
    f = conv_factor(aid, u, T[aid]['si'])
    return None if f is None else v * f


# ----------------------------------------------------------------------------------------------- mapping
BLOOD_SYS = {'Ser/Plas', 'Ser', 'Plas', 'Bld', 'BldA', 'BldV', 'BldC', 'BldCo', 'BldMV', 'Ser/Plas/Bld', 'RBC',
             'Bld/Ser/Plas', 'BldCV', 'BldCoA', 'BldCoV', 'Plas/Bld', 'Ser/Bld', 'PPP'}
# LOINC COMPONENT (exact, case-insensitive) -> analyte, for codes outside truth/; SYSTEM must be blood-type
COMPONENT = {
    'sodium': 'sodium', 'potassium': 'potassium', 'chloride': 'chloride', 'bicarbonate': 'bicarbonate',
    'carbon dioxide': 'bicarbonate', 'carbon dioxide, total': 'bicarbonate', 'glucose': 'glucose', 'urea': 'urea',
    'urea nitrogen': 'bun', 'creatinine': 'creatinine', 'urate': 'uric_acid', 'calcium': 'calcium',
    'calcium.ionized': 'calcium_ion', 'magnesium': 'magnesium', 'phosphate': 'phosphate', 'albumin': 'albumin',
    'protein': 'total_protein', 'bilirubin.total': 'bili_total', 'bilirubin.glucuronidated': 'bili_direct',
    'bilirubin.direct': 'bili_direct', 'bilirubin.glucuronidated+bilirubin.albumin bound': 'bili_direct',
    'alanine aminotransferase': 'alt', 'aspartate aminotransferase': 'ast', 'alkaline phosphatase': 'alp',
    'gamma glutamyl transferase': 'ggt', 'lactate dehydrogenase': 'ldh', 'creatine kinase': 'ck', 'triacylglycerol lipase': 'lipase',
    'cholesterol': 'chol_total', 'cholesterol.in hdl': 'hdl', 'cholesterol.in ldl': 'ldl', 'triglyceride': 'tg',
    'hemoglobin': 'hb', 'hematocrit': 'hct', 'erythrocytes': 'rbc', 'leukocytes': 'wbc', 'platelets': 'plt',
    'erythrocyte mean corpuscular volume': 'mcv', 'erythrocyte mean corpuscular hemoglobin': 'mch',
    'erythrocyte mean corpuscular hemoglobin concentration': 'mchc', 'hemoglobin a1c/hemoglobin.total': 'hba1c',
    'lactate': 'lactate', 'ammonia': 'ammonia', 'thyrotropin': 'tsh', 'thyroxine.free': 't4_free', 'thyroxine': 't4_total',
    'triiodothyronine.free': 't3_free', 'triiodothyronine': 't3_total', 'cortisol': 'cortisol', 'testosterone': 'testosterone',
    'estradiol': 'estradiol', 'cobalamins': 'b12', 'vitamin b12': 'b12', 'folate': 'folate', 'ferritin': 'ferritin',
    'iron': 'iron', 'c reactive protein': 'crp', 'troponin i.cardiac': 'ctni', 'troponin t.cardiac': 'ctnt',
    'natriuretic peptide.b prohormone n-terminal': 'ntprobnp', 'insulin': 'insulin',
}
# COMPONENT/PROPERTY combinations that are a different measurand from the analyte
COMPONENT_PROP_OK = {'hb': {'MCnc', 'SCnc'}, 'hct': {'VFr', 'NFr'}, 'calcium': {'MCnc', 'SCnc'}, 'glucose': {'MCnc', 'SCnc'},
                     'hba1c': {'MFr', 'SFr', 'MFr.DF', 'NFr'}}

QUANT_PROPS = {'MCnc', 'SCnc', 'CCnc', 'ACnc', 'NCnc', 'VFr', 'MFr', 'NFr', 'SFr', 'EntMeanVol', 'EntMass', 'EntMCnc', 'MSCnc', 'EntSub'}
EXCL = re.compile(r'urin|\burine|\bcsf\b|cerebrospinal|fluid|stool|f(a)?eces|faecal|fecal|\b24\s*h|/creat|creatinine ratio|'
                  r'\bratio\b|pleural|ascit|peritoneal|synovial|amniotic|sweat|drain|dialys|gastric|saliva|semen|vitreous|'
                  r'bronch|clearance|excretion|fractional|\bdose\b|infusion|\brate\b|administered|challenge|tolerance|'
                  r'post[- ]?(dose|prandial)|\b(1|2|3|one|two)[- ]?h(ou)?r|\bpoint of care\b.*urine|gradient|\bdelta\b|change|'
                  r'\bmax\b|\bmin\b|\bmean of\b|velocity|index|antibod|\bab\b|igg|igm|\bgene\b|mutation|percentile|z-?score|'
                  r'binding capacity|tibc|saturation|transferrin|capacity|kinetic|\bwater\b|\bair\b|\bsoil\b|/100|per 100|\[presence\]|'
                  r'\[interpretation\]|\[titer\]|\[quintile\]|\[ratio\]|crystal|poor plasma|mean volume|in red blood cells|corrected for|'
                  r'management indicator|mean blood|mean value|estimated from|\bd-lactate|isoenzyme|dehydrogenase [1-5]\b|'
                  r'other source|miction|liquor|\band\b|\bpanel\b', re.I)

ALIAS = [  # (analyte, include regex, extra exclude regex or None) -- first match wins; reviewed in QA.md
    ('hba1c', r'a1c|glycated h(a)?emoglobin|glycosylated h(a)?emoglobin|h(é|e)moglobine glyqu', None),
    ('mchc', r'\bmchc\b|\bccmh\b|mean (corpuscular|cell) h(a)?emoglobin conc|concentration corpusculaire moyenne', None),
    ('mch', r'\bmch\b|\btcmh\b|mean (corpuscular|cell) h(a)?emoglobin(?! conc)|teneur corpusculaire moyenne', None),
    ('mcv', r'\bmcv\b|\bvgm\b|mean (corpuscular|cell|cell\'s) volume', None),
    ('hdl', r'\bhdl\b|high[- ]density lipoprotein chol', r'non[- ]?hdl|ratio|ldl/hdl|chol/hdl|tc/hdl'),
    ('ldl', r'\bldl\b|low[- ]density lipoprotein chol', r'vldl|ratio|/hdl|particle|size'),
    ('tg', r'triglycerid|\btrig\b|\btg\b', None),
    ('chol_total', r'cholest(e)?rol', r'hdl|ldl|vldl|idl|\bester|ratio|high[- ]density|low[- ]density|percentile'),
    ('bun', r'urea[ _]nitrogen|\bbun\b|\bblood urea\b', None),
    ('urea', r'\bur(e|é)e?\b|\burea\b|ur(é|e)mie', r'nitrogen|\bbun\b|breath'),
    ('creatinine', r'cr(e|é)atinin', r'kinase|clearance|ratio|/creat|creatinine/|phosph|\bmax'),
    ('uric_acid', r'uric acid|\burate\b|acide urique|\buric\b', None),
    ('calcium_ion', r'calcium\.ioni[sz]ed|calcium \(ioni[sz]ed\)|ioni[sz]ed calcium|calcium[, ]+ioni[sz]ed|free calcium|\bica\b|calcium ion|ca\+\+|ca2\+', r'total'),
    ('calcium', r'\bcalcium\b|\bcalc[ée]mie\b|ca2\+ total', r'ioni[sz]|free|channel|oxalate|score|blocker|carbonate|gluconate|chloride'),
    ('magnesium', r'magn(e|é)sium|magn(e|é)s(e|é)mie', r'sulfate|sulphate'),
    ('phosphate', r'phosph(ate|orus|orous)|phosphore|phosphor\b|\bphos\b', r'phosphatase|alkaline|kinase|creatine|pyridox|ribos|glycer'),
    ('albumin', r'\balbumin|albumine', r'micro|prealbumin|globulin|a/g|ratio|creatinine|/(prot|creat|glob)|bone'),
    ('total_protein', r'total protein|protein[, ]+total|prot(e|é)ines? totales|prot(e|é)inemie|\bprotides\b|^protein$|serum protein', r'urin|creatinine|/(prot|creat|glob)|albumin|electrophoresis|fraction'),
    ('bili_direct', r'direct bilirubin|bilirubin[,;.]? *direct|bilirubin\.conjugated|bilirubin \(conjugated|bilirubin[, ]+conjugated|conjugated bilirubin|bilirubine (directe|conjugu)', r'indirect|unconjugated|non'),
    ('bili_total', r'bilirubin|bilirubine', r'direct|conjugated|indirect|neonatal|transcutaneous'),
    ('alt', r'\balt\b|\balat\b|alanine (amino)?transferase|\bsgpt\b|\bgpt\b|transaminases? gpt|alanine aminotransférase', None),
    ('ast', r'\bast\b|\basat\b|aspar?tate (amino)?transferase|\bsgot\b|\bgot\b|transaminases? got|aspartate aminotransférase', None),
    ('alp', r'alkaline phosphat(ase|e)|phosphatase, alkaline|\balk ?phos\b|\balp\b|phosphatases? alcalines?|\bpal\b', r'bone|isoenzyme|placental'),
    ('ggt', r'gamma[- ]?glutamyl|\bggt\b|\bgamma[- ]?gt\b|\bγ-?gt\b', None),
    ('ldh', r'lactate dehydrogenase|lactic dehydrogenase|\bldh\b|\bld\b|lactico-?d(e|é)shydrog', r'isoenzyme'),
    ('ck', r'creatine (phospho)?kinase|\bck\b|\bcpk\b|creatine kinase', r'\bmb\b|-mb|isoenzyme|\bbb\b|\bmm\b'),
    ('lipase', r'\blipase\b', r'lipoprotein'),
    ('lactate', r'lact(ate|ic acid)\b|\blactate\b|lactat', r'dehydrogenase'),
    ('ammonia', r'ammonia|ammoniak|ammoni(é|e)mie', None),
    ('glucose', r'glucose|glyc(e|é)mie|blood sugar|\bglu\b|\bglucemia\b', r'glucose-6|g6pd|dehydrogenase|tolerance|challenge|\bpost\b'),
    ('sodium', r'\bsodium\b|\bnatr(ium|émie|emie)\b|\bna\b|\bna\+', r'bicarbonate|chloride|valproate|heparin|citrate|fluoride|excret'),
    ('potassium', r'\bpotassium\b|\bkali(um|émie|emie)\b|\bk\+|^k$|\(k\)', r'chloride|citrate'),
    ('chloride', r'\bchlorid(e|es)\b|\bchlorure|\bchlor(é|e)mie\b|\bcl\b|\bcl-', r'potassium|sodium|calcium|methylene|vinyl'),
    ('bicarbonate', r'bicarbonate|\bhco3\b|total co2|\btco2\b|co2,? total|carbon dioxide|\bco2 content\b|^co2$|\(co2\)',
     r'pco2|partial pressure|end[- ]?tidal|etco2|sodium'),
    ('hb', r'h(a)?emoglobin|h(é|e)moglobine|\bhgb\b|\bhb\b', r'a1c|glyc|fetal|\bf\b|plasma|free|mean|urine|electrophoresis|variant|'
     r'\ba2\b|\ba1\b|oxy|carboxy|\bmet|saturation|\bs\b|\bc\b|\be\b|\bh\b|distribution|reticulocyte|ret-?he|chr|ratio|derivative|sulf|mch'),
    ('hct', r'h(a)?ematocrit|h(é|e)matocrite|packed cell volume|\bhct\b|\bpcv\b', None),
    ('rbc', r'\brbcs\b|red blood cell|erythrocyte|\brbc\b|globules rouges|h(é|e)maties|^gr$', r'urine|hpf|distribution|rdw|morph|nucleated|'
     r'fragment|sediment|sedimentation|\besr\b|mean|volume|folate|cholinesterase|antibod|width|inclusion|\bcsf\b|fluid|%'),
    ('wbc', r'\bwbcs\b|white blood cell|leu(k|c)ocyte|\bwbc\b|globules blancs|\bgb\b', r'urine|hpf|esterase|sediment|fluid|\bcsf\b|stool|'
     r'differential|%|cast|clump'),
    ('plt', r'\bplts\b|platelet|thrombocyte|plaquette|\bplt\b', r'mean platelet volume|\bmpv\b|distribution|aggregat|antibod|function|crit|'
     r'large|immature|clump|transfus|heparin|factor'),
    ('tsh', r'\btsh\b|thyroid stimulating hormone|thyrotropin|thyr(é|e)ostimuline', r'receptor|antibod|trab|tsi'),
    ('t4_free', r'free t4|\bft4\b|thyroxine \(t4\),? free|free thyroxine|thyroxine[, ]+free|t4 libre|\bflt4\b|t4,? free', None),
    ('t3_free', r'free t3|\bft3\b|triiodothyronine \(t3\),? free|free triiodothyronine|triiodothyronine[, ]+free|t3 libre|t3,? free', None),
    ('t4_total', r'\bt4\b|thyroxine', r'free|libre|uptake|index|binding'),
    ('t3_total', r'\bt3\b|triiodothyronine', r'free|libre|uptake|reverse|\brt3\b|resin'),
    ('cortisol', r'cortisol', r'free|salivary|urin|hydro|suppression|stim'),
    ('testosterone', r'testost(e|é)rone', r'free|bioavailable|libre|ratio|weak'),
    ('estradiol', r'(o)?estradiol|\be2\b', r'free|ethinyl'),
    ('b12', r'vit(amin)? ?b ?12|cobalamin|\bb12\b', r'holo|transcobalamin|binding'),
    ('folate', r'folate|folic acid|\bfolates?\b', r'rbc|red (blood )?cell|erythrocyte|receptor'),
    ('ferritin', r'ferritin', None),
    ('iron', r'\biron\b|\bfer s(é|e)rique\b|\bsideremia\b|\bfe\b', r'binding|tibc|saturation|ferritin|deficien|stain|stores|marrow|chelat'),
    ('crp', r'c[- ]?reactive protein|\bcrp\b|\bhs-?crp\b|prot(e|é)ine c r(e|é)active', None),
    ('ctni', r'troponin[ -]?i\b|\bctni\b|\btni\b|\bhs-?tni\b', None),
    ('ctnt', r'troponin[ -]?t\b|\bctnt\b|\btnt\b|\bhs-?tnt\b', None),
    ('ntprobnp', r'nt[- ]?pro[- ]?bnp|n-terminal pro', None),
    ('insulin', r'^insulin\b|\binsulin(e)?( level| serum| plasma|, serum|, plasma)|serum insulin|insulin \[', r'like|igf|antibod|dose|rate|drip|infusion|pump|glargine|lispro|aspart|resistance|sensitivity|c-peptide'),
]
ALIAS_C = [(a, re.compile(i, re.I), re.compile(x, re.I) if x else None) for a, i, x in ALIAS]

PROP_FROM_NAME = [(r'\[Mass/volume\]', 'MCnc'), (r'\[Moles/volume\]', 'SCnc'), (r'\[Enzymatic activity/volume\]', 'CCnc'),
                  (r'\[#/volume\]', 'NCnc'), (r'\[Units/volume\]', 'ACnc'), (r'\[Volume Fraction\]', 'VFr'),
                  (r'\[Entitic volume\]', 'EntMeanVol'), (r'\[Entitic mass\]', 'EntMass'), (r'\[Mass Fraction\]', 'MFr'),
                  (r'\[Moles/mass\]', 'SCnt'), (r'\[Mass/mass\]', 'MCnt'), (r'\[Presence\]', 'PrThr'), (r'\[Moles/time\]', 'SRat'),
                  (r'\[Mass/time\]', 'MRat'), (r'\[Pressure\]', 'PPres'), (r'\[Partial pressure\]', 'PPres'),
                  (r'\[Arbitrary concentration\]', 'ACnc')]


def name_prop(name):
    for p, prop in PROP_FROM_NAME:
        if re.search(p, name, re.I):
            return prop
    return None


def map_name(name):
    n = name or ''
    n2 = re.sub(r'\s+', ' ', n)
    # system words in LOINC-style names
    if EXCL.search(n2):
        return None
    for a, inc, exc in ALIAS_C:
        if inc.search(n2) and not (exc and exc.search(n2)):
            return a
    return None


def loinc_map_type(r):
    m = re.search(r'loinc_map_type=([A-Z-]+)', r['note'])
    return m.group(1) if m else None


def map_row(r):
    """-> (analyte or None, method, loinc_property or None)"""
    fl = re.search(r'fluid=([^;]*)', r['note'])
    if fl and fl.group(1).strip() not in ('Blood',):   # MIMIC d_labitems.fluid: only blood specimens map
        return None, 'fluid=%s (not blood)' % fl.group(1).strip(), None
    code = (r['loinc'] or '').strip()
    mtype = loinc_map_type(r)
    loose = mtype is not None and mtype != 'SAME-AS'
    prop = None
    a_l = None
    how = None
    if code in TRUTH_LOINC:
        a_l, prop, sysm = TRUTH_LOINC[code]
        how = 'loinc(truth)'
    elif code in LOINC_CACHE:
        c = LOINC_CACHE[code]
        prop = c.get('PROPERTY')
        comp = (c.get('COMPONENT') or '').strip().lower()
        sysm = c.get('SYSTEM') or ''
        a = COMPONENT.get(comp)
        if a and sysm == 'RBC' and a not in ('mcv', 'mch', 'mchc'):
            a = None
        if a and prop not in QUANT_PROPS:
            a = None
        if a and sysm in BLOOD_SYS and (a not in COMPONENT_PROP_OK or prop in COMPONENT_PROP_OK[a]) \
                and (c.get('SCALE_TYP') in (None, 'Qn')):
            a_l, how = a, 'loinc(component)'
        else:
            how = 'loinc(other measurand)'
    elif code:
        how = 'loinc(unknown code)'
    np_ = name_prop(r['name'])
    if prop is None and np_:
        prop = np_
    if a_l and not loose:
        return a_l, how, prop
    # no LOINC, unknown LOINC, or loose (BROADER/NARROWER) OCL map: name decides
    if code and how == 'loinc(other measurand)' and not loose:
        return None, how, prop
    a_n = map_name(r['name'])
    if a_n:
        return a_n, ('name' + ('; loose loinc ' + mtype if loose else '')), (prop if not loose else None)
    if a_l and loose:
        return None, 'loose loinc only (%s -> %s); name unmatched' % (mtype, a_l), None
    return None, how or 'name unmatched', (prop if not loose else None)


# ----------------------------------------------------------------------------------------------- read rows
def read_rows():
    rows = []
    for f in sorted(glob.glob(os.path.join(HERE, 'extract/*/out/*.csv'))):
        rel = os.path.relpath(f, HERE)
        for i, r in enumerate(csv.DictReader(open(f, encoding='utf-8'))):
            r['_file'] = rel
            r['_line'] = i + 2
            rows.append(r)
    return rows


def lineage(r):
    s = r['source']
    if s.startswith(('CIEL', 'OpenMRS O3', 'PIH')):
        return 'CIEL-family'
    if 'N3C' in s or 'ConvertUnitHarmonization2DQD' in s:
        return 'N3C-family'
    if s.startswith(('mimic3-benchmarks', 'MIMIC_Extract')):
        return 'mimic3-benchmarks-family'
    if s.startswith('labNorm'):
        return 'labNorm'
    if s.startswith('DQD'):
        return 'DQD'
    if s.startswith('OpenELIS'):
        return 'OpenELIS'
    return s.split('@')[0].split(' ')[0]


def g(x):
    return '%.4g' % x if x is not None else ''


# ----------------------------------------------------------------------------------------------- F1
def diagnose_factor(aid, actual, expected, uf, ut):
    q = actual / expected
    lq = math.log10(q)
    if abs(actual * expected - 1) < 0.02 and abs(expected - 1) > 0.05:
        return 'inverse used (actual = 1/expected)', 'ERROR'
    k = round(lq)
    if k != 0 and abs(lq - k) < 0.01:
        cause = 'x10^%d decimal/prefix slip' % k
        if abs(k) == 1 and uf and uf.dim == 'mass/vol':
            cause += ' (g/dL vs g/L or mg/dL vs mg/L mixed)'
        if abs(k) == 3:
            cause += ' (1000x: e.g. umol vs mmol, /uL vs /mL, ng/mL vs ng/L)'
        return cause, 'ERROR'
    if aid in ('bun', 'urea') and (abs(q / 2.1438 - 1) < 0.02 or abs(q * 2.1438 - 1) < 0.02):
        return 'urea vs BUN (urea-nitrogen) mass basis mixed (x2.144)', 'ERROR'
    if aid in HB_IDS and (abs(q / 4 - 1) < 0.02 or abs(q * 4 - 1) < 0.02):
        return 'Hb tetramer vs monomer molar mass (4x)', 'ERROR'
    if aid == 'ammonia' and abs(q / (17.031 / 14.007) - 1) < 0.02:
        return 'ammonia as-N basis (0.714) vs NH3 basis (0.587): convention', 'CONVENTION'
    if aid == 'ammonia' and abs(q / (17.031 / 14.007) ** -1 - 1) < 0.02:
        return 'ammonia NH3 basis vs as-N: convention', 'CONVENTION'
    if aid == 'ammonia' and abs(q - 0.59 / 0.58716) < 0.02:
        return 'ammonia rounding', 'CONVENTION'
    if aid == 'insulin' and (abs(q / (6.945 / 6) - 1) < 0.02 or abs(q * (6.945 / 6) - 1) < 0.02):
        return 'insulin 6.945 vs 6.00 pmol/L per uIU/mL: contested calibration convention', 'CONVENTION'
    if aid == 'lactate' and abs(q - 1) < 0.015:
        return 'lactate anion vs lactic-acid basis (1.2%): convention', 'CONVENTION'
    if aid == 'phosphate' and (abs(q / (30.974 / 94.971) - 1) < 0.02 or abs(q * (30.974 / 94.971) - 1) < 0.02):
        return 'phosphate PO4 basis (94.97) used instead of P (30.97): 3.07x', 'ERROR'
    if aid in CHARGE and CHARGE[aid] == 2 and (abs(q / 2 - 1) < 0.02 or abs(q * 2 - 1) < 0.02):
        return 'mEq vs mmol (valence 2) mixed', 'ERROR'
    if aid in ('calcium', 'magnesium') and (abs(q * expected * expected / 2 - 1) < 0.03 or abs(q * expected * expected * 2 - 1) < 0.03):
        return 'inverse used together with mEq/mmol (valence 2) confusion', 'ERROR'
    M = T.get(aid, {}).get('M') if aid else None
    if aid in HB_IDS:
        M = 16114.5
    if M and uf and ut and {uf.dim, ut.dim} & {'mol/vol', 'eq/vol', 'mol'} and {uf.dim, ut.dim} & {'mass/vol', 'mass'}:
        # mass -> mol factor ~ 1/M ; mol -> mass ~ M
        impl = M / q if uf.dim in ('mass/vol', 'mass') else M * q
        return 'wrong molar mass (implies M = %.4g g/mol vs %.4g)' % (impl, M), 'ERROR'
    return 'other (ratio %.4g)' % q, 'ERROR'


def eval_formula(expr, x):
    e = expr.replace('^', '**')
    if not re.fullmatch(r'[\dx\s+\-*/().e]+', e):
        return None
    try:
        return eval(e, {'__builtins__': {}}, {'x': x})
    except Exception:
        return None


def check_factor(r, aid, F):
    uf, ut = parse_unit(r['factor_from']), parse_unit(r['factor_to'])
    fac = fnum(r['factor'])
    if aid == 'hba1c' and uf and ut and {uf.dim, ut.dim} <= {'frac', 'mol/mol'} and uf.dim != ut.dim:
        m = re.search(r':\s*([^;]+)$', r['raw']) or re.search(r'formula:\s*([^;]+)', r['note'])
        expr = m.group(1).strip() if m else None
        if fac is not None:
            expr = 'x*%r' % fac
        if not expr:
            return 'formula not found'
        if uf.dim == 'mol/mol':   # mmol/mol -> %
            xin = 53.0 / (uf.scale * 1000); want = 7.0 * 0.01 / ut.scale
        else:
            xin = 7.0 * 0.01 / uf.scale; want = 53.0 / (ut.scale * 1000)
        got = eval_formula(expr, xin)
        if got is None:
            return 'formula not evaluable: ' + expr
        if abs(got / want - 1) > 0.02:
            F.append(finding(r, aid, 'F1', 'HbA1c formula "%s" (%s -> %s) maps %g to %.4g' % (expr, r['factor_from'], r['factor_to'], xin, got),
                             '%g -> %g (IFCC = 10.93*NGSP - 23.50; NGSP = 0.09148*IFCC + 2.152)' % (xin, want), 'high',
                             cause='affine formula applied in the wrong direction' if abs(eval_formula(expr, want) / xin - 1) < 0.05 or got > 100 else 'other', cls_hint='ERROR'))
        return 'ok'
    if fac is None and 'returns a constant' in r['note']:
        m = re.search(r'formula:\s*([^;]+)', r['note'])
        F.append(finding(r, aid, 'F1', 'conversion %s -> %s is the constant formula "%s": every converted value becomes that constant'
                         % (r['factor_from'], r['factor_to'], m.group(1).strip() if m else '?'),
                         'x (identity)' if (uf and ut and conv_factor(aid, uf, ut) == 1) else 'a multiplier of x', 'high',
                         cause='constant formula (x missing)', cls_hint='ERROR'))
        return 'ok'
    if fac is None or uf is None or ut is None:
        return 'unparsed'
    exp = conv_factor(aid, uf, ut)
    # basis annotations that change the measurand: urea vs BUN, FEU vs DDU
    def tag(raw):
        t = raw.lower()
        if 'bun' in t or 'urea nitrogen' in t:
            return 'BUN'
        if 'urea' in t:
            return 'UREA'
        if 'feu' in t or 'fibrinogen equivalent' in t:
            return 'FEU'
        if 'ddu' in t:
            return 'DDU'
        return ''
    tf, tt = tag(r['factor_from']), tag(r['factor_to'])
    mc = re.search(r'measurement_concept_name="([^"]*)"', r['note'])
    if tf == '' and tt in ('FEU', 'DDU') and mc:   # plain unit: basis is the measurement concept's
        tf = 'FEU' if re.search(r'\bFEU\b', mc.group(1)) else ('DDU' if re.search(r'\bDDU\b', mc.group(1)) else '')
    if exp is not None and {tf, tt} == {'BUN', 'UREA'} and uf.dim == ut.dim == 'mass/vol':
        exp = exp * (2.1437853 if tf == 'BUN' else 1 / 2.1437853)
    if exp is not None and (tf, tt) in (('', 'FEU'), ('', 'DDU'), ('DDU', 'FEU'), ('FEU', 'DDU')):
        return 'ambiguous FEU/DDU basis'
    if exp is None and aid is None and uf.dim != ut.dim:
        return 'needs analyte'
    if exp is None:
        return 'not commensurate'
    if exp == 0:
        return 'bad'
    rel = fac / exp - 1
    if abs(rel) > 0.01:
        cause, cls = diagnose_factor(aid, fac, exp, uf, ut)
        mt = re.search(r'multiplier_type=(\w+)', r['note'])
        if mt and mt.group(1) in ('unit_typo', 'missing_numerator'):
            cause, cls = 'declared relabel (multiplier_type=%s): multiplier 1 by design, assumes the source unit label is a typo' % mt.group(1), 'CONVENTION'
        sev = 'low' if cls == 'CONVENTION' else ('high' if abs(math.log(fac / exp)) > math.log(1.2) else 'medium')
        F.append(finding(r, aid, 'F1', 'factor %s -> %s = %.6g; differs by %+.1f%% (ratio %.4g); likely cause: %s'
                         % (r['factor_from'], r['factor_to'], fac, rel * 100, fac / exp, cause),
                         '%.6g' % exp + (' (via M=%g)' % (16114.5 if aid in HB_IDS else T[aid]['M']) if aid and uf.dim != ut.dim and T[aid]['M'] else ''),
                         sev, cause=cause, cls_hint=cls))
    return 'ok'


# ----------------------------------------------------------------------------------------------- F2
PROP_DIMS = {'MCnc': {'mass/vol'}, 'SCnc': {'mol/vol', 'eq/vol'}, 'CCnc': {'cat/vol', 'iu/vol'},
             'ACnc': {'iu/vol', 'arb/vol', 'cat/vol'}, 'NCnc': {'num/vol'}, 'VFr': {'frac'}, 'MFr': {'frac'},
             'NFr': {'frac'}, 'SFr': {'mol/mol', 'frac'}, 'EntMeanVol': {'vol'}, 'EntVol': {'vol'}, 'EntMass': {'mass'},
             'EntMCnc': {'mass/vol'}, 'EntSub': {'mol'}, 'PPres': {'pressure'}, 'MCnt': {'mass/mass'}, 'RelMCnc': {'frac'},
             'MRto': {'frac', 'mass/mass'}, 'SRto': {'frac', 'mol/mol'}}


def check_f2(r, aid, prop, F):
    if not prop or prop not in PROP_DIMS:
        return
    for col in ('unit',) if r['kind'] != 'factor' else ():
        u = parse_unit(r[col])
        if u is None:
            continue
        if u.dim in PROP_DIMS[prop]:
            continue
        # conventions that are not errors
        if prop == 'MFr' and aid == 'hba1c' and u.dim == 'mol/mol':
            pass
        # HbA1c IFCC mmol/mol coded on an MFr code is a property mismatch, keep
        sev = 'medium'
        F.append(finding(r, aid, 'F2', 'unit "%s" (%s) on LOINC %s with PROPERTY %s' % (r[col], u.dim, r['loinc'] or '(from name)', prop),
                         'a %s unit (%s)' % (prop, '/'.join(sorted(PROP_DIMS[prop]))), sev, cause='unit/property mismatch', cls_hint='ERROR'))


# ----------------------------------------------------------------------------------------------- F3
SEX_HORMONE = {'testosterone', 'estradiol', 'ferritin', 'cortisol', 'tsh', 'insulin', 'folate', 'b12', 't3_free', 't4_free', 't3_total', 't4_total'}
CAND_UNITS = {
    'mass/vol': ['g/L', 'g/dL', 'mg/dL', 'mg/L', 'ug/dL', 'ug/L', 'ng/dL', 'pg/mL', 'ng/L', 'mg/mL', 'pg/dL'],
    'mol/vol': ['mol/L', 'mmol/L', 'umol/L', 'nmol/L', 'pmol/L'],
    'eq/vol': ['meq/L'],
    'num/vol': ['10^3/uL', '10^6/uL', '/uL', '10^3/mL', '10^9/uL'],
    'frac': ['%', '1'], 'cat/vol': ['U/L', 'ukat/L', 'U/mL'], 'iu/vol': ['mIU/L', 'IU/L', 'uIU/L'],
    'vol': ['fL'], 'mass': ['pg'], 'mol': ['fmol'], 'mol/mol': ['mmol/mol'],
}


def scale_rep(lo, hi):
    if lo is not None and hi is not None and lo > 0 and hi > 0:
        return math.sqrt(lo * hi)
    if hi is not None and hi > 0:
        return hi
    if lo is not None and lo > 0:
        return lo
    return None


def explain(aid, lo, hi, u, target):
    """Find an alternative unit in which the raw bounds sit at the truth RI scale."""
    best = None
    pools = []
    for dims in CAND_UNITS.values():
        pools += dims
    for cu in pools + [T[aid]['conv_label'], T[aid]['si_label']]:
        pu = parse_unit(cu)
        if pu is None or (u and pu.dim == u.dim and abs(pu.scale / u.scale - 1) < 1e-9):
            continue
        l2, h2 = to_si(aid, lo, pu), to_si(aid, hi, pu)
        if l2 is None and h2 is None:
            continue
        s = scale_rep(l2, h2)
        if s is None:
            continue
        d = abs(math.log(s / target))
        if best is None or d < best[0]:
            best = (d, cu)
    if best and best[0] < math.log(1.6):
        return best[1]
    return None


def check_f3(r, aid, F):
    lo, hi = fnum(r['low']), fnum(r['high'])
    if lo is None and hi is None:
        return
    kind = r['kind']
    is_tox = 'toxicity grade' in r['note']
    if lo is not None and hi is not None and lo > hi and kind != 'factor':
        F.append(finding(r, aid, 'F3', 'low %s > high %s' % (r['low'], r['high']), 'low <= high', 'high', cause='low>high', cls_hint='ERROR'))
    if aid is None:
        return
    if (lo is not None and lo < 0) or (hi is not None and hi < 0):
        F.append(finding(r, aid, 'F3', 'negative bound (%s..%s) for a non-negative quantity' % (r['low'], r['high']), '>= 0', 'medium', cause='negative', cls_hint='ERROR'))
        return
    u = parse_unit(r['unit'])
    if u is None:
        return
    d = T[aid]
    l_si, h_si = to_si(aid, lo, u), to_si(aid, hi, u)
    if l_si is None and h_si is None:
        return  # not commensurate -> F2 territory
    pl, ph, rl, rh = d['pl'], d['ph'], d['rl'], d['rh']
    if aid == 'hba1c':
        pl, ph, rl, rh = 9.0, 250.0, 16.0, 39.0
    si = d['si_label']
    rng = '%s..%s %s = %s..%s %s' % (r['low'], r['high'], r['unit'], g(l_si), g(h_si), si)
    ri_txt = 'typical RI %s-%s %s; plausible %s-%s %s' % (g(rl), g(rh), si, g(pl), g(ph), si)
    rep = scale_rep(l_si, h_si)
    ri_rep = scale_rep(rl, rh) if (lo or 0) > 0 or hi is None else rh
    young = fnum(r['age_high']) is not None and fnum(r['age_high']) <= 18
    # (a) bounds outside the physiological envelope by a large factor
    big = None
    if l_si is not None and ph and l_si > ph * 1.5:
        big = 'low bound %s %s exceeds plausible max %s' % (g(l_si), si, g(ph))
    elif h_si is not None and pl and h_si > 0 and h_si < pl / 1.5:
        big = 'high bound %s %s below plausible min %s' % (g(h_si), si, g(pl))
    elif h_si is not None and ph and h_si > ph * 30 and kind in ('normal', 'generated'):
        big = 'high bound %s %s is >30x plausible max %s' % (g(h_si), si, g(ph))
    if big:
        alt = explain(aid, lo, hi, u, ri_rep) if ri_rep else None
        F.append(finding(r, aid, 'F3', '%s: %s%s' % (rng, big, ('; values fit the RI if the unit were %s' % alt) if alt else ''),
                         ri_txt, 'high', cause='unit/scale slip' + (' (fits %s)' % alt if alt else ''), cls_hint='ERROR'))
        return
    if kind == 'generated' and rep and ri_rep and h_si is not None:
        s = rep / ri_rep
        if s < 1 / 30 or s > 30:
            alt = explain(aid, lo, hi, u, ri_rep)
            F.append(finding(r, aid, 'F3', '%s (generated values) sits %.3gx the typical RI scale%s' % (rng, s, ('; values fit the RI if the unit were %s' % alt) if alt else ''),
                             ri_txt, 'medium', cause='generator range implausible' + (' (fits %s)' % alt if alt else ''), cls_hint='ERROR'))
        return
    if is_tox:
        return
    if kind == 'normal' and rep and ri_rep and not young:
        s = rep / ri_rep
        if s > 4 or s < 0.25:
            alt = explain(aid, lo, hi, u, ri_rep)
            if alt or s > 8 or s < 0.125:
                F.append(finding(r, aid, 'F3', '%s sits %.3gx the typical RI scale%s' % (rng, s, ('; values fit the RI if the unit were %s' % alt) if alt else ''),
                                 ri_txt, 'high' if alt else 'medium', cause='unit/scale slip' + (' (fits %s)' % alt if alt else ''), cls_hint='ERROR'))
                return
        # shifted normal range: excludes a large part of the typical RI
        if rl is not None and rh is not None and l_si is not None and h_si is not None and rh > rl:
            mid = (rl + rh) / 2
            w = rh - rl
            if l_si > rh or h_si < rl:
                alt = explain(aid, lo, hi, u, ri_rep)
                F.append(finding(r, aid, 'F3', '%s does not overlap the typical RI%s' % (rng, ('; values fit the RI if the unit were %s' % alt) if alt else ''),
                                 ri_txt, 'medium', cause='range shifted' + (' (fits %s)' % alt if alt else ''), cls_hint='ERROR'))
            elif (l_si - rl > 0.6 * w or rh - h_si > 0.6 * w) and not r['sex'] and aid not in SEX_HORMONE and aid != 'hba1c':
                F.append(finding(r, aid, 'F3', '%s: reference range is shifted and excludes >60%% of the typical RI width (would flag common normal values)' % rng,
                                 ri_txt, 'low', cause='range shifted', cls_hint='ERROR'))
    elif kind in ('absolute', 'plausible', 'critical') and rl is not None and rh is not None:
        # envelope / critical limits that would reject or alarm on normal values
        w = 0.25 * (rh - rl)
        if kind == 'critical':
            # a critical low above the RI low (+margin) or a critical high below the RI high (-margin) alarms on normal values
            bad = (l_si is not None and l_si > rl + w) or (h_si is not None and h_si < rh - w)
        else:
            bad = (h_si is not None and h_si < rh - w) or (l_si is not None and l_si > rl + w)
        if bad and not young:
            alt = explain(aid, lo, hi, u, scale_rep(rl, rh))
            F.append(finding(r, aid, 'F3', '%s (%s) would %s values inside the typical RI%s' % (rng, kind, 'alarm on' if kind == 'critical' else 'reject', ('; fits if unit were %s' % alt) if alt else ''),
                             ri_txt, 'medium', cause='limit inside normal range', cls_hint='ERROR'))


# ----------------------------------------------------------------------------------------------- F4
def check_f4(rows_mapped, F):
    groups = collections.defaultdict(dict)
    for r, aid in rows_mapped:
        if r['sex'] not in ('M', 'F') or aid is None or T[aid]['sexdir'] is None or r['kind'] != 'normal':
            continue
        lo, hi = fnum(r['low']), fnum(r['high'])
        if lo is None and hi is None:
            continue
        ah = fnum(r['age_high'])
        if ah is not None and ah <= 14:
            continue
        key = (r['source'], r['artifact'].split('#')[0], r['item_id'], r['unit'], r['kind'], r['age_low'], r['age_high'])
        groups[key][r['sex']] = r
    for key, d in groups.items():
        if 'M' not in d or 'F' not in d:
            continue
        m, f = d['M'], d['F']
        aid = m['_aid']
        ml, mh, fl, fh = fnum(m['low']), fnum(m['high']), fnum(f['low']), fnum(f['high'])
        want = T[aid]['sexdir']
        def gt(a, b):
            return a is not None and b is not None and a > b
        if want == 'M>F':
            rev = (gt(fh, mh) or (mh == fh and gt(fl, ml))) and not gt(mh, fh) and not gt(ml, fl)
        else:
            rev = (gt(mh, fh) or (mh == fh and gt(ml, fl))) and not gt(fh, mh) and not gt(fl, ml)
        if not rev:
            # partial reversal: one bound in the wrong direction by >5% (other bound in the right direction)
            if want == 'M>F':
                part = (fl is not None and ml and fl > ml * 1.05) or (fh is not None and mh and fh > mh * 1.05)
            else:
                part = (ml is not None and fl and ml > fl * 1.05) or (mh is not None and fh and mh > fh * 1.05)
            if part:
                F.append(finding(m, aid, 'F4', 'partially reversed: M %s-%s vs F %s-%s %s (%s expected; %s)' % (m['low'], m['high'], f['low'], f['high'], m['unit'], want, T[aid]['sex_text']),
                                 'male and female ranges in the %s direction' % want, 'low', cause='sex ranges partially reversed', cls_hint='ERROR',
                                 extra_item='%s / F row %s' % (m['item_id'], f['_file'] + ':' + str(f['_line']))))
        if rev:
            F.append(finding(m, aid, 'F4', 'M %s-%s vs F %s-%s %s: %s expected (%s)' % (m['low'], m['high'], f['low'], f['high'], m['unit'], want, T[aid]['sex_text']),
                             'male and female ranges in the %s direction' % want, 'medium', cause='sex ranges swapped/reversed', cls_hint='ERROR',
                             extra_item='%s / F row %s' % (m['item_id'], f['_file'] + ':' + str(f['_line']))))


# ----------------------------------------------------------------------------------------------- F5
def check_f5(rows_mapped, F):
    groups = collections.defaultdict(list)
    for r, aid in rows_mapped:
        if aid is None or r['kind'] not in ('normal', 'plausible', 'absolute', 'critical') or 'toxicity grade' in r['note']:
            continue
        if fnum(r['age_high']) is not None and fnum(r['age_high']) <= 18:
            continue
        u = parse_unit(r['unit'])
        if u is None:
            continue
        lo, hi = fnum(r['low']), fnum(r['high'])
        if lo is None and hi is None:
            continue
        ukey = '%s@%g' % (u.dim, u.scale)
        groups[(aid, ukey, r['kind'])].append(r)
    for (aid, ukey, kind), rs in groups.items():
        by_lin = collections.defaultdict(list)
        for r in rs:
            by_lin[lineage(r)].append(r)
        if len(by_lin) < 3:
            continue
        for side in ('low', 'high'):
            vals = {}
            for lin, lr in by_lin.items():
                v = [fnum(x[side]) for x in lr if fnum(x[side]) is not None]
                if v:
                    vals[lin] = statistics.median(v)
            if len(vals) < 3:
                continue
            med = statistics.median(vals.values())
            for r in rs:
                v = fnum(r[side])
                if v is None:
                    continue
                if med == 0:
                    off = v > 0 and kind == 'normal' and side == 'low' and False
                else:
                    off = v / med > (1.5 if kind == 'normal' else 5) or v / med < (1 / 1.5 if kind == 'normal' else 0.2) if v > 0 else (kind == 'normal' and side == 'high')
                if off:
                    F.append(finding(r, aid, 'F5', '%s %s = %s %s vs cross-project median %s (%d lineages)' % (kind, side, r[side], r['unit'], g(med), len(vals)),
                                     'about %s' % g(med), 'low', cause='cross-project outlier', cls_hint='OUTLIER'))


# ----------------------------------------------------------------------------------------------- findings
def finding(r, aid, check, details, expected, sev, cause='', cls_hint='', extra_item=None):
    return dict(source=r['source'], artifact=r['artifact'], item_id=extra_item or r['item_id'], name=r['name'], loinc=r['loinc'],
                check=check, details=details, expected=expected, severity=sev, analyte=aid or '', kind=r['kind'], sex=r['sex'],
                unit=r['unit'], low=r['low'], high=r['high'], factor=r['factor'], raw=r['raw'][:200], cause=cause, auto=cls_hint,
                row='%s:%d' % (r['_file'], r['_line']), map_method=r.get('_how', ''))


def fkey(f):
    return '%s|%s|%s' % (f['check'], f['row'], f['details'][:60])


def main():
    rows = read_rows()
    F = []
    mapped = []
    unmatched = []
    stats = collections.Counter()
    fstat = collections.Counter()
    mapping_out = []
    for r in rows:
        aid, how, prop = map_row(r)
        r['_aid'], r['_how'] = aid, how
        mapping_out.append(dict(row='%s:%d' % (r['_file'], r['_line']), source=r['source'], item_id=r['item_id'], name=r['name'],
                                loinc=r['loinc'], unit=r['unit'], kind=r['kind'], analyte=aid or '', method=how, loinc_property=prop or ''))
        stats['mapped' if aid else 'unmatched'] += 1
        if not aid:
            unmatched.append(r)
        mapped.append((r, aid))
        if r['kind'] == 'factor':
            st = check_factor(r, aid, F)
            fstat[st] += 1
        else:
            check_f2(r, aid, prop, F)
            check_f3(r, aid, F)
    check_f4(mapped, F)
    check_f5(mapped, F)
    # merge QA verdicts
    qa = {}
    qp = os.path.join(HERE, 'qa_verdicts.csv')
    if os.path.exists(qp):
        for q in csv.DictReader(open(qp, encoding='utf-8')):
            qa[q['key']] = q
    os.makedirs(OUT, exist_ok=True)
    cols = ['source', 'artifact', 'item_id', 'name', 'loinc', 'check', 'details', 'expected', 'severity',
            'classification', 'qa_note', 'existing_issue', 'analyte', 'kind', 'sex', 'unit', 'low', 'high', 'factor', 'cause', 'row', 'map_method', 'raw', 'key']
    with open(os.path.join(OUT, 'findings.csv'), 'w', newline='', encoding='utf-8') as fh:
        w = csv.DictWriter(fh, fieldnames=cols, extrasaction='ignore')
        w.writeheader()
        for f in sorted(F, key=lambda f: (f['check'], f['source'], f['row'])):
            k = fkey(f)
            f['key'] = k
            q = qa.get(k)
            if q:
                f['classification'] = q['classification']; f['qa_note'] = q['qa_note']; f['existing_issue'] = q.get('existing_issue', '')
                if q.get('severity'):
                    f['severity'] = q['severity']
            elif f['check'] == 'F5':
                f['classification'] = 'OUTLIER (not hand-verified)'
            else:
                f['classification'] = 'UNREVIEWED'
            w.writerow(f)
    with open(os.path.join(OUT, 'mapping.csv'), 'w', newline='', encoding='utf-8') as fh:
        w = csv.DictWriter(fh, fieldnames=list(mapping_out[0]))
        w.writeheader(); w.writerows(mapping_out)
    with open(os.path.join(OUT, 'unmatched.csv'), 'w', newline='', encoding='utf-8') as fh:
        w = csv.writer(fh)
        w.writerow(['row', 'source', 'item_id', 'name', 'loinc', 'unit', 'kind', 'reason'])
        for r in unmatched:
            w.writerow(['%s:%d' % (r['_file'], r['_line']), r['source'], r['item_id'], r['name'], r['loinc'], r['unit'], r['kind'], r['_how']])
    write_summary(rows, F, stats, fstat, qa)
    print(stats, fstat, collections.Counter(f['check'] for f in F))


SUMMARY_TAIL = "**Pipeline.** `python3 check.py` (findings) -> `python3 qa.py` (hand-QA verdicts into `qa_verdicts.csv`, writes `QA.md`) -> `python3 check.py` (merge). Stdlib only. `cache_loinc.py` looked up all 1,181 LOINC codes in the rows on tx.fhir.org (1,163 found, LOINC 2.83) into `cache/loinc_rows.json`.\n\n**Mapping.** A row maps to an analyte by (1) a truth LOINC code; (2) a looked-up LOINC whose COMPONENT is in a reviewed table, whose SYSTEM is a blood system and whose PROPERTY is quantitative; (3) for rows without LOINC, or OCL rows whose LOINC map is BROADER/NARROWER-THAN, a reviewed alias regex table with exclusions (urine, CSF, ratios, challenge tests, isoenzymes, ...). A known LOINC for another measurand blocks name matching. MIMIC rows map only when `fluid=Blood`. 4,134 of 11,680 rows map; all unmatched rows and the reason are in `out/unmatched.csv`.\n\n**Units.** `units.py` is a table-driven UCUM-style parser for the 561 unit strings present (UCUM codes, OMOP long names, `x10E3/uL`, `10^3/mL`, `UI/L`, ...). It does not use ucum-lhc; its scale factors reproduce the truth factors, which were themselves verified with ucum-lhc 8.0.1. Annotations that change the measurand (urea vs BUN, FEU vs DDU) are handled explicitly. IU = U for enzymes; U = IU for TSH/insulin.\n\n**Checks.** F1: |factor/truth - 1| > 1%, with a diagnosed cause. Analyte-agnostic unit maps are checked for pure scale. F2: unit dimension vs LOINC PROPERTY, only for SAME-AS or direct LOINC codes, never for loose OCL maps. F3: bounds outside the plausible envelope (x1.5); normal ranges more than 4x off the RI scale (with a search for the unit that would explain them); normal ranges that do not overlap the RI or are shifted by more than 60% of its width; envelope/critical limits that would reject or alarm on values inside the RI (25% margin); generated ranges more than 30x off the RI scale; low > high; negative bounds. Paediatric rows (age_high <= 18) are skipped. F4: M/F ranges of the same item/age band against the truth direction (full or partial reversal). F5: per analyte+unit+kind, one vote per lineage (CIEL/O3/PIH = 1, N3C-derived = 1, mimic3/MIMIC_Extract = 1), needs at least 3 lineages, and flags values more than 1.5x (normal) or 5x (envelopes) from the median.\n\n**Limitations.**\n- Only the 56 truth analytes are range-checked; analyte-agnostic unit maps are checked for scale only. Leads outside the truth set were not adjudicated: OpenELIS differential %/absolute swap, CD4 % valid 0-5000, labNorm CRP/vitamin D, AUMCdb MCH x0.016113 and HiRID MCHC x0.16114 in ricu. The ricu leads need the source unit, which ricu does not state and which needs credentialed data.\n- The RIs are typical adult intervals. Shifted-range flags are judged by hand; PIH ALP 80-306 is left UNRESOLVED because it may be paediatric.\n- 434 factor rows are not checkable: formulas, temperature, rates, time units, unparsed units. Another 251 are analyte-agnostic cross-dimension rows.\n- The Bahmni CIEL zip (47 MB) was not re-fetched. CIEL-only concepts 161503, 161504 and 166038 rest on the extractor's ijson read; 166038 is corroborated by its verified PIH copy 12987. The O3 and PIH exports were re-read at their pins.\n- Existing-issue search covers GitHub issues where enabled. Not searched: HL7 FHIR (GitHub issues disabled; HL7 Jira not searched), OpenMRS Talk (blocks automated search) and the PIH repo (search refused).\n- F5 outliers are not hand-verified.\n"


def write_summary(rows, F, stats, fstat, qa):
    by = collections.Counter((f['check'], f.get('classification', '')) for f in F)
    checks = ['F1', 'F2', 'F3', 'F4', 'F5']
    classes = sorted({c for _, c in by})
    L = ['# labref-audit: checker summary', '',
         'Generated by `check.py` from %d extracted rows (%d mapped to one of %d truth analytes, %d unmatched; see `out/mapping.csv`, `out/unmatched.csv`).'
         % (len(rows), stats['mapped'], len(T), stats['unmatched']), '',
         'Factor rows: ' + ', '.join('%s %d' % kv for kv in sorted(fstat.items())) + '.', '',
         '## Findings by check and hand-QA classification', '',
         '| check | ' + ' | '.join(classes) + ' | total |', '|---|' + '---|' * (len(classes) + 1)]
    for c in checks:
        L.append('| %s | ' % c + ' | '.join(str(by[(c, k)]) for k in classes) + ' | %d |' % sum(by[(c, k)] for k in classes))
    L += ['', 'Classifications: CONFIRMED (verified at the pinned source, real error), CONVENTION (documented basis/convention, not an error), '
          'EXTRACTOR-ERROR (row does not reflect the source), TRUTH-ERROR / CHECKER-ERROR (flag caused by truth table or checker logic). '
          'F5 outliers are reported without hand verification (lower severity). Details of every verdict: `QA.md`.', '',
          '## CONFIRMED findings (grouped; one line per source + item + verdict)', '',
          '| check | severity | source | item | what is wrong (QA note) | expected | rows | existing issue |', '|---|---|---|---|---|---|---|---|']
    grp = collections.OrderedDict()
    for f in sorted(F, key=lambda f: ({'high': 0, 'medium': 1, 'low': 2}.get(f['severity'], 3), f['check'], f['source'], f['item_id'])):
        if f.get('classification') != 'CONFIRMED':
            continue
        k = (f['check'], f['source'], f['item_id'].split(' / ')[0] if f['check'] == 'F4' else f['item_id'].split('::')[0], f.get('qa_note'))
        grp.setdefault(k, []).append(f)
    for (c, src, item, note), fs in grp.items():
        f = fs[0]
        L.append('| %s | %s | [%s](%s) | %s (%s) | %s | %s | %d | %s |' % (c, f['severity'], src, f['artifact'].split(' ')[0], item, f['name'][:50],
                 (note or f['details']).replace('|', '/'), f['expected'].replace('|', '/')[:120], len(fs), f.get('existing_issue', '') or 'none found'))
    hist = [f for f in F if f.get('classification') == 'CONFIRMED-HISTORICAL']
    if hist:
        L += ['', '## CONFIRMED-HISTORICAL (DQD v1.4.1 Concept_Level thresholds; removed in DQD v2.0.0)', '',
              '%d threshold rows, all verified at the pinned lines of `OMOP_CDMv5.3.1_Concept_Level.csv` (DQD tag v1.4.1). Concepts affected: %s.'
              % (len(hist), '; '.join(sorted({'%s %s' % (f['item_id'], f['name'][:40]) for f in hist})))]
    L += ['', '## Method and limitations', '', SUMMARY_TAIL]
    open(os.path.join(OUT, 'summary.md'), 'w', encoding='utf-8').write('\n'.join(L) + '\n')


if __name__ == '__main__':
    main()
