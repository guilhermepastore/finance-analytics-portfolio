# Power BI model · Inventory Control Tower

## 1. Load and prepare (Power Query)

1. **Get data → Text/CSV**, and load every CSV in `../data/`.
2. In each fact table, add a date column from the `month` text column (`2025-01`):
   ```powerquery
   = Table.AddColumn(Source, "MonthStart", each Date.FromText([month] & "-01"), type date)
   ```
3. Create a **daily date table** (Modeling → New table), then mark it as a date table:
   ```dax
   dim_date =
   ADDCOLUMNS (
       CALENDAR ( DATE ( 2025, 1, 1 ), DATE ( 2026, 12, 31 ) ),
       "MonthStart", DATE ( YEAR ( [Date] ), MONTH ( [Date] ), 1 ),
       "Month", FORMAT ( [Date], "mmm yy" ),
       "MonthSort", YEAR ( [Date] ) * 100 + MONTH ( [Date] ),
       "Year", YEAR ( [Date] )
   )
   ```
4. Relationships (one-to-many, single direction):
   - `dim_date[Date]` → `fact[MonthStart]`
   - `dim_country[country]` → `fact[country]`
   - `dim_sku[sku_id]` → `fact_inventory_snapshot[sku_id]`

   Use `dim_sku[product_line]` for the product-line slicer.

## 2. Measures

Inventory is a **snapshot** (semi-additive), so the month-end value must not be summed across months.

```dax
Inventory (EoP) =
CALCULATE (
    SUM ( fact_inventory_snapshot[inventory_value_usd] ),
    LASTNONBLANK ( dim_date[Date], CALCULATE ( SUM ( fact_inventory_snapshot[inventory_value_usd] ) ) )
)

SLOB (EoP) =
CALCULATE ( [Inventory (EoP)], fact_inventory_snapshot[is_slob] = TRUE () )

SLOB % = DIVIDE ( [SLOB (EoP)], [Inventory (EoP)] )

Reserve (EoP) =
CALCULATE (
    SUM ( fact_inventory_snapshot[reserve_usd] ),
    LASTNONBLANK ( dim_date[Date], CALCULATE ( SUM ( fact_inventory_snapshot[reserve_usd] ) ) )
)

COGS = SUM ( fact_inventory_snapshot[cogs_usd] )

COGS 3M =
CALCULATE ( [COGS], DATESINPERIOD ( dim_date[Date], MAX ( dim_date[Date] ), -3, MONTH ) )

Days 3M =
COUNTROWS ( DATESINPERIOD ( dim_date[Date], MAX ( dim_date[Date] ), -3, MONTH ) )

DIO = DIVIDE ( [Inventory (EoP)], [COGS 3M] ) * [Days 3M]

Forecast Value (EoP) =
CALCULATE (
    SUMX ( fact_inventory_snapshot, fact_inventory_snapshot[avg_monthly_forecast_units] * fact_inventory_snapshot[unit_cost_usd] ),
    LASTNONBLANK ( dim_date[Date], CALCULATE ( SUM ( fact_inventory_snapshot[inventory_value_usd] ) ) )
)

Forward Coverage (months) = DIVIDE ( [Inventory (EoP)], [Forecast Value (EoP)] )

SLOB % LY =
CALCULATE ( [SLOB %], DATEADD ( dim_date[Date], -12, MONTH ) )

SLOB % vs LY (pp) = ( [SLOB %] - [SLOB % LY] ) * 100
```

## 3. Suggested report page

| Visual | Fields |
|--------|--------|
| Cards | Inventory (EoP), SLOB (EoP), SLOB %, DIO, Forward Coverage, Reserve (EoP) |
| Stacked column | Axis `dim_date[Month]` (sort by MonthSort); values `Inventory (EoP) − SLOB (EoP)` and `SLOB (EoP)` |
| Line charts (two separate visuals) | DIO by month · SLOB % by month |
| Bar chart | `dim_country[country]` × DIO (one bar per country, no grouping) |
| 100% stacked bar | country × `aging_bucket` × Inventory (EoP) |
| Table | Top N SKUs by Inventory (EoP), filtered to `is_slob = TRUE`, with days since last movement, coverage and reserve |

Slicers: Month (single select), Country, Product line.
