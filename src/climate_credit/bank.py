"""Lending-bank lens: PD, LGD, expected loss, Basel IRB risk weight, spread mark-to-market."""
from __future__ import annotations

from math import exp, log, sqrt
from statistics import NormalDist

import pandas as pd

from .model import lookup

N = NormalDist()

# name, maturity, collateral/EAD, baseline LGD unsecured, stressed LGD unsecured, notch add-on
FACILITIES = [
    ("Revolving credit (unsecured)", 1.0, 0.00, 0.40, 0.50, 0),
    ("Secured term loan (plant + current assets)", 4.0, 1.25, 0.40, 0.50, 0),
    ("Unsecured bond / NCD", 3.0, 0.00, 0.40, 0.55, 0),
    ("Commodity hedge line (uncollateralised)", 1.5, 0.00, 0.45, 0.60, 0),
    ("HoldCo bond (Vedanta Resources) - reference", 4.0, 0.00, 0.60, 0.75, 3),
]


def irb_risk_weight(pd_: float, lgd: float, maturity: float) -> float:
    """Basel III corporate IRB formula (BIS CRE31). Returns risk weight, 1.0 = 100%."""
    pd_ = max(pd_, 0.0005)
    x = (1 - exp(-50 * pd_)) / (1 - exp(-50))
    r = 0.12 * x + 0.24 * (1 - x)
    b = (0.11852 - 0.05478 * log(pd_)) ** 2
    m = min(max(maturity, 1.0), 5.0)
    k = lgd * N.cdf((N.inv_cdf(pd_) + sqrt(r) * N.inv_cdf(0.999)) / sqrt(1 - r)) - pd_ * lgd
    k *= (1 + (m - 2.5) * b) / (1 - 1.5 * b)
    return 12.5 * k


def secured_lgd(lgd_unsecured: float, coverage: float, haircut: float, lgd_secured: float = 0.25) -> float:
    """Blend secured and unsecured parts. Coverage = collateral value / exposure."""
    covered = min(1.0, coverage * (1 - haircut))
    return covered * lgd_secured + (1 - covered) * lgd_unsecured


def shift_rating(inputs: dict, rating: str, notches: int) -> str:
    m = inputs["rating_map"]
    i = min(int(m.set_index("rating")["score"][rating]) + notches, int(m["score"].max()))
    return m.set_index("score")["rating"][i]


def facility_table(inputs: dict, base_rating: str, stress_rating: str,
                   base_haircut: float = 0.40, climate_haircut: float = 0.25) -> pd.DataFrame:
    """Collateral haircuts stack: (1 - base) x (1 - climate)."""
    stressed_haircut = 1 - (1 - base_haircut) * (1 - climate_haircut)
    rows = []
    for name, mat, cov, lgd0, lgd1, add in FACILITIES:
        r0, r1 = shift_rating(inputs, base_rating, add), shift_rating(inputs, stress_rating, add)
        pd0, pd1 = lookup(inputs, r0, "pd_1y"), lookup(inputs, r1, "pd_1y")
        if cov:
            lgd0 = secured_lgd(lgd0, cov, base_haircut)
            lgd1 = secured_lgd(lgd1, cov, stressed_haircut, 0.35)
        rw0, rw1 = irb_risk_weight(pd0, lgd0, mat), irb_risk_weight(pd1, lgd1, mat)
        ds = lookup(inputs, r1, "spread_bps") - lookup(inputs, r0, "spread_bps")
        dur = (1 - (1 + 0.09) ** -mat) / 0.09
        rows.append({"facility": name, "rating_base": r0, "rating_stress": r1,
                     "pd_base": pd0, "pd_stress": pd1, "lgd_base": lgd0, "lgd_stress": lgd1,
                     "el_base_bps": pd0 * lgd0 * 1e4, "el_stress_bps": pd1 * lgd1 * 1e4,
                     "el_change_bps": (pd1 * lgd1 - pd0 * lgd0) * 1e4,
                     "rw_base": rw0, "rw_stress": rw1,
                     "spread_change_bps": ds, "mtm_pct": -ds / 1e4 * dur})
    return pd.DataFrame(rows)
