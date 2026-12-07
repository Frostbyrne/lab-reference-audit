#!/usr/bin/env python3
"""Build truth/analytes.csv (ground truth for the lab reference-range / unit-conversion audit).

Pipeline (all files under truth/):
  1. python3 loinc_lookup.py           -> loinc_lookup.json   (tx.fhir.org $lookup, LOINC 2.83)
  2. python3 build_analytes.py         -> analytes.csv        (this file; stdlib only)
  3. node check_factors.js --write     -> fills ucum_lhc_* columns in analytes.csv using NLM ucum-lhc

Molar masses are computed here from the PubChem molecular formula with CIAAW abridged standard
atomic weights (independent of PubChem's rounded MolecularWeight, which is recorded alongside).
Conversion factors are computed here as scale / M with a hand-written decimal scale (e.g. mg/dL ->
umol/L: scale 10000), i.e. independently of UCUM; check_factors.js then re-derives every factor
with ucum-lhc and records agreement.
"""
import csv, json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))

# CIAAW abridged standard atomic weights (conventional values), https://www.ciaaw.org/abridged-atomic-weights.htm
AW = {"H": 1.008, "C": 12.011, "N": 14.007, "O": 15.999, "Na": 22.990, "Mg": 24.305, "P": 30.974,
      "S": 32.06, "Cl": 35.45, "K": 39.098, "Ca": 40.078, "Fe": 55.845, "Co": 58.933, "I": 126.90}

def formula_mass(f):
    f = re.sub(r"[+-]\d*$", "", f)
    tot = 0.0
    for el, n in re.findall(r"([A-Z][a-z]?)(\d*)", f):
        tot += AW[el] * (int(n) if n else 1)
    return tot

# PubChem PUG-REST property/Title,MolecularFormula,MolecularWeight (retrieved 2026-12-07)
PUBCHEM = {
    5793: ("D-Glucose", "C6H12O6", 180.16), 588: ("creatinine", "C4H7N3O", 113.12),
    1176: ("Urea", "CH4N2O", 60.056), 1175: ("Uric Acid", "C5H4N4O3", 168.11),
    5997: ("Cholesterol", "C27H46O", 386.7), 5497163: ("Triolein", "C57H104O6", 885.4),
    5280352: ("Bilirubin", "C33H36N4O6", 584.7), 5460341: ("Calcium", "Ca", 40.08),
    5462224: ("Magnesium", "Mg", 24.305), 5462309: ("Phosphorus", "P", 30.973762),
    23925: ("Iron", "Fe", 55.84), 166596686: ("Cyanocobalamin", "C63H88CoN14O14P", 1355.4),
    135398658: ("Folic Acid", "C19H19N7O6", 441.4), 5754: ("Cortisol", "C21H30O5", 362.5),
    5819: ("Thyroxine", "C15H11I4NO4", 776.87), 5920: ("Liothyronine", "C15H12I3NO4", 650.97),
    6013: ("Testosterone", "C19H28O2", 288.4), 5757: ("Estradiol", "C18H24O2", 272.4),
    612: ("Lactic Acid", "C3H6O3", 90.08), 91435: ("Lactate", "C3H5O3-", 89.07),
    222: ("Ammonia", "H3N", 17.031), 223: ("Ammonium", "H4N+", 18.039),
    5360545: ("Sodium", "Na", 22.9897693), 5462222: ("Potassium", "K", 39.0983),
    312: ("Chloride", "Cl-", 35.45), 769: ("Bicarbonate Ion", "CHO3-", 61.017),
    947: ("Nitrogen", "N2", 28.014), 1061: ("Phosphate", "O4P-3", 94.971),
    118984375: ("Insulin Human", "C257H383N65O77S6", 5808),
}

HB_MONO = 16114.5   # ICSH 1995 / IFCC convention, Hb monomer (one haem, Fe) basis
HB_TETRA = 4 * HB_MONO
ALB_M = 66438.0     # mature HSA (UniProt P02768 v2, residues 25-609, 17 disulfides), computed

# Published factors seen in third-party tables. LC = Labcorp SI unit conversion table (fetched 2026-12-07);
# AMA = AMA Manual of Style SI calculator as reported in scout/refs.md (not re-fetched by truth role).
# Format: list of (source, direction, value); direction 'c2s' (conv->SI) or 's2c' (SI->conv).
PUB = {
    "glucose": [("AMA", "c2s", 0.0555), ("LC", "c2s", 0.0555), ("LC", "s2c", 18.02)],
    "creatinine": [("AMA", "c2s", 88.4), ("LC", "c2s", 88.4), ("LC", "s2c", 0.0113), ("common-legacy", "c2s", 88.42)],
    "urea": [],
    "bun": [("AMA", "c2s", 0.357), ("LC", "c2s", 0.357), ("LC", "s2c", 2.80)],
    # uric acid: published per mmol/L; 4th element rescales the value to the row's primary units (umol/L)
    "uric_acid": [("AMA(mmol/L)", "c2s", 0.0595, 1000), ("LC(mmol/L)", "c2s", 0.059, 1000), ("LC(mmol/L)", "s2c", 16.9, 0.001)],
    "chol_total": [("AMA", "c2s", 0.0259), ("LC", "c2s", 0.0259), ("LC", "s2c", 38.61), ("scout:AMA-inverse", "s2c", 38.67)],
    "hdl": [("LC", "c2s", 0.0259), ("LC", "s2c", 38.61)],
    "ldl": [("LC", "c2s", 0.0259), ("LC", "s2c", 38.61)],
    "tg": [("AMA", "c2s", 0.0113), ("LC", "c2s", 0.0113), ("LC", "s2c", 88.5), ("common", "s2c", 88.57)],
    "bili_total": [("AMA", "c2s", 17.104), ("LC", "c2s", 17.1), ("LC", "s2c", 0.0585)],
    "bili_direct": [("LC", "c2s", 17.1), ("LC", "s2c", 0.0585)],
    "calcium": [("AMA", "c2s", 0.25), ("LC", "c2s", 0.25), ("LC", "s2c", 4.0)],
    "calcium_ion": [("LC", "c2s", 0.25), ("LC", "s2c", 4.0)],
    "magnesium": [("AMA", "c2s", 0.4114), ("LC", "c2s", 0.4114), ("LC", "s2c", 2.43)],
    "phosphate": [("AMA", "c2s", 0.323), ("LC", "c2s", 0.323), ("LC", "s2c", 3.10)],
    "iron": [("AMA", "c2s", 0.179), ("LC", "c2s", 0.179), ("LC", "s2c", 5.587)],
    "b12": [("AMA", "c2s", 0.7378), ("LC(ng/mL->pmol/L 738)", "c2s", 0.738), ("LC", "s2c", 1.355)],
    "folate": [("AMA", "c2s", 2.266), ("LC", "c2s", 2.265), ("LC", "s2c", 0.442)],
    "cortisol": [("AMA", "c2s", 27.588), ("LC", "c2s", 27.6), ("LC", "s2c", 0.036)],
    "t4_total": [("AMA", "c2s", 12.871), ("LC", "c2s", 12.9), ("LC", "s2c", 0.0775)],
    "t4_free": [("AMA", "c2s", 12.871), ("LC", "c2s", 12.9), ("LC", "s2c", 0.0775)],
    "t3_total": [("AMA", "c2s", 0.0154), ("LC", "c2s", 0.0154), ("LC", "s2c", 64.9)],
    "testosterone": [("AMA", "c2s", 0.0347), ("LC", "c2s", 0.0347), ("LC", "s2c", 28.8)],
    "estradiol": [("AMA", "c2s", 3.671), ("LC", "c2s", 3.67), ("LC", "s2c", 0.272)],
    "lactate": [("AMA", "c2s", 0.111), ("LC", "c2s", 0.111), ("LC", "s2c", 9.01), ("anion-basis", "c2s", 0.1123)],
    "ammonia": [("LC", "c2s", 0.59), ("LC", "s2c", 1.69), ("GlobalRPh(scout)", "c2s", 0.587), ("AMA(as N)", "c2s", 0.714)],
    "insulin": [("Knopp2019", "c2s", 6.00), ("legacy(Roche)", "c2s", 6.945)],
    "albumin": [("AMA", "c2s", 10), ("LC", "c2s", 10)],
    "total_protein": [("LC", "c2s", 10)],
    "ferritin": [("AMA", "c2s", 1), ("LC", "c2s", 1)],
    "tsh": [("LC", "c2s", 1)],
}

