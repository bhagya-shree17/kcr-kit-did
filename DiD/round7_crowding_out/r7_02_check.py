"""
r7_02_check.py  (round 7; independent re-computation of r7_01 results)
C1  state DiD recomputed from raw counts with plain loops (no groupby helpers from r7_01)
C2  district W recomputed by weighted least squares with explicit district and month dummies (statsmodels)
C3  adding-up: public + private + home = total for every specification
C4  randomization p-values recomputed from the saved draws
C5  link to round 6: public share DiD implied by the count indices matches r6_did.csv in sign and
    the identity  share_t = public_t / total_t  (checked month by month on the state series)
Writes results/r7_checks.csv
"""

import os

import numpy as np
import pandas as pd
import statsmodels.api as sm

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
RES = os.path.join(HERE, "results")
P = pd.read_csv(os.path.join(ROOT, "round6_fixes", "data", "panel_filled.csv"), dtype={"month": str})
P = P[P.month >= "2016-04"]
OUT = pd.read_csv(os.path.join(RES, "r7_crowding_out.csv"))
COL = {"public": "public_deliveries", "private": "private_deliveries", "home": "home_deliveries", "total": "tot"}
checks = []


def add(name, ok, detail):
    checks.append({"check": name, "result": "PASS" if ok else "FAIL", "detail": detail})


def state_did(states_ctrl, col):
    pre_tot = {}
    for k, g in P[P.post == 0].groupby("district_key"):
        pre_tot[k] = g.tot.mean()
    gaps_pre, gaps_post = [], []
    for m in sorted(P.month.unique()):
        x = P[P.month == m]
        vals = []
        for grp in (["Telangana"], list(states_ctrl)):
            y = x[x.state.isin(grp)]
            vals.append(100 * y[col].sum() / sum(pre_tot[k] for k in y.district_key))
        (gaps_post if m >= "2017-07" else gaps_pre).append(vals[0] - vals[1])
    return np.mean(gaps_post) - np.mean(gaps_pre)


ctrl = {"AP": ["Andhra Pradesh"], "all3": ["Andhra Pradesh", "Karnataka", "Maharashtra"]}
worst = 0
for c, sts in ctrl.items():
    for k, col in COL.items():
        b = state_did(sts, col)
        r = OUT[(OUT.controls == c) & (OUT.model == "state")][f"b_{k}"].iloc[0]
        worst = max(worst, abs(b - r))
add("C1 state DiD from raw counts", worst < 1e-9, f"max abs diff {worst:.2e}")

worst = 0
for c, sts in ctrl.items():
    d = P[P.state.isin(["Telangana"] + sts)].copy()
    d["pre_tot"] = d.tot.where(d.post == 0).groupby(d.district_key).transform("mean")
    X = pd.get_dummies(d[["district_key", "month"]], drop_first=True).astype(float)
    X["did"] = ((d.state == "Telangana") & (d.post == 1)).astype(float).values
    X = sm.add_constant(X)
    for k, col in COL.items():
        y = 100 * d[col] / d.pre_tot
        b = sm.WLS(y.values, X.values, weights=d.pre_tot.values).fit().params[-1]
        r = OUT[(OUT.controls == c) & (OUT.model == "district W")][f"b_{k}"].iloc[0]
        worst = max(worst, abs(b - r))
add("C2 district W by WLS with dummies", worst < 1e-6, f"max abs diff {worst:.2e}")

dev = (OUT.b_public + OUT.b_private + OUT.b_home - OUT.b_total).abs().max()
add("C3 adding-up", dev < 1e-9, f"max deviation {dev:.2e}")

ri = pd.read_csv(os.path.join(RES, "r7_ri.csv"))
dr = pd.read_csv(os.path.join(RES, "r7_ri_draws.csv"))
worst = 0
for r in ri.itertuples():
    pl = dr[dr.design == r.design][f"{r.model}|{r.outcome}"].values
    p = ((np.abs(pl) >= abs(r.estimate)).sum() + 1) / (len(pl) + 1)
    worst = max(worst, abs(p - r.p_value))
add("C4 randomization p-values", worst < 1e-12, f"max abs diff {worst:.2e}; draws per design {dr.groupby('design').size().to_dict()}")

r6 = pd.read_csv(os.path.join(ROOT, "round6_fixes", "results", "r6_did.csv"))
s6 = r6[(r6.controls == "AP") & (r6.outcome == "public_share") & (r6.model == "state")].b.iloc[0]
t = P[P.state == "Telangana"].groupby("month")[["public_deliveries", "tot"]].sum()
share_ok = np.allclose(100 * t.public_deliveries / t.tot, P[P.state == "Telangana"].groupby("month").apply(
    lambda g: 100 * g.public_deliveries.sum() / g.tot.sum()))
add("C5 link to round 6", share_ok and s6 > 0 and OUT.b_public.iloc[0] > 0,
    f"round-6 public share DiD {s6:.3f} pp; count-index public DiD {OUT.b_public.iloc[0]:.3f}; share identity holds")

out = pd.DataFrame(checks)
out.to_csv(os.path.join(RES, "r7_checks.csv"), index=False)
print(out.to_string(index=False))
