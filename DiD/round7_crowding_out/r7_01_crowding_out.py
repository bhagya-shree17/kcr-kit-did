"""
r7_01_crowding_out.py  (round 7; `did` conda environment; reads round-6 filled panel, writes only here)

Question: when KCR Kit raised public deliveries in Telangana, did it pull deliveries away from private
hospitals (crowding out of private provision), from home, or did it add deliveries that were not
recorded before? Shares cannot answer this on their own, because public + private + home shares
always sum to 100. Counts can: the total number of recorded deliveries is free to change.

Outcomes (deliveries in month t as % of the unit's own mean monthly TOTAL deliveries in the
pre-period, April 2016 - May 2017), so Telangana and the comparison are on the same scale:
    public_idx, private_idx, home_idx, total_idx   (public + private + home = total, exactly)
Estimators (same samples, windows and weights as the round-6 headline):
    state      : treated-group index (sum of counts / sum of pre-period totals) minus control-group
                 index, by month; b = mean post gap - mean pre gap (post = Jul 2017 - Feb 2020).
    district W : TWFE with district and month fixed effects, weighted by the pre-period mean total.
Because all four regressions are linear with identical weights, b_public + b_private + b_home =
b_total exactly (checked).

Crowding-out ratio  = -b_private / b_public  (1 = every extra public delivery came out of private)
Home share of gain  = -b_home / b_public
Net new deliveries  =  b_total / b_public    (recorded deliveries that did not exist before)
Year-by-year (state model): separate post means for Jul 2017-Mar 2018, 2018-19, Apr 2019-Feb 2020.

Inference: unit randomization exactly as round 6 (r6_04): 1,000 draws, 10 districts of one control
state as pseudo-treated (B1: vs Andhra; B2: vs the other two states), same seed. Applied to each
count outcome; the ratio itself is not randomized (its placebo denominator is near zero).
Outputs: results/r7_crowding_out.csv, results/r7_by_year.csv, results/r7_ri.csv, results/r7_ri_draws.csv
"""

import os
import warnings

import numpy as np
import pandas as pd
import pyfixest as pf

warnings.filterwarnings("ignore")
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
PANEL = os.path.join(ROOT, "round6_fixes", "data", "panel_filled.csv")
RES = os.path.join(HERE, "results")
os.makedirs(RES, exist_ok=True)
TG = "Telangana"
CONTROLS = {"AP": ("Andhra Pradesh",), "all3": ("Andhra Pradesh", "Karnataka", "Maharashtra")}
COUNTS = {"public_idx": "public_deliveries", "private_idx": "private_deliveries",
          "home_idx": "home_deliveries", "total_idx": "tot"}
N_DRAWS = 1000
SEED = 20170601


def load():
    a = pd.read_csv(PANEL, dtype={"month": str})
    a = a[a.month >= "2016-04"].copy()
    a["pre_tot"] = a.tot.where(a.post == 0).groupby(a.district_key).transform("mean")
    for o, c in COUNTS.items():
        a[o] = 100 * a[c] / a.pre_tot
    a["treated"] = (a.state == TG).astype(int)
    return a


def state_b(d, o, tr):
    c = COUNTS[o]
    s = d.assign(tr=tr.astype(int)).groupby(["tr", "month"])[[c, "pre_tot"]].sum()
    v = (100 * s[c] / s.pre_tot).unstack("tr")
    gap = (v[1] - v[0]).sort_index()
    post = gap.index >= "2017-07"
    return gap[post].mean() - gap[~post].mean(), gap


def twfe_w(y, w, unit, time, did):
    yv, dv = y.astype(float).copy(), did.astype(float).copy()
    uc, tc = pd.factorize(unit)[0], pd.factorize(time)[0]
    for _ in range(1000):
        y_old, d_old = yv.copy(), dv.copy()
        for g in (uc, tc):
            sw = np.bincount(g, weights=w)
            yv -= (np.bincount(g, weights=w * yv) / sw)[g]
            dv -= (np.bincount(g, weights=w * dv) / sw)[g]
        if max(np.max(np.abs(yv - y_old)), np.max(np.abs(dv - d_old))) < 1e-12:
            break
    return np.sum(w * dv * yv) / np.sum(w * dv * dv)


def district_b(d, o, tr):
    did = (tr.values.astype(int) * d.post.values).astype(float)
    return twfe_w(d[o].values, d.pre_tot.values, d.district_key.values, d.month.values, did)