def sig(x, n=4):
    if x is None:
        return ""
    if x == 0:
        return "0"
    from math import log10, floor
    d = n - 1 - floor(log10(abs(x)))
    v = round(x, d)
    s = f"{v:.{max(d,0)}f}" if d > 0 else f"{int(round(v))}"
    return s

def fx(x):
    """Full-precision factor string (8 significant digits)."""
    return "" if x is None else f"{x:.8g}"

# ---------------------------------------------------------------------------------------------
# Analyte table. Units: (display, UCUM). 'mm' = ('cid', CID) | ('conv', M, text) | None.
# 'scale': factor = scale / M (mass conc -> substance conc). Or 'factor' for non-molar conversions.
# 'pl' = plausible (physiologically possible / survivable-or-measurable) adult bounds, in 'si' or 'conv'.
# 'ri' = typical adult reference interval: {'si':(lo,hi), 'conv':(lo,hi), 'sex':..., 'src':...}
# 'extra' = list of (from_ucum, to_ucum, factor, mw or None, charge or None, label)
# ---------------------------------------------------------------------------------------------
A = []
def add(**k): A.append(k)

MEQ1 = dict(conv=("mEq/L", "meq/L"), si=("mmol/L", "mmol/L"), factor=1.0, ftype="identity(charge 1)", charge=1)

add(id="sodium", name="Sodium", cat="electrolyte", loinc=["2951-2", "2947-0"], **MEQ1,
    mm=("cid", 5360545), other="mg/dL (rare; x0.4350 -> mmol/L)",
    extra=[("mg/dL", "mmol/L", 10 / AW["Na"], AW["Na"], None, "Na mass->mol")],
    pl=(80, 250, "si"), pl_basis="survived hypo/hyper-natraemia reports ~100 and ~200+ mmol/L; outward-rounded",
    ri=dict(si=(135, 145), conv=(135, 145), src="AACB"), slips="mg/dL vs mmol/L (2.30x); 10x",
    note="mEq/L == mmol/L for monovalent ions.")
add(id="potassium", name="Potassium", cat="electrolyte", loinc=["2823-3", "6298-4"], **MEQ1,
    mm=("cid", 5462222), other="",
    extra=[("mg/dL", "mmol/L", 10 / AW["K"], AW["K"], None, "K mass->mol")],
    pl=(0.5, 15, "si"), pl_basis="K <1 and >12 mmol/L reported only peri-arrest/haemolysed; outward-rounded",
    ri=dict(si=(3.5, 5.2), conv=(3.5, 5.2), src="AACB"), slips="10x (e.g. 35-52)",
    note="Serum and plasma differ by ~0.1-0.4 mmol/L; haemolysis raises K.")
add(id="chloride", name="Chloride", cat="electrolyte", loinc=["2075-0", "2069-3"], **MEQ1,
    mm=("cid", 312), other="",
    extra=[("mg/dL", "mmol/L", 10 / AW["Cl"], AW["Cl"], None, "Cl mass->mol")],
    pl=(50, 200, "si"), pl_basis="outward-rounded envelope; bromide interference can read >150",
    ri=dict(si=(95, 110), conv=(95, 110), src="AACB"), slips="10x", note="")
add(id="bicarbonate", name="Bicarbonate / total CO2", cat="electrolyte", loinc=["1963-8", "2028-9", "1959-6"], **MEQ1,
    mm=("cid", 769), other="",
    extra=[],
    pl=(1, 60, "si"), pl_basis="severe acidosis ~2-3; metabolic alkalosis ~50+",
    ri=dict(si=(22, 32), conv=(22, 32), src="AACB"), slips="confusion with pCO2 mmHg (LOINC 2019-8 / 2021-4)",
    note="2028-9 is total CO2 (bicarbonate + dissolved CO2); clinically interchangeable within ~1-2 mmol/L.")

add(id="glucose", name="Glucose", cat="chemistry",
    loinc=["2345-7", "2339-0", "41653-7", "1558-6", "14749-6", "15074-8"],
    conv=("mg/dL", "mg/dL"), si=("mmol/L", "mmol/L"), mm=("cid", 5793), scale=10, ftype="molar",
    pl=(0, 170, "si"), pl_basis="hypoglycaemia to ~0.5; highest survived ~147 mmol/L (2656 mg/dL) HHS case",
    ri=dict(si=(4.0, 6.0), conv=(70, 100), detail="fasting plasma; WP lists 3.8/4.0-6.0/6.1 mmol/L, 65/70/72-100/110 mg/dL", src="WP"),
    slips="18x (factor), 10x, mmol/L range in mg/dL field", other="",
    note="Whole blood reads ~11% lower than plasma (LOINC system Bld vs Ser/Plas).")
add(id="urea", name="Urea (as urea)", cat="renal", loinc=["3091-6", "22664-7"],
    conv=("mg/dL", "mg/dL"), si=("mmol/L", "mmol/L"), mm=("cid", 1176), scale=10, ftype="molar",
    pl=(0.5, 150, "si"), pl_basis="severe uraemia rarely >100 mmol/L",
    ri=dict(si=(3.0, 7.0), conv=None, detail="WP 3.0-7.0 mmol/L; conv derived", src="WP"),
    slips="2.144x (urea vs BUN mass basis); 6.006x (factor)", other="",
    note="Urea mg/dL = BUN mg/dL x 2.1438 (60.056/28.014). Do NOT apply 0.357 (BUN factor) to urea mass.")
add(id="bun", name="Urea nitrogen (BUN)", cat="renal", loinc=["3094-0", "6299-2", "14937-7"],
    conv=("mg/dL", "mg/dL"), si=("mmol/L", "mmol/L"), mm=("conv", 2 * AW["N"], "N2 = 2 x 14.007 (2 N per urea); PubChem CID 947 (N2) for formula only"),
    pubcid=947, formula="N2", scale=10, ftype="molar (urea-N basis)",
    extra=[("mg/dL", "mg/dL", formula_mass("CH4N2O") / (2 * AW["N"]), None, None, "BUN mg/dL -> urea mg/dL (ratio, no UCUM check)")],
    pl=(1, 420, "conv"), pl_basis="= urea 0.5-150 mmol/L",
    ri=dict(si=None, conv=(7, 21), detail="WP 7-18/21 mg/dL; SI derived (mmol/L urea)", src="WP"),
    slips="2.144x vs urea mass; 2.80x (inverse factor)", other="",
    note="Result in mmol/L is mmol of UREA per L (each urea has 2 N). LOINC 14937-7 'Urea nitrogen [Moles/volume]' is used for mmol/L urea in practice; a literal 'mmol N/L' reading would be 2x - ambiguous, flag but do not call an error.")
