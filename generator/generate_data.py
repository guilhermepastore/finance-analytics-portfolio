"""
Synthetic data generator - Finance Analytics Portfolio (Guilherme Pastore)

One fictional company ("Aurora Consumer Health LatAm") seen through three lenses:
  01 Inventory Control Tower   (SKU-level inventory snapshots)
  02 P&L Variance Analysis     (FY2026 actual vs budget, PVM + FX)
  03 Working Capital / CCC     (DSO, DIO, DPO by country)

Everything is built bottom-up from SKU-level sales and inventory so the numbers
reconcile across projects (e.g. inventory and COGS in project 03 equal project 01).
ALL DATA IS SYNTHETIC. No real company data is used.

Usage:  python generate_data.py            (writes CSVs + dashboard JSON)
"""
import json
import os
from pathlib import Path

import numpy as np
import pandas as pd

SEED = 2026
rng = np.random.default_rng(SEED)
ROOT = Path(__file__).resolve().parents[1]

MONTHS = pd.period_range("2025-01", "2026-11", freq="M")
MONTH_STR = [str(m) for m in MONTHS]
PROGRAM_START = 6  # index of 2025-07: SLOB reduction program starts

# country: (code, currency, SKU count, demand scale, budget FX 2026, FX path start, monthly FX drift)
COUNTRIES = {
    "Brazil":             ("BR", "BRL", 190, 2.60, 5.45, 5.60, -0.002),
    "Mexico":             ("MX", "MXN", 170, 2.00, 18.80, 19.60, -0.003),
    "Colombia":           ("CO", "COP", 120, 0.95, 4150, 4250, 0.001),
    "Argentina":          ("AR", "ARS", 110, 0.80, 1250, 1050, 0.028),
    "Chile":              ("CL", "CLP", 95, 0.70, 930, 950, 0.000),
    "Peru":               ("PE", "PEN", 90, 0.62, 3.72, 3.75, -0.001),
    "Ecuador":            ("EC", "USD", 70, 0.42, 1.0, 1.0, 0.0),
    "Guatemala":          ("GT", "GTQ", 60, 0.33, 7.72, 7.75, 0.0),
    "Costa Rica":         ("CR", "CRC", 55, 0.30, 505, 510, -0.001),
    "Panama":             ("PA", "USD", 55, 0.28, 1.0, 1.0, 0.0),
    "Dominican Republic": ("DO", "DOP", 55, 0.31, 61.0, 60.0, 0.004),
    "Uruguay":            ("UY", "UYU", 45, 0.24, 40.5, 40.0, 0.002),
    "Paraguay":           ("PY", "PYG", 40, 0.21, 7650, 7400, 0.002),
}

# product line: (gross margin, unit cost mean USD, shelf life months)
LINES = {
    "Pain Relief":      (0.64, 2.2, 36),
    "Skin Care":        (0.60, 3.4, 30),
    "Oral Care":        (0.55, 1.6, 36),
    "Baby Care":        (0.48, 3.0, 24),
    "Digestive Health": (0.61, 2.6, 30),
}
LINE_NAMES = list(LINES)

# Working-capital profile: (DSO start, DSO end, DPO start, DPO end, DIO start, DIO end)
WC = {
    "Brazil": (78, 66, 72, 84, 112, 82),
    "Mexico": (62, 55, 85, 92, 98, 76),
    "Colombia": (74, 70, 70, 74, 120, 96),
    "Argentina": (40, 34, 60, 58, 135, 118),
    "Chile": (65, 60, 80, 85, 105, 84),
    "Peru": (70, 63, 75, 80, 110, 88),
    "Ecuador": (68, 66, 66, 70, 125, 101),
    "Guatemala": (60, 58, 70, 72, 118, 98),
    "Costa Rica": (58, 55, 72, 75, 115, 95),
    "Panama": (55, 52, 75, 78, 108, 90),
    "Dominican Republic": (63, 61, 68, 70, 122, 104),
    "Uruguay": (66, 62, 72, 76, 116, 94),
    "Paraguay": (64, 62, 68, 70, 126, 108),
}

SEASON = np.array([0.92, 0.90, 1.00, 0.98, 1.02, 1.00, 1.04, 1.03, 1.01, 1.05, 1.06, 1.12])


def lerp(a, b, t):
    return a + (b - a) * t


