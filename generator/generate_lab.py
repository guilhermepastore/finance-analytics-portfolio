"""
Inventory-to-Cash Lab - synthetic panel of six US small and mid-sized businesses.

Applies the five stages of the Inventory-to-Cash Framework (Validate, Measure,
Diagnose, Release, Sustain) to QuickBooks-style data. ALL DATA IS SYNTHETIC.

Writes:
  05-inventory-to-cash/data/*.csv      (for Power BI / Excel)
  generator/build/d5.json              (for the web lab)
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd

rng = np.random.default_rng(1205)
ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "05-inventory-to-cash" / "data"
OUT.mkdir(parents=True, exist_ok=True)

T_GRID = [0.70, 0.75, 0.80, 0.85, 0.90, 0.95, 1.00]
READINGS = 7  # opening position + 6 month-ends (persistence needs at least 3)

# name, model, state, annual revenue, gross margin, items, non-moving share, DSO, contract DSO, DPO, terms available, cash buffer days
FIRMS = [
    dict(id="HHG", name="Harbor Home Goods", model="Retail", desc="Home goods retailer, 3 stores + online", state="Florida",
         rev=9.4e6, gm=0.46, items=1250, nm=0.30, dso=4, dso_c=3, dpo=24, terms=45, buffer=19),
    dict(id="POT", name="Peak Outfitters", model="E-commerce", desc="Online outdoor gear brand", state="Colorado",
         rev=6.1e6, gm=0.42, items=820, nm=0.26, dso=6, dso_c=5, dpo=20, terms=30, buffer=22),
    dict(id="LSC", name="Lakeside Supply Co.", model="Wholesale distribution", desc="Food-service supplies distributor", state="Texas",
         rev=18.5e6, gm=0.24, items=640, nm=0.14, dso=52, dso_c=30, dpo=28, terms=45, buffer=24),
    dict(id="CPP", name="Cedar Precision Parts", model="Manufacturing", desc="Machined components for OEMs", state="Ohio",
         rev=14.2e6, gm=0.31, items=310, nm=0.18, dso=68, dso_c=45, dpo=33, terms=60, buffer=26),
    dict(id="BPK", name="Brightline Packaging", model="Manufacturing", desc="Custom corrugated packaging", state="Georgia",
         rev=11.0e6, gm=0.27, items=240, nm=0.12, dso=61, dso_c=30, dpo=30, terms=45, buffer=21),
    dict(id="NFS", name="Northfield Facility Services", model="B2B services", desc="Commercial cleaning and maintenance", state="California",
         rev=5.3e6, gm=0.35, items=0, nm=0, dso=74, dso_c=30, dpo=18, terms=30, buffer=15),
]
TRIAGE = {"Retail": "Inventory", "E-commerce": "Inventory", "Wholesale distribution": "Receivables",
          "Manufacturing": "Receivables", "B2B services": "Receivables"}
DIO_TARGET = {"Retail": 115, "E-commerce": 95, "Wholesale distribution": 55, "Manufacturing": 70, "B2B services": 0}

VALIDATE = {
    "HHG": [("fail", "The item field 'Last received' had been reused by staff to store the reorder date. Item age was rebuilt from the purchase history instead."),
            ("adjust", "The QuickBooks Inventory Asset balance differed from the item valuation report by 6.8%. A count at the largest store set the item valuation as the reference.")],
    "POT": [("adjust", "Returned goods were booked back to stock at full cost, including 3PL damaged units. Damaged units were removed from the cohort."),
            ("ok", "The item list, the inventory valuation report and the general ledger reconciled within 0.5%.")],
    "LSC": [("fail", "34% of accounts payable was owed to a warehouse company owned by the same shareholders. It was treated as a related-party transfer and excluded from DPO."),
            ("adjust", "Customer deposits were netted inside A/R as credit balances. They were reclassified, and DSO was recomputed on gross receivables.")],
    "CPP": [("adjust", "Unapplied customer payments of $212K sat in A/R aging as open invoices. They were matched before ageing was measured."),
            ("ok", "The raw-material item list reconciled to the ledger, and the work-in-progress valuation was confirmed with the controller.")],
    "BPK": [("fail", "Contract payment terms in QuickBooks showed 'Net 30' for every customer, but signed contracts showed Net 45 for two key accounts. The terms granted were taken from the contracts."),
            ("ok", "Inventory and payables reconciled to the ledger.")],
    "NFS": [("adjust", "Retainage billed on long contracts was mixed with overdue invoices. It was split out, because retainage is due only at contract completion."),
            ("ok", "No inventory: the Inventory leg was skipped by triage.")],
}


def persistence_items(f):
    """Opening cohort and month-end on-hand per item; returns item-level frame."""
    n = f["items"]
    if n == 0:
        return pd.DataFrame()
    cost = rng.lognormal(np.log(14), 0.9, n)
    qty0 = np.round(rng.lognormal(np.log(60), 0.8, n)) + 1
    # minimum ratio reached over the period (min closing / opening)
    u = rng.random(n)
    nm, slow = f["nm"], 0.025
    r = np.where(u < nm * 0.65, 1.0,
        np.where(u < nm, rng.uniform(0.905, 0.999, n),
        np.where(u < nm + slow, rng.uniform(0.70, 0.90, n), rng.uniform(0.0, 0.55, n))))
    # monthly path: monotone non-increasing toward r (min-to-date), with small replenishment noise
    paths = np.empty((n, READINGS))
    paths[:, 0] = 1.0
    for k in range(1, READINGS):
        target = 1 - (1 - r) * (k / (READINGS - 1)) ** rng.uniform(0.6, 1.4, n)
        paths[:, k] = np.minimum(paths[:, k - 1], target)
    paths[:, -1] = np.minimum(paths[:, -1], r)
    paths = np.maximum(paths, r[:, None])
    df = pd.DataFrame({"item_id": [f"{f['id']}-{i:04d}" for i in range(n)], "unit_cost": cost.round(2), "opening_qty": qty0})
    for k in range(READINGS):
        df[f"m{k}_qty"] = np.floor(qty0 * paths[:, k])
    df["min_qty"] = df[[f"m{k}_qty" for k in range(READINGS)]].min(axis=1)
    df["min_ratio"] = (df.min_qty / df.opening_qty).round(4)
    return df


firms_out, items_all, ar_all, actions_all, monthly_all = [], [], [], [], []
for f in FIRMS:
    daily_rev = f["rev"] / 365
    daily_cogs = f["rev"] * (1 - f["gm"]) / 365
    daily_out = (f["rev"] * 0.94) / 365  # cash outflows ~ 94% of revenue
    cash = f["buffer"] * daily_out
    items = persistence_items(f)

    # --- Measure
    if len(items):
        inv_value = float((items.opening_qty * items.unit_cost).sum())
        # scale item costs so the opening cohort matches a realistic DIO for the model
        target_inv = DIO_TARGET[f["model"]] * daily_cogs * rng.uniform(1.15, 1.35)
        scale = target_inv / inv_value
        items["unit_cost"] = (items.unit_cost * scale).round(2)
        inv_value = float((items.opening_qty * items.unit_cost).sum())
    else:
        inv_value = 0.0
    dio = inv_value / daily_cogs if daily_cogs else 0
    ar = f["dso"] * daily_rev
    ap = f["dpo"] * daily_cogs
    ccc = dio + f["dso"] - f["dpo"]

    # --- Diagnose: persistence sensitivity
    sens = []
    for T in T_GRID:
        if len(items):
            fl = items[items.min_ratio >= T - 1e-9]
            sens.append(dict(T=T, items=int(len(fl)), idle=round(float((fl.min_qty * fl.unit_cost).sum()))))
        else:
            sens.append(dict(T=T, items=0, idle=0))
    curve = []
    if len(items):
        v0 = (items.opening_qty * items.unit_cost).sum()
        run_min = items[[f"m{k}_qty" for k in range(READINGS)]].cummin(axis=1)
        curve = [round(float((run_min[f"m{k}_qty"] * items.unit_cost).sum() / v0), 4) for k in range(READINGS)]
    idle90 = next(s["idle"] for s in sens if s["T"] == 0.90)

    # --- Diagnose: receivables (customer level)
    n_cust = {"Retail": 0, "E-commerce": 0}.get(f["model"], int(rng.integers(35, 70)))
    if n_cust:
        w = rng.pareto(1.3, n_cust) + 0.2
        bal = w / w.sum() * ar
        late = rng.beta(1.4, 3.2, n_cust)
        buckets = np.stack([1 - late, late * 0.45, late * 0.25, late * 0.30], axis=1)
        cust = pd.DataFrame({"firm_id": f["id"], "customer_id": [f"{f['id']}-C{i:03d}" for i in range(n_cust)],
                             "balance": bal.round(2)})
        for j, b in enumerate(["current", "d1_30", "d31_60", "d61_plus"]):
            cust[b] = (bal * buckets[:, j]).round(2)
        ar_all.append(cust)
        top5 = float(np.sort(bal)[::-1][:5].sum() / ar)
        over60 = float(cust.d61_plus.sum())
        overdue = float(cust[["d1_30", "d31_60", "d61_plus"]].sum().sum())
    else:
        top5 = over60 = overdue = 0.0

    # --- Release: 90-day plan, ranked by cash per unit of effort
    acts = []
    if len(items):
        acts += [
            ("Inventory", "Stop replenishment on non-moving items", idle90 * 0.25, 1, "Purchasing lead", 30),
            ("Inventory", "Clearance channel for non-moving items (recovery at ~55% of cost)", idle90 * 0.35 * 0.55, 2, "Store / e-commerce manager", 60),
            ("Inventory", "Return-to-vendor where supplier terms allow", idle90 * 0.10 * 0.9, 2, "Owner + purchasing", 90),
        ]
    if n_cust:
        acts += [
            ("Receivables", "Collect invoices more than 60 days past due, with a weekly call list", over60 * 0.5, 2, "Office manager", 30),
            ("Receivables", "Bill on the contractual terms actually signed and enforce them", max(f["dso"] - f["dso_c"], 0) * daily_rev * 0.30, 2, "Owner + sales", 60),
            ("Receivables", "Deposits or milestone billing on new large orders", daily_rev * 3, 3, "Owner", 90),
        ]
    if f["terms"] > f["dpo"]:
        acts.append(("Payables", "Pay suppliers on the terms available, not early", (f["terms"] - f["dpo"]) * daily_cogs * 0.5, 1, "Bookkeeper", 30))
    acts = [a for a in acts if a[2] > 1000]
    acts = sorted(acts, key=lambda a: -a[2] / a[3])
    act_rows = [dict(firm_id=f["id"], rank=i + 1, leg=a[0], action=a[1], cash=round(a[2], -2), effort=a[3], owner=a[4], due_day=a[5])
                for i, a in enumerate(acts)]
    actions_all += act_rows
    released = sum(a["cash"] for a in act_rows)

    # --- Sustain: 12 monthly readings (3 baseline, 3 engagement, 6 after)
    leg_cash = {L: sum(a["cash"] for a in act_rows if a["leg"] == L) for L in ("Inventory", "Receivables", "Payables")}
    ccc_after = ccc - leg_cash["Inventory"] / daily_cogs - leg_cash["Receivables"] / daily_rev - leg_cash["Payables"] / daily_cogs
    months = pd.period_range("2026-01", "2026-12", freq="M").astype(str).tolist()
    path = []
    for i, m in enumerate(months):
        if i < 3:
            v = ccc * rng.normal(1, 0.025)
        elif i < 6:
            v = ccc + (ccc_after - ccc) * (i - 2) / 3 + rng.normal(0, 1.2)
        else:
            v = ccc_after * rng.normal(1.0, 0.03) + (i - 6) * 0.15
        path.append(round(v, 1))
    monthly_all += [dict(firm_id=f["id"], month=m, ccc_days=v, phase="Baseline" if i < 3 else "Engagement" if i < 6 else "Sustain")
                    for i, (m, v) in enumerate(zip(months, path))]

    firms_out.append(dict(
        id=f["id"], name=f["name"], model=f["model"], desc=f["desc"], state=f["state"], revenue=f["rev"], gm=f["gm"],
        primary=TRIAGE[f["model"]], items=f["items"], inventory=round(inv_value), ar=round(ar), ap=round(ap),
        dio=round(dio, 1), dso=f["dso"], dso_contract=f["dso_c"], dpo=f["dpo"], terms=f["terms"], ccc=round(ccc, 1),
        cash=round(cash), buffer=f["buffer"], daily_out=round(daily_out), daily_rev=round(daily_rev), daily_cogs=round(daily_cogs),
        top5=round(top5, 3), overdue=round(overdue), over60=round(over60),
        sens=sens, curve=curve, validate=VALIDATE[f["id"]],
        released=round(released), buffer_after=round(f["buffer"] + released / daily_out, 1), ccc_after=round(ccc_after, 1),
        actions=act_rows, sustain=dict(months=months, ccc=path)))
    if len(items):
        it = items.copy(); it.insert(0, "firm_id", f["id"]); items_all.append(it)

# CSVs
pd.DataFrame([{k: v for k, v in x.items() if k not in ("sens", "curve", "validate", "actions", "sustain")} for x in firms_out]).to_csv(OUT / "dim_firm.csv", index=False)
pd.concat(items_all).to_csv(OUT / "fact_inventory_cohort.csv", index=False)
pd.concat(ar_all).to_csv(OUT / "fact_ar_by_customer.csv", index=False)
pd.DataFrame(actions_all).to_csv(OUT / "fact_release_plan.csv", index=False)
pd.DataFrame(monthly_all).to_csv(OUT / "fact_ccc_monthly.csv", index=False)
pd.DataFrame([dict(firm_id=x["id"], **s) for x in firms_out for s in x["sens"]]).to_csv(OUT / "fact_persistence_sensitivity.csv", index=False)

(ROOT / "generator" / "build").mkdir(exist_ok=True)
(ROOT / "generator" / "build" / "d5.json").write_text(json.dumps(dict(firms=firms_out, T=T_GRID), separators=(",", ":")))

for x in firms_out:
    s = {d["T"]: d["idle"] for d in x["sens"]}
    print(f"{x['id']} {x['primary']:<11} CCC {x['ccc']:>6} -> {x['ccc_after']:>6}  released ${x['released']/1e3:,.0f}K  "
          f"buffer {x['buffer']} -> {x['buffer_after']}  idle@.7 {s[0.7]/1e3:,.0f}K @.9 {s[0.9]/1e3:,.0f}K @.95 {s[0.95]/1e3:,.0f}K @1 {s[1.0]/1e3:,.0f}K")
print("panel released", sum(x["released"] for x in firms_out))
