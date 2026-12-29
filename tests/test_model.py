"""Checks on arithmetic, logic and source tie-outs. Run:  pytest"""
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT)]

import run_all
from climate_credit import bank, breach, model, montecarlo
from climate_credit.inputs import build_anchors, load_inputs, usd_mn_to_cr


@pytest.fixture(scope="module")
def ctx():
    x = load_inputs()
    return x, build_anchors(x)


def test_net_debt_ties_out(ctx):
    r = ctx[0]["r"]
    assert abs(r["R09"] - r["R10"] - r["R11"]) <= 1
    assert round(r["R11"] / r["R02"], 2) == 0.95        # reported leverage


def test_segments_add_to_reported_ebitda(ctx):
    x, _ = ctx
    assert x["clusters"]["ebitda_inr_cr"].sum() == pytest.approx(x["r"]["R02"], abs=1)


def test_scorecard_matches_actual_ratings(ctx):
    """FY26 credit metrics should score AA+ and the weaker FY25 EBITDA should score AA."""
    x, a = ctx
    assert model.run_scenario(x, a["group"], "Baseline")["base_rating"][0] == "AA+"
    assert model.run_scenario(x, a["midcycle"], "Baseline")["base_rating"][0] == "AA"


def test_breakeven_price_lands_on_threshold(ctx):
    x, a = ctx
    for days in (0, 30):
        p = breach.breakeven_carbon(x, a["group"], icr=2.5, days=days)
        assert breach.ebitda_after(x, a["group"], p, days) / a["group"].interest == pytest.approx(2.5)
        p = breach.breakeven_carbon(x, a["vaml"], leverage=2.0, days=days)
        e = breach.ebitda_after(x, a["vaml"], p, days)
        assert a["vaml"].net_debt / e == pytest.approx(2.0)


def test_outage_reduces_carbon_bill(ctx):
    """No carbon tax on output that was never produced."""
    x, a = ctx
    s = x["scenarios"].loc[("Disorderly", "10Y")].copy()
    high = s.copy()
    high["physical_mult"] = 8.0
    assert (model.ebitda_channels(x, a["group"], high)["india_carbon"]
            < model.ebitda_channels(x, a["group"], s)["india_carbon"])


def test_combined_tail_is_less_than_sum_of_parts(ctx):
    x, a = ctx
    loss = lambda n: model.run_scenario(x, a["group"], n).set_index("horizon").loc["10Y", "ebitda_loss"]
    assert max(loss("Disorderly"), loss("Hot House")) < loss("Combined Tail") < loss("Disorderly") + loss("Hot House")


def test_normal_weather_costs_nothing_extra(ctx):
    x, a = ctx
    c = model.ebitda_channels(x, a["group"], x["scenarios"].loc[("Baseline", "1Y")])
    assert c["phys_acute"] == 0 and c["phys_chronic"] == 0


def test_cbam_is_capped(ctx):
    x, a = ctx
    for _, s in x["scenarios"].iterrows():
        assert 0 <= model.cbam_cost_per_t(x, s, a["group"]) <= x["a"]["diversion_cap"]


def test_bridge_adds_up(ctx):
    x, a = ctx
    for key in a:                       # includes a borrower whose tax bill falls to zero
        for scen in ("Orderly", "Disorderly", "Combined Tail"):
            row = model.run_scenario(x, a[key], scen).set_index("horizon").loc["10Y"]
            level = 0.0
            for _, v, kind in run_all.bridge(a[key], row):
                if kind == "total" and level:
                    assert level == pytest.approx(v, abs=1e-6)
                level = v if kind == "total" else level + v


def test_irb_formula_known_value():
    """Textbook check: PD 1%, LGD 45%, 2.5 years gives a risk weight of about 92%."""
    assert bank.irb_risk_weight(0.01, 0.45, 2.5) == pytest.approx(0.923, abs=0.003)


def test_monte_carlo_is_repeatable_and_climate_adds_risk(ctx):
    x, a = ctx
    beta = x["r"]["R28"] * 10 * usd_mn_to_cr(x)
    run = lambda c: montecarlo.simulate(x, a["group"], beta, 0.83, 2.5, 2.5, climate=c)["p_breach"]
    assert run(True) == run(True)
    assert run(True) > run(False)


def test_every_reported_row_has_a_source(ctx):
    rep = ctx[0]["reported"]
    assert rep["url"].str.startswith("http").all()
    assert rep["source_document"].notna().all()
    assert rep.index.is_unique


def test_price_volatility_matches_history(ctx):
    """Simulated yearly EBITDA swing should sit near the FY22-FY26 record (about 22%)."""
    r = ctx[0]["r"]
    hist = np.diff(np.log([r["H01"], r["H02"], r["H03"], r["R04"], r["R02"]])).std(ddof=1)
    p = montecarlo.PARAMS
    beta = r["R28"] * 10 * usd_mn_to_cr(ctx[0]) / r["R02"]
    assert p["price_vol"] * (1 - p["cost_offset"]) * beta == pytest.approx(hist, abs=0.05)
