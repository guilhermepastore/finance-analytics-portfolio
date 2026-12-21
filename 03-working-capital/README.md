# 03 · Working Capital & Cash Conversion Cycle

**[Open the live dashboard](https://guilhermeldsouza-gb.github.io/finance-analytics-portfolio/03-working-capital/)**

![Working Capital](../assets/wc.png)

## Business problem

Cash is tied up in three places: customers (receivables), warehouses (inventory) and suppliers (payables, which work in our favor). The question for leadership is how many days of cash the cycle holds, where it is worst, and **how much cash each improvement releases**.

## KPI definitions (trailing-3-month count-back)

| KPI | Definition |
|-----|------------|
| DSO | AR ÷ revenue of the last 3 months × days in those months |
| DIO | Inventory ÷ COGS of the last 3 months × days (same inventory as project 01) |
| DPO | AP ÷ COGS of the last 3 months × days |
| CCC | DSO + DIO − DPO |
| Net working capital | AR + inventory − AP |
| Value of one day | Daily revenue (for DSO) or daily COGS (for DIO and DPO) |

## What the dashboard shows (Nov 2026 vs Mar 2025)

- CCC fell from **124 to 66 days**. At the current run-rate, that unlocks about **$84M** of cash.
- **Inventory was the main lever** (DIO 130 → 88 days), followed by collections (DSO) and longer supplier terms (DPO).
- One day of DSO is worth about **$2.9M**, and one day of DIO or DPO about **$1.2M**.
- **Colombia** has the highest share of overdue receivables and should be the collections priority.
- The **simulator** lets you set targets for DSO, DIO and DPO and see the one-off cash release for any country.

## Data model (Power BI)

- `fact_working_capital.csv`: month × country, with revenue, COGS, inventory, AR, AP, AR aging buckets and trailing-3-month revenue, COGS and days
- `dim_country.csv`

DAX measures: [`powerbi/MEASURES.md`](powerbi/MEASURES.md).

*All data is synthetic. See the [repository README](../README.md).*
