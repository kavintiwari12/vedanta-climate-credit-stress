# Lending-bank impact

Tags: **[R]** reported, **[S]** statutory or official benchmark, **[M]** modelled assumption. Money is INR crore unless stated. FX is INR 93.87 per USD (company closing rate, 31 Mar 2026) **[R]**.

**Stress used:** operating-company rating moves from AA+ to A on the domestic scale. That is the model result for the group at FY25 EBITDA in the Disorderly case at five years (interest cover 3.2x, net debt/EBITDA 2.15x).

| Facility | One-year PD | LGD | Expected loss, bps of EAD | IRB risk weight | Spread mark-to-market | Wrong-way risk |
|---|---|---|---|---|---|---|
| Revolving credit (unsecured) | 0.40% → 1.60% | 40% → 50% | 16 → 80 (**+64**) | 41% → 98% | +210 bps, price -1.9% | Drawn hardest when prices fall and CP markets shut |
| Secured term loan (plant + current assets) | 0.40% → 1.60% | 29% → 42% | 12 → 66 (**+55**) | 51% → 117% | +210 bps, price -6.8% | Stock value falls with LME while coal-linked plant loses buyers |
| Unsecured bond / NCD | 0.40% → 1.60% | 40% → 55% | 16 → 88 (**+72**) | 61% → 139% | +210 bps, price -5.3% | Spread widens with LME and with parent dividend needs |
| Commodity hedge line (uncollateralised) | 0.40% → 1.60% | 45% → 60% | 18 → 96 (**+78**) | 52% → 126% | +210 bps, price -2.8% | Partly right-way: a producer's short hedge pays the producer when prices fall, so the bank's claim shrinks as the borrower weakens. It turns wrong-way if an outage stops deliveries while prices rise |
| HoldCo bond (Vedanta Resources) - reference | 1.15% → 4.50% | 60% → 75% | 69 → 338 (**+268**) | 155% → 271% | +350 bps, price -11.3% | Highest. Dividends are cut exactly when operating companies are stressed |

All PD, LGD and spread inputs are modelled [M]. Risk weights come from the Basel III corporate IRB formula (BIS CRE31) [S].

**Capital example.** On a INR 1,000 crore secured term loan, risk-weighted assets rise by INR 665 crore. At a 10.5% capital ratio that ties up INR 70 crore more capital.

**How the pieces work**
- **PD.** Domestic AA+ is not a global AA+. S&P rated the parent BB with a stable outlook in 2026 [R]. The PD scale is set so that domestic AA+ to AA- sits at 0.40%-0.80%. S&P's 2020 US study puts the long-run BB one-year average at 0.86% [R].
- **LGD.** Secured loan: collateral is 1.25x exposure, less a 40% ordinary haircut, less a further 25% climate haircut. The unsecured part takes 40% LGD, rising to 50%.
- **Risk weight under the standardised approach** may not move for a foreign bank if the borrower has no international rating. Capital is then blind to this risk, so the limit has to do the work.
- **Credit-spread VaR.** Loans held at amortised cost show no daily loss. Bonds and hedge valuation adjustments do.

## Actions the bank can take now

| Lever | Terms | Why this level |
|---|---|---|
| 1. Limit by borrower | Hold total limits flat. Set separate caps for Vedanta Aluminium, residual Vedanta Ltd and the parent. No cross-support counted | The demerger ended the single consolidated borrower on 1 May 2026 |
| 2. Springing protection | Net debt/EBITDA test at 2.0x, twice a year. At 1.5x: dividend lock-up, 50% cash sweep, security over receivables and stock | 1.5x is the low end of Crisil's trigger range, so protection arrives before the downgrade |
| 3. Insurance and tenor | Tenor capped at three years, or five with a carbon-policy review in 2029. Interruption cover renewed yearly, bank as loss payee | Policy risk is concentrated after 2028, while cover can lapse within 12 months |

Optional hedge: buy protection on the listed parent bonds as a proxy. Basis risk is high because the parent and the operating company can move apart.
