"""Breaking points: carbon price alone, carbon price + outage days, refinancing wall."""
from __future__ import annotations

import numpy as np
import pandas as pd

from .inputs import Anchor, usd_mn_to_cr


def ebitda_after(inputs, anchor: Anchor, carbon_usd, days, priced_share=1.0, pass_through=0.0):
    """EBITDA under a carbon price on `priced_share` of Scope 1+2 plus outage days."""
    k, lev = usd_mn_to_cr(inputs), inputs["a"]["op_leverage"]
    down = np.asarray(days) / 365.0
    carbon = (np.asarray(carbon_usd) * k * anchor.emissions_all * priced_share
              * (1 - pass_through) * (1 - down))
    return anchor.ebitda * (1 - lev * down) - carbon


def breakeven_carbon(inputs, anchor: Anchor, *, icr=None, leverage=None, days=0.0,
                     priced_share=1.0, pass_through=0.0) -> float:
    """Closed-form carbon price (USD/t) at which one threshold is hit. Balance sheet is static."""
    if (icr is None) == (leverage is None):
        raise ValueError("give exactly one of icr or leverage")
    need = icr * anchor.interest if icr is not None else anchor.net_debt / leverage
    k, lev = usd_mn_to_cr(inputs), inputs["a"]["op_leverage"]
    down = days / 365.0
    room = anchor.ebitda * (1 - lev * down) - need
    per_usd = k * anchor.emissions_all * priced_share * (1 - pass_through) * (1 - down)
    return max(room, 0.0) / per_usd


def threshold_table(inputs, anchor: Anchor, tests, days=(0, 15, 30, 60)) -> pd.DataFrame:
    rows = []
    for label, kw in tests:
        row = {"perimeter": anchor.name, "threshold": label}
        for d in days:
            row[f"usd_t_at_{d}d"] = breakeven_carbon(inputs, anchor, days=d, **kw)
        rows.append(row)
    return pd.DataFrame(rows)


def icr_grid(inputs, anchor: Anchor, prices, days) -> np.ndarray:
    p, d = np.meshgrid(prices, days)
    return ebitda_after(inputs, anchor, p, d) / anchor.interest


def leverage_grid(inputs, anchor: Anchor, prices, days) -> np.ndarray:
    p, d = np.meshgrid(prices, days)
    e = ebitda_after(inputs, anchor, p, d)
    return np.where(e > 0, anchor.net_debt / np.where(e > 0, e, 1), np.inf)


def refinancing_wall(inputs, anchor: Anchor) -> dict:
    """36-month sources vs uses for a group perimeter, before any new borrowing."""
    r, a = inputs["r"], inputs["a"]
    t = a["tax_rate"]
    wall = r["R15"] + r["R16"] + r["R17"]
    fcf3 = 3 * anchor.fcf_pre_growth
    capex3 = 3 * r["R14"]
    div3 = 3 * r["R53"] * a["shares_crore"]
    parent_cash = r["R10"] - r["R48"]            # cash outside Hindustan Zinc
    surplus = fcf3 - wall
    shock = surplus / (3 * (1 - t))
    shock_cash = (surplus + parent_cash) / (3 * (1 - t))
    per_usd = usd_mn_to_cr(inputs) * anchor.emissions_all
    return {"perimeter": anchor.name, "maturities_36m": wall, "fcf_36m": fcf3,
            "coverage_x": fcf3 / wall, "annual_ebitda_shock_to_fail": shock,
            "shock_pct_ebitda": shock / anchor.ebitda, "carbon_usd_to_fail": shock / per_usd,
            "accessible_cash": parent_cash, "shock_pct_with_cash": shock_cash / anchor.ebitda,
            "growth_capex_36m": capex3, "dividends_36m": div3,
            "gap_after_capex": fcf3 - wall - capex3,
            "gap_after_capex_dividends": fcf3 - wall - capex3 - div3}