# --------------------------------------------------------------------------
# 1. SKU master
# --------------------------------------------------------------------------
sku_rows = []
for country, (code, ccy, n_sku, scale, *_rest) in COUNTRIES.items():
    for i in range(n_sku):
        line = LINE_NAMES[rng.choice(5, p=[0.24, 0.22, 0.20, 0.18, 0.16])]
        gm, cost_mu, shelf = LINES[line]
        r = rng.random()
        profile = "healthy" if r < 0.72 else ("slow" if r < 0.89 else "obsolete")
        sku_rows.append(dict(
            sku_id=f"{code}-{LINE_NAMES.index(line)+1}{i:04d}",
            country=country,
            product_line=line,
            unit_cost_usd=round(float(rng.lognormal(np.log(cost_mu), 0.35)), 2),
            unit_price_usd=None,
            base_demand=float(rng.lognormal(np.log(9000 * scale), 0.9)),
            profile=profile,
            shelf_life_m=shelf,
            gm=gm,
        ))
skus = pd.DataFrame(sku_rows)
skus["unit_price_usd"] = (skus.unit_cost_usd / (1 - skus.gm) * rng.normal(1, 0.05, len(skus))).round(2)
skus.loc[skus.profile == "slow", "base_demand"] *= 0.12
skus.loc[skus.profile == "obsolete", "base_demand"] *= 0.08

# --------------------------------------------------------------------------
# 2. Monthly simulation per SKU: sales units, on-hand, days since movement
# --------------------------------------------------------------------------
country_trend = {c: rng.normal(0.004, 0.003) for c in COUNTRIES}  # monthly growth
records = []
for s in skus.itertuples():
    wc = WC[s.country]
    # obsolete SKUs start with an existing stuck stock and age
    stuck_units = 0.0
    age_days = 0
    obsolete = s.profile == "obsolete"
    if obsolete:
        stuck_units = s.base_demand / 0.08 * rng.uniform(0.8, 2.6)
        age_days = int(rng.uniform(120, 600))
    for t, m in enumerate(MONTHS):
        prog = max(0, t - PROGRAM_START) / (len(MONTHS) - 1 - PROGRAM_START)
        dio_target = lerp(wc[4], wc[5], min(1, t / (len(MONTHS) - 1)) ** 0.8)
        demand = s.base_demand * SEASON[m.month - 1] * (1 + country_trend[s.country]) ** t * rng.lognormal(0, 0.12)

        # new obsolescence events (fewer once the program runs)
        if not obsolete and s.profile != "healthy" and rng.random() < (0.018 if t < PROGRAM_START else 0.014):
            obsolete = True
            stuck_units = demand * rng.uniform(4, 9)
            age_days = 0

        if obsolete:
            sold = demand * 0.05
            # SLOB program: clearance (discount sale / destruction) after July 2025
            if t >= PROGRAM_START and stuck_units > 0 and rng.random() < 0.040 + 0.020 * prog:
                stuck_units = 0.0
                age_days = 0
            else:
                age_days += 30
            on_hand = stuck_units
            last_move_days = age_days
        else:
            sold = demand
            cover_m = dio_target / 30 * rng.lognormal(0, 0.18)
            if s.profile == "slow":
                cover_m *= rng.uniform(2.5, 4.5) * (1 - 0.35 * prog)
            fwd = s.base_demand * SEASON[[(m.month + k) % 12 for k in range(3)]].mean() * (1 + country_trend[s.country]) ** t
            on_hand = fwd * cover_m
            last_move_days = int(rng.uniform(5, 35)) if s.profile == "healthy" else int(min(cover_m * 30 * rng.uniform(0.3, 0.7), 400))

        forecast_3m = (demand if not obsolete else demand * 0.03) * rng.lognormal(0, 0.10)
        records.append((MONTH_STR[t], s.sku_id, s.country, s.product_line,
                        round(sold), round(on_hand), last_move_days, forecast_3m))

inv = pd.DataFrame(records, columns=["month", "sku_id", "country", "product_line",
                                     "units_sold", "on_hand_units", "days_since_last_movement",
                                     "avg_monthly_forecast_units"])
