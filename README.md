# Vedanta climate credit stress test

**Question:** at what point do carbon costs, floods, heat and insurance losses break Vedanta's ability to service its debt, and what should a lending bank do about it?

**Answer:** tighten covenants now and hold limits flat. Refinancing is the first constraint, within 1 to 3 years. Carbon pricing becomes the larger threat after 2030, mainly at Vedanta Aluminium.

| Finding | Number |
|---|---|
| Carbon price that takes Vedanta Aluminium to its 2.0x rating trigger (Mar-26 debt) | **$18/tCO2e** on all emissions |
| Same test on Sep-26 debt and trailing earnings | $66/tCO2e |
| Carbon price that takes the old consolidated group to 2.5x interest cover | $52/tCO2e |
| Free cash flow cover of FY27-FY29 debt at FY26 / FY25 earnings | 1.46x / 0.94x |
| Carbon price at which renewable power beats captive coal | $12/tCO2e |

India's scheme today charges only for missing an intensity target. These breaking points assume every tonne is charged.

![Interest cover heatmap](outputs/charts/01_icr_heatmap.png)

## Where to look

| If you want | Open |
|---|---|
| The one-page decision memo | [Risk committee memo](docs/01_risk_committee_memo.md) |
| To try it yourself with sliders | `index.html` (see "Live page" below) |
| Asset-by-asset physical risk | [Physical risk map](docs/02_physical_risk_map.md) |
| Scenarios, ratings and breaking points | [Transition and thresholds](docs/03_transition_and_thresholds.md) |
| PD, LGD, expected loss and capital | [Bank impact](docs/04_bank_impact.md) |
| Which green financing is real | [Transition finance audit](docs/05_transition_finance_audit.md) |
| Model design, blind spots, tough questions | [Implementation and defence](docs/06_implementation_and_defense.md) |
| Every source and assumption | [Sources](docs/07_sources_and_assumptions.md) |
| The spreadsheet | [Excel model](excel/Vedanta_Climate_Credit_Model.xlsx) |

## How it works

```
data/*.csv  ->  physical losses  ->  carbon + CBAM on remaining output  ->  EBITDA and cash flow
            ->  leverage, interest cover, FFO/Debt  ->  rating  ->  wider spreads  ->  final metrics
            ->  bank PD, LGD, expected loss, risk weight
```

Four scenarios follow NGFS themes: Baseline, Orderly, Disorderly and Hot House. Each runs at 1, 5 and 10 years on four borrower views. The group split into separate companies on 1 May 2026, so Vedanta Aluminium is modelled on its own.

## Run it

You need Python 3.10 or newer.

```bash
pip install -r requirements.txt
python run_all.py        # rebuilds tables, charts and the web page numbers
python build_excel.py    # rebuilds the Excel model
pytest                   # runs the checks
```

To test your own view, edit a number in `data/scenarios.csv` or `data/assumptions.csv` and run `python run_all.py` again. The written documents in `docs/` do not update by themselves. A rebuilt Excel file shows its numbers after you open it in Excel.

## Live page

Turn on GitHub Pages (Settings > Pages > Deploy from a branch > `main` / root). The slider page then appears at `https://YOUR-USERNAME.github.io/vedanta-climate-credit-stress/`.

## Limits

- Loan covenants are private. The 2.0x and 2.5x tests are proxies.
- Metal prices and volumes are held flat in the scenario tables. The simulation lets prices move.
- Several Vedanta Aluminium inputs are derived because audited standalone accounts are not yet published.
- PDs, LGDs, spreads and carbon paths are assumptions, tagged as such.

Independent portfolio project using public disclosures only. Not affiliated with Vedanta or any bank. Not investment, credit or legal advice. Built with AI assistance (Claude).
