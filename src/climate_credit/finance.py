"""Transition-finance economics: what each instrument is worth in INR crore a year."""
from __future__ import annotations

import pandas as pd

# Deal terms are modelled assumptions, not quotes.
TERMS = {
    "deal_size": 3000.0,            # INR crore
    "coal_kwh_per_t": 14_500,       # smelter power use, kWh per tonne aluminium
    "re_tariff_inr_kwh": 4.25,      # landed round-the-clock renewable tariff
    "grid_factor_t_per_mwh": 0.95,  # captive coal emission factor
    "re_mw": 1000, "re_cuf": 0.70,
}


def coal_power_cost(inputs: dict) -> float:
    """INR per kWh implied by the reported USD 493/t power cost."""
    return inputs["r"]["R54"] * inputs["r"]["R20"] / TERMS["coal_kwh_per_t"]


def ppa_breakeven_carbon(inputs: dict) -> float:
    """USD/tCO2e at which round-the-clock renewable power matches captive coal."""
    gap = TERMS["re_tariff_inr_kwh"] - coal_power_cost(inputs)      # INR/kWh
    return gap * 1000 / TERMS["grid_factor_t_per_mwh"] / inputs["r"]["R20"]


def ppa_annual_value(inputs: dict, carbon_usd: float) -> float:
    """INR crore a year for the assumed PPA block at a given marginal carbon price."""
    mwh = TERMS["re_mw"] * 8760 * TERMS["re_cuf"]
    carbon = carbon_usd * inputs["r"]["R20"] * TERMS["grid_factor_t_per_mwh"]   # INR/MWh
    gap = (TERMS["re_tariff_inr_kwh"] - coal_power_cost(inputs)) * 1000         # INR/MWh
    return mwh * (carbon - gap) / 1e7


def instrument_table(inputs: dict) -> pd.DataFrame:
    size = TERMS["deal_size"]
    bps = lambda x: size * x / 1e4
    # (name, benefit low/high in bps, cost low/high in bps, note)
    raw = [
        ("Green bond (use of proceeds)", 3, 10, 2, 5),
        ("Sustainability-linked loan / bond", 5, 10, 3, 5),
        ("Ring-fenced transition capex facility", 10, 25, 5, 10),
        ("ECA / DFI blended green line", 60, 150, 25, 50),
        ("Accelerated depreciation / carbon-credit monetisation", 30, 70, 5, 10),
    ]
    rows = [{"instrument": n, "benefit_low_bps": bl, "benefit_high_bps": bh, "cost_low_bps": cl,
             "cost_high_bps": ch, "net_low_inr_cr": bps(bl - ch), "net_high_inr_cr": bps(bh - cl)}
            for n, bl, bh, cl, ch in raw]
    rows.insert(3, {"instrument": "Renewable PPA (1,000 MW round-the-clock)",
                    "net_low_inr_cr": ppa_annual_value(inputs, 8.5),
                    "net_high_inr_cr": ppa_annual_value(inputs, 50)})
    return pd.DataFrame(rows)
