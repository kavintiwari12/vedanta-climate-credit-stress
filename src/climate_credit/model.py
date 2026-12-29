"""Scenario engine: climate drivers -> EBITDA -> cash flow -> credit metrics -> rating.

Order of operations (prevents double counting):
  0. Normal weather losses are already in reported EBITDA; only the excess is charged.
  1. Physical shocks remove output first.
  2. Carbon cost is charged only on the output that is left.
  3. CBAM is net of the Indian carbon price already paid, and capped at the cost of
     selling the tonne outside the EU.
"""
from __future__ import annotations

import pandas as pd

from .inputs import HORIZONS, Anchor, usd_mn_to_cr


# ---------- EBITDA channels ----------------------------------------------------------
def lost_output(inputs: dict, anchor: Anchor, mult: float) -> tuple[float, float]:
    """EBITDA-weighted share of output lost to (outage days, chronic derating).

    Reported EBITDA already contains a normal year of weather and outages, so only the
    part above 1.0x normal is counted.
    """
    extra = max(mult - 1.0, 0.0)
    c = inputs["clusters"]
    if anchor.aluminium_only:
        c = c[c["is_aluminium"] == 1]
    w = c["ebitda_inr_cr"] / c["ebitda_inr_cr"].sum()
    acute = float((w * c["base_outage_days"]).sum()) * extra / 365.0
    chronic = float((w * c["base_derate"]).sum()) * extra
    return acute, chronic


def cbam_cost_per_t(inputs: dict, s: pd.Series, anchor: Anchor) -> float:
    """USD per tonne of aluminium sold to the EU, before pass-through."""
    a = inputs["a"]
    payable = max(0.0, a["cbam_ee_direct"] - a["cbam_benchmark"] * (1 - s["cbam_phase"]))
    if s["cbam_indirect"]:
        payable += a["cbam_ee_indirect"] * s["cbam_phase"]
    paid_at_home = s["priced_shortfall"] * a["cbam_ee_direct"] * s["india_carbon_usd"]
    if s["cbam_indirect"]:
        paid_at_home += s["priced_shortfall"] * a["cbam_ee_indirect"] * s["india_carbon_usd"]
    gross = payable * s["eua_eur"] * a["eur_usd"] - paid_at_home
    return min(max(gross, 0.0), a["diversion_cap"])


def ebitda_channels(inputs: dict, anchor: Anchor, s: pd.Series) -> dict:
    a, k = inputs["a"], usd_mn_to_cr(inputs)
    acute, chronic = lost_output(inputs, anchor, s["physical_mult"])
    lost = acute + chronic
    phys_acute = anchor.ebitda * a["op_leverage"] * acute * (1 - s["bi_recovery"])
    phys_chronic = anchor.ebitda * a["op_leverage"] * chronic
    premium = a["insurance_premium_base"] * anchor.premium_share * s["premium_uplift"]
    covered = anchor.emissions_wide if s["wide_coverage"] else anchor.emissions_ccts
    ccts = (covered * (1 - lost) * s["priced_shortfall"] * s["india_carbon_usd"] * k
            * (1 - s["pass_through"]))
    cbam = (anchor.aluminium_mt * a["eu_share_aluminium"] * (1 - lost)
            * cbam_cost_per_t(inputs, s, anchor) * k * (1 - s["pass_through"]))
    out = {"lost_output": lost, "phys_acute": phys_acute, "phys_chronic": phys_chronic,
           "insurance": premium, "india_carbon": ccts, "cbam": cbam,
           "disclosure": s["disclosure_inr_cr"]}
    out["ebitda_loss"] = sum(v for key, v in out.items() if key != "lost_output")
    return out


# ---------- Rating scorecard ---------------------------------------------------------
RATING_CAP_SCORE = 2   # AA+: parent linkage stops the borrower scoring AAA


def _score(value: float, cuts: pd.Series, scores: pd.Series, higher_is_better: bool) -> int:
    ok = (value >= cuts) if higher_is_better else (value <= cuts)
    return int(scores[ok].min())


def scorecard(inputs: dict, nd_ebitda: float, icr: float, ffo_debt: float) -> tuple[float, str]:
    """Weighted score: 40% leverage, 35% coverage, 25% FFO/Debt. Rounded half up."""
    m = inputs["rating_map"]
    lev = _score(nd_ebitda, m["nd_ebitda_max"], m["score"], False)
    cov = _score(icr, m["icr_min"], m["score"], True)
    ffo = _score(ffo_debt, m["ffo_debt_min"], m["score"], True)
    raw = max(0.40 * lev + 0.35 * cov + 0.25 * ffo, RATING_CAP_SCORE)
    rating = m.set_index("score")["rating"][int(raw + 0.5)]
    return raw, rating


def lookup(inputs: dict, rating: str, col: str) -> float:
    return float(inputs["rating_map"].set_index("rating")[col][rating])


# ---------- Full scenario path -------------------------------------------------------
def _cumulative(y1: float, y5: float, y10: float) -> dict:
    """Cash shortfall accumulated to each horizon, straight-line between horizons."""
    c5 = 5 * (y1 + y5) / 2
    return {"1Y": y1, "5Y": c5, "10Y": c5 + 5 * (y5 + y10) / 2}