add(id="creatinine", name="Creatinine", cat="renal", loinc=["2160-0", "38483-4", "14682-9", "59826-8"],
    conv=("mg/dL", "mg/dL"), si=("umol/L", "umol/L"), mm=("cid", 588), scale=10000, ftype="molar",
    pl=(5, 3500, "si"), pl_basis="ESRD pre-dialysis rarely >2000 umol/L (~23 mg/dL)",
    ri=dict(si=(45, 110), conv=None, detail="AACB M 60-110, F 45-90 umol/L (18-60 y); conv derived", src="AACB"),
    sexri="M:60-110;F:45-90 umol/L",
    slips="88.4x (unit mix), 1000x (umol vs mmol), 0.0884 with wrong prefix", other="mmol/L (x0.0884)",
    note="88.4 vs 88.42 vs 88.5 all acceptable (<0.15%). Jaffe vs enzymatic differ ~10-20 umol/L at low end.")
add(id="uric_acid", name="Uric acid (urate)", cat="renal", loinc=["3084-1", "14933-6"],
    conv=("mg/dL", "mg/dL"), si=("umol/L", "umol/L"), mm=("cid", 1175), scale=10000, ftype="molar",
    extra=[("mg/dL", "mmol/L", 10 / formula_mass("C5H4N4O3"), formula_mass("C5H4N4O3"), None, "mg/dL->mmol/L")],
    pl=(5, 2500, "si"), pl_basis="tumour lysis to ~30 mg/dL (1800 umol/L)",
    ri=dict(si=(180, 480), conv=(2.0, 8.5), detail="WP 0.18-0.48 mmol/L; F 2.0-7.0, M 2.1-8.5 mg/dL", src="WP"),
    slips="1000x (umol vs mmol); 59.5x", other="mmol/L", note="LOINC component name is 'Urate'.")
add(id="calcium", name="Calcium, total", cat="electrolyte", loinc=["17861-6", "49765-1", "2000-8"],
    conv=("mg/dL", "mg/dL"), si=("mmol/L", "mmol/L"), mm=("cid", 5460341), scale=10, ftype="molar",
    extra=[("mmol/L", "meq/L", 2.0, None, 2, "mmol/L->mEq/L (charge 2)"), ("mg/dL", "meq/L", 20 / AW["Ca"], AW["Ca"], 2, "mg/dL->mEq/L")],
    pl=(0.5, 6.0, "si"), pl_basis="hypocalcaemia ~0.8; hypercalcaemic crisis ~5",
    ri=dict(si=(2.10, 2.60), conv=None, detail="AACB 2.10-2.60 mmol/L (same for albumin-adjusted); conv derived", src="AACB"),
    slips="4.008x (factor); 2x (mEq vs mmol)", other="mEq/L (x2)", note="")
add(id="calcium_ion", name="Calcium, ionized", cat="electrolyte", loinc=["1994-3", "1995-0", "17863-2"],
    conv=("mg/dL", "mg/dL"), si=("mmol/L", "mmol/L"), mm=("cid", 5460341), scale=10, ftype="molar",
    pl=(0.2, 3.5, "si"), pl_basis="outward-rounded",
    ri=dict(si=(1.10, 1.30), conv=(4.4, 5.2), detail="WP 1.03/1.10-1.23/1.30 mmol/L; 4.1/4.4-4.9/5.2 mg/dL", src="WP"),
    slips="confusion with total Ca (~2x)", other="", note="")
add(id="magnesium", name="Magnesium", cat="electrolyte", loinc=["19123-9", "2601-3", "2593-2"],
    conv=("mg/dL", "mg/dL"), si=("mmol/L", "mmol/L"), mm=("cid", 5462224), scale=10, ftype="molar",
    extra=[("mmol/L", "meq/L", 2.0, None, 2, "mmol/L->mEq/L"), ("mg/dL", "meq/L", 20 / AW["Mg"], AW["Mg"], 2, "mg/dL->mEq/L")],
    pl=(0.1, 8, "si"), pl_basis="Mg toxicity reports to ~7 mmol/L",
    ri=dict(si=(0.70, 1.10), conv=None, detail="AACB 0.70-1.10 mmol/L; conv derived", src="AACB"),
    slips="2.43x; 2x (mEq/L vs mmol/L); mEq/L ~ mg/dL numerically close (1.7-2.2) causing label swaps", other="mEq/L", note="")
add(id="phosphate", name="Phosphate, inorganic (as P)", cat="electrolyte", loinc=["2777-1", "14879-1"],
    conv=("mg/dL", "mg/dL"), si=("mmol/L", "mmol/L"), mm=("cid", 5462309), scale=10, ftype="molar (P atom basis)",
    pl=(0.05, 10, "si"), pl_basis="tumour lysis / renal failure to ~8 mmol/L",
    ri=dict(si=(0.75, 1.50), conv=None, detail="AACB 0.75-1.50 mmol/L (from 20 y); conv derived", src="AACB"),
    slips="3.066x (PO4 94.971 vs P 30.974 basis)", other="",
    note="LOINC 2777-1 is named 'Phosphate [Mass/volume]' but mg/dL results are reported as phosphorus (P). Using PO4 mass (CID 1061) gives 0.1053 instead of 0.3229.")
add(id="albumin", name="Albumin", cat="protein", loinc=["1751-7", "61151-7", "61152-5", "2862-1"],
    conv=("g/dL", "g/dL"), si=("g/L", "g/L"), mm=("conv", ALB_M, "mature HSA, UniProt P02768 v2 (585 aa, 17 disulfides), computed; molar units rarely used"),
    factor=10.0, ftype="decimal",
    extra=[("g/L", "umol/L", 1e6 / ALB_M, ALB_M, None, "g/L->umol/L (rare)")],
    pl=(5, 70, "si"), pl_basis="nephrotic/critical illness ~10 g/L",
    ri=dict(si=(35, 50), conv=(3.5, 5.0), detail="WP 35-48/55 g/L; 3.5-4.8/5.5 (WP mislabels the conv unit 'U/L'; it is g/dL)", src="WP"),
    slips="10x (g/dL vs g/L)", other="umol/L", note="BCG reads higher than BCP at low albumin.")
add(id="total_protein", name="Protein, total", cat="protein", loinc=["2885-2"],
    conv=("g/dL", "g/dL"), si=("g/L", "g/L"), mm=None, factor=10.0, ftype="decimal",
    pl=(20, 160, "si"), pl_basis="myeloma to ~140 g/L",
    ri=dict(si=(60, 80), conv=None, detail="AACB 60-80 g/L; conv derived", src="AACB"), slips="10x", other="", note="")
add(id="bili_total", name="Bilirubin, total", cat="liver", loinc=["1975-2", "42719-5", "14631-6"],
    conv=("mg/dL", "mg/dL"), si=("umol/L", "umol/L"), mm=("cid", 5280352), scale=10000, ftype="molar",
    pl=(0, 1200, "si"), pl_basis="neonatal/obstructive extremes ~600-850 umol/L",
    ri=dict(si=(1, 20), conv=None, detail="AACB 1-20 umol/L; conv derived", src="AACB"),
    slips="17.1x", other="", note="17.1 vs 17.104 acceptable.")
add(id="bili_direct", name="Bilirubin, direct", cat="liver", loinc=["1968-7", "15152-2", "14629-0"],
    conv=("mg/dL", "mg/dL"), si=("umol/L", "umol/L"), mm=("cid", 5280352), scale=10000, ftype="molar",
    pl=(0, 900, "si"), pl_basis="<= total bilirubin",
    ri=dict(si=(0, 5), conv=(0, 0.3), detail="WP 0-5/7 umol/L; 0-0.3/0.4 mg/dL", src="WP"),
    slips="17.1x", other="", note="Direct (diazo-reactive) vs conjugated (15152-2) are method-distinct.")