inv = inv.merge(skus[["sku_id", "unit_cost_usd", "unit_price_usd", "shelf_life_m"]], on="sku_id")
inv["inventory_value_usd"] = (inv.on_hand_units * inv.unit_cost_usd).round(2)
inv["cogs_usd"] = (inv.units_sold * inv.unit_cost_usd).round(2)
inv["revenue_usd"] = (inv.units_sold * inv.unit_price_usd).round(2)
inv["avg_monthly_forecast_units"] = inv.avg_monthly_forecast_units.round(1)
inv["coverage_months"] = np.where(inv.avg_monthly_forecast_units > 0,
                                  inv.on_hand_units / inv.avg_monthly_forecast_units.clip(lower=0.1), 99).round(1)
inv["coverage_months"] = inv.coverage_months.clip(upper=99)


def aging_bucket(d):
    if d <= 90:
        return "0-90"
    if d <= 180:
        return "91-180"
    if d <= 365:
        return "181-365"
    return ">365"


inv["aging_bucket"] = inv.days_since_last_movement.map(aging_bucket)
inv["is_slob"] = ((inv.days_since_last_movement > 180) | (inv.coverage_months > 12)) & (inv.on_hand_units > 0)
inv["reserve_pct"] = np.select(
    [inv.days_since_last_movement > 365, inv.days_since_last_movement > 180, inv.coverage_months > 12],
    [1.0, 0.5, 0.25], 0.0)
inv["reserve_usd"] = (inv.inventory_value_usd * inv.reserve_pct).round(2)

# --------------------------------------------------------------------------
# 3. Country-month summary (shared by 01 and 03)
# --------------------------------------------------------------------------
cm = inv.groupby(["month", "country"], as_index=False).agg(
    revenue_usd=("revenue_usd", "sum"), cogs_usd=("cogs_usd", "sum"),
    inventory_usd=("inventory_value_usd", "sum"))

# --------------------------------------------------------------------------
# 4. P&L FY2026 actual vs budget (country x product line x month)
# --------------------------------------------------------------------------
# scenario story by country: (volume vs budget, price LC vs budget, cost vs budget, mix shift to Baby Care)
STORY = {
    "Brazil": (0.010, 0.018, 0.025, 0.18),
    "Mexico": (0.065, 0.012, 0.010, 0.00),
    "Colombia": (-0.070, -0.012, 0.015, 0.00),
    "Argentina": (-0.030, 0.210, 0.060, 0.00),
    "Chile": (0.020, 0.010, 0.005, 0.00),
    "Peru": (0.035, 0.008, 0.012, 0.00),
}
DEFAULT_STORY = (0.0, 0.01, 0.01, 0.0)

pl_rows = []
act26 = inv[inv.month >= "2026-01"].groupby(["month", "country", "product_line"], as_index=False).agg(
    units=("units_sold", "sum"), revenue_usd=("revenue_usd", "sum"), cogs_usd=("cogs_usd", "sum"))
for country, (code, ccy, _n, _s, bfx, fx0, drift) in COUNTRIES.items():
    vol_v, price_v, cost_v, mix_shift = STORY.get(country, DEFAULT_STORY)
    for t, m in enumerate([m for m in MONTH_STR if m >= "2026-01"]):
        tt = MONTH_STR.index(m)
        afx = fx0 * (1 + drift) ** tt * rng.lognormal(0, 0.008) if ccy != "USD" else 1.0
        sub = act26[(act26.month == m) & (act26.country == country)]
        for r in sub.itertuples():
            # actual: price in LC = USD list price converted at the budget rate, plus realized price change
            base_price_usd = r.revenue_usd / r.units
            bp_lc = base_price_usd * bfx                         # budget price LC
            ap_lc = bp_lc * (1 + price_v) * rng.lognormal(0, 0.006)
            line_mix = (-mix_shift if r.product_line == "Baby Care" else mix_shift / 4)
            bv = r.units / (1 + vol_v) * (1 + line_mix) * rng.lognormal(0, 0.03)
            bcu = r.cogs_usd / r.units                            # budget std cost USD
            acu = bcu * (1 + cost_v) * rng.lognormal(0, 0.008)
            pl_rows.append(dict(month=m, country=country, currency=ccy, product_line=r.product_line,
                                act_units=round(r.units), act_price_lc=round(ap_lc, 4), act_unit_cost_usd=round(acu, 4),
                                act_fx=round(afx, 4),
                                bud_units=round(bv), bud_price_lc=round(bp_lc, 4), bud_unit_cost_usd=round(bcu, 4),
                                bud_fx=bfx))
