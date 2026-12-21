# Power BI model · P&L Variance Analysis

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

   No product-line relationship exists for opex, so filtering by product line affects sales measures only.

## 2. Calculated column (fact_sales_actual_vs_budget)

```dax
Bud GP per Unit =
fact_sales_actual_vs_budget[bud_price_lc] / fact_sales_actual_vs_budget[bud_fx]
    - fact_sales_actual_vs_budget[bud_unit_cost_usd]
```

## 3. P&L measures

```dax
Act Revenue = SUMX ( fact_sales_actual_vs_budget, [act_units] * [act_price_lc] / [act_fx] )
Bud Revenue = SUMX ( fact_sales_actual_vs_budget, [bud_units] * [bud_price_lc] / [bud_fx] )
Act COGS    = SUMX ( fact_sales_actual_vs_budget, [act_units] * [act_unit_cost_usd] )
Bud COGS    = SUMX ( fact_sales_actual_vs_budget, [bud_units] * [bud_unit_cost_usd] )
Act GP = [Act Revenue] - [Act COGS]
Bud GP = [Bud Revenue] - [Bud COGS]
Act Opex = SUM ( fact_opex_actual_vs_budget[act_usd] )
Bud Opex = SUM ( fact_opex_actual_vs_budget[bud_usd] )
Act EBIT = [Act GP] - [Act Opex]
Bud EBIT = [Bud GP] - [Bud Opex]
```

## 4. Bridge measures (they add up exactly from Bud EBIT to Act EBIT)

```dax
Bud Avg GP per Unit =
DIVIDE (
    SUMX ( fact_sales_actual_vs_budget, [bud_units] * [Bud GP per Unit] ),
    SUM ( fact_sales_actual_vs_budget[bud_units] )
)

Volume Effect =
( SUM ( fact_sales_actual_vs_budget[act_units] ) - SUM ( fact_sales_actual_vs_budget[bud_units] ) )
    * [Bud Avg GP per Unit]

Mix Effect =
SUMX ( fact_sales_actual_vs_budget, [act_units] * [Bud GP per Unit] )
    - SUM ( fact_sales_actual_vs_budget[act_units] ) * [Bud Avg GP per Unit]

Price Effect =
SUMX ( fact_sales_actual_vs_budget, [act_units] * ( [act_price_lc] - [bud_price_lc] ) / [bud_fx] )

FX Effect =
SUMX ( fact_sales_actual_vs_budget, [act_units] * [act_price_lc] * ( 1 / [act_fx] - 1 / [bud_fx] ) )

Cost Effect =
- SUMX ( fact_sales_actual_vs_budget, [act_units] * ( [act_unit_cost_usd] - [bud_unit_cost_usd] ) )

Opex Effect = - ( [Act Opex] - [Bud Opex] )

Bridge Check = [Bud EBIT] + [Volume Effect] + [Mix Effect] + [Price Effect] + [FX Effect] + [Cost Effect] + [Opex Effect] - [Act EBIT]   -- must be 0
```

## 5. Waterfall visual

Create a disconnected table for the steps:

```dax
Bridge Steps =
DATATABLE ( "Step", STRING, "Order", INTEGER, {
    { "Budget EBIT", 1 }, { "Volume", 2 }, { "Mix", 3 }, { "Price", 4 },
    { "FX", 5 }, { "Cost", 6 }, { "A&P", 7 }, { "S&D", 8 }, { "G&A", 9 } } )

Bridge Value =
VAR s = SELECTEDVALUE ( 'Bridge Steps'[Step] )
RETURN
    SWITCH ( s,
        "Budget EBIT", [Bud EBIT],
        "Volume", [Volume Effect],
        "Mix", [Mix Effect],
        "Price", [Price Effect],
        "FX", [FX Effect],
        "Cost", [Cost Effect],
        "A&P", - CALCULATE ( [Act Opex] - [Bud Opex], fact_opex_actual_vs_budget[account] = "A&P" ),
        "S&D", - CALCULATE ( [Act Opex] - [Bud Opex], fact_opex_actual_vs_budget[account] = "Selling & Distribution" ),
        "G&A", - CALCULATE ( [Act Opex] - [Bud Opex], fact_opex_actual_vs_budget[account] = "G&A" )
    )
```

Use the **Waterfall** visual with Category = `Bridge Steps[Step]` (sort by Order) and Y = `Bridge Value`. The automatic total column is Actual EBIT. Set the Budget EBIT step color to the total color in the format pane.

## 6. YTD

Wrap any measure with `TOTALYTD` (for example `TOTALYTD ( [Volume Effect], dim_date[Date] )`), or drive the whole page from a relative-date slicer on `dim_date`.
