# Physical risk: from hazard to cash flow and collateral

Tags: **[R]** reported, **[S]** statutory or official benchmark, **[M]** modelled assumption. Money is INR crore unless stated. FX is INR 93.87 per USD (company closing rate, 31 Mar 2026) **[R]**.

**Main point:** physical risk is mainly a liquidity problem for one bad year at Jharsuguda. A severe chronic scenario costs up to INR 7,149 crore a year (13% of FY26 EBITDA) by year 10.

| Asset / state | Segment and share | Main hazards | Cash-flow shock | Collateral shock [M] | Mitigants and capex |
|---|---|---|---|---|---|
| **Odisha aluminium complex (Jharsuguda + Lanjigarh)** (Odisha) | Aluminium. About 1.86 Mt of 2.46 Mt output [M split] | Cyclone and flood on rail and road; high heat rating; Hirakud basin water supply | Potline freeze after a long power loss; coal and alumina rail delays; captive plant derating in heat. Hot House cost: 1,059 (5 yr), 2,061 (10 yr) | 30% extra haircut | Captive power, water recycling, 1.03 GW of renewable PPAs across the group [R]. Site flood capex: not publicly disclosed |
| **BALCO Korba** (Chhattisgarh) | Aluminium. About 0.60 Mt [M split] | Water scarcity; heat; monsoon coal shortfall | Cooling-water limits on captive power; coal quality. Hot House cost: 476 (5 yr), 923 (10 yr) | 30% extra haircut | New 0.435 Mt smelter completed Sep-25 [R] |
| **Hindustan Zinc** (Rajasthan) | Zinc, lead, silver. 39% of EBITDA [R] | Severe water stress (Banas basin); heat underground | Mill throughput limits; ventilation cost. Hot House cost: 1,212 (5 yr), 2,358 (10 yr) | 20% extra haircut | Water recycling and treated sewage supply. Verify volumes in filing |
| **Cairn oil and gas** (Rajasthan) | Oil and gas. 8% of EBITDA [R] | Water stress (RJ block is a listed water-stressed site); extreme heat; flash floods | Injection-water limits; surface facility trips. Hot House cost: 261 (5 yr), 503 (10 yr) | 45% extra haircut | Produced-water reinjection. Verify in filing |
| **Zinc International (Gamsberg / Black Mountain)** (South Africa) | Zinc. 2% of EBITDA [R] | Arid site; grid instability | Grid curtailment; water pipeline reliance. Hot House cost: 51 (5 yr), 98 (10 yr) | 30% extra haircut | Priority site in the company's 2025 nature-risk review [R] |
| **Power (Mansa / Meenakshi / Athena)** (Punjab; Andhra Pradesh; Chhattisgarh) | Power. 3% of EBITDA [R] | Water stress at Mansa; cyclone at the Andhra coast; heat | Cooling limits; availability penalties. Hot House cost: 124 (5 yr), 241 (10 yr) | 45% extra haircut | Availability was 83% at Mansa in FY26 [R]. Mansa sells under a long-term contract; the other two sell partly in the open market. Verify in filing |
| **Iron ore; steel; ports; other** (Goa; Karnataka; Jharkhand; AP) | 2% of EBITDA [R] | Coastal flood and cyclone; mine flooding in monsoon | Seasonal mine shutdown; port closure. Hot House cost: 82 (5 yr), 164 (10 yr) | 35% extra haircut | Multi-hazard coastal exposure noted in the FY26 annual report [R] |

Hazards come from the company's TCFD report FY23, CDP response FY25, BRSR FY26 and annual report FY26 [R]. Costs are INR crore of EBITDA a year above a normal year [M]. They exclude higher insurance premiums.

## Two different kinds of loss

| | Recurring earnings shock | Permanent recovery shock |
|---|---|---|
| What it hits | EBITDA and free cash flow | Collateral value and recovery after default |
| Drivers | Outage days, heat and water derating, premiums | Immobile plant, few buyers, coal-linked power, lost insurability |
| Where it is modelled | [Scenario engine](../src/climate_credit/model.py) | [Bank view](04_bank_impact.md): 40% ordinary haircut, then 25% climate haircut on what is left (55% combined) |
| Counted in EBITDA? | Yes | No. It affects loss given default only |

The site haircuts above are extra haircuts for a site-specific charge. The bank table uses a blended 25%.

## Single-event check: a partial potline freeze

If 25% of the Odisha complex stops for six months, the EBITDA loss is about **INR 3,012 crore** ($321mn) before insurance.
Working: 19,280 x 1.25 operating leverage x 25% x 6/12 [M].

## Insurance renewal cliff

- Cover renews every year, while loans run three to five years. A bank can lend against insured assets and hold uninsured ones a year later.
- Programme limits, deductibles and premiums are **not publicly disclosed / verify in filing**. Proxy premium = 0.25% x assumed insured value of INR 1.6 lakh crore = INR 400 crore a year [M].
- The Hot House case lets business-interruption recovery fall from 25% to 0% by year 10.

## How double counting is avoided

1. FY26 EBITDA already contains a normal year of weather. Only losses **above** normal are charged.
2. Lost output is removed first. Carbon cost applies only to output that is still produced.
3. The combined tail costs INR 33,518 crore in year 10, against INR 37,646 crore if the two parts were simply added.
