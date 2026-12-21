# Power BI model · Working Capital & CCC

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

## 2. Measures

Balances (AR, AP, inventory) are snapshots. Flows (revenue, COGS) are summed over the trailing 3 months.

```dax
AR (EoP) =
CALCULATE ( SUM ( fact_working_capital[ar_usd] ),
    LASTNONBLANK ( dim_date[Date], CALCULATE ( SUM ( fact_working_capital[ar_usd] ) ) ) )

AP (EoP) =
CALCULATE ( SUM ( fact_working_capital[ap_usd] ),
    LASTNONBLANK ( dim_date[Date], CALCULATE ( SUM ( fact_working_capital[ap_usd] ) ) ) )

Inventory (EoP) =
CALCULATE ( SUM ( fact_working_capital[inventory_usd] ),
    LASTNONBLANK ( dim_date[Date], CALCULATE ( SUM ( fact_working_capital[inventory_usd] ) ) ) )

Revenue 3M =
CALCULATE ( SUM ( fact_working_capital[revenue_usd] ),
    DATESINPERIOD ( dim_date[Date], MAX ( dim_date[Date] ), -3, MONTH ) )

COGS 3M =
CALCULATE ( SUM ( fact_working_capital[cogs_usd] ),
    DATESINPERIOD ( dim_date[Date], MAX ( dim_date[Date] ), -3, MONTH ) )

Days 3M = COUNTROWS ( DATESINPERIOD ( dim_date[Date], MAX ( dim_date[Date] ), -3, MONTH ) )

DSO = DIVIDE ( [AR (EoP)], [Revenue 3M] ) * [Days 3M]
DIO = DIVIDE ( [Inventory (EoP)], [COGS 3M] ) * [Days 3M]
DPO = DIVIDE ( [AP (EoP)], [COGS 3M] ) * [Days 3M]
CCC = [DSO] + [DIO] - [DPO]
Net Working Capital = [AR (EoP)] + [Inventory (EoP)] - [AP (EoP)]

Value of 1 Day DSO = DIVIDE ( [Revenue 3M], [Days 3M] )
Value of 1 Day DIO-DPO = DIVIDE ( [COGS 3M], [Days 3M] )

Overdue AR % =
DIVIDE (
    CALCULATE ( SUM ( fact_working_capital[ar_1_30_usd] ) + SUM ( fact_working_capital[ar_31_60_usd] )
              + SUM ( fact_working_capital[ar_61_90_usd] ) + SUM ( fact_working_capital[ar_over_90_usd] ),
        LASTNONBLANK ( dim_date[Date], CALCULATE ( SUM ( fact_working_capital[ar_usd] ) ) ) ),
    [AR (EoP)]
)
```

> The CSV also includes precomputed `rev_3m_usd`, `cogs_3m_usd` and `days_3m` columns, which you can use to check the DAX results.

## 3. Cash release simulator (what-if parameters)

Create three **Numeric range** parameters (Modeling → New parameter): `DSO Reduction` (0–20), `DIO Reduction` (0–30), `DPO Extension` (0–20). Then:

```dax
Cash Released =
    [DSO Reduction Value] * [Value of 1 Day DSO]
  + ( [DIO Reduction Value] + [DPO Extension Value] ) * [Value of 1 Day DIO-DPO]

Simulated CCC = [CCC] - [DSO Reduction Value] - [DIO Reduction Value] - [DPO Extension Value]
```
