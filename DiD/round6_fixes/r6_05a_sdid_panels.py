"""
r6_05a_sdid_panels.py (round 6) - balanced synthetic-DiD panels from the FILLED panel (fix 2), April 2016
window, in the same format as round 4 (state, unit, month, t, y, treated, post, treat). With the fill,
all 10 Telangana districts and all 78 control districts are complete for every outcome used here.
Two treated versions: 'districts' (each Telangana district a unit) and 'aggregate' (one delivery-
weighted Telangana unit = sum of numerators / sum of denominators). Output: data/sdid/panel_*.csv
"""
import os
import numpy as np
import pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "data", "sdid")
os.makedirs(OUT, exist_ok=True)
DEFS = {"public_share": ("public_deliveries", "tot"), "private_share": ("private_deliveries", "tot"),
        "public_share_of_institutional": ("public_deliveries", "inst"), "public_cs_rate": ("public_cs", "public_deliveries")}
a = pd.read_csv(os.path.join(HERE, "data", "panel_filled.csv"), dtype={"month": str})
a = a[a.month >= "2016-04"].copy()
months = sorted(a.month.unique()); tix = {m: i + 1 for i, m in enumerate(months)}
for o, (n, q) in DEFS.items():
    ok = a.groupby("district_key")[o].apply(lambda s: s.notna().all())
    if not ok.all():
        raise SystemExit(f"{o}: districts with gaps {list(ok[~ok].index)}")
    u = a[["state", "district_key", "month", o]].rename(columns={"district_key": "unit", o: "y"})
    tg = a[a.state == "Telangana"].groupby("month")[[n, q]].sum()
    agg = pd.DataFrame({"state": "Telangana", "unit": "TELANGANA (aggregate)", "month": tg.index, "y": 100 * tg[n] / tg[q]})
    for rep, fr in (("districts", u), ("aggregate", pd.concat([u[u.state != "Telangana"], agg]))):
        p = fr.copy(); p["t"] = p.month.map(tix); p["treated"] = (p.state == "Telangana").astype(int)
        p["post"] = (p.month >= "2017-07").astype(int); p["treat"] = p.treated * p.post
        p.sort_values(["treated", "unit", "t"]).to_csv(os.path.join(OUT, f"panel_apr2016_{o}_{rep}.csv"), index=False)
    print(o, "TG units", u[u.state == "Telangana"].unit.nunique(), "donors", u[u.state != "Telangana"].unit.nunique())