ENZ = dict(conv=("U/L", "U/L"), si=("ukat/L", "ukat/L"), mm=None, factor=1 / 60, ftype="catalytic (1 U = 1 umol/min = 16.667 nkat)")
add(id="alt", name="Alanine aminotransferase (ALT)", cat="liver", loinc=["1742-6", "1743-4", "1744-2"], **ENZ,
    pl=(0, 20000, "conv"), pl_basis="ischaemic/toxic hepatitis >10000 U/L",
    ri=dict(si=None, conv=(5, 40), detail="AACB (no P-5-P) M 5-40, F 5-35 U/L; SI derived", src="AACB"),
    sexri="M:5-40;F:5-35 U/L", slips="60x (U/L vs ukat/L)", other="IU/L (UCUM invalid; = U/L)",
    note="Labcorp keeps U/L as 'SI'. 37 C IFCC; P-5-P vs non-P-5-P bias up to 44% at low end (AACB).")
add(id="ast", name="Aspartate aminotransferase (AST)", cat="liver", loinc=["1920-8", "30239-8"], **ENZ,
    pl=(0, 40000, "conv"), pl_basis="outward-rounded",
    ri=dict(si=None, conv=(5, 35), detail="AACB (no P-5-P) M 5-35, F 5-30 U/L; SI derived", src="AACB"),
    sexri="M:5-35;F:5-30 U/L", slips="60x", other="IU/L", note="")
add(id="alp", name="Alkaline phosphatase (ALP)", cat="liver", loinc=["6768-6"], **ENZ,
    pl=(0, 10000, "conv"), pl_basis="outward-rounded",
    ri=dict(si=None, conv=(30, 110), detail="AACB 30-110 U/L (adult); SI derived", src="AACB"), slips="60x", other="IU/L",
    note="Children/adolescents several-fold higher.")
add(id="ggt", name="Gamma-glutamyltransferase (GGT)", cat="liver", loinc=["2324-2"], **ENZ,
    pl=(0, 10000, "conv"), pl_basis="outward-rounded",
    ri=dict(si=None, conv=(5, 50), detail="AACB M 5-50, F 5-35 U/L; SI derived", src="AACB"), sexri="M:5-50;F:5-35 U/L",
    slips="60x", other="IU/L", note="")
add(id="ldh", name="Lactate dehydrogenase (LD, L->P)", cat="chemistry", loinc=["14804-9", "2532-0"], **ENZ,
    pl=(0, 50000, "conv"), pl_basis="outward-rounded",
    ri=dict(si=None, conv=(120, 250), detail="AACB 120-250 U/L (IFCC L->P); SI derived", src="AACB"), slips="60x; P->L methods ~2x higher",
    other="IU/L", note="2532-0 is DISCOURAGED in LOINC 2.83.")
add(id="ck", name="Creatine kinase (CK)", cat="chemistry", loinc=["2157-6"], **ENZ,
    pl=(0, 1000000, "conv"), pl_basis="rhabdomyolysis to several 100k U/L",
    ri=dict(si=None, conv=(30, 250), detail="AACB M<60y 45-250, M60+ 40-200, F 30-150 U/L; SI derived", src="AACB"),
    sexri="M:45-250;F:30-150 U/L", slips="60x", other="IU/L", note="")
add(id="lipase", name="Lipase", cat="chemistry", loinc=["3040-3"], **ENZ,
    pl=(0, 50000, "conv"), pl_basis="outward-rounded",
    ri=dict(si=None, conv=(10, 60), detail="AACB 10-60 U/L (excl. Siemens Dimension, Ortho Vitros); SI derived", src="AACB"),
    slips="60x; assay-specific (Vitros ~5x)", other="", note="")

CHOL = dict(conv=("mg/dL", "mg/dL"), si=("mmol/L", "mmol/L"), mm=("cid", 5997), scale=10, ftype="molar")
add(id="chol_total", name="Cholesterol, total", cat="lipid", loinc=["2093-3", "14647-2"], **CHOL,
    pl=(0.5, 60, "si"), pl_basis="HoFH ~25 mmol/L; lipoprotein-X cholestasis higher",
    ri=dict(si=(3.0, 6.5), conv=(120, 250), detail="WP 3.0/3.6-5.0/6.5 mmol/L; 120/140-200/250 mg/dL (targets differ)", src="WP"),
    slips="38.67x; 2.29x (TG factor used)", other="", note="Same factor for HDL/LDL/non-HDL.")
add(id="hdl", name="HDL cholesterol", cat="lipid", loinc=["2085-9", "14646-4"], **CHOL,
    pl=(0, 6, "si"), pl_basis="CETP deficiency ~4-5 mmol/L",
    ri=dict(si=(0.9, 2.2), conv=(35, 86), detail="WP F 1.0-2.2 mmol/L (40-86 mg/dL), M 0.9-2.0 (35-80)", src="WP"),
    sexri="M:0.9-2.0;F:1.0-2.2 mmol/L", slips="38.67x; 2.29x", other="", note="")
add(id="ldl", name="LDL cholesterol", cat="lipid", loinc=["13457-7", "18262-6", "2089-1", "22748-8", "39469-2"], **CHOL,
    pl=(0, 50, "si"), pl_basis="HoFH ~20+ mmol/L",
    ri=dict(si=(2.0, 3.4), conv=(80, 130), detail="WP 2.0/2.4-3.0/3.4 mmol/L, 80/94-120/130 mg/dL", src="WP"),
    slips="38.67x; 2.29x", other="", note="Friedewald in mmol/L uses TG/2.2 (=TG/2.18 exact), in mg/dL TG/5.")
add(id="tg", name="Triglycerides", cat="lipid", loinc=["2571-8", "14927-8"],
    conv=("mg/dL", "mg/dL"), si=("mmol/L", "mmol/L"), mm=("cid", 5497163), scale=10, ftype="molar (triolein basis)",
    pl=(0.1, 350, "si"), pl_basis="chylomicronaemia >100 mmol/L reported",
    ri=dict(si=(0.6, 1.7), conv=(54, 150), detail="WP age-banded 0.61-1.7 mmol/L, 54-150 mg/dL", src="WP"),
    slips="88.5x; 2.29x (cholesterol factor used)", other="",
    note="Triolein convention (M 885.45); 88.5 vs 88.57 acceptable.")

add(id="hb", name="Hemoglobin", cat="hematology", loinc=["718-7", "20509-6", "30313-1", "59260-0"],
    conv=("g/dL", "g/dL"), si=("g/L", "g/L"), mm=("conv", HB_MONO, "Hb monomer (Fe) 16114.5 g/mol, ICSH 1995 convention; tetramer 64458"),
    factor=10.0, ftype="decimal (+ molar extra)",
    extra=[("g/dL", "mmol/L", 10 / (HB_MONO / 1000), HB_MONO, None, "g/dL->mmol/L MONOMER (clinical NL/Nordic)"),
           ("g/dL", "mmol/L", 10 / (HB_TETRA / 1000), HB_TETRA, None, "g/dL->mmol/L TETRAMER (pitfall; 4x smaller)")],
    pl=(10, 270, "si"), pl_basis="survived Hb ~1.4 g/dL; polycythaemia ~25 g/dL",
    ri=dict(si=(120, 175), conv=(12.0, 17.5), detail="WP M 130/132/135-162/170/175 g/L, F 120-150/152/160 g/L; monomer M 8.0/8.4-10.0/10.8, F 7.2/7.6-9.2/10.0 mmol/L; tetramer M 2.0/2.1-2.5/2.7, F 1.8/1.9-2.3/2.5 mmol/L", src="WP"),
    sexri="M:130-175;F:120-160 g/L", slips="10x (g/dL vs g/L); 4x (monomer vs tetramer mmol/L); 0.6206x / 1.611x (g/dL vs mmol/L)",
    other="mmol/L (monomer: x0.6206 from g/dL)",
    note="Clinical mmol/L Hb (NL) = monomer basis, ~7.5-11 mmol/L. A mmol/L range of ~2 is tetramer basis.")
