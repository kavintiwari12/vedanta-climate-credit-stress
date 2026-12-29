"""Static charts. One axis per chart, direct labels, colour-blind-safe palette."""
from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.colors import LinearSegmentedColormap

from .breach import breakeven_carbon, icr_grid
from .inputs import HORIZONS

INK, MUTED, GRID = "#191919", "#666666", "#e4e4e4"
BLUE, ORANGE, AQUA, RED = "#257de0", "#f47230", "#00b894", "#dc3c3d"
BLUES = LinearSegmentedColormap.from_list("blues", ["#0e3d7e", "#257de0", "#84b9f3", "#cce3fd"])
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10, "text.color": INK,
                     "axes.edgecolor": GRID, "axes.labelcolor": MUTED, "xtick.color": MUTED,
                     "ytick.color": MUTED, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.titlelocation": "left", "axes.titleweight": "bold", "axes.titlesize": 12})


def _save(fig, path: Path):
    fig.savefig(path, dpi=160, bbox_inches="tight", facecolor="white")
    plt.close(fig)


def heatmap(inputs, anchor, path: Path, icr_floor=2.5):
    prices, days = np.arange(0, 71, 10), np.array([0, 10, 20, 30, 45, 60, 90])
    g = icr_grid(inputs, anchor, prices, days)
    fig, ax = plt.subplots(figsize=(8.4, 4.6))
    ax.imshow(g, cmap=BLUES, aspect="auto", vmin=0, vmax=g.max())
    for i in range(len(days)):
        for j in range(len(prices)):
            bad = g[i, j] < icr_floor
            ax.text(j, i, f"{g[i, j]:.1f}x" + (" ✕" if bad else ""), ha="center", va="center",
                    color="white" if g[i, j] < 0.47 * g.max() else INK,
                    fontweight="bold" if bad else "normal", fontsize=9.5)
    ax.set_xticks(range(len(prices)), [f"${p}" for p in prices])
    ax.set_yticks(range(len(days)), days)
    ax.set_xticks(np.arange(-.5, len(prices)), minor=True)
    ax.set_yticks(np.arange(-.5, len(days)), minor=True)
    ax.grid(which="minor", color="white", lw=2)
    ax.tick_params(which="both", length=0)
    ax.spines[:].set_visible(False)
    ax.set_xlabel("Carbon price on 100% of Scope 1+2 emissions, no pass-through (USD/tCO2e)")
    ax.set_ylabel("Outage days a year")
    ax.set_title(f"Interest cover by carbon price and outage days: {anchor.name}\n"
                 f"✕ = below the {icr_floor}x covenant proxy", fontsize=11)
    _save(fig, path)


def frontier(inputs, items, path: Path):
    """items: (label, anchor, kwargs, colour, label_dy)"""
    days = np.linspace(0, 90, 91)
    fig, ax = plt.subplots(figsize=(8.4, 4.6))
    for label, anchor, kw, colour, dy in items:
        y = [breakeven_carbon(inputs, anchor, days=d, **kw) for d in days]
        ax.plot(days, y, color=colour, lw=2)
        ax.annotate(label, (90, y[-1]), xytext=(8, dy), textcoords="offset points", va="center", fontsize=9)
    ax.set_xlim(0, 90)
    ax.set_ylim(0)
    ax.grid(axis="y", color=GRID, lw=0.8)
    ax.set_axisbelow(True)
    ax.set_xlabel("Outage days a year")
    ax.set_ylabel("Carbon price that triggers the breach (USD/tCO2e)")
    ax.set_title("Breach frontier: combinations on or above a line fail the test")
    _save(fig, path)


