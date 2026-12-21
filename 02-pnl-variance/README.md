# 02 · P&L Variance Analysis (Actual vs Budget)

**[Open the live dashboard](https://guilhermeldsouza-gb.github.io/finance-analytics-portfolio/02-pnl-variance/)**

![P&L Variance Analysis](../assets/pnl.png)

## Business problem

"We beat budget" or "we missed budget" is not useful on its own. In a multi-currency LatAm business, leadership needs to know **why**:

- Did we sell more or fewer units (**volume**)?
- Did we sell a richer or poorer product **mix**?
- Did we realize higher prices (**price**), or did the currency eat them (**FX**)?
- Did product cost or opex move against plan?

## Method: EBIT bridge

For each month × country × product line cell, with actual (A) and budget (B) units (V), local-currency price (P), USD unit cost (C) and FX rate (FX):

| Effect | Formula |
|--------|---------|
| Volume | (ΣAV − ΣBV) × budget average GP per unit |
| Mix | Σ AV × budget GP per unit of each cell − ΣAV × budget average GP per unit |
| Price | Σ AV × (AP − BP) ÷ budget FX, which is the price change in local currency at budget rates |
| FX | Σ AV × AP × (1/actual FX − 1/budget FX), which is pure translation |
| Cost | − Σ AV × (AC − BC) |
| Opex | − (actual − budget) for A&P, Selling & Distribution and G&A |

The effects **add up exactly** from budget EBIT to actual EBIT. The dashboard checks this in the bridge subtitle. When you filter by product line, the bridge switches to gross profit, because opex is not allocated by product line.

## What the dashboard shows (YTD Nov 2026)

- Revenue of **$925.3M** is 2.3% above budget, and EBIT of **$202.8M** is $3.5M above budget. Gross margin is still 0.7 pp below plan.
- **Price (+$21.2M)** is the largest driver, but **FX (−$13.1M)** gives back more than half of it.
- **Argentina:** +$10.6M of local-currency price is more than offset by −$15.6M of FX from devaluation. In USD, inflation-driven pricing does not protect margin unless it outpaces the currency.
- **Brazil:** revenue beats budget, but volume shifted toward Baby Care, the lowest-margin line, which gives a negative mix effect of about −$1.9M.
- **Mexico** is the best country vs budget, driven by volume. **Colombia** misses on volume.

## Data model (Power BI)

- `fact_sales_actual_vs_budget.csv`: month × country × product line, with actual and budget units, local-currency price, USD unit cost and FX rate
- `fact_opex_actual_vs_budget.csv`: month × country × account (A&P, S&D, G&A)
- `dim_country.csv`

DAX measures for every bridge step: [`powerbi/MEASURES.md`](powerbi/MEASURES.md).

*All data is synthetic. See the [repository README](../README.md).*
