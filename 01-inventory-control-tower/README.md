# 01 · Inventory Control Tower

**[Open the live dashboard](https://guilhermeldsouza-gb.github.io/finance-analytics-portfolio/01-inventory-control-tower/)**

![Inventory Control Tower](../assets/inventory.png)

## Business problem

Across 13 LatAm countries, inventory is the largest working-capital item and the main source of write-off risk. Leadership needs one view that answers:

1. How much cash is tied up in inventory, and is it trending the right way?
2. How much of it is **SLOB** (slow-moving and obsolete), and what is the P&L exposure?
3. Which countries and SKUs need action **now**, before reserves step up?

## KPI definitions

| KPI | Definition |
|-----|------------|
| Inventory value | Month-end on-hand units × standard unit cost (USD) |
| SLOB | No movement for more than 180 days **or** forward coverage above 12 months |
| SLOB % | SLOB value ÷ inventory value |
| DIO | Ending inventory ÷ trailing-3-month COGS × days in those 3 months |
| Forward coverage | Inventory value ÷ average monthly forecast consumption (at cost) |
| Reserve | 25% for excess cover (> 12 months), 50% for no movement > 180 days, 100% for > 365 days |

## What the dashboard shows (Nov 2026 vs Mar 2025)

- SLOB fell from **$19.3M (14.3%)** to **$5.6M (5.4%)** after a SLOB program started in July 2025: clearance channels, destruction of expired stock and lower replenishment of slow SKUs.
- DIO dropped from **130 to 88 days**. At the current COGS run-rate, each day of DIO is about **$1.2M** of cash.
- Argentina has the highest DIO. That is consistent with an inflationary market, where holding stock is a hedge, but it still needs a country-specific target.
- The **action list** ranks the top SLOB SKUs with a suggested action based on aging: cut replenishment or transfer to another market, use a clearance channel, or write off and claim with the supplier.

## Data model (Power BI)

Star schema in `data/`:

- `fact_inventory_snapshot.csv`: one row per SKU per month (about 26.6k rows), with on-hand units, value, COGS, forecast, coverage, days since last movement, aging bucket, SLOB flag and reserve
- `dim_sku.csv`, `dim_country.csv`

DAX measures and model steps: [`powerbi/MEASURES.md`](powerbi/MEASURES.md).

*All data is synthetic. See the [repository README](../README.md).*