def leverage_paths(results: dict, path: Path):
    cols = {"Baseline": MUTED, "Orderly": AQUA, "Disorderly": ORANGE, "Hot House": BLUE}
    fig, axes = plt.subplots(1, 2, figsize=(10.5, 4.3), sharey=True)
    for ax, (title, (df, base, trig, trig_label)) in zip(axes, results.items()):
        ax.axhline(trig, color=RED, lw=1.2, ls=(0, (4, 3)))
        ax.text(0.02, trig + 0.08, trig_label, color=INK, fontsize=8.5)
        for name, c in cols.items():
            y = [base] + [df[(df.scenario == name) & (df.horizon == h)].nd_ebitda.iloc[0] for h in HORIZONS]
            clipped = [min(v, 6.2) for v in y]
            ax.plot(range(4), clipped, color=c, lw=2, marker="o", ms=6, label=name,
                    markeredgecolor="white", markeredgewidth=1.2)
            off = y[-1] > 6.2
            ax.annotate(f"{y[-1]:.1f}x" + (" (off scale)" if off else ""), (3, clipped[-1]),
                        xytext=(6, {"Orderly": 4, "Hot House": -5}.get(name, 0)) if not off else (-6, 8), ha="left" if not off else "right",
                        textcoords="offset points", va="center", fontsize=8.5)
        ax.set_xticks(range(4), ["Mar-26", "1 year", "5 years", "10 years"])
        ax.set_xlim(-0.15, 3.35)
        ax.set_ylim(0, 6.6)
        ax.grid(axis="y", color=GRID, lw=0.8)
        ax.set_axisbelow(True)
        ax.set_title(title, fontsize=11)
    axes[0].set_ylabel("Net debt / EBITDA (x)")
    axes[0].legend(frameon=False, fontsize=9, loc="upper left")
    fig.tight_layout()
    _save(fig, path)


def waterfall(steps, path: Path, title: str):
    """steps: (label, value, kind) with kind in {'total','change'}. INR thousand crore."""
    fig, ax = plt.subplots(figsize=(10.5, 4.8))
    level = 0.0
    for i, (label, v, kind) in enumerate(steps):
        if kind == "total":
            bottom, height, colour, level, txt = 0, v, BLUE, v, f"{v:,.1f}"
        else:
            bottom, height, colour, txt = min(level, level + v), abs(v), ORANGE, f"{v:+,.1f}"
            level += v
        ax.bar(i, height, bottom=bottom, width=0.62, color=colour)
        ax.text(i, max(bottom + height, bottom) + 0.7, txt, ha="center", fontsize=9)
    ax.axhline(0, color=MUTED, lw=1)
    ax.set_xticks(range(len(steps)), [s[0] for s in steps], fontsize=8.5)
    ax.tick_params(length=0)
    ax.grid(axis="y", color=GRID, lw=0.8)
    ax.set_axisbelow(True)
    ax.set_ylabel("INR thousand crore a year")
    ax.set_title(title, fontsize=11)
    _save(fig, path)


def mc_chart(off, on, floor, path: Path, name: str):
    fig, ax = plt.subplots(figsize=(8.4, 4.3))
    bins = np.linspace(0, 14, 57)
    ax.hist(np.clip(off["icr_year3"], 0, 14), bins, histtype="step", color=BLUE, lw=2, label="Commodity risk only")
    ax.hist(np.clip(on["icr_year3"], 0, 14), bins, histtype="step", color=ORANGE, lw=2, label="Commodity + climate risk")
    ax.axvline(floor, color=RED, lw=1.2, ls=(0, (4, 3)))
    ax.text(floor - 0.12, ax.get_ylim()[1] * 0.95, f"{floor}x\ncovenant proxy", ha="right", va="top", fontsize=9)
    ax.set_xlabel("Interest cover in year 3 (x)")
    ax.set_ylabel("Simulated paths (of 10,000)")
    ax.grid(axis="y", color=GRID, lw=0.8)
    ax.set_axisbelow(True)
    ax.legend(frameon=False)
    ax.set_title(f"Simulated year-3 interest cover: {name}", fontsize=11)
    _save(fig, path)