def _metrics(anchor: Anchor, t: float, loss: float, d_int: float, d_debt: float) -> dict:
    ebitda = anchor.ebitda - loss
    interest = anchor.interest + d_int
    tax = max(0.0, anchor.tax - t * (loss + d_int))
    return {"ebitda": ebitda, "interest": interest, "net_debt": anchor.net_debt + d_debt,
            "gross_debt": anchor.gross_debt + d_debt,
            "nd_ebitda": (anchor.net_debt + d_debt) / ebitda, "icr": ebitda / interest,
            "ffo_debt": (ebitda - interest - tax) / (anchor.gross_debt + d_debt)}


def run_scenario(inputs: dict, anchor: Anchor, scenario: str) -> pd.DataFrame:
    """Two-pass solve. Pass 1 finds the rating; pass 2 adds the wider spread to interest."""
    a, t = inputs["a"], inputs["a"]["tax_rate"]
    reprice = {"1Y": a["reprice_1y"], "5Y": a["reprice_5y"], "10Y": a["reprice_10y"]}
    base_ratios = _metrics(anchor, t, 0, 0, 0)
    _, base_rating = scorecard(inputs, base_ratios["nd_ebitda"], base_ratios["icr"],
                               base_ratios["ffo_debt"])
    S = {h: inputs["scenarios"].loc[(scenario, h)] for h in HORIZONS}
    ch = {h: ebitda_channels(inputs, anchor, S[h]) for h in HORIZONS}

    def cash_loss(h, d_int=0.0):
        hit = ch[h]["ebitda_loss"] + d_int
        tax_saved = min(anchor.tax, t * hit)       # savings stop once the tax bill reaches zero
        return hit - tax_saved + S[h]["climate_capex_inr_cr"]

    cum1 = _cumulative(*(cash_loss(h) for h in HORIZONS))
    keep = 1 - a["dividend_flex"]
    d_int, spread1 = {}, {}
    for h in HORIZONS:
        d_debt = cum1[h] * keep
        m = _metrics(anchor, t, ch[h]["ebitda_loss"], 0, d_debt)
        _, rating1 = scorecard(inputs, m["nd_ebitda"], m["icr"], m["ffo_debt"])
        widen = max(0.0, lookup(inputs, rating1, "spread_bps")
                    - lookup(inputs, base_rating, "spread_bps"))
        spread1[h] = widen
        d_int[h] = widen / 1e4 * reprice[h] * anchor.gross_debt + a["new_debt_rate"] * d_debt
    cum2 = _cumulative(*(cash_loss(h, d_int[h]) for h in HORIZONS))

    rows = []
    for h in HORIZONS:
        loss = ch[h]["ebitda_loss"]
        m = _metrics(anchor, t, loss, d_int[h], cum2[h] * keep)
        raw, rating = scorecard(inputs, m["nd_ebitda"], m["icr"], m["ffo_debt"])
        rev = anchor.revenue * (1 - ch[h]["lost_output"])
        rows.append({
            "perimeter": anchor.name, "scenario": scenario, "horizon": h, **ch[h], **m,
            "margin_delta_bps": (m["ebitda"] / rev - anchor.ebitda / anchor.revenue) * 1e4,
            "fcf_delta": -cash_loss(h, d_int[h]), "climate_capex": S[h]["climate_capex_inr_cr"],
            "fcf_pre_growth": anchor.fcf_pre_growth - cash_loss(h, d_int[h]),
            "base_rating": base_rating, "score": raw, "rating": rating,
            "notches": int(lookup(inputs, rating, "score") - lookup(inputs, base_rating, "score")),
            "spread_widening_bps": spread1[h],
        })
    return pd.DataFrame(rows)


def run_all_scenarios(inputs: dict, anchor: Anchor) -> pd.DataFrame:
    names = list(dict.fromkeys(inputs["scenarios"].index.get_level_values(0)))
    return pd.concat([run_scenario(inputs, anchor, n) for n in names], ignore_index=True)


# ---------- Valuation ----------------------------------------------------------------
def valuation(inputs: dict, anchor: Anchor, results: pd.DataFrame, horizon: str = "10Y") -> pd.DataFrame:
    """Equity cushion after the EBITDA loss and the lower terminal multiple."""
    r, a = inputs["r"], inputs["a"]
    t = a["tax_rate"]
    mcap = r["R50"] * a["shares_crore"]
    nci = r["R49"] / 0.607 * 0.393
    multiple = (mcap + r["R11"] + nci) / r["R02"]
    we = mcap / (mcap + r["R11"])        # today's weights, so WACC cannot fall just because debt rises
    rows = []
    for _, x in results[results["horizon"] == horizon].iterrows():
        s = inputs["scenarios"].loc[(x["scenario"], horizon)]
        cut = s["ev_multiple_haircut"]
        ev = x["ebitda"] * multiple * (1 - cut)
        equity = ev - x["net_debt"] - nci
        kd = r["R19"] + x["spread_widening_bps"] / 1e4
        d_e = max(x["net_debt"], 0) / equity if equity > 0 else float("nan")   # nan = no equity left
        ke = a["rf"] + a["beta_u"] * (1 + (1 - t) * d_e) * a["erp"]
        rows.append({"scenario": x["scenario"], "ev": ev, "net_debt": x["net_debt"], "nci": nci,
                     "equity": equity, "equity_change": equity / mcap - 1, "ke": ke, "kd": kd,
                     "wacc": we * ke + (1 - we) * kd * (1 - t), "multiple": multiple * (1 - cut)})
    out = pd.DataFrame(rows)
    out.attrs.update(market_cap=mcap, market_multiple=multiple)
    return out
