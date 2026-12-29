"""Rebuild every table and chart:  python run_all.py"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))

import pandas as pd

from climate_credit import bank, breach, charts, finance, model, montecarlo
from climate_credit.inputs import build_anchors, load_inputs, usd_mn_to_cr

TABLES, CHARTS = ROOT / "outputs" / "tables", ROOT / "outputs" / "charts"

THRESHOLDS = [
    ("Interest cover 2.5x", {"icr": 2.5}),
    ("Interest cover 2.0x", {"icr": 2.0}),
    ("Net debt/EBITDA 2.5x", {"leverage": 2.5}),
    ("Net debt/EBITDA 2.0x", {"leverage": 2.0}),
    ("Net debt/EBITDA 1.5x", {"leverage": 1.5}),
]


def simulate_pair(inputs, anchor, beta_usd_mn_per_10pct, midcycle_ebitda, icr, lev):
    """Run the simulation with climate off and on, using the reported price sensitivity."""
    beta = beta_usd_mn_per_10pct * 10 * usd_mn_to_cr(inputs)
    keep = 1 - montecarlo.PARAMS["cost_offset"]
    ratio = 1 - (anchor.ebitda - midcycle_ebitda) / (beta * keep)
    return tuple(montecarlo.simulate(inputs, anchor, beta, ratio, icr, lev, climate=c) for c in (False, True))


def bridge(anchor, row, tax_rate=0.2517) -> list:
    """Reported EBITDA -> stressed free cash flow, INR thousand crore. Adds up exactly."""
    other = anchor.ebitda - anchor.interest - anchor.tax - anchor.fcf_pre_growth
    tax = max(0.0, anchor.tax - (anchor.ebitda - row.ebitda + row.interest - anchor.interest) * tax_rate)
    k = 1000
    return [("Reported\nEBITDA", anchor.ebitda / k, "total"),
            ("India\ncarbon", -row.india_carbon / k, "change"),
            ("EU CBAM", -row.cbam / k, "change"),
            ("Physical\nlosses", -(row.phys_acute + row.phys_chronic) / k, "change"),
            ("Insurance,\ndisclosure", -(row.insurance + row.disclosure) / k, "change"),
            ("Stressed\nEBITDA", row.ebitda / k, "total"),
            ("Interest", -row.interest / k, "change"),
            ("Tax", -tax / k, "change"),
            ("Sustaining\ncapex, other", -other / k, "change"),
            ("Climate\ncapex", -row.climate_capex / k, "change"),
            ("Free cash flow\nbefore growth", row.fcf_pre_growth / k, "total")]


def refresh_site(x, A, scen) -> None:
    """Write current model numbers into the web page (index.html)."""
    data = {"op_leverage": float(x["a"]["op_leverage"]), "fx_cr": float(usd_mn_to_cr(x)),
            "anchors": {k: {"name": v.name, "ebitda": round(float(v.ebitda), 2), "interest": round(float(v.interest), 2),
                            "net_debt": round(float(v.net_debt), 2), "emissions": round(float(v.emissions_all), 4),
                            "leverage_test": 2.0 if v.aluminium_only else 2.5} for k, v in A.items()},
            "results": {k: [[r.scenario, r.horizon, round(r.ebitda), round(r.nd_ebitda, 2), round(r.icr, 2), r.rating, r.notches]
                            for r in df.itertuples()] for k, df in scen.items()}}
    page = ROOT / "index.html"
    tag = '<script id="model-data" type="application/json">'
    head, rest = page.read_text(encoding="utf-8").split(tag, 1)
    page.write_text(head + tag + json.dumps(data) + "</script>" + rest.split("</script>", 1)[1], encoding="utf-8")


def main() -> dict:
    TABLES.mkdir(parents=True, exist_ok=True)
    CHARTS.mkdir(parents=True, exist_ok=True)
    x = load_inputs()
    A = build_anchors(x)
    r = x["r"]

    scen = {k: model.run_all_scenarios(x, a) for k, a in A.items()}
    pd.concat(scen.values()).round(4).to_csv(TABLES / "scenario_results.csv", index=False)
    val = pd.concat([model.valuation(x, A["group"], scen["group"], h).assign(horizon=h) for h in ("5Y", "10Y")])
    val.round(4).to_csv(TABLES / "valuation.csv", index=False)
    thr = pd.concat([breach.threshold_table(x, a, THRESHOLDS) for a in A.values()])
    thr.round(2).to_csv(TABLES / "breach_thresholds.csv", index=False)
    wall = pd.DataFrame([breach.refinancing_wall(x, A[k]) for k in ("group", "midcycle")])
    wall.round(3).to_csv(TABLES / "refinancing_wall.csv", index=False)

    fac = bank.facility_table(x, "AA+", "A")
    fac.round(5).to_csv(TABLES / "bank_facilities.csv", index=False)
    fin = finance.instrument_table(x)
    fin.round(2).to_csv(TABLES / "transition_finance.csv", index=False)

    al, grp = r["R29"], r["R28"]
    mc = {"group": simulate_pair(x, A["group"], grp, r["R04"], 2.5, 2.5),
          "vaml": simulate_pair(x, A["vaml"], al, r["H04"], 2.5, 2.0),
          "vaml_latest": simulate_pair(x, A["vaml_latest"], al, r["R39"], 2.5, 2.0)}
    mc_table = pd.DataFrame([{"perimeter": A[k].name, "p_breach_price_only": off["p_breach"],
                              "p_breach_with_climate": on["p_breach"],
                              "climate_effect": on["p_breach"] - off["p_breach"],
                              "std_error": on["std_error"]} for k, (off, on) in mc.items()])
    mc_table.round(4).to_csv(TABLES / "monte_carlo.csv", index=False)

    charts.heatmap(x, A["group"], CHARTS / "01_icr_heatmap.png")
    charts.frontier(x, [
        ("Group FY26, cover 2.5x", A["group"], {"icr": 2.5}, charts.BLUE, 0),
        ("Vedanta Aluminium Mar-26,\nleverage 2.0x", A["vaml"], {"leverage": 2.0}, charts.ORANGE, 12),
        ("Vedanta Aluminium Sep-26,\nleverage 2.0x", A["vaml_latest"], {"leverage": 2.0}, charts.AQUA, 0),
    ], CHARTS / "02_breach_frontier.png")
    charts.leverage_paths({
        "Consolidated group (FY26)": (scen["group"], A["group"].net_debt / A["group"].ebitda, 2.5, "2.5x trigger proxy"),
        "Vedanta Aluminium (Mar-26 balance sheet)": (scen["vaml"], A["vaml"].net_debt / A["vaml"].ebitda, 2.0, "2.0x rating trigger"),
    }, CHARTS / "03_leverage_paths.png")
    g = scen["group"].set_index(["scenario", "horizon"])
    charts.waterfall(bridge(A["group"], g.loc[("Disorderly", "10Y")]), CHARTS / "04_ebitda_to_fcf_bridge.png",
                     "From reported EBITDA to stressed free cash flow: group, Disorderly, 10 years")
    charts.mc_chart(*mc["group"], 2.5, CHARTS / "05_monte_carlo_icr.png", "consolidated group")

    refresh_site(x, A, scen)
    summary = {
        "fx_inr_per_usd": float(r["R20"]),
        "aluminium_emissions_mt": float(A["vaml"].emissions_all),
        "ppa_breakeven_usd_t": float(finance.ppa_breakeven_carbon(x)),
        "coal_power_inr_kwh": float(finance.coal_power_cost(x)),
        "market_cap_inr_cr": float(r["R50"] * x["a"]["shares_crore"]),
        "market_ev_multiple": float(val["multiple"].iloc[0] / 0.97),
    }
    (TABLES / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(scen["group"][["scenario", "horizon", "ebitda", "nd_ebitda", "icr", "rating", "notches"]].round(2).to_string(index=False))
    print("\nSimulated chance of breaching a covenant proxy within three years")
    print(mc_table.round(3).to_string(index=False))
    print(f"\nDone. Tables: {TABLES.relative_to(ROOT)}  Charts: {CHARTS.relative_to(ROOT)}")
    return {"x": x, "A": A, "scen": scen, "val": val, "thr": thr, "wall": wall, "fac": fac, "fin": fin, "mc": mc_table, "summary": summary}


if __name__ == "__main__":
    main()