add(id="hct", name="Hematocrit", cat="hematology", loinc=["4544-3", "20570-8", "31100-1"],
    conv=("%", "%"), si=("L/L", "L/L"), mm=None, factor=0.01, ftype="decimal (fraction)",
    pl=(0.03, 0.85, "si"), pl_basis="outward-rounded",
    ri=dict(si=(0.35, 0.53), conv=(35, 53), detail="WP M 0.39/0.41-0.50/0.53, F 0.35/0.37-0.46/0.48 L/L", src="WP"),
    sexri="M:0.39-0.53;F:0.35-0.48 L/L", slips="100x (fraction vs %)", other="1 (unitless fraction)",
    note="Known lead: labNorm converts L/L -> % as x (should be 100x).")
add(id="rbc", name="Erythrocytes (RBC count)", cat="hematology", loinc=["789-8", "26453-1"],
    conv=("10^6/uL", "10*6/uL"), si=("10^12/L", "10*12/L"), mm=None, factor=1.0, ftype="identity",
    pl=(0.3, 10, "si"), pl_basis="outward-rounded",
    ri=dict(si=(3.5, 5.9), conv=(3.5, 5.9), detail="WP M 4.2/4.3-5.7/5.9/6.2/6.9, F 3.5/3.8/3.9-5.1/5.5 x10^12/L", src="WP"),
    sexri="M:4.3-5.9;F:3.5-5.5 10^12/L", slips="1000x (10^6/mL or 10^3/uL)", other="million/mm3", note="")
add(id="wbc", name="Leukocytes (WBC count)", cat="hematology", loinc=["6690-2", "26464-8", "804-5"],
    conv=("10^3/uL", "10*3/uL"), si=("10^9/L", "10*9/L"), mm=None, factor=1.0, ftype="identity",
    pl=(0, 1500, "si"), pl_basis="leukaemic hyperleukocytosis ~1000",
    ri=dict(si=(3.5, 11.0), conv=(3.5, 11.0), detail="WP 3.5/3.9/4.1/4.5-9.0/10.0/10.9/11", src="WP"),
    slips="1000x (10^3/mL or /uL raw)", other="/mm3 (x1000)", note="")
add(id="plt", name="Platelets", cat="hematology", loinc=["777-3", "26515-7"],
    conv=("10^3/uL", "10*3/uL"), si=("10^9/L", "10*9/L"), mm=None, factor=1.0, ftype="identity",
    pl=(0, 5000, "si"), pl_basis="essential thrombocythaemia >2000",
    ri=dict(si=(140, 450), conv=(140, 450), detail="WP 140/150-350/400/450", src="WP"),
    slips="1000x (10^3/mL - CIEL 729 lead)", other="", note="")
add(id="mcv", name="Mean corpuscular volume (MCV)", cat="hematology", loinc=["787-2", "30428-7"],
    conv=("fL", "fL"), si=("fL", "fL"), mm=None, factor=1.0, ftype="identity (um3 = fL)",
    extra=[("um3", "fL", 1.0, None, None, "um3 == fL")],
    pl=(40, 160, "si"), pl_basis="outward-rounded",
    ri=dict(si=(80, 100), conv=(80, 100), detail="WP M 76/82-100/102, F 78-101 fL", src="WP"), slips="", other="um3", note="")
add(id="mch", name="Mean corpuscular hemoglobin (MCH)", cat="hematology", loinc=["785-6", "28539-5"],
    conv=("pg", "pg"), si=("fmol", "fmol"), mm=("conv", HB_MONO, "Hb monomer 16114.5 g/mol"), scale=1000, ftype="molar (Hb monomer)",
    extra=[("pg", "fmol", 1000 / HB_TETRA, HB_TETRA, None, "pg->fmol TETRAMER (pitfall)")],
    pl=(10, 60, "conv"), pl_basis="outward-rounded",
    ri=dict(si=None, conv=(27, 33), detail="WP 25/27-32/33/35 pg; WP fmol 0.39-0.54 is TETRAMER basis (monomer ~1.7-2.1 fmol)", src="WP"),
    slips="4x (monomer vs tetramer)", other="", note="In practice pg is retained as SI-acceptable; fmol used in NL.")
add(id="mchc", name="Mean corpuscular hemoglobin concentration (MCHC)", cat="hematology", loinc=["786-4", "28540-3"],
    conv=("g/dL", "g/dL"), si=("g/L", "g/L"), mm=("conv", HB_MONO, "Hb monomer 16114.5 g/mol"), factor=10.0, ftype="decimal (+ molar extra)",
    extra=[("g/dL", "mmol/L", 10 / (HB_MONO / 1000), HB_MONO, None, "g/dL->mmol/L MONOMER")],
    pl=(200, 450, "si"), pl_basis="outward-rounded",
    ri=dict(si=(310, 360), conv=(31, 36), detail="WP 31/32-35/36 g/dL; WP mmol/L 4.8-5.6 is TETRAMER basis (monomer ~19-22)", src="WP"),
    slips="10x; 4x", other="mmol/L", note="")
add(id="hba1c", name="Hemoglobin A1c", cat="diabetes", loinc=["4548-4", "17856-6", "62388-4", "59261-8"], props=("MFr", "SFr"),
    conv=("% (NGSP/DCCT)", "%"), si=("mmol/mol (IFCC)", "mmol/mol"), mm=None, factor=None, ftype="affine (IFCC-NGSP master equation)",
    affine="IFCC mmol/mol = 10.93 x NGSP% - 23.50 ; NGSP% = 0.09148 x IFCC + 2.152 ; (IFCC% scale: NGSP = 0.9148 x IFCC% + 2.152)",
    pl=(3, 25, "conv"), pl_si=(9, 250), pl_basis="assay-reportable ~3-20%; % below ~2.2 maps to negative mmol/mol",
    ri=dict(si=(16, 34), conv=(3.6, 5.3), detail="WP 3.6-5.0% (<50 y), 3.9-5.3% (>50 y); SI via master eq; ADA dx threshold 6.5% = 48 mmol/mol", src="WP;DC;NGSP"),
    slips="naive x10 (7% -> 70 instead of 53); fraction 0.07 vs 7%; LOINC 41995-2 is Hb A1c MASS conc (g/dL), not a fraction",
    other="1 (fraction)", note="Not a unit conversion: UCUM %->mmol/mol is x10 and is WRONG for HbA1c. LOINC 59261-8 display in 2.83 reads 'standardized per IFCC-RMP for CDT' (sic).")

add(id="lactate", name="Lactate", cat="chemistry", loinc=["2524-7", "32693-4", "2518-9", "14118-4", "59032-3"],
    conv=("mg/dL", "mg/dL"), si=("mmol/L", "mmol/L"), mm=("cid", 612), scale=10, ftype="molar (lactic acid basis)",
    extra=[("mg/dL", "mmol/L", 10 / formula_mass("C3H5O3"), formula_mass("C3H5O3"), None, "anion basis CID 91435 (1.1% higher; acceptable)")],
    pl=(0.1, 35, "si"), pl_basis="survived lactate >30 mmol/L reported",
    ri=dict(si=(0.5, 2.2), conv=(4.5, 19.8), detail="WP venous 0.5-2.2 mmol/L, 4.5-19.8 mg/dL; arterial 0.5-1.6", src="WP"),
    slips="9.01x; 59032-3 (MCnc) coded with mmol/L (Synthea #1198)", other="", note="")