def main():
    a = load()
    tg_pre_monthly = a[(a.state == TG) & (a.post == 0)].groupby("month").tot.sum().mean()
    rows, yrs, ri_rows, draws = [], [], [], []
    for cname, ctrl in CONTROLS.items():
        d = a[a.state.isin((TG,) + ctrl)].copy()
        tr = d.state == TG
        b = {}
        for o in COUNTS:
            bs, gap = state_b(d, o, tr)
            bd = district_b(d, o, tr)
            chk = d.assign(did=(tr & (d.post == 1)).astype(int))
            bpf = float(pf.feols(f"{o} ~ did | district_key + month", data=chk, weights="pre_tot").coef()["did"])
            if abs(bpf - bd) > 1e-6:
                raise SystemExit(f"fast TWFE disagrees with pyfixest: {cname} {o} {bd} vs {bpf}")
            b[("state", o)], b[("district W", o)] = bs, bd
            if cname == "AP":
                for lab, lo, hi in (("Jul 2017 - Mar 2018", "2017-07", "2018-03"), ("2018-19", "2018-04", "2019-03"),
                                    ("Apr 2019 - Feb 2020", "2019-04", "2020-02")):
                    pre = gap[gap.index < "2017-06"].mean()
                    yrs.append({"controls": cname, "outcome": o, "period": lab,
                                "b": gap[(gap.index >= lo) & (gap.index <= hi)].mean() - pre})
        for model in ("state", "district W"):
            bp, bv, bh, bt = (b[(model, o)] for o in COUNTS)
            if abs(bp + bv + bh - bt) > 1e-8:
                raise SystemExit(f"adding-up failed: {cname} {model}")
            rows.append({"controls": cname, "model": model, "b_public": bp, "b_private": bv, "b_home": bh,
                         "b_total": bt, "crowd_out_ratio": -bv / bp, "home_share_of_gain": -bh / bp,
                         "net_new_share_of_gain": bt / bp,
                         "public_per_month": bp / 100 * tg_pre_monthly, "private_per_month": bv / 100 * tg_pre_monthly,
                         "total_per_month": bt / 100 * tg_pre_monthly, "tg_pre_total_per_month": tg_pre_monthly})

    # randomization inference over units (as r6_04)
    rng = np.random.default_rng(SEED)
    for design, pools in (("B1", ["Karnataka", "Maharashtra"]), ("B2", ["Andhra Pradesh", "Karnataka", "Maharashtra"])):
        base = a[a.state.isin([TG, "Andhra Pradesh"])] if design == "B1" else a
        real = {(m, o): (state_b(base, o, base.state == TG)[0] if m == "state" else district_b(base, o, base.state == TG))
                for m in ("state", "district W") for o in COUNTS}
        dr = []
        for i in range(N_DRAWS):
            st = pools[rng.integers(len(pools))]
            pick = set(rng.choice(a[a.state == st].district_key.unique(), size=10, replace=False))
            if design == "B1":
                d = a[(a.state == "Andhra Pradesh") | a.district_key.isin(pick)]
            else:
                d = a[(a.state != TG) & ((a.state != st) | a.district_key.isin(pick))]
            t = d.district_key.isin(pick)
            rec = {"design": design, "draw": i, "pseudo_state": st}
            for o in COUNTS:
                rec[f"state|{o}"] = state_b(d, o, t)[0]
                rec[f"district W|{o}"] = district_b(d, o, t)
            dr.append(rec)
        dr = pd.DataFrame(dr)
        draws.append(dr)
        for (m, o), v in real.items():
            pl = dr[f"{m}|{o}"].values
            k = int((np.abs(pl) >= abs(v)).sum())
            ri_rows.append({"design": design, "controls": "AP" if design == "B1" else "all3", "model": m, "outcome": o,
                            "estimate": v, "as_large": k, "n": N_DRAWS, "p_value": (k + 1) / (N_DRAWS + 1)})

    out = pd.DataFrame(rows)
    out.to_csv(os.path.join(RES, "r7_crowding_out.csv"), index=False)
    pd.DataFrame(yrs).to_csv(os.path.join(RES, "r7_by_year.csv"), index=False)
    ri = pd.DataFrame(ri_rows)
    ri.to_csv(os.path.join(RES, "r7_ri.csv"), index=False)
    pd.concat(draws).to_csv(os.path.join(RES, "r7_ri_draws.csv"), index=False)
    pd.set_option("display.width", 220)
    print(out.round(3).to_string(index=False))
    print(pd.DataFrame(yrs).pivot(index="period", columns="outcome", values="b").round(2))
    print(ri.round(3).to_string(index=False))


if __name__ == "__main__":
    main()
