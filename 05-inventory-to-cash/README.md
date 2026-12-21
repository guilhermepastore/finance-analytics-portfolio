# 05 · Inventory-to-Cash: framework and lab

**[Read the framework (v1.0)](https://guilhermepastore.github.io/finance-analytics-portfolio/05-inventory-to-cash/framework.html)** · **[Open the interactive lab](https://guilhermepastore.github.io/finance-analytics-portfolio/05-inventory-to-cash/)** · [PDF](Inventory-to-Cash-Framework-v1.0.pdf)

## What this is

**Inventory-to-Cash** is a five-stage method that lets a small or mid-sized business find and release cash trapped in its working capital. It runs on the standard reports its accounting software already produces, with no finance department needed.

| Stage | Output |
|-------|--------|
| 0 · Validate | A written statement of what the data can and cannot support. Every field is tested against an independent source. |
| 1 · Measure | Cash conversion cycle (DIO + DSO − DPO) against the cash buffer |
| 2 · Diagnose | Where the cash is trapped, by leg and by item, including inventory **persistence** at threshold T = 0.90 |
| 3 · Release | A 90-day plan ranked by cash per unit of effort, with an owner and a date |
| 4 · Sustain | Monthly measurement in software after the engagement |

This folder contains:

- `framework.html` / `Inventory-to-Cash-Framework-v1.0.pdf`: the public specification of the method
- `index.html`: an interactive lab that applies the method end to end to six **fictional** US businesses (retail, e-commerce, distribution, two manufacturers, B2B services) built from QuickBooks-style data
- `data/`: the lab's synthetic data for Power BI or Excel
- `../generator/generate_lab.py`: the seeded generator, so every figure can be reproduced

## Data files

| File | Grain |
|------|-------|
| `dim_firm.csv` | One row per business: model, triage leg, DIO / DSO / DPO, CCC before and after, cash released, buffer days |
| `fact_inventory_cohort.csv` | One row per item: opening quantity, 6 month-end quantities, lowest quantity, persistence ratio |
| `fact_persistence_sensitivity.csv` | Business × threshold T: items flagged and idle capital |
| `fact_ar_by_customer.csv` | Business × customer: balance by age band |
| `fact_release_plan.csv` | The ranked 90-day actions |
| `fact_ccc_monthly.csv` | Monthly cash conversion cycle by phase (baseline, engagement, sustain) |

## Key DAX (Power BI)

```dax
Idle Capital (T) =
VAR T = SELECTEDVALUE ( 'Threshold'[T], 0.90 )
RETURN
    SUMX (
        FILTER ( fact_inventory_cohort, fact_inventory_cohort[min_ratio] >= T ),
        fact_inventory_cohort[min_qty] * fact_inventory_cohort[unit_cost]
    )

Items Flagged (T) =
VAR T = SELECTEDVALUE ( 'Threshold'[T], 0.90 )
RETURN COUNTROWS ( FILTER ( fact_inventory_cohort, fact_inventory_cohort[min_ratio] >= T ) )
```

Create `Threshold` as a numeric what-if parameter from 0.70 to 1.00 in steps of 0.05.

*All businesses and figures in the lab are synthetic. See the [repository README](../README.md).*