pl = pd.DataFrame(pl_rows)
pl["act_revenue_usd"] = (pl.act_units * pl.act_price_lc / pl.act_fx).round(2)
pl["bud_revenue_usd"] = (pl.bud_units * pl.bud_price_lc / pl.bud_fx).round(2)
pl["act_cogs_usd"] = (pl.act_units * pl.act_unit_cost_usd).round(2)
pl["bud_cogs_usd"] = (pl.bud_units * pl.bud_unit_cost_usd).round(2)

# Opex (country x month)
OPEX_STORY = {"Brazil": (0.04, -0.02, 0.01), "Mexico": (0.06, 0.03, 0.0), "Colombia": (-0.08, -0.04, 0.02),
              "Argentina": (-0.10, 0.05, 0.08)}
opex_rows = []
bud_rev_cm = pl.groupby(["month", "country"]).bud_revenue_usd.sum()
for (m, c), brev in bud_rev_cm.items():
    a_v, s_v, g_v = OPEX_STORY.get(c, (0.0, 0.0, 0.0))
    for acct, pct, var in [("A&P", 0.15, a_v), ("Selling & Distribution", 0.13, s_v), ("G&A", 0.09, g_v)]:
        b = brev * pct
        opex_rows.append(dict(month=m, country=c, account=acct, bud_usd=round(b, 2),
                              act_usd=round(b * (1 + var) * rng.lognormal(0, 0.03), 2)))
opex = pd.DataFrame(opex_rows)

# --------------------------------------------------------------------------
# 5. Working capital (country x month) - AR/AP derived from DSO/DPO paths
# --------------------------------------------------------------------------
cm = cm.sort_values(["country", "month"]).reset_index(drop=True)
wc_rows = []
for c, g in cm.groupby("country"):
    g = g.sort_values("month").reset_index(drop=True)
    p = WC[c]
    rev3 = g.revenue_usd.rolling(3, min_periods=1).sum()
    cogs3 = g.cogs_usd.rolling(3, min_periods=1).sum()
    days3 = g.month.map(lambda s: pd.Period(s).days_in_month).rolling(3, min_periods=1).sum()
    for i, r in g.iterrows():
        t = i / (len(g) - 1)
        prog = max(0, i - PROGRAM_START) / (len(g) - 1 - PROGRAM_START)
        dso = lerp(p[0], p[1], prog) * rng.lognormal(0, 0.025)
        dpo = lerp(p[2], p[3], prog) * rng.lognormal(0, 0.025)
        ar = rev3[i] / days3[i] * dso
        ap = cogs3[i] / days3[i] * dpo
        overdue = max(0.06, lerp(0.22, 0.12, prog) + rng.normal(0, 0.015) + (0.05 if c == "Colombia" else 0))
        split = np.array([0.50, 0.25, 0.13, 0.12]) * rng.lognormal(0, 0.08, 4)
        split = split / split.sum() * overdue
        wc_rows.append(dict(month=r.month, country=c, revenue_usd=round(r.revenue_usd, 2), cogs_usd=round(r.cogs_usd, 2),
                            inventory_usd=round(r.inventory_usd, 2), ar_usd=round(ar, 2), ap_usd=round(ap, 2),
                            ar_current_usd=round(ar * (1 - overdue), 2),
                            ar_1_30_usd=round(ar * split[0], 2), ar_31_60_usd=round(ar * split[1], 2),
                            ar_61_90_usd=round(ar * split[2], 2), ar_over_90_usd=round(ar * split[3], 2),
                            rev_3m_usd=round(rev3[i], 2), cogs_3m_usd=round(cogs3[i], 2), days_3m=int(days3[i])))
wc = pd.DataFrame(wc_rows)

# --------------------------------------------------------------------------
# 6. Write CSVs (for Power BI) and dashboard JSON (for the web dashboards)
# --------------------------------------------------------------------------
def out(folder, name, df):
    d = ROOT / folder / "data"
    d.mkdir(parents=True, exist_ok=True)
    df.to_csv(d / name, index=False)


countries_dim = pd.DataFrame([dict(country=c, country_code=v[0], currency=v[1]) for c, v in COUNTRIES.items()])

out("01-inventory-control-tower", "fact_inventory_snapshot.csv",
    inv[["month", "sku_id", "country", "product_line", "on_hand_units", "unit_cost_usd", "inventory_value_usd",
         "units_sold", "cogs_usd", "avg_monthly_forecast_units", "coverage_months", "days_since_last_movement",
         "aging_bucket", "is_slob", "reserve_pct", "reserve_usd"]])
