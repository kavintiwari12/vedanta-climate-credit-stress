# Implementation pack and defence preparation

## Excel model

File: [`excel/Vedanta_Climate_Credit_Model.xlsx`](../excel/Vedanta_Climate_Credit_Model.xlsx). It has 16 tabs and about 1,300 live formulas. Results match Python on every scenario (see the Checks tab).

| Tab | Purpose |
|---|---|
| README, Drivers | Instructions, borrower selector, stress multipliers, assumptions |
| Anchors | Four borrower perimeters |
| Scenarios, Clusters, Rating_Map | Input tables |
| Engine | Two-pass calculation, one column per scenario and horizon |
| Results, Dashboard | Committee table, bridge chart, interest-cover chart |
| Breach_Solver, Heatmap | Exact breaking points and the carbon x outage grid |
| Refi_Wall, Bank_Lens, Transition_Finance | Debt maturities, bank view, instrument economics |
| Sources, Checks | Source links and tie-outs |

**Colours:** blue = typed input, black = formula, green = link to another tab, yellow fill = cell meant to be changed.

**Main toggles (Drivers tab):** borrower, India carbon price multiplier, physical loss multiplier, EU sales multiplier. Share of emissions paid for and pass-through sit on Breach_Solver.

**Rating migration logic**
```
score  = MAX(2, 0.40 x leverage score + 0.35 x cover score + 0.25 x FFO/Debt score)
rating = INDEX(rating list, INT(score + 0.5))
pass 1 : rating before wider spreads -> spread widening -> added interest
pass 2 : added interest -> more debt -> final leverage, cover and rating
```

**Breach solver logic**
```
needed EBITDA = cover test x interest            (or net debt / leverage test)
carbon price  = MAX(0, EBITDA x (1 - 1.25 x days/365) - needed EBITDA)
                / (emissions x FX x share paid x (1 - pass-through) x (1 - days/365))
```

## Python model

**Input files** (all in `data/`)

| File | Columns |
|---|---|
| `reported_data.csv` | id, item, value, unit, period, tag, source_document, url |
| `assumptions.csv` | key, value, unit, low, high, rationale |
| `scenarios.csv` | scenario, horizon, india_carbon_usd, priced_shortfall, wide_coverage, pass_through, eua_eur, cbam_phase, cbam_indirect, physical_mult, bi_recovery, premium_uplift, climate_capex_inr_cr, disclosure_inr_cr, ev_multiple_haircut, rationale |
| `clusters.csv` | cluster, state, segment, ebitda_inr_cr, share_basis, is_aluminium, base_outage_days, base_derate |
| `rating_map.csv` | rating, score, nd_ebitda_max, icr_min, ffo_debt_min, spread_bps, pd_1y |

**Main functions**

| Module | Functions |
|---|---|
| `inputs.py` | `load_inputs`, `aluminium_emissions`, `build_anchors` |
| `model.py` | `lost_output`, `cbam_cost_per_t`, `ebitda_channels`, `scorecard`, `run_scenario`, `run_all_scenarios`, `valuation` |
| `breach.py` | `ebitda_after`, `breakeven_carbon`, `threshold_table`, `icr_grid`, `leverage_grid`, `refinancing_wall` |
| `montecarlo.py` | `simulate` (10,000 paths, same random draws with climate on and off) |
| `bank.py` | `irb_risk_weight`, `secured_lgd`, `facility_table` |
| `finance.py` | `coal_power_cost`, `ppa_breakeven_carbon`, `ppa_annual_value`, `instrument_table` |
| `charts.py` | `heatmap`, `frontier`, `leverage_paths`, `waterfall`, `mc_chart` |

## Four blind spots

| Blind spot | Why it matters | How it could flip the conclusion |
|---|---|---|
| 1. Supplier and power pass-through | Scope 3 is 42.1 Mt [R] and only shown as a sensitivity. Coal, alumina and grid suppliers could pass on their carbon cost | Each 10% priced at $50/t costs INR 1,976 crore. At 50% the cost is about INR 9,900 crore, close to the INR 11,000 crore fall that breaks refinancing cover |
| 2. Captive power curtailment | Outage days are averaged over a year. A few hours without power can freeze potlines for months | A 25% loss for six months costs about INR 3,012 crore. Two in one year take Vedanta Aluminium to about 1.9x leverage on March debt, next to its 2.0x trigger |
| 3. Insurance non-renewal | The model reprices cover but does not model a sudden refusal | Loan security would change overnight. The advice would move from tighter covenants to lower exposure |
| 4. Late or partial data | BRSR is annual, and standalone audited accounts for the demerged companies are not yet available. Several Vedanta Aluminium inputs are derived | If audited debt or guarantees are higher, the $18/t trigger falls. If September's lower debt holds, it rises to about $66/t |

Smaller gaps: metal prices are held flat in the scenario tables, volume growth is excluded, and the EU sales share is a guess. The widened carbon scheme leaves out Vedanta Power (12.9 Mt [R]) on the view that buyers bear the cost. That may not hold for power sold in the open market.

## Five hard questions

**1. "The group has been demerged. Why show consolidated numbers at all?"**
FY26 is the last full audited perimeter and shows the total debt and emissions. The decision rests on Vedanta Aluminium: 1.47x leverage in March, a 2.0x trigger, and 39.8 Mt of emissions. Its breaking point is $18/t against $44/t for the group at the same 2.0x test.

**2. "India's scheme costs almost nothing. Isn't $18/t pure theory?"**
Yes, under today's rules. With 5% of emissions charged, the breach needs about $358/t. The risk is a rule change on the share charged, not the price. That is why the advice is a 2029 policy review and not a cut today.

**3. "Leverage is 0.7x now. Why tighten?"**
Because 0.7x reflects LME aluminium above $3,200/t. FY25 EBITDA for the same business was INR 17,798 crore, against about INR 37,800 crore trailing. On March debt, FY25 EBITDA gives 2.1x, already past the trigger.

**4. "How do you know you aren't double counting flood losses and carbon cost?"**
Lost output comes off first, and carbon applies to what remains. Normal weather is already in reported EBITDA. The combined tail is INR 4,128 crore below the simple sum, and an automated test checks this.

**5. "Your PDs and spreads are invented. Why trust the expected loss?"**
They are assumptions, labelled as such. The direction holds: a move from AA+ to A raises expected loss by 55-78 bps and more than doubles IRB risk weights. Replace the PD column in `rating_map.csv` with the bank's own scale before any use.
