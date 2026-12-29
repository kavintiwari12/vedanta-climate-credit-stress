"""Load the CSV inputs and derive the borrower anchors used by every module."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data"
HORIZONS = ["1Y", "5Y", "10Y"]
SCENARIOS = ["Baseline", "Orderly", "Disorderly", "Hot House"]
TAIL = "Combined Tail"


@dataclass(frozen=True)
class Anchor:
    """One borrower perimeter. All money in INR crore, emissions in Mt."""
    name: str
    revenue: float
    ebitda: float
    interest: float
    gross_debt: float
    net_debt: float
    tax: float
    fcf_pre_growth: float      # after interest, tax and sustaining capex
    emissions_all: float       # Scope 1+2
    emissions_ccts: float      # inside the Indian scheme today
    emissions_wide: float      # inside a widened scheme
    aluminium_mt: float
    premium_share: float       # share of the group insurance premium
    aluminium_only: bool


def load_inputs(data_dir: Path = DATA) -> dict:
    rep = pd.read_csv(data_dir / "reported_data.csv", dtype={"value": str}).set_index("id")
    val = pd.to_numeric(rep["value"], errors="coerce")
    ass = pd.read_csv(data_dir / "assumptions.csv").set_index("key")["value"].astype(float)
    return {
        "reported": rep,
        "r": val,
        "a": ass,
        "scenarios": pd.read_csv(data_dir / "scenarios.csv").set_index(["scenario", "horizon"]),
        "clusters": pd.read_csv(data_dir / "clusters.csv"),
        "rating_map": pd.read_csv(data_dir / "rating_map.csv"),
    }


def usd_mn_to_cr(inputs: dict) -> float:
    """USD 1 million in INR crore (1 crore = 10 million)."""
    return inputs["r"]["R20"] / 10.0


def aluminium_emissions(inputs: dict) -> float:
    """CCTS-covered aluminium emissions (Mt) = output x notified FY24 intensity."""
    r, a = inputs["r"], inputs["a"]
    jh = r["R30"] * a["al_jharsuguda_share"]
    balco = r["R30"] - jh
    jh_intensity = a["smelter2_share"] * r["B01"] + (1 - a["smelter2_share"]) * r["B03"]
    return jh * jh_intensity + balco * r["B05"] + r["R31"] * r["B07"]


def build_anchors(inputs: dict) -> dict[str, Anchor]:
    r, a = inputs["r"], inputs["a"]
    t = a["tax_rate"]
    al = aluminium_emissions(inputs)
    total = r["R32"] + r["R33"]
    wide = total - r["R35"]                      # power stations pass fuel/policy cost to buyers
    group = Anchor("Group FY26", r["R01"], r["R02"], r["R05"], r["R09"], r["R11"], r["R07"],
                   r["R12"], total, al, wide, r["R30"], 1.0, False)
    mid = Anchor("Group mid-cycle (FY25 EBITDA)", r["R03"], r["R04"], r["R05"], r["R09"], r["R11"],
                 r["R08"], r["R12"] - (r["R02"] - r["R04"]) * (1 - t),
                 total, al, wide, r["R30"], 1.0, False)
    v_ebitda = r["R39"]
    v_int = r["R21"] / r["R41"]
    v_tax = t * (v_ebitda - v_int - a["vaml_da"])
    vaml = Anchor("Vedanta Aluminium FY26", r["R21"] / 0.39, v_ebitda, v_int, r["R42"] * r["R21"],
                  r["R40"] * v_ebitda, v_tax,
                  v_ebitda - v_int - v_tax - a["vaml_sustaining_capex"],
                  al, al, al, r["R30"], r["R21"] / r["R02"], True)
    # Sept 2026 position: trailing EBITDA backed out of the reported net debt and leverage
    l_ebitda = r["R43"] / r["R44"]
    l_gross = r["R43"] + a["vaml_cash"]
    l_int = a["new_debt_rate"] * l_gross
    l_tax = t * (l_ebitda - l_int - a["vaml_da"])
    latest = Anchor("Vedanta Aluminium Sep-26", r["R21"] / 0.39 * l_ebitda / v_ebitda, l_ebitda,
                    l_int, l_gross, r["R43"], l_tax,
                    l_ebitda - l_int - l_tax - a["vaml_sustaining_capex"],
                    al, al, al, r["R30"], r["R21"] / r["R02"], True)
    return {"group": group, "midcycle": mid, "vaml": vaml, "vaml_latest": latest}