add(id="ammonia", name="Ammonia", cat="chemistry", loinc=["16362-6", "22763-7", "1841-6"],
    conv=("ug/dL", "ug/dL"), si=("umol/L", "umol/L"), mm=("cid", 222), scale=10, ftype="molar (NH3 basis)",
    extra=[("ug/dL", "umol/L", 10 / AW["N"], AW["N"], None, "as-N basis (AMA 0.714) - only if reported as NH3-N"),
           ("ug/dL", "umol/L", 10 / formula_mass("H4N"), formula_mass("H4N"), None, "NH4+ basis (0.554)")],
    pl=(1, 3000, "si"), pl_basis="neonatal urea-cycle defects >2000 umol/L",
    ri=dict(si=(10, 50), conv=(17, 85), detail="WP 10/20-35/65 umol/L; 17/34-60/110 ug/dL (method-dependent)", src="WP"),
    slips="1.22x (N vs NH3 basis); 0.587x", other="", note="1841-6 (serum) is DISCOURAGED.")

add(id="tsh", name="Thyrotropin (TSH)", cat="endocrine", loinc=["3016-3", "11580-8", "11579-0"],
    conv=("uIU/mL", "u[IU]/mL"), si=("mIU/L", "m[IU]/L"), mm=None, factor=1.0, ftype="identity (arbitrary IU)",
    pl=(0, 2000, "si"), pl_basis="congenital/severe hypothyroidism >500",
    ri=dict(si=(0.4, 4.5), conv=(0.4, 4.5), detail="WP adults 0.3/0.4/0.5/0.6-4.0/4.5/6.0 mIU/L (assay-specific)", src="WP"),
    slips="1000x (uIU/L vs mIU/L)", other="", note="'uIU/mL' and 'mIU/L' are not valid UCUM; use u[IU]/mL, m[IU]/L.")
add(id="t4_free", name="Thyroxine, free (FT4)", cat="endocrine", loinc=["3024-7", "14920-3"],
    conv=("ng/dL", "ng/dL"), si=("pmol/L", "pmol/L"), mm=("cid", 5819), scale=10000, ftype="molar",
    pl=(0.5, 200, "si"), pl_basis="thyroid storm ~100+ pmol/L",
    ri=dict(si=(9, 23), conv=(0.7, 1.8), detail="WP adult 0.7/0.8-1.4/1.5/1.8 ng/dL; 9/10/12-18/23 pmol/L (method-specific)", src="WP"),
    slips="12.87x; 1000x (pmol vs nmol)", other="", note="")
add(id="t4_total", name="Thyroxine, total (T4)", cat="endocrine", loinc=["3026-2", "14921-1"],
    conv=("ug/dL", "ug/dL"), si=("nmol/L", "nmol/L"), mm=("cid", 5819), scale=10000, ftype="molar",
    pl=(5, 600, "si"), pl_basis="outward-rounded",
    ri=dict(si=(60, 160), conv=(4.0, 12.3), detail="WP 4/5.5-11/12.3 ug/dL; 60-140/160 nmol/L", src="WP"),
    slips="12.87x; free/total confusion (~1000x)", other="", note="")
add(id="t3_free", name="Triiodothyronine, free (FT3)", cat="endocrine", loinc=["3051-0", "14928-6"],
    conv=("pg/mL", "pg/mL"), si=("pmol/L", "pmol/L"), mm=("cid", 5920), scale=1000, ftype="molar",
    extra=[("pg/dL", "pmol/L", 10 / formula_mass("C15H12I3NO4"), formula_mass("C15H12I3NO4"), None, "pg/dL->pmol/L (AMA tabulates this)"),
           ("ng/dL", "pmol/L", 10000 / formula_mass("C15H12I3NO4"), formula_mass("C15H12I3NO4"), None, "ng/dL->pmol/L (WP uses ng/dL)")],
    pl=(0.3, 100, "si"), pl_basis="outward-rounded",
    ri=dict(si=(3.1, 7.7), conv=(2.0, 5.0), detail="WP 0.2-0.5 ng/dL (=2-5 pg/mL); 3.1-7.7 pmol/L", src="WP"),
    slips="100x (pg/mL vs pg/dL); 10x (ng/dL vs pg/mL)", other="pg/dL, ng/dL", note="")
add(id="t3_total", name="Triiodothyronine, total (T3)", cat="endocrine", loinc=["3053-6", "14930-2"],
    conv=("ng/dL", "ng/dL"), si=("nmol/L", "nmol/L"), mm=("cid", 5920), scale=10, ftype="molar",
    pl=(0.1, 20, "si"), pl_basis="outward-rounded",
    ri=dict(si=(0.9, 2.7), conv=(60, 181), detail="WP 60/75-175/181 ng/dL; 0.9/1.1-2.5/2.7 nmol/L", src="WP"),
    slips="65.1x; free/total confusion", other="", note="")
add(id="cortisol", name="Cortisol", cat="endocrine", loinc=["2143-6", "14675-3"],
    conv=("ug/dL", "ug/dL"), si=("nmol/L", "nmol/L"), mm=("cid", 5754), scale=10000, ftype="molar",
    pl=(0, 8000, "si"), pl_basis="ectopic ACTH / stress to several thousand nmol/L",
    ri=dict(si=(140, 700), conv=(5, 25), detail="WP 09:00 140-700 nmol/L, 5-25 ug/dL; midnight 80-350 nmol/L", src="WP"),
    slips="27.6x; time-of-day", other="", note="")
add(id="testosterone", name="Testosterone, total", cat="endocrine", loinc=["2986-8", "49041-7", "14913-8"],
    conv=("ng/dL", "ng/dL"), si=("nmol/L", "nmol/L"), mm=("cid", 6013), scale=10, ftype="molar",
    pl=(0, 400, "si"), pl_basis="supraphysiological exogenous/tumour ~100-200 nmol/L",
    ri=dict(si=(0.7, 35), conv=(20, 1000), detail="WP M 8/10-27/35 nmol/L (230/300-780/1000 ng/dL); F 0.7-2.8/3.0 nmol/L (20-80/85 ng/dL)", src="WP"),
    sexri="M:8-35;F:0.7-3.0 nmol/L", slips="28.8x; ng/dL vs ng/mL (100x); sex swap (~10x)", other="ng/mL", note="Immunoassay vs LC-MS/MS differ in women.")
add(id="estradiol", name="Estradiol (E2)", cat="endocrine", loinc=["2243-4", "14715-7"],
    conv=("pg/mL", "pg/mL"), si=("pmol/L", "pmol/L"), mm=("cid", 5757), scale=1000, ftype="molar",
    pl=(0, 200000, "si"), pl_basis="late pregnancy ~20-40 ng/mL (73000-147000 pmol/L)",
    ri=dict(si=(50, 600), conv=(14, 160), detail="WP adult M 50-200 pmol/L (14-55 pg/mL); F follicular/luteal 70-500/600 pmol/L (19-140/160 pg/mL); postmenopausal 0-130", src="WP"),
    slips="3.67x; pg/mL vs ng/dL (10x)", other="ng/dL", note="Strongly cycle/age dependent.")
add(id="b12", name="Cobalamin (vitamin B12)", cat="vitamin", loinc=["2132-9", "14685-2"],
    conv=("pg/mL", "pg/mL"), si=("pmol/L", "pmol/L"), mm=("cid", 166596686), scale=1000, ftype="molar (cyanocobalamin basis)",
    pl=(10, 50000, "si"), pl_basis="post-injection / liver disease / myeloproliferative >10000 pmol/L",
    ri=dict(si=(100, 700), conv=(130, 950), detail="WP 130/160-700/950 ng/L; 100/120-520/700 pmol/L (assay-specific)", src="WP"),
    slips="1.355x; ng/mL vs pg/mL (1000x)", other="ng/L (=pg/mL)", note="")
