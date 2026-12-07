"""Small UCUM-aware unit parser for the unit strings that occur in extract/*/out/*.csv.

parse_unit(s) -> Unit(dim, scale, label) or None.
  dim    : 'mass/vol' (base g/L), 'mol/vol' (mol/L), 'eq/vol' (eq/L), 'cat/vol' (kat/L; 1 U = 1/6e7 kat),
           'iu/vol' ([IU]/L), 'arb/vol' (arbitrary U/L), 'num/vol' (1/L), 'frac' (1), 'mol/mol' (1),
           'vol' (L), 'mass' (g), 'mol' (mol), 'pressure' (mmHg), 'time' (s), 'mass/mass' (g/g)
  scale  : multiply a value in this unit by scale to get the base unit of dim.
Annotations ({..}, 'FEU', '(BUN)', 'calculated' ...) are recorded in .annot but do not change the dimension.
Verified against NLM ucum-lhc for every pair used in truth/ (see truth/check_factors.js); the parser itself is
small and table-driven so it can be read in full.
"""
import re
from dataclasses import dataclass

PREFIX = {'': 1.0, 'k': 1e3, 'h': 1e2, 'd': 1e-1, 'c': 1e-2, 'm': 1e-3, 'u': 1e-6, 'mc': 1e-6, 'µ': 1e-6,
          'μ': 1e-6, 'n': 1e-9, 'p': 1e-12, 'f': 1e-15, 'a': 1e-18}
KAT_PER_U = 1.0 / 6e7

WORDS = [  # long OMOP / prose names -> symbols (longest first)
    ('milli-international unit', 'mIU'), ('micro-international unit', 'uIU'), ('international unit', 'IU'),
    ('arbitrary unit', "arbU"), ('milliequivalent', 'mEq'), ('equivalent', 'Eq'),
    ('kilounit', 'kU'), ('milliunit', 'mU'), ('microunit', 'uU'), ('unit', 'U'), ('microkatal', 'ukat'), ('katal', 'kat'),
    ('kilogram', 'kg'), ('milligram', 'mg'), ('microgram', 'ug'), ('nanogram', 'ng'), ('picogram', 'pg'), ('gram', 'g'),
    ('millimole', 'mmol'), ('micromole', 'umol'), ('nanomole', 'nmol'), ('picomole', 'pmol'), ('femtomole', 'fmol'), ('mole', 'mol'),
    ('deciliter', 'dL'), ('milliliter', 'mL'), ('microliter', 'uL'), ('femtoliter', 'fL'), ('liter', 'L'),
    ('cubic millimeter', 'mm3'), ('millimeter mercury column', 'mmHg'),
    ('ten thousand', '10^4'), ('thousand', '10^3'), ('million', '10^6'), ('billion', '10^9'), ('trillion', '10^12'),
    ('percent', '%'), (' per ', '/'),
]
COUNT_WORDS = r'(cells?|#|red blood cells|platelets|count)'


@dataclass(frozen=True)
class Unit:
    dim: str
    scale: float
    label: str
    annot: str = ''


def _num_mult(tok):
    """Parse a count multiplier like 10^3, 10*3, x10E3, x10(3), 10E3, K, 1000, m (million in 'm/uL')."""
    t = tok.strip().lower().replace(' ', '')
    if t in ('', '1', '#', 'cells', 'cell', 'count', 'counts'):
        return 1.0
    m = re.fullmatch(r'x?10(?:\^|\*|e|\(|\*\*)(\d+)\)?(?:' + COUNT_WORDS + r')?', t)
    if m:
        return 10.0 ** int(m.group(1))
    m = re.fullmatch(r'(1000|1000000|10000)(?:' + COUNT_WORDS + ')?', t)
    if m:
        return float(m.group(1))
    if t in ('k', 'thou', 'mille', 'g'):   # 'G/l' = giga per litre
        return 1e3 if t != 'g' else 1e9
    if t in ('m', 'mill', 'millions', 'million'):
        return 1e6
    return None


def _vol(tok):
    t = tok.strip().replace('µ', 'u').replace('μ', 'u')
    t = re.sub(r'^mc', 'u', t)
    if t.lower() in ('mm3', 'cmm', 'cumm', 'mm^3'):
        return 1e-6
    if t in ('um3',):
        return 1e-15
    m = re.fullmatch(r'([kdcmunpf]?)[lL]', t)
    if m:
        return PREFIX[m.group(1)]
    if t in ('dl', 'DL'):
        return 0.1
    return None


def clean(s):
    s = (s or '').strip()
    annot = []
    for pat in [r'\{[^}]*\}', r'\((?:BUN|urea|or [^)]*)\)', r'\bcalculated\b', r'\bFEU\b', r'\bDDU\b',
                r'of fibrinogen equivalent unit', r'fibrinogen equivalent unit']:
        for m in re.findall(pat, s, flags=re.I):
            annot.append(m)
        s = re.sub(pat, '', s, flags=re.I)
    s = s.strip().strip(',').strip()
    low = ' ' + s.lower() + ' '
    for w, sym in WORDS:
        low = low.replace(w, sym if w == ' per ' else sym)
    s2 = low.strip()
    return s2, ' '.join(annot)