out("01-inventory-control-tower", "dim_sku.csv", skus[["sku_id", "country", "product_line", "unit_cost_usd", "shelf_life_m"]])
out("01-inventory-control-tower", "dim_country.csv", countries_dim)
out("02-pnl-variance", "fact_sales_actual_vs_budget.csv", pl)
out("02-pnl-variance", "fact_opex_actual_vs_budget.csv", opex)
out("02-pnl-variance", "dim_country.csv", countries_dim)
out("03-working-capital", "fact_working_capital.csv", wc)
out("03-working-capital", "dim_country.csv", countries_dim)

# Dashboard JSON 01: aggregated month x country x line x bucket
agg1 = inv.groupby(["month", "country", "product_line", "aging_bucket"], as_index=False).agg(
    inv=("inventory_value_usd", "sum"), cogs=("cogs_usd", "sum"), res=("reserve_usd", "sum"),
    fc_val=("avg_monthly_forecast_units", lambda x: 0))
slob_val = inv[inv.is_slob].groupby(["month", "country", "product_line", "aging_bucket"]).inventory_value_usd.sum()
agg1["slob"] = agg1.set_index(["month", "country", "product_line", "aging_bucket"]).index.map(slob_val).fillna(0)
inv["fc_value"] = inv.avg_monthly_forecast_units * inv.unit_cost_usd
fcv = inv.groupby(["month", "country", "product_line", "aging_bucket"]).fc_value.sum()
agg1["fc_val"] = agg1.set_index(["month", "country", "product_line", "aging_bucket"]).index.map(fcv).fillna(0)
cogs_cl = inv.groupby(["month", "country", "product_line"]).cogs_usd.sum()
last = MONTH_STR[-1]
top = inv[(inv.month == last) & inv.is_slob].nlargest(40, "inventory_value_usd")
d1 = dict(
    months=MONTH_STR, countries=list(COUNTRIES), lines=LINE_NAMES, buckets=["0-90", "91-180", "181-365", ">365"],
    rows=[[MONTH_STR.index(r.month), list(COUNTRIES).index(r.country), LINE_NAMES.index(r.product_line),
           ["0-90", "91-180", "181-365", ">365"].index(r.aging_bucket), round(r.inv), round(r.slob), round(r.res), round(r.fc_val)]
          for r in agg1.itertuples()],
    cogs=[[MONTH_STR.index(m), list(COUNTRIES).index(c), LINE_NAMES.index(l), round(v)] for (m, c, l), v in cogs_cl.items()],
    top_slob=[dict(sku=r.sku_id, country=r.country, line=r.product_line, value=round(r.inventory_value_usd),
                   days=int(r.days_since_last_movement), cover=float(r.coverage_months), reserve=round(r.reserve_usd))
              for r in top.itertuples()],
)
# Dashboard JSON 02
d2 = dict(
    months=sorted(pl.month.unique().tolist()), countries=list(COUNTRIES), lines=LINE_NAMES,
    sales=[[r.month, r.country, r.product_line, r.act_units, r.act_price_lc, r.act_unit_cost_usd, r.act_fx,
            r.bud_units, r.bud_price_lc, r.bud_unit_cost_usd, r.bud_fx] for r in pl.itertuples()],
    opex=[[r.month, r.country, r.account, r.act_usd, r.bud_usd] for r in opex.itertuples()],
)
# Dashboard JSON 03
d3 = dict(months=MONTH_STR, countries=list(COUNTRIES),
          rows=[[r.month, r.country, round(r.revenue_usd), round(r.cogs_usd), round(r.inventory_usd), round(r.ar_usd),
                 round(r.ap_usd), round(r.ar_current_usd), round(r.ar_1_30_usd), round(r.ar_31_60_usd),
                 round(r.ar_61_90_usd), round(r.ar_over_90_usd), round(r.rev_3m_usd), round(r.cogs_3m_usd), r.days_3m]
                for r in wc.itertuples()])

build = ROOT / "generator" / "build"
build.mkdir(exist_ok=True)
for name, d in [("d1", d1), ("d2", d2), ("d3", d3)]:
    (build / f"{name}.json").write_text(json.dumps(d, separators=(",", ":")))

print("inventory rows", len(inv), "| P&L rows", len(pl), "| WC rows", len(wc))
