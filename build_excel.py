"""Build the live-formula Excel model from the same CSV inputs:  python build_excel.py

Every result cell is a formula. Python values appear only on the Checks tab, for comparison.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))

import pandas as pd
from openpyxl import Workbook
from openpyxl.chart import BarChart, Reference
from openpyxl.formatting.rule import CellIsRule, ColorScaleRule, FormulaRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter as L
from openpyxl.workbook.defined_name import DefinedName
from openpyxl.worksheet.datavalidation import DataValidation

from climate_credit import breach, model
from climate_credit.bank import FACILITIES
from climate_credit.finance import TERMS
from climate_credit.inputs import build_anchors, load_inputs

OUT = ROOT / "excel" / "Vedanta_Climate_Credit_Model.xlsx"
F = "Arial"
BLUE, GREEN, BLACK = "0000FF", "008000", "000000"
HEAD = PatternFill("solid", fgColor="0E3D7E")
SUB = PatternFill("solid", fgColor="E8F0FA")
KEY = PatternFill("solid", fgColor="FFFF00")
THIN = Border(bottom=Side(style="thin", color="D0D0D0"))
NUM, PCT, X, BPS, USD = '#,##0;(#,##0);"-"', '0.0%;(0.0%);"-"', '0.00"x"', '#,##0;(#,##0);"-"', '"$"0.0'


def put(ws, ref, v, fmt=None, color=None, bold=False, fill=None, wrap=False):
    c = ws[ref]
    c.value = v
    if color is None:
        is_f = isinstance(v, str) and v.startswith("=")
        color = (GREEN if "!" in v else BLACK) if is_f else (BLUE if isinstance(v, (int, float)) else BLACK)
    c.font = Font(name=F, size=10, color=color, bold=bold)
    if fmt:
        c.number_format = fmt
    if fill:
        c.fill = fill
    text = fmt == "@" or (isinstance(v, str) and not v.startswith("="))
    c.alignment = Alignment(wrap_text=wrap, vertical="center", indent=1 if text and ref[0] != "A" else 0)
    return c


def title(ws, text, note=None):
    ws["A1"].value = text
    ws["A1"].font = Font(name=F, size=14, bold=True, color="0E3D7E")
    if note:
        ws["A2"].value = note
        ws["A2"].font = Font(name=F, size=9, italic=True, color="666666")
    ws.sheet_view.showGridLines = False


def header(ws, row, labels, col=1):
    for i, t in enumerate(labels):
        c = ws.cell(row, col + i, t)
        c.font = Font(name=F, size=10, bold=True, color="FFFFFF")
        c.fill = HEAD
        c.alignment = Alignment(wrap_text=True, vertical="center", horizontal="left" if i == 0 else "center")


def widths(ws, *w):
    for i, v in enumerate(w, 1):
        ws.column_dimensions[L(i)].width = v


def build() -> Path:
    x = load_inputs()
    A = build_anchors(x)
    r, a = x["r"], x["a"]
    wb = Workbook()

    def name(n, ref):
        wb.defined_names[n] = DefinedName(n, attr_text=ref)

    # ---- README ----------------------------------------------------------------------
    ws = wb.active
    ws.title = "README"
    title(ws, "Vedanta climate-adjusted credit model")
    lines = ["Independent portfolio project built only from public disclosures. Not investment, credit or legal advice.",
             "", "HOW TO USE",
             "1. Go to Drivers. Pick a borrower in the yellow cell C4 and change the yellow stress multipliers.",
             "2. Read Results (scenario table), Breach_Solver, Heatmap and Dashboard. They update by themselves.",
             "3. Check that the Checks tab says ALL OK when the borrower is Group FY26 and the multipliers are 1.0.",
             "", "COLOURS",
             "Blue = typed input.  Black = formula.  Green = link to another tab.  Yellow fill = cell meant to be changed.",
             "", "TABS"]
    tabs = [("Drivers", "Borrower selector, stress multipliers, assumptions"), ("Anchors", "Four borrower perimeters built from reported data"),
            ("Scenarios", "Climate drivers for four scenarios plus a combined tail"), ("Clusters", "Asset clusters, outage days and output loss"),
            ("Rating_Map", "Scorecard cut-offs, spreads and default probabilities"), ("Engine", "Line-by-line calculation, two passes"),
            ("Results", "Scenario table for the committee"), ("Breach_Solver", "Carbon price and outage breaking points"),
            ("Heatmap", "Interest cover by carbon price and outage days"), ("Refi_Wall", "36-month sources and uses of cash"),
            ("Bank_Lens", "PD, LGD, expected loss, Basel risk weight, spread loss"), ("Transition_Finance", "Economics of six instruments"),
            ("Dashboard", "Two charts and headline numbers"), ("Sources", "Every reported number with its document and link"), ("Checks", "Tie-outs and Excel vs Python")]
    for i, t in enumerate(lines, 3):
        put(ws, f"A{i}", t, bold=t.isupper())
    for i, (t, d) in enumerate(tabs, 3 + len(lines)):
        put(ws, f"A{i}", t, bold=True)
        put(ws, f"B{i}", d)
    widths(ws, 24, 100)

    # ---- Sources ---------------------------------------------------------------------
    src = wb.create_sheet("Sources")
    title(src, "Reported data and statutory benchmarks", "Reported = company or agency document. Statutory = regulation or official benchmark.")
    header(src, 4, ["ID", "Item", "Value", "Unit", "Period", "Tag", "Source document", "Link"])
    S = {}
    for i, (k, row) in enumerate(x["reported"].iterrows(), 5):
        val = pd.to_numeric(row["value"], errors="coerce")
        for c, v in zip("ABDEFGH", [k, row["item"], row["unit"], row["period"], row["tag"], row["source_document"], row["url"]]):
            put(src, f"{c}{i}", v)
        v = float(val) if pd.notna(val) else row["value"]
        fmt = "0.0%" if row["unit"] == "ratio" else ("#,##0" if pd.notna(val) and abs(val) >= 1000 else "#,##0.00##")
        put(src, f"C{i}", v, fmt)
        S[k] = f"Sources!$C${i}"
    widths(src, 7, 62, 14, 16, 13, 11, 62, 60)
    src.freeze_panes = "A5"

    # ---- Drivers ---------------------------------------------------------------------
    d = wb.create_sheet("Drivers", 1)
    title(d, "Drivers", "Change only the yellow cells for a quick stress. Change blue cells to alter an assumption.")
    put(d, "A4", "Borrower", bold=True)
    put(d, "C4", A["group"].name, color=BLUE, bold=True, fill=KEY)
    dv = DataValidation(type="list", formula1="Anchors!$B$4:$E$4", allow_blank=False)
    d.add_data_validation(dv)
    dv.add("C4")
    name("borrower", "Drivers!$C$4")
    for i, (n, t) in enumerate([("mult_carbon", "Multiplier on India carbon price"), ("mult_physical", "Multiplier on excess physical losses"),
                                ("mult_eu", "Multiplier on EU export share")], 5):
        put(d, f"A{i}", t)
        put(d, f"C{i}", 1.0, "0.00", fill=KEY)
        name(n, f"Drivers!$C${i}")
    header(d, 10, ["Assumption", "Key", "Value", "Unit", "Low", "High", "Why"])
    ass = pd.read_csv(ROOT / "data" / "assumptions.csv")
    for i, row in enumerate(ass.itertuples(), 11):
        put(d, f"A{i}", row.key.replace("_", " ").capitalize())
        put(d, f"B{i}", row.key)
        fmt = '#,##0' if row.value >= 100 else '0.0000' if row.value < 1 else '0.00'
        for c, v in zip("CEF", [row.value, row.low, row.high]):
            put(d, f"{c}{i}", float(v), fmt)
        put(d, f"D{i}", row.unit)
        put(d, f"G{i}", row.rationale)
        name(f"a_{row.key}", f"Drivers!$C${i}")
    n = 11 + len(ass)
    put(d, f"A{n}", "INR crore per USD million")
    put(d, f"B{n}", "fx_cr")
    put(d, f"C{n}", f"={S['R20']}/10", "0.000")
    put(d, f"G{n}", "Closing rate INR 93.87 per USD, 31 Mar 2026 (company presentation). One FX rate is used everywhere.")
    name("fx_cr", f"Drivers!$C${n}")
    widths(d, 38, 24, 26, 16, 10, 10, 95)

    # ---- Anchors ---------------------------------------------------------------------
    an = wb.create_sheet("Anchors", 2)
    title(an, "Borrower perimeters", "INR crore unless stated. The demerger took effect on 1 May 2026, so the consolidated group is no longer one borrower.")
    header(an, 4, ["Item"] + [v.name for v in A.values()] + ["SELECTED"])
    jh = f"{S['R30']}*a_al_jharsuguda_share"
    al = (f"{jh}*(a_smelter2_share*{S['B01']}+(1-a_smelter2_share)*{S['B03']})+({S['R30']}-{jh})*{S['B05']}+{S['R31']}*{S['B07']}")
    rows = [
        ("Revenue", f"={S['R01']}", f"={S['R03']}", f"={S['R21']}/0.39", "=D5*E6/D6", NUM),
        ("EBITDA", f"={S['R02']}", f"={S['R04']}", f"={S['R39']}", f"={S['R43']}/{S['R44']}", NUM),
        ("Interest", f"={S['R05']}", f"={S['R05']}", f"={S['R21']}/{S['R41']}", "=a_new_debt_rate*E8", NUM),
        ("Gross debt", f"={S['R09']}", f"={S['R09']}", f"={S['R42']}*{S['R21']}", "=E9+a_vaml_cash", NUM),
        ("Net debt", f"={S['R11']}", f"={S['R11']}", f"={S['R40']}*{S['R39']}", f"={S['R43']}", NUM),
        ("Tax", f"={S['R07']}", f"={S['R08']}", "=a_tax_rate*(D6-D7-a_vaml_da)", "=a_tax_rate*(E6-E7-a_vaml_da)", NUM),
        ("Free cash flow before growth capex", f"={S['R12']}", "=B11-(B6-C6)*(1-a_tax_rate)", "=D6-D7-D10-a_vaml_sustaining_capex", "=E6-E7-E10-a_vaml_sustaining_capex", NUM),
        ("Scope 1+2 emissions (Mt)", f"={S['R32']}+{S['R33']}", "=B12", "=" + al, "=D12", "0.00"),
        ("Emissions in Indian scheme today (Mt)", "=D12", "=D12", "=D12", "=D12", "0.00"),
        ("Emissions in widened scheme (Mt)", f"=B12-{S['R35']}", "=B14", "=D12", "=D12", "0.00"),
        ("Aluminium output (Mt)", f"={S['R30']}", "=B15", "=B15", "=B15", "0.00"),
        ("Share of insurance premium", 1, 1, f"={S['R21']}/{S['R02']}", "=D16", "0.0%"),
        ("Aluminium assets only? (1 = yes)", 0, 0, 1, 1, "0"),
    ]
    keys = ["revenue", "ebitda", "interest", "gross", "net", "tax", "fcf", "em_all", "em_ccts", "em_wide", "al_mt", "prem", "alonly"]
    for i, (row, k) in enumerate(zip(rows, keys), 5):
        put(an, f"A{i}", row[0])
        for c, v in zip("BCDE", row[1:5]):
            put(an, f"{c}{i}", v, row[5])
        put(an, f"F{i}", f"=INDEX(B{i}:E{i},MATCH(borrower,$B$4:$E$4,0))", row[5], bold=True, fill=SUB)
        name(f"s_{k}", f"Anchors!$F${i}")
    notes = ["FY25 column: FY25 EBITDA, revenue and tax with the March 2026 balance sheet. It tests a normal price year.",
             "Vedanta Aluminium FY26: EBITDA and leverage from Crisil (16 Jul 2026), coverage and total debt from ICRA (27 May 2026). Revenue uses a 39% margin proxy.",
             "Vedanta Aluminium Sep-26: trailing EBITDA = reported net debt / reported 0.7x leverage. Rounding alone gives a range of about INR 35,300-40,700 crore.",
             "Emissions in scheme = output x notified FY24 plant intensity."]
    for i, t in enumerate(notes, 20):
        put(an, f"A{i}", t)
    widths(an, 40, 18, 30, 24, 26, 18)

    # ---- Scenarios -------------------------------------------------------------------
    sc = wb.create_sheet("Scenarios", 3)
    title(sc, "Scenario drivers", "All values are modelled assumptions guided by NGFS Phase V, EU CBAM phase-in and the Indian scheme. The combined tail is a stress overlay, not an NGFS scenario.")
    cols = list(x["scenarios"].reset_index().columns)
    header(sc, 4, ["Scenario", "Horizon", "India carbon USD/t", "Priced share of emissions", "Wide coverage 1/0", "Pass-through", "EU carbon EUR/t",
                   "CBAM phase-in", "CBAM on power 1/0", "Physical multiple of normal", "Interruption cover paid", "Premium uplift", "Climate capex INR cr",
                   "Disclosure INR cr", "Multiple cut", "Why"])
    sfmt = ["@", "@", "0.0", "0.0%", "0", "0%", "0", "0.0%", "0", "0.00", "0%", "0%", "#,##0", "0", "0%", "@"]
    for i, row in enumerate(x["scenarios"].reset_index().itertuples(index=False), 5):
        for j, v in enumerate(row):
            put(sc, f"{L(j + 1)}{i}", v if isinstance(v, str) else float(v), sfmt[j])
    widths(sc, 16, 9, *[12] * 13, 75)
    sc.row_dimensions[4].height = 44
    sc.freeze_panes = "C5"

    # ---- Clusters --------------------------------------------------------------------
    cl = wb.create_sheet("Clusters", 4)
    title(cl, "Asset clusters", "EBITDA from segment disclosure. Aluminium is split by output. Outage days and derating are modelled assumptions for a normal year.")
    header(cl, 4, ["Cluster", "State", "Segment", "EBITDA INR cr", "Share basis", "Aluminium 1/0", "Normal outage days", "Normal derating", "Weight used"])
    m = len(x["clusters"])
    for i, row in enumerate(x["clusters"].itertuples(index=False), 5):
        for c, v, f in zip("ABCDEFGH", row, ["@", "@", "@", NUM, "@", "0", "0.0", "0.0%"]):
            put(cl, f"{c}{i}", v if isinstance(v, str) else float(v), f)
        put(cl, f"I{i}", f"=IF(s_alonly=1,F{i},1)*D{i}/SUMPRODUCT(IF(s_alonly=1,1,0)*$F$5:$F${4 + m}*$D$5:$D${4 + m}+IF(s_alonly=1,0,1)*$D$5:$D${4 + m})", "0.0%")
    e = 5 + m
    put(cl, f"A{e}", "Total / weighted", bold=True)
    put(cl, f"D{e}", f"=SUM(D5:D{e - 1})", NUM, bold=True)
    put(cl, f"G{e}", f"=SUMPRODUCT(G5:G{e - 1},I5:I{e - 1})", "0.00", bold=True)
    put(cl, f"H{e}", f"=SUMPRODUCT(H5:H{e - 1},I5:I{e - 1})", "0.00%", bold=True)
    put(cl, f"I{e}", f"=SUM(I5:I{e - 1})", "0.0%", bold=True)
    name("w_days", f"Clusters!$G${e}")
    name("w_derate", f"Clusters!$H${e}")
    widths(cl, 52, 34, 20, 14, 38, 12, 12, 12, 12)
    cl.row_dimensions[4].height = 30

    # ---- Rating map ------------------------------------------------------------------
    rm = wb.create_sheet("Rating_Map", 5)
    title(rm, "Rating scorecard", "Modelled, agency-style. It scores AA+ on FY26 metrics and AA on FY25 EBITDA, matching the actual domestic ratings. Weights: leverage 40%, cover 35%, FFO/Debt 25%. Best score is capped at AA+ for parent linkage.")
    header(rm, 4, ["Rating", "Score", "Net debt/EBITDA max", "Interest cover min", "FFO/Debt min", "Spread bps", "One-year PD"])
    q = x["rating_map"]
    for i, row in enumerate(q.itertuples(index=False), 5):
        for c, v, f in zip("ABCDEFG", row, ["@", "0", "0.00", "0.00", "0.00", "0", "0.00%"]):
            put(rm, f"{c}{i}", v if isinstance(v, str) else float(v), f)
    last = 4 + len(q)
    R = lambda c: f"Rating_Map!${c}$5:${c}${last}"
    widths(rm, 10, 8, 20, 18, 14, 12, 14)

    # ---- Engine ----------------------------------------------------------------------
    en = wb.create_sheet("Engine", 6)
    title(en, "Engine", "Each column is one scenario and horizon. Order: physical loss first, then carbon on the output that is left, then rating, then wider spread, then final metrics.")
    ns = len(x["scenarios"])
    header(en, 4, ["Line", ""] + [None] * ns)
    lab = {}

    def line(row, key, text, fn, fmt=NUM, bold=False):
        lab[key] = row
        put(en, f"A{row}", text, bold=bold)
        for j in range(ns):
            c, sr = L(3 + j), 5 + j
            put(en, f"{c}{row}", fn(c, sr, j), fmt, bold=bold)

    def g(key, c):
        return f"{c}{lab[key]}"

    for j in range(ns):
        c, sr = L(3 + j), 5 + j
        for rr, col in ((4, "A"), (5, "B")):
            cell = put(en, f"{c}{rr}", f"=Scenarios!{col}{sr}", bold=True)
            cell.font = Font(name=F, size=10, bold=True, color="FFFFFF")
            cell.fill = HEAD
        en.column_dimensions[c].width = 14
    put(en, "A5", "Horizon", bold=True)
    sr_ = lambda col: (lambda c, sr, j: f"=Scenarios!{col}{sr}")

    def score(lev, cov, ffo):
        rng = lambda col: R(col)
        lev_s = f"MATCH(TRUE,INDEX({lev}<={rng('C')},0),0)"
        cov_s = f"MATCH(TRUE,INDEX({cov}>={rng('D')},0),0)"
        ffo_s = f"MATCH(TRUE,INDEX({ffo}>={rng('E')},0),0)"
        return f"=MAX(2,0.4*{lev_s}+0.35*{cov_s}+0.25*{ffo_s})"

    line(7, "extra", "Physical loss above a normal year (x)", lambda c, s, j: f"=MAX(Scenarios!J{s}-1,0)*mult_physical", "0.00")
    line(8, "acute", "Output lost to outages", lambda c, s, j: f"=w_days*{c}7/365", "0.00%")
    line(9, "chronic", "Output lost to heat and water limits", lambda c, s, j: f"=w_derate*{c}7", "0.00%")
    line(10, "lost", "Total output lost", lambda c, s, j: f"={c}8+{c}9", "0.00%")
    line(12, "p_ac", "Outage cost after insurance", lambda c, s, j: f"=s_ebitda*a_op_leverage*{c}8*(1-Scenarios!K{s})")
    line(13, "p_ch", "Heat and water cost", lambda c, s, j: f"=s_ebitda*a_op_leverage*{c}9")
    line(14, "prem", "Higher insurance premium", lambda c, s, j: f"=a_insurance_premium_base*s_prem*Scenarios!L{s}")
    line(15, "ccts", "India carbon cost", lambda c, s, j: f"=IF(Scenarios!E{s}=1,s_em_wide,s_em_ccts)*(1-{c}10)*Scenarios!D{s}*Scenarios!C{s}*mult_carbon*fx_cr*(1-Scenarios!F{s})")
    line(16, "cb_t", "CBAM cost per EU tonne (USD)", lambda c, s, j:
         f"=MIN(MAX((MAX(0,a_cbam_ee_direct-a_cbam_benchmark*(1-Scenarios!H{s}))+Scenarios!I{s}*a_cbam_ee_indirect*Scenarios!H{s})*Scenarios!G{s}*a_eur_usd"
         f"-Scenarios!D{s}*(a_cbam_ee_direct+Scenarios!I{s}*a_cbam_ee_indirect)*Scenarios!C{s}*mult_carbon,0),a_diversion_cap)", "0.0")
    line(17, "cbam", "CBAM cost", lambda c, s, j: f"=s_al_mt*a_eu_share_aluminium*mult_eu*(1-{c}10)*{c}16*fx_cr*(1-Scenarios!F{s})")
    line(18, "disc", "Disclosure and assurance", sr_("N"))
    line(19, "loss", "Total EBITDA loss", lambda c, s, j: f"=SUM({c}12:{c}15)+{c}17+{c}18", bold=True)
    line(20, "ebitda", "Stressed EBITDA", lambda c, s, j: f"=s_ebitda-{c}19", bold=True)
    line(21, "capex", "Climate capex a year", sr_("M"))

    def cum(row):
        def f(c, s, j):
            b = j - j % 3
            y1, y5, y10 = (f"{L(3 + b + k)}{row}" for k in range(3))
            return [f"={y1}", f"=5*({y1}+{y5})/2", f"=5*({y1}+{y5})/2+5*({y5}+{y10})/2"][j % 3]
        return f

    put(en, "A23", "PASS 1: before spreads widen", bold=True)
    line(24, "cash1", "Cash lost a year", lambda c, s, j: f"={c}19-MIN(s_tax,a_tax_rate*{c}19)+{c}21")
    line(25, "cum1", "Cash lost to date", cum(24))
    line(26, "dd1", "Added debt", lambda c, s, j: f"={c}25*(1-a_dividend_flex)")
    line(27, "lev1", "Net debt / EBITDA", lambda c, s, j: f"=(s_net+{c}26)/{c}20", X)
    line(28, "icr1", "Interest cover", lambda c, s, j: f"={c}20/s_interest", X)
    line(29, "ffo1", "FFO / Debt", lambda c, s, j: f"=({c}20-s_interest-MAX(0,s_tax-a_tax_rate*{c}19))/(s_gross+{c}26)", "0.0%")
    line(30, "sc1", "Score", lambda c, s, j: score(f"{c}27", f"{c}28", f"{c}29"), "0.00")
    line(31, "wid", "Spread widening (bps)", lambda c, s, j: f"=MAX(0,INDEX({R('F')},INT({c}30+0.5))-INDEX({R('F')},base_score))", BPS)
    line(32, "rep", "Share of debt repriced", lambda c, s, j: "=" + ["a_reprice_1y", "a_reprice_5y", "a_reprice_10y"][j % 3], "0%")
    line(33, "dint", "Added interest", lambda c, s, j: f"={c}31/10000*{c}32*s_gross+a_new_debt_rate*{c}26")
    put(en, "A35", "PASS 2: final", bold=True)
    line(36, "cash2", "Cash lost a year", lambda c, s, j: f"={c}19+{c}33-MIN(s_tax,a_tax_rate*({c}19+{c}33))+{c}21")
    line(37, "cum2", "Cash lost to date", cum(36))
    line(38, "net2", "Net debt", lambda c, s, j: f"=s_net+{c}37*(1-a_dividend_flex)")
    line(39, "gross2", "Gross debt", lambda c, s, j: f"=s_gross+{c}37*(1-a_dividend_flex)")
    line(40, "int2", "Interest", lambda c, s, j: f"=s_interest+{c}33")
    line(41, "tax2", "Tax", lambda c, s, j: f"=MAX(0,s_tax-a_tax_rate*({c}19+{c}33))")
    line(42, "lev2", "Net debt / EBITDA", lambda c, s, j: f"={c}38/{c}20", X, True)
    line(43, "icr2", "Interest cover", lambda c, s, j: f"={c}20/{c}40", X, True)
    line(44, "ffo2", "FFO / Debt", lambda c, s, j: f"=({c}20-{c}40-{c}41)/{c}39", "0.0%", True)
    line(45, "sc2", "Score", lambda c, s, j: score(f"{c}42", f"{c}43", f"{c}44"), "0.00")
    line(46, "rat", "Implied rating", lambda c, s, j: f"=INDEX({R('A')},INT({c}45+0.5))", "@", True)
    line(47, "not", "Notches down", lambda c, s, j: f"=INT({c}45+0.5)-base_score", "0", True)
    line(48, "mar", "EBITDA margin change (bps)", lambda c, s, j: f"=({c}20/(s_revenue*(1-{c}10))-s_ebitda/s_revenue)*10000", BPS)
    line(49, "fcfd", "Free cash flow change", lambda c, s, j: f"=-{c}36")
    line(50, "fcf", "Free cash flow before growth capex", lambda c, s, j: f"=s_fcf-{c}36")
    put(en, "A52", "Starting position of the selected borrower", bold=True)
    for i, (t, f, fm) in enumerate([("Net debt / EBITDA", "=s_net/s_ebitda", X), ("Interest cover", "=s_ebitda/s_interest", X),
                                    ("FFO / Debt", "=(s_ebitda-s_interest-s_tax)/s_gross", "0.0%")], 53):
        put(en, f"A{i}", t)
        put(en, f"C{i}", f, fm)
    put(en, "A56", "Base score")
    put(en, "C56", score("C53", "C54", "C55").replace("=MAX", "=INT(MAX") + "+0.5)", "0")
    name("base_score", "Engine!$C$56")
    put(en, "A57", "Base rating")
    put(en, "C57", f"=INDEX({R('A')},base_score)", "@", bold=True)
    widths(en, 40, 3)
    en.freeze_panes = "C6"

    # ---- Results ---------------------------------------------------------------------
    rs = wb.create_sheet("Results", 7)
    title(rs, "Scenario results")
    put(rs, "A2", '="Borrower: "&borrower&"   |   Starting rating (model): "&Engine!C57&"   |   INR crore"', bold=True)
    heads = [("Scenario", 4, "@"), ("Horizon", 5, "@"), ("Stressed EBITDA", 20, NUM), ("EBITDA margin change (bps)", 48, BPS), ("Free cash flow change", 49, NUM),
             ("Climate capex a year", 21, NUM), ("Net debt / EBITDA", 42, X), ("FFO / Debt", 44, "0.0%"), ("Interest cover", 43, X),
             ("Implied rating", 46, "@"), ("Notches down", 47, "0"), ("Spread widening (bps)", 31, BPS)]
    header(rs, 4, [h[0] for h in heads])
    for j in range(ns):
        for k, (_, er, fm) in enumerate(heads):
            put(rs, f"{L(k + 1)}{5 + j}", f"=Engine!{L(3 + j)}{er}", fm)
            rs[f"{L(k + 1)}{5 + j}"].border = THIN
    red = PatternFill("solid", bgColor="F8D0D0")
    rs.conditional_formatting.add(f"I5:I{4 + ns}", CellIsRule(operator="lessThan", formula=["2.5"], fill=red))
    rs.conditional_formatting.add(f"G5:G{4 + ns}", CellIsRule(operator="greaterThan", formula=["2.5"], fill=red))
    put(rs, f"A{6 + ns}", "Red = below 2.5x interest cover or above 2.5x net debt/EBITDA. These are proxies. Actual loan covenants are not publicly disclosed.")
    widths(rs, 16, 9, *[15] * 10)
    rs.row_dimensions[4].height = 32
    rs.freeze_panes = "C5"

    # ---- Breach solver ---------------------------------------------------------------
    bs = wb.create_sheet("Breach_Solver", 8)
    title(bs, "Breaking points", "Carbon price in USD/tCO2e that takes the selected borrower to each threshold. Balance sheet held still, so these are first-round numbers.")
    put(bs, "A4", "Share of emissions that must be paid for")
    put(bs, "C4", 1.0, "0%", fill=KEY)
    put(bs, "D4", "100% = full auction. About 5% = today's Indian intensity scheme with a small miss.")
    put(bs, "A5", "Pass-through to customers")
    put(bs, "C5", 0.0, "0%", fill=KEY)
    put(bs, "D5", "Set at 0% because aluminium and zinc are sold at LME-linked prices.")
    header(bs, 7, ["Threshold", "Type", "Level", "0 days", "15 days", "30 days", "60 days", "90 days"])
    for j, v in enumerate([0, 15, 30, 60, 90]):
        put(bs, f"{L(4 + j)}8", v, "0")
    put(bs, "A8", "Outage days a year")
    for i, (t, ty, lv) in enumerate([("Interest cover", "ICR", 2.5), ("Interest cover", "ICR", 2.0), ("Net debt / EBITDA", "LEV", 2.5),
                                     ("Net debt / EBITDA", "LEV", 2.0), ("Net debt / EBITDA", "LEV", 1.5)], 9):
        put(bs, f"A{i}", t)
        put(bs, f"B{i}", ty)
        put(bs, f"C{i}", lv, X)
        for j in range(5):
            c = L(4 + j)
            put(bs, f"{c}{i}", f'=MAX(0,s_ebitda*(1-a_op_leverage*{c}$8/365)-IF($B{i}="ICR",$C{i}*s_interest,s_net/$C{i}))/(fx_cr*s_em_all*$C$4*(1-$C$5)*(1-{c}$8/365))', USD, bold=True)
    put(bs, "A15", "Formula: price = (EBITDA after outage - EBITDA needed at the threshold) / (emissions x FX x share paid x (1 - pass-through)). It is exact, so no Goal Seek is needed.")
    put(bs, "A16", "Public rating triggers: Crisil 1.5-2.0x and ICRA 2.0x net debt/EBITDA for Vedanta Aluminium, both on a sustained basis.")
    widths(bs, 40, 8, 10, 12, 12, 12, 12, 12)

    # ---- Heatmap ---------------------------------------------------------------------
    hm = wb.create_sheet("Heatmap", 9)
    title(hm, "Interest cover: carbon price x outage days", "Uses the share paid and pass-through set on Breach_Solver. Red text = below 2.5x.")
    put(hm, "A4", "Outage days  \\  USD per tCO2e", bold=True)
    for j, p in enumerate(range(0, 101, 10)):
        put(hm, f"{L(2 + j)}4", p, '"$"0', bold=True)
    for i, dd in enumerate([0, 10, 20, 30, 45, 60, 90, 120], 5):
        put(hm, f"A{i}", dd, "0", bold=True)
        for j in range(11):
            c = L(2 + j)
            put(hm, f"{c}{i}", f"=(s_ebitda*(1-a_op_leverage*$A{i}/365)-{c}$4*fx_cr*s_em_all*Breach_Solver!$C$4*(1-Breach_Solver!$C$5)*(1-$A{i}/365))/s_interest", '0.0"x"', color=BLACK)
            hm[f"{c}{i}"].alignment = Alignment(horizontal="center")
    hm.conditional_formatting.add("B5:L12", CellIsRule(operator="lessThan", formula=["2.5"], font=Font(color="C00000", bold=True)))
    hm.conditional_formatting.add("B5:L12", ColorScaleRule(start_type="num", start_value=0, start_color="84B9F3", end_type="num", end_value=7, end_color="FFFFFF"))
    widths(hm, 30, *[9] * 11)

    # ---- Refinancing wall ------------------------------------------------------------
    rw = wb.create_sheet("Refi_Wall", 10)
    title(rw, "36-month refinancing wall (consolidated perimeter)", "INR crore. Free cash flow is after interest, tax and sustaining capex, as the company defines it.")
    header(rw, 4, ["Line", "FY26 EBITDA", "FY25 EBITDA (normal prices)"])
    put(rw, "A5", "Yearly EBITDA shock to test")
    put(rw, "B5", 0, NUM, fill=KEY)
    put(rw, "C5", 0, NUM, fill=KEY)
    body = [("Yearly free cash flow before growth capex", "=Anchors!{A}11-{c}5*(1-a_tax_rate)"),
            ("Three-year free cash flow", "=3*{c}6"),
            ("Term debt due FY27-FY29", f"={S['R15']}+{S['R16']}+{S['R17']}"),
            ("Coverage (x)", "={c}7/{c}8"),
            ("Surplus before growth capex and dividends", "={c}7-{c}8"),
            ("Growth capex, three years at FY27 guidance", f"=3*{S['R14']}"),
            ("Dividends, three years at FY26 rate", f"=3*{S['R53']}*a_shares_crore"),
            ("Gap after growth capex", "={c}10-{c}11"),
            ("Gap after growth capex and dividends", "={c}13-{c}12"),
            ("Cash outside Hindustan Zinc, March 2026", f"={S['R10']}-{S['R48']}"),
            ("Yearly EBITDA fall at which free cash flow stops covering maturities", "=(3*Anchors!{A}11-{c}8)/(3*(1-a_tax_rate))"),
            ("  as % of EBITDA", "={c}16/Anchors!{A}6"),
            ("  as a carbon price on all emissions (USD/t)", "={c}16/(fx_cr*Anchors!{A}12)")]
    fm = [NUM, NUM, NUM, X, NUM, NUM, NUM, NUM, NUM, NUM, NUM, PCT, '"$"0.0;("$"0.0)']
    for i, ((t, f), ff) in enumerate(zip(body, fm), 6):
        put(rw, f"A{i}", t)
        for c, ac in (("B", "B"), ("C", "C")):
            put(rw, f"{c}{i}", f.format(c=c, A=ac), ff)
    widths(rw, 66, 18, 28)

    # ---- Bank lens -------------------------------------------------------------------
    bk = wb.create_sheet("Bank_Lens", 11)
    title(bk, "Lending-bank view", "PD from Rating_Map. Risk weight uses the Basel III corporate IRB formula (BIS CRE31). LGDs are modelled assumptions.")
    for rr, (t, v, f) in enumerate([("Base rating", "AA+", "@"), ("Stressed rating", "A", "@"), ("Ordinary collateral haircut", 0.40, "0%"), ("Extra climate haircut", 0.25, "0%"),
                                    ("Secured-part LGD, base", 0.25, "0%"), ("Secured-part LGD, stressed", 0.35, "0%")], 4):
        put(bk, f"A{rr}", t)
        put(bk, f"B{rr}", v, f, color=BLUE, fill=KEY if rr in (4, 5, 7) else None)
    dv2 = DataValidation(type="list", formula1=f"Rating_Map!$A$5:$A${last}")
    bk.add_data_validation(dv2)
    dv2.add("B4:B5")
    header(bk, 12, ["Facility", "Maturity (years)", "Collateral / exposure", "Unsecured LGD base", "Unsecured LGD stress", "Notches weaker", "PD base", "PD stress", "LGD base", "LGD stress",
                    "EL base bps", "EL stress bps", "EL change bps", "Risk weight base", "Risk weight stress", "Spread change bps", "Price change"])
    for i, (nm, mat, cov, l0, l1, add) in enumerate(FACILITIES, 13):
        for c, v, f in zip("ABCDEF", [nm, mat, cov, l0, l1, add], ["@", "0.0", '0.00"x"', "0%", "0%", "0"]):
            put(bk, f"{c}{i}", v, f)
        idx = lambda col, cell: f"INDEX({R(col)},MIN({len(q)},MATCH({cell},{R('A')},0)+$F{i}))"
        put(bk, f"G{i}", "=" + idx("G", "$B$4"), "0.00%")
        put(bk, f"H{i}", "=" + idx("G", "$B$5"), "0.00%")
        put(bk, f"I{i}", f"=MIN(1,C{i}*(1-$B$6))*$B$8+(1-MIN(1,C{i}*(1-$B$6)))*D{i}", "0.0%")
        put(bk, f"J{i}", f"=MIN(1,C{i}*(1-$B$6)*(1-$B$7))*$B$9+(1-MIN(1,C{i}*(1-$B$6)*(1-$B$7)))*E{i}", "0.0%")
        put(bk, f"K{i}", f"=G{i}*I{i}*10000", "0.0")
        put(bk, f"L{i}", f"=H{i}*J{i}*10000", "0.0")
        put(bk, f"M{i}", f"=L{i}-K{i}", "0.0", bold=True)
        for out, p, l in (("N", "G", "I"), ("O", "H", "J")):
            P, LG, M_ = f"{p}{i}", f"{l}{i}", f"MIN(MAX(B{i},1),5)"
            rho = f"(0.12*(1-EXP(-50*{P}))/(1-EXP(-50))+0.24*(1-(1-EXP(-50*{P}))/(1-EXP(-50))))"
            b = f"(0.11852-0.05478*LN({P}))^2"
            put(bk, f"{out}{i}", f"=12.5*{LG}*(NORMSDIST((NORMSINV({P})+SQRT({rho})*NORMSINV(0.999))/SQRT(1-{rho}))-{P})*(1+({M_}-2.5)*{b})/(1-1.5*{b})", "0%")
        put(bk, f"P{i}", "=" + idx("F", "$B$5") + "-" + idx("F", "$B$4"), BPS)
        put(bk, f"Q{i}", f"=-P{i}/10000*(1-1.09^-B{i})/0.09", "0.0%")
    widths(bk, 46, *[12] * 16)
    bk.row_dimensions[12].height = 44

    # ---- Transition finance ----------------------------------------------------------
    tf = wb.create_sheet("Transition_Finance", 12)
    title(tf, "Transition finance economics", "Deal terms are modelled assumptions, not quotes. The power-cost input is reported.")
    pr = [("Deal size (INR cr)", TERMS["deal_size"], NUM), ("Smelter power use (kWh/t)", TERMS["coal_kwh_per_t"], NUM), ("Round-the-clock renewable tariff (INR/kWh)", TERMS["re_tariff_inr_kwh"], "0.00"),
          ("Coal power emission factor (t/MWh)", TERMS["grid_factor_t_per_mwh"], "0.00"), ("PPA size (MW)", TERMS["re_mw"], NUM), ("Load factor", TERMS["re_cuf"], "0%"),
          ("Marginal carbon price to test (USD/t)", 50, "0.0")]
    for i, (t, v, f) in enumerate(pr, 4):
        put(tf, f"A{i}", t)
        put(tf, f"B{i}", v, f, fill=KEY if i in (6, 10) else None)
    put(tf, "A12", "Coal power cost implied by reported USD 493/t (INR/kWh)")
    put(tf, "B12", f"={S['R54']}*{S['R20']}/B5", "0.00")
    put(tf, "A13", "Carbon price at which the PPA breaks even (USD/t)", bold=True)
    put(tf, "B13", f"=(B6-B12)*1000/B7/{S['R20']}", USD, bold=True)
    put(tf, "A14", "PPA value a year at the tested carbon price (INR cr)", bold=True)
    put(tf, "B14", f"=B8*8760*B9*(B10*{S['R20']}*B7-(B6-B12)*1000)/10000000", NUM, bold=True)
    header(tf, 16, ["Instrument", "Benefit low bps", "Benefit high bps", "Cost low bps", "Cost high bps", "Net low INR cr", "Net high INR cr"])
    inst = [("Green bond (use of proceeds)", 3, 10, 2, 5), ("Sustainability-linked loan / bond", 5, 10, 3, 5), ("Ring-fenced transition capex facility", 10, 25, 5, 10),
            ("ECA / DFI blended green line", 60, 150, 25, 50), ("Accelerated depreciation / carbon-credit monetisation", 30, 70, 5, 10)]
    for i, row in enumerate(inst, 17):
        for c, v in zip("ABCDE", row):
            put(tf, f"{c}{i}", v, "0")
        put(tf, f"F{i}", f"=$B$4*(B{i}-E{i})/10000", "0.0")
        put(tf, f"G{i}", f"=$B$4*(C{i}-D{i})/10000", "0.0")
    widths(tf, 58, 14, 14, 12, 12, 14, 14)

    # ---- Dashboard -------------------------------------------------------------------
    db = wb.create_sheet("Dashboard", 13)
    title(db, "Dashboard")
    put(db, "A2", '="Borrower: "&borrower', bold=True)
    kp = [("Starting rating (model)", "=Engine!C57", "@"), ("Net debt / EBITDA now", "=Engine!C53", X), ("Interest cover now", "=Engine!C54", X),
          ("Carbon price at 2.5x cover, full auction", "=Breach_Solver!D9", USD), ("Carbon price at 2.0x leverage, full auction", "=Breach_Solver!D12", USD),
          ("Worst 5-year interest cover", "=MIN(Engine!D43,Engine!G43,Engine!J43,Engine!M43,Engine!P43)", X)]
    for i, (t, f, fm_) in enumerate(kp, 4):
        put(db, f"A{i}", t)
        put(db, f"B{i}", f, fm_, bold=True)
    put(db, "A12", "Scenario for the bridge", bold=True)
    put(db, "B12", "Disorderly", color=BLUE, fill=KEY)
    put(db, "A13", "Horizon", bold=True)
    put(db, "B13", "10Y", color=BLUE, fill=KEY)
    for cell, lst in (("B12", '"Baseline,Orderly,Disorderly,Hot House,Combined Tail"'), ("B13", '"1Y,5Y,10Y"')):
        v = DataValidation(type="list", formula1=lst)
        db.add_data_validation(v)
        v.add(cell)
    put(db, "A14", "Engine column")
    lastc = L(2 + ns)
    put(db, "B14", f"=MATCH(1,INDEX((Engine!$C$4:${lastc}$4=B12)*(Engine!$C$5:${lastc}$5=B13),0),0)", "0")
    eng = lambda row: f"INDEX(Engine!$C${row}:${lastc}${row},$B$14)"
    header(db, 16, ["Bridge (INR cr)", "Value", "Hidden base", "Total", "Decrease", "Running level"])
    steps = [("Reported EBITDA", "=s_ebitda", 1), ("India carbon", f"=-{eng(15)}", 0), ("EU CBAM", f"=-{eng(17)}", 0), ("Physical", f"=-{eng(12)}-{eng(13)}", 0),
             ("Insurance, disclosure", f"=-{eng(14)}-{eng(18)}", 0), ("Stressed EBITDA", f"={eng(20)}", 1), ("Interest", f"=-{eng(40)}", 0), ("Tax", f"=-{eng(41)}", 0),
             ("Sustaining capex, other", "=-(s_ebitda-s_interest-s_tax-s_fcf)", 0), ("Climate capex", f"=-{eng(21)}", 0), ("Stressed FCF before growth", f"={eng(50)}", 1)]
    for i, (t, f, tot) in enumerate(steps, 17):
        put(db, f"A{i}", t, bold=bool(tot))
        put(db, f"B{i}", f, NUM)
        put(db, f"F{i}", f"=B{i}" if tot else f"=F{i - 1}+B{i}", NUM)
        put(db, f"C{i}", 0 if tot else f"=MAX(0,MIN(F{i - 1},F{i}))", NUM, color=BLACK)
        put(db, f"D{i}", f"=B{i}" if tot else 0, NUM, color=BLACK)
        put(db, f"E{i}", 0 if tot else f"=MAX(0,F{i - 1})-MAX(0,F{i})", NUM, color=BLACK)
    put(db, "A29", "The chart shows levels above zero. If cash flow turns negative, read the exact step in the Value column.")
    ch = BarChart()
    ch.type, ch.grouping, ch.overlap, ch.gapWidth = "col", "stacked", 100, 45
    ch.title = "Reported EBITDA to stressed free cash flow (INR crore)"
    for col in (3, 4, 5):
        ch.add_data(Reference(db, min_col=col, min_row=16, max_row=27), titles_from_data=True)
    ch.set_categories(Reference(db, min_col=1, min_row=17, max_row=27))
    ch.series[0].graphicalProperties.noFill = True
    ch.series[0].graphicalProperties.line.noFill = True
    ch.series[1].graphicalProperties.solidFill = "257DE0"
    ch.series[2].graphicalProperties.solidFill = "F47230"
    ch.legend = None
    ch.x_axis.tickLblPos = "low"
    ch.width, ch.height = 26, 11
    db.add_chart(ch, "H3")
    header(db, 31, ["Interest cover by scenario", "Baseline", "Orderly", "Disorderly", "Hot House"])
    for i, h in enumerate(["1Y", "5Y", "10Y"]):
        put(db, f"A{32 + i}", h)
        for j in range(4):
            put(db, f"{L(2 + j)}{32 + i}", f"=Engine!{L(3 + 3 * j + i)}43", X)
    c2 = BarChart()
    c2.type, c2.grouping, c2.gapWidth, c2.overlap = "col", "clustered", 60, -5
    c2.title = "Interest cover (x) by horizon"
    c2.add_data(Reference(db, min_col=2, max_col=5, min_row=31, max_row=34), titles_from_data=True)
    c2.set_categories(Reference(db, min_col=1, min_row=32, max_row=34))
    for s_, col in zip(c2.series, ["8A8A8A", "00B894", "F47230", "257DE0"]):
        s_.graphicalProperties.solidFill = col
    c2.legend.position = "b"
    c2.legend.overlay = False
    c2.width, c2.height = 26, 10
    db.add_chart(c2, "H27")
    for c_ in (ch, c2):
        c_.roundedCorners = False
        c_.title.overlay = False
        c_.x_axis.delete = c_.y_axis.delete = False
    widths(db, 44, 16, 14, 14, 14, 14, 3)

    # ---- Checks ----------------------------------------------------------------------
    ck = wb.create_sheet("Checks")
    title(ck, "Checks", "Python values are pasted for comparison. They apply only to Group FY26 with all multipliers at 1.0 and unchanged assumptions.")
    put(ck, "A3", "Overall", bold=True)
    header(ck, 5, ["Check", "Excel", "Expected", "Difference", "Status"])
    py = model.run_all_scenarios(x, A["group"])
    items = [("Net debt = gross debt - cash", f"={S['R09']}-{S['R10']}", f"={S['R11']}", 1),
             ("Segment EBITDA adds to reported EBITDA", f"=Clusters!D{e}", f"={S['R02']}", 1),
             ("Reported leverage 0.95x", f"=ROUND({S['R11']}/{S['R02']},2)", 0.95, 0.001),
             ("Bridge ends at stressed free cash flow", "=F26", None, 1)]
    items[3] = ("Bridge ends at stressed free cash flow", "=Dashboard!F26", "=Dashboard!B27", 1)
    for j, row in enumerate(py.itertuples()):
        c = L(3 + j)
        items += [(f"{row.scenario} {row.horizon}: EBITDA vs Python", f"=Engine!{c}20", round(row.ebitda, 4), 0.5),
                  (f"{row.scenario} {row.horizon}: leverage vs Python", f"=Engine!{c}42", round(row.nd_ebitda, 6), 0.001),
                  (f"{row.scenario} {row.horizon}: notches vs Python", f"=Engine!{c}47", row.notches, 0.1)]
    items.append(("Carbon price at 2.5x cover vs Python", "=Breach_Solver!D9", round(breach.breakeven_carbon(x, A["group"], icr=2.5), 6), 0.01))
    for i, (t, f, exp, tol) in enumerate(items, 6):
        put(ck, f"A{i}", t)
        put(ck, f"B{i}", f, "#,##0.00")
        put(ck, f"C{i}", exp, "#,##0.00")
        put(ck, f"D{i}", f"=B{i}-C{i}", "0.000")
        guard = "Python" in t
        test = f'IF(ABS(D{i})<={tol},"OK","CHECK")'
        put(ck, f"E{i}", f'=IF(borrower<>Anchors!$B$4,"n/a",{test})' if guard else "=" + test)
    z = 5 + len(items)
    put(ck, "B3", f'=IF(COUNTIF(E6:E{z},"CHECK")=0,"ALL OK","REVIEW")', bold=True)
    ck.conditional_formatting.add(f"E6:E{z}", FormulaRule(formula=['E6="CHECK"'], fill=red))
    widths(ck, 52, 16, 16, 14, 10)

    wb.move_sheet("Sources", 0)
    for w in wb.worksheets:
        w.page_setup.orientation = "landscape"
        w.page_setup.fitToWidth, w.page_setup.fitToHeight = 1, 0
        w.sheet_properties.pageSetUpPr.fitToPage = True
    OUT.parent.mkdir(exist_ok=True)
    wb.save(OUT)
    return OUT


if __name__ == "__main__":
    print("Saved", build())
