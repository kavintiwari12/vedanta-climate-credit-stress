"""10,000-path simulation of covenant breach over three years, with climate on or off."""
from __future__ import annotations

import numpy as np

from .inputs import Anchor, usd_mn_to_cr

PARAMS = {
    "price_vol": 0.18,          # annual volatility of the commodity basket
    "cost_offset": 0.30,        # share of a price fall recovered through cheaper inputs
    "mean_reversion": 0.35,     # yearly pull toward the mid-cycle price
    "corr_price_carbon": -0.25, # negative = carbon spikes when commodity prices fall
    "carbon_mu_usd": 12.0,      # median effective carbon price
    "carbon_sigma": 0.70,       # lognormal sigma
    "shortfall_low": 0.01, "shortfall_mode": 0.03, "shortfall_high": 0.12,
    "p_severe_policy": 0.04,    # yearly chance of a sudden step to broad auctioning
    "severe_priced_share": 0.35, "severe_price_usd": 60.0,
    "event_rate": 0.8,          # severe weather or grid events a year
    "event_days_median": 4.0, "event_days_sigma": 1.0,
}


def simulate(inputs: dict, anchor: Anchor, price_beta: float, midcycle_ratio: float,
             icr_floor: float, leverage_cap: float, n: int = 10_000, years: int = 3,
             seed: int = 42, climate: bool = True, params: dict | None = None) -> dict:
    """price_beta = EBITDA (INR crore) gained per 100% rise in basket price.

    midcycle_ratio = mid-cycle price / today's price. The same random draws are used with
    climate on and off, so the difference between the two runs is the climate effect alone.
    """
    p = {**PARAMS, **(params or {})}
    rng = np.random.default_rng(seed)
    k, a = usd_mn_to_cr(inputs), inputs["a"]
    t = a["tax_rate"]
    log_p, net_debt = np.zeros(n), np.full(n, anchor.net_debt)
    breached = np.zeros(n, bool)
    path_icr, path_lev = [], []
    for _ in range(years):
        z1, z2 = rng.standard_normal((2, n))
        zc = p["corr_price_carbon"] * z1 + np.sqrt(1 - p["corr_price_carbon"] ** 2) * z2
        log_p += (p["mean_reversion"] * (np.log(midcycle_ratio) - log_p)
                  - 0.5 * p["price_vol"] ** 2 + p["price_vol"] * z1)
        carbon = p["carbon_mu_usd"] * np.exp(p["carbon_sigma"] * zc)
        share = rng.triangular(p["shortfall_low"], p["shortfall_mode"], p["shortfall_high"], n)
        severe = rng.random(n) < p["p_severe_policy"]
        events = rng.poisson(p["event_rate"], n)
        days = events * p["event_days_median"] * np.exp(p["event_days_sigma"] * rng.standard_normal(n))
        e = anchor.ebitda + price_beta * (1 - p["cost_offset"]) * (np.exp(log_p) - 1)
        if climate:
            price = np.where(severe, np.maximum(carbon, p["severe_price_usd"]), carbon)
            share = np.where(severe, p["severe_priced_share"], share)
            down = np.minimum(days, 180) / 365
            e = e - np.maximum(e, 0) * a["op_leverage"] * down
            e = e - price * share * anchor.emissions_ccts * k * (1 - down)
        net_debt = net_debt + (anchor.ebitda - e) * (1 - t) * (1 - a["dividend_flex"])
        icr = e / anchor.interest
        lev = np.where(e > 0, net_debt / np.maximum(e, 1), 99.0)
        breached |= (icr < icr_floor) | (lev > leverage_cap)
        path_icr.append(icr)
        path_lev.append(lev)
    prob = breached.mean()
    return {"p_breach": prob, "std_error": float(np.sqrt(prob * (1 - prob) / n)),
            "icr_year3": path_icr[-1], "leverage_year3": path_lev[-1]}