add(id="folate", name="Folate (serum)", cat="vitamin", loinc=["2284-8", "14732-2"],
    conv=("ng/mL", "ng/mL"), si=("nmol/L", "nmol/L"), mm=("cid", 135398658), scale=1000, ftype="molar (folic acid basis)",
    pl=(0.5, 500, "si"), pl_basis="supplementation to ~100 nmol/L",
    ri=dict(si=(6.8, 36), conv=(3.0, 16), detail="WP serum 3.0-16 ng/mL; 6.8-36 nmol/L", src="WP"),
    slips="2.27x; serum vs RBC folate (~30x)", other="ug/L", note="1000/441.404 = 2.26550: 2.265 and 2.266 are both rounding of 2.2655.")
add(id="ferritin", name="Ferritin", cat="iron", loinc=["2276-4", "20567-4"],
    conv=("ng/mL", "ng/mL"), si=("ug/L", "ug/L"), mm=None, factor=1.0, ftype="identity (mass)",
    pl=(0, 300000, "si"), pl_basis="HLH/Still >100000 ug/L",
    ri=dict(si=(12, 300), conv=(12, 300), detail="WP M & postmenopausal F 12-300; premenopausal F 12-150/200 ng/mL", src="WP"),
    sexri="M:12-300;F(premenopausal):12-150 ug/L", slips="1000x (ng/mL vs ug/mL or ng/L)", other="pmol/L (x2.247, rare)", note="")
add(id="iron", name="Iron (serum)", cat="iron", loinc=["2498-4", "14798-3"],
    conv=("ug/dL", "ug/dL"), si=("umol/L", "umol/L"), mm=("cid", 23925), scale=10, ftype="molar",
    pl=(0.5, 300, "si"), pl_basis="iron poisoning >1000 ug/dL (180 umol/L)",
    ri=dict(si=(4.6, 35), conv=(26, 198), detail="WP M 65/76-176/198 ug/dL (11.6/13.6-30/32/35 umol/L); F 26/50-170 ug/dL (4.6/8.9-30.4 umol/L)", src="WP"),
    sexri="M:11.6-35;F:4.6-30.4 umol/L", slips="5.585x", other="", note="TIBC (2500-7/14800-7) uses the same factor.")

add(id="crp", name="C-reactive protein", cat="inflammation", loinc=["1988-5", "30522-7", "71426-1"],
    conv=("mg/dL", "mg/dL"), si=("mg/L", "mg/L"), mm=None, factor=10.0, ftype="decimal",
    pl=(0, 700, "si"), pl_basis="sepsis ~500-600 mg/L",
    ri=dict(si=(0, 5), conv=(0, 0.5), detail="WP upper 5/6 mg/L; hs-CRP CV risk cut-offs <1, 1-3, >3 mg/L", src="WP"),
    slips="10x (mg/dL vs mg/L)", other="", note="LOINC example UCUM unit for 1988-5 is mg/L.")
add(id="ctni", name="Troponin I, cardiac", cat="cardiac", loinc=["10839-9", "42757-5", "49563-0", "89579-7"],
    conv=("ng/mL", "ng/mL"), si=("ng/L", "ng/L"), mm=None, factor=1000.0, ftype="decimal",
    pl=(0, 1000000, "si"), pl_basis="large MI peak ~100-500 ng/mL",
    ri=dict(si=(0, 30), conv=(0, 0.03), detail="WP 99th pct 0.03 ng/mL (contemporary); hs-cTnI 99th pct assay- and sex-specific (~10-60 ng/L)", src="WP"),
    slips="1000x (ng/mL vs ng/L); ug/L == ng/mL", other="ug/L (=ng/mL)", note="89579-7 (hs) reports ng/L.")
add(id="ctnt", name="Troponin T, cardiac", cat="cardiac", loinc=["6598-7", "48425-3", "67151-1"],
    conv=("ng/mL", "ng/mL"), si=("ng/L", "ng/L"), mm=None, factor=1000.0, ftype="decimal",
    pl=(0, 100000, "si"), pl_basis="MI peak ~10-30 ng/mL",
    ri=dict(si=(0, 22), conv=(0, 0.022), detail="WP hs-cTnT 99th pct M 0.022, F 0.014 ng/mL (14 ng/L overall Roche)", src="WP"),
    sexri="M:<22;F:<14 ng/L", slips="1000x", other="ug/L", note="")
add(id="ntprobnp", name="NT-proBNP", cat="cardiac", loinc=["33762-6", "83107-3", "71425-3"],
    conv=("pg/mL", "pg/mL"), si=("ng/L", "ng/L"), mm=("conv", 8457, "NT-proBNP(1-76) ~8457 g/mol as used for pmol/L (manufacturer convention; UNVERIFIED)"),
    factor=1.0, ftype="identity (mass)",
    extra=[("pg/mL", "pmol/L", 1000 / 8457, 8457, None, "pg/mL->pmol/L (rare; UNVERIFIED MW)")],
    pl=(0, 300000, "si"), pl_basis="renal failure/shock >35000 pg/mL",
    ri=dict(si=(0, 125), conv=(0, 125), detail="WP HF-likely cut-off >125 pg/mL (<75 y), >450 (>=75 y)", src="WP"),
    slips="1000x; {1,2} pg/mL ranges (Synthea lead)", other="pmol/L", note="")
add(id="insulin", name="Insulin (fasting)", cat="endocrine", loinc=["20448-7", "14796-7"],
    conv=("uIU/mL", "u[IU]/mL"), si=("pmol/L", "pmol/L"), mm=("cid", 118984375), factor=6.00, ftype="calibration convention (not a UCUM conversion)",
    pl=(0, 30000, "si"), pl_basis="insulinoma / exogenous overdose",
    ri=dict(si=None, conv=None, detail="no open RI fetched; assay-specific", src=""),
    slips="6.00 vs 6.945 (15.7%, KNOWN CONTESTED - not an error)", other="mIU/L (=uIU/mL)",
    note="1 uIU/mL = 6.00 pmol/L (Knopp 2019, JDST, PMC6501531); 6.945 legacy. MW 5808 is formula-consistent but IU<->mol is defined by the WHO IS, not by UCUM.")

# ---------------------------------------------------------------------------------------------
SRC_TXT = {
    "AACB": "AACB/RCPA harmonised adult RIs, Koerbin et al. Clin Biochem Rev 2016, PMC5111244 Table 1",
    "WP": "Wikipedia 'Reference ranges for blood tests' oldid=1374126566 (2026-09-10)",
    "DC": "Diabetes Canada CPG Appendix 15 (IFCC = 10.93 NGSP - 23.50)",
    "NGSP": "ngsp.org/ifccngsp.asp (NGSP = 0.09148 IFCC + 2.152)",
}

COLS = ["analyte_id", "analyte", "category", "loinc_codes", "loinc_verified", "loinc_property_conv", "loinc_property_si",
        "conv_unit", "conv_ucum", "si_unit", "si_ucum", "other_units",
        "molar_mass_g_mol", "molar_mass_basis", "pubchem_cid", "formula", "pubchem_mw",
        "factor_type", "factor_conv_to_si", "factor_si_to_conv", "factor_conv_to_si_rounded", "affine_formula", "charge",
        "extra_conversions", "ucum_lhc_factor", "ucum_lhc_check",
        "plausible_low_conv", "plausible_high_conv", "plausible_low_si", "plausible_high_si", "plausible_basis",
        "ri_low_conv", "ri_high_conv", "ri_low_si", "ri_high_si", "ri_sex_specific", "ri_detail", "ri_source",
        "published_factors", "published_factor_disagreement", "slip_ratios", "note"]