SPECIAL = {
    '%': ('frac', 0.01), 'percent': ('frac', 0.01), '% sat.': ('frac', 0.01), 'percent saturation': ('frac', 0.01),
    'volume percent': ('frac', 0.01), 'percent hemoglobin': ('frac', 0.01), 'percent total': ('frac', 0.01),
    'percent hemoglobin a1c': ('frac', 0.01), 'gram percent': ('mass/vol', 10.0),
    'l/l': ('frac', 1.0), 'liter per liter': ('frac', 1.0), 'ratio': ('frac', 1.0), 'ratio units': ('frac', 1.0),
    'ratio unit': ('frac', 1.0), '1': ('frac', 1.0),
    'mmol/mol': ('mol/mol', 1e-3), 'millimole per mole': ('mol/mol', 1e-3),
    'fl': ('vol', 1e-15), 'femtoliter': ('vol', 1e-15), 'um3': ('vol', 1e-15),
    'pg': ('mass', 1e-12), 'picogram': ('mass', 1e-12), 'pg/cell': ('mass', 1e-12), 'picogram per cell': ('mass', 1e-12),
    'fmol': ('mol', 1e-15),
    'mmhg': ('pressure', 1.0), 'mm[hg]': ('pressure', 1.0), 'mm hg': ('pressure', 1.0), 'kpa': ('pressure', 7.50062),
}


def parse_unit(s):
    if s is None:
        return None
    raw = s.strip()
    if not raw or raw.lower() in ('n/a', 'null', 'none', 'not applicable', '(none: -1 sentinel)'):
        return None
    if '|' in raw:   # alternatives (ricu 'mEq/L|mmol/l'): accept only if all alternatives agree
        us = [parse_unit(x) for x in raw.split('|')]
        if all(us) and len({(u.dim, round(u.scale, 15)) for u in us}) == 1:
            return us[0]
        return None
    if raw.lower() in SPECIAL:
        d, sc = SPECIAL[raw.lower()]
        return Unit(d, sc, raw, '')
    t, annot = clean(raw)
    key = t.lower().strip()
    if key in SPECIAL:
        d, sc = SPECIAL[key]
        return Unit(d, sc, raw, annot)
    t = t.replace('µ', 'u').replace('μ', 'u').replace(' ', '')
    t = t.replace('[iu]', 'IU').replace('[IU]', 'IU').replace('[iU]', 'IU').replace("[arb'u]", 'arbU').replace("arb'u", 'arbU')
    t = t.replace('ui', 'IU') if re.fullmatch(r'[a-z]*ui/[a-z]*', t.lower()) else t
    if '/' not in t:
        return None
    num, den = t.split('/', 1)
    # denominator: a volume (concentration) or mass (content) or mol (ratio)
    vs = _vol(den)
    nl = num.lower()
    if vs is not None:
        # substance / mass / eq / catalytic / IU / count
        m = re.fullmatch(r'(k|m|u|mc|n|p|f|)(g|mol|eq|kat|iu|u|arbu)', nl)
        if m:
            pre, base = m.groups()
            if pre == 'mc':
                pre = 'u'
            # 'mu' ambiguous: milli-unit; 'mg' milligram. regex already split prefix/base greedily-safe:
            sc = PREFIX[pre] / vs
            if base == 'g':
                return Unit('mass/vol', sc, raw, annot)
            if base == 'mol':
                return Unit('mol/vol', sc, raw, annot)
            if base == 'eq':
                return Unit('eq/vol', sc, raw, annot)
            if base == 'kat':
                return Unit('cat/vol', sc, raw, annot)
            if base == 'u':
                return Unit('cat/vol', sc * KAT_PER_U, raw, annot)   # UCUM U = umol/min (enzyme unit)
            if base == 'iu':
                return Unit('iu/vol', sc, raw, annot)
            if base == 'arbu':
                return Unit('arb/vol', sc, raw, annot)
        if nl in ('ug', 'mcg'):
            return Unit('mass/vol', 1e-6 / vs, raw, annot)
        mult = _num_mult(num)
        if mult is not None:
            return Unit('num/vol', mult / vs, raw, annot)
        return None
    m = re.fullmatch(r'(k|m|u|n|p|)(g)', nl)
    m2 = re.fullmatch(r'(k|m|u|n|p|)(g)', den.lower())
    if m and m2:
        return Unit('mass/mass', PREFIX[m.group(1)] / PREFIX[m2.group(1)], raw, annot)
    return None


if __name__ == '__main__':
    import sys
    for a in sys.argv[1:]:
        print(a, parse_unit(a))