def main():
    lk = json.load(open(os.path.join(HERE, "loinc_lookup.json")))
    ver = {v.get("version") for k, v in lk.items() if not k.startswith("_") and v.get("found")}
    rows, problems = [], []
    for a in A:
        # LOINC
        parts, props, flags = [], {}, []
        for c in a["loinc"]:
            v = lk.get(c)
            if not v or not v.get("found"):
                parts.append(f"{c}(UNVERIFIED)"); flags.append(f"{c} not found"); continue
            parts.append(f"{c}({v['PROPERTY']},{v['SYSTEM']},{v.get('EXAMPLE_UCUM_UNITS') or '-'})")
            props.setdefault(v["PROPERTY"], []).append(c)
            if v.get("STATUS") != "ACTIVE":
                flags.append(f"{c} {v.get('STATUS')}")
        lverified = f"tx.fhir.org LOINC {'/'.join(sorted(x for x in ver if x))}: {len(a['loinc']) - sum(1 for f in flags if 'not found' in f)}/{len(a['loinc'])} found" + (("; " + "; ".join(flags)) if flags else "; all ACTIVE")
        prop_mass = [p for p in props if p not in ("SCnc",)]
        lp_conv = ",".join(sorted(p for p in props if p != "SCnc")) or ""
        lp_si = ",".join(sorted(p for p in props if p == "SCnc")) or lp_conv
        lp_conv = lp_conv or lp_si
        if a.get("props"):
            lp_conv, lp_si = a["props"]
        # molar mass
        M, mbasis, cid, formula, pmw = None, "", "", a.get("formula", ""), ""
        mm = a.get("mm")
        if mm and mm[0] == "cid":
            cid = mm[1]; title, formula, pmw = PUBCHEM[cid]
            M = formula_mass(formula)
            mbasis = f"{title}; M from formula with CIAAW abridged weights"
        elif mm and mm[0] == "conv":
            M = mm[1]; mbasis = mm[2]; cid = a.get("pubcid", "")
            if cid: formula = PUBCHEM[cid][1]; pmw = PUBCHEM[cid][2]
        if cid and pmw and M and mm[0] == "cid":
            if abs(M - pmw) / pmw > 0.002:
                problems.append(f"{a['id']}: computed M {M} vs PubChem {pmw}")
        # factor
        if "scale" in a:
            f = a["scale"] / M
        else:
            f = a.get("factor")
        inv = (1 / f) if f else None
        # extras
        ex = []
        for (fu, tu, ff, mw, ch, lab) in a.get("extra", []):
            s = f"{fu}>{tu}={ff:.8g}"
            if mw: s += f"@{mw:.8g}"
            if ch: s += f"#{ch}"
            ex.append(s + " [" + lab.replace(";", ",") + "]")
        # plausible
        pl = a["pl"]
        if pl[2] == "si":
            pls = (pl[0], pl[1]); plc = tuple(x / f for x in pls) if f else a.get("pl_conv", ("", ""))
        else:
            plc = (pl[0], pl[1]); pls = tuple(x * f for x in plc) if f else a.get("pl_si", ("", ""))
        # RI
        ri = a["ri"]; rs, rc = ri.get("si"), ri.get("conv")
        if rs is None and rc is not None and f: rs = tuple(x * f for x in rc)
        if rc is None and rs is not None and f: rc = tuple(x / f for x in rs)
        if a["id"] == "hba1c":
            rs = ri["si"]
        src = ";".join(SRC_TXT[s] for s in ri.get("src", "").split(";") if s)
        # published factors: normalise every value to the conv->SI direction in the row's primary units,
        # compare with the molar-mass-derived factor, and summarise disagreement between tables.
        pubs, dis, norm = [], [], []
        for item in PUB.get(a["id"], []):
            s_, d, val = item[:3]; k = item[3] if len(item) > 3 else 1
            ref = f if d == "c2s" else inv
            if ref is None: continue
            v = val * k
            rel = (v - ref) / ref * 100
            pubs.append(f"{s_}:{d}={val:g}({rel:+.2f}% vs derived)")
            norm.append((s_, d, val, v if d == "c2s" else 1 / v, rel))
        if norm:
            c2s_vals = [x[3] for x in norm]
            spread = (max(c2s_vals) / min(c2s_vals) - 1) * 100
            worst = max(norm, key=lambda x: abs(x[4]))
            w_src, w_dir, w_val, _, w_rel = worst
            k_w = next((it[3] for it in PUB[a["id"]] if it[0] == w_src and it[1] == w_dir and len(it) > 3), 1)
            w_ref = (f if w_dir == "c2s" else inv) / k_w  # derived value in the published value's own units/direction
            nsig = len(re.sub(r"^0\.0*|\.", "", f"{w_val:g}").lstrip("0")) or 1
            if spread > 0.005:
                if abs(w_rel) < 0.5:
                    cls = "rounding-level (<0.5%; NOT an error)"
                elif float(sig(w_ref, nsig)) == w_val:
                    cls = f"over-rounded published value ({nsig} s.f.; >=0.5% but same basis; NOT an error)"
                else:
                    cls = "MATERIAL: different basis/convention (>=0.5% and not explained by rounding)"
                dis.append(f"tables disagree, spread {spread:.2f}%; worst {w_src} {w_dir} {w_val:g} vs derived {sig(w_ref, 5)} ({w_rel:+.2f}%); {cls}")
        rows.append({
            "analyte_id": a["id"], "analyte": a["name"], "category": a["cat"],
            "loinc_codes": ";".join(parts), "loinc_verified": lverified,
            "loinc_property_conv": lp_conv, "loinc_property_si": lp_si,
            "conv_unit": a["conv"][0], "conv_ucum": a["conv"][1], "si_unit": a["si"][0], "si_ucum": a["si"][1],
            "other_units": a.get("other", ""),
            "molar_mass_g_mol": f"{M:.8g}" if M else "", "molar_mass_basis": mbasis, "pubchem_cid": cid,
            "formula": formula, "pubchem_mw": pmw,
            "factor_type": a["ftype"], "factor_conv_to_si": fx(f), "factor_si_to_conv": fx(inv),
            "factor_conv_to_si_rounded": sig(f, 4) if f else "", "affine_formula": a.get("affine", ""),
            "charge": a.get("charge", ""),
            "extra_conversions": "; ".join(ex), "ucum_lhc_factor": "", "ucum_lhc_check": "NOT RUN",
            "plausible_low_conv": sig(plc[0], 3) if plc[0] != "" else "", "plausible_high_conv": sig(plc[1], 3) if plc[1] != "" else "",
            "plausible_low_si": sig(pls[0], 3) if pls[0] != "" else "", "plausible_high_si": sig(pls[1], 3) if pls[1] != "" else "",
            "plausible_basis": a["pl_basis"] + " (author judgment; envelope, NOT a reference interval)",
            "ri_low_conv": sig(rc[0], 3) if rc else "", "ri_high_conv": sig(rc[1], 3) if rc else "",
            "ri_low_si": sig(rs[0], 3) if rs else "", "ri_high_si": sig(rs[1], 3) if rs else "",
            "ri_sex_specific": a.get("sexri", ""), "ri_detail": ri.get("detail", ""), "ri_source": src,
            "published_factors": "; ".join(pubs), "published_factor_disagreement": "; ".join(dis),
            "slip_ratios": a.get("slips", ""), "note": a.get("note", ""),
        })
    out = os.path.join(HERE, "analytes.csv")
    # preserve ucum columns from a previous check run if present
    if os.path.exists(out):
        old = {r["analyte_id"]: r for r in csv.DictReader(open(out, newline=""))}
        for r in rows:
            o = old.get(r["analyte_id"])
            if o and o.get("factor_conv_to_si") == r["factor_conv_to_si"] and o.get("extra_conversions") == r["extra_conversions"]:
                r["ucum_lhc_factor"], r["ucum_lhc_check"] = o.get("ucum_lhc_factor", ""), o.get("ucum_lhc_check", "NOT RUN")
    with open(out, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=COLS, lineterminator="\n")
        w.writeheader(); w.writerows(rows)
    print(f"wrote {out}: {len(rows)} analytes")
    for p in problems: print("PROBLEM:", p)

if __name__ == "__main__":
    main()
