"""
r6_02_did_es.py  (round 6; `did` conda environment; after r6_01_build_filled.py)
DiD and event study on the FILLED panel (fix 2), Telangana vs Andhra Pradesh (baseline) and vs all
three control states (pooled), pre April 2016 - May 2017, post July 2017 - February 2020, June 2017
excluded. With the fill every district reports every share outcome in every month, so state
approaches A and B coincide ("state" = Telangana total vs control total).

Estimators
  state      : Gap_t = c + b Post_t (+ bin dummies for the event study); b = change in mean gap
  district W : TWFE (pyfixest) with district and month FE, weighted by the pre-period mean
               denominator; district U : unweighted. Two-step series (district FE removed, weighted
               state-month means, treated-minus-control gap) carries the time-series structure.
Newey-West SEs are saved but LABELLED as unreliable (round 3: 30-70% false positives); headline
inference comes from r6_04_randomization.py.

Event-study bins (reference Apr-May 2017):
  quarterly : Apr-Jun 2016, Jul-Sep 2016, Oct-Dec 2016, Jan-Mar 2017 | ref | 11 post quarters
  merged    : Apr-Jun 2016, Jul-Sep 2016, Oct 2016 - Mar 2017 (one bin, fix 4) | ref | 11 post quarters
JSON exports (coefficients + full Newey-West covariance) for HonestDiD in data/es_<spec>.json.
Outputs: results/r6_did.csv, results/r6_event_study.csv, results/r6_gap_series.csv
"""

import json
import math
import os
import warnings

import numpy as np
import pandas as pd
import pyfixest as pf
import statsmodels.api as sm

warnings.filterwarnings("ignore")
HERE = os.path.dirname(os.path.abspath(__file__))
DATA, RES = os.path.join(HERE, "data"), os.path.join(HERE, "results")
TG = "Telangana"
DEFS = {"public_share": ("public_deliveries", "tot"), "private_share": ("private_deliveries", "tot"),
        "home_share": ("home_deliveries", "tot"), "public_share_of_institutional": ("public_deliveries", "inst"),
        "public_cs_rate": ("public_cs", "public_deliveries")}
CONTROLS = {"AP": ("Andhra Pradesh",), "all3": ("Andhra Pradesh", "Karnataka", "Maharashtra")}


def nw_lag(T):
    return int(math.floor(4 * (T / 100) ** (2 / 9)))


def bin_q(m):
    y, mo = int(m[:4]), int(m[5:7])
    if "2017-04" <= m <= "2017-05":
        return 0
    if m < "2017-04":
        return (y * 12 + mo - 1 - 2017 * 12) // 3 - 1
    return (y * 12 + mo - 1 - (2017 * 12 + 6)) // 3 + 1


def bin_merged(m):
    k = bin_q(m)
    return -1 if k in (-2, -1) else (-2 if k == -3 else (-3 if k == -4 else k))


def label(k, scheme):
    names = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()
    if k == 0:
        return "Apr-May 2017 (ref)"
    if k > 0:
        if k == 11:
            return "Jan-Feb 2020"
        s = 2017 * 12 + 6 + 3 * (k - 1)
        return f"{names[s % 12]}-{names[(s + 2) % 12]} {(s + 2) // 12}"
    if scheme == "merged":
        return {-1: "Oct 2016-Mar 2017", -2: "Jul-Sep 2016", -3: "Apr-Jun 2016"}[k]
    s = 2017 * 12 + 3 * (k + 1)
    return f"{names[s % 12]}-{names[(s + 2) % 12]} {(s + 2) // 12}"


def load(start="2016-04"):
    a = pd.read_csv(os.path.join(DATA, "panel_filled.csv"), dtype={"month": str})
    return a[a.month >= start].copy()


def state_gap(d, o):
    n, q = DEFS[o]
    s = d.groupby(["treated", "month"])[[n, q]].sum()
    v = (100 * s[n] / s[q]).unstack("treated")
    return (v[1] - v[0]).sort_index()


def two_step(d, o, weighted, regs):
    """TWFE with district + month FE and regressors `regs` (dict name -> 0/1 column already in d)."""
    n, q = DEFS[o]
    d = d[d[o].notna()].copy()
    d["w"] = d[q].where(d.post == 0).groupby(d.district_key).transform("mean") if weighted else 1.0
    fit = pf.feols(f"{o} ~ " + " + ".join(regs) + " | district_key + month", data=d,
                   **({"weights": "w"} if weighted else {}))
    b = {k: float(fit.coef()[k]) for k in regs}
    r = d[o].values - sum(b[k] * d[k].values for k in regs)
    dk, mo, wv = d.district_key.values, d.month.values, d.w.values
    lam = pd.Series(0.0, index=pd.unique(mo))
    for _ in range(10000):
        al = pd.Series(r - lam[mo].values).groupby(dk).mean()
        new = pd.Series((r - al[dk].values) * wv).groupby(mo).sum() / pd.Series(wv).groupby(mo).sum()
        done = np.max(np.abs(new.values - lam[new.index].values)) < 1e-12
        lam = new
        if done:
            break
    al = pd.Series(r - lam[mo].values).groupby(dk).mean()
    if not np.allclose(al[dk].values + lam[mo].values + (d[o].values - r), np.asarray(fit.predict()), atol=1e-4):
        raise SystemExit(f"two-step reconstruction failed: {o}")
    d["z"] = d[o] - d.district_key.map(al)
    s = d.groupby(["treated", "month"]).apply(lambda g: np.average(g.z, weights=g.w)).unstack("treated")
    return b, (s[1] - s[0]).sort_index()


def ols_nw(y, X):
    T = len(y)
    f = sm.OLS(np.asarray(y, float), X).fit(cov_type="HAC", cov_kwds={"maxlags": nw_lag(T)}, use_t=True)
    return f


def main():
    did_rows, es_rows, gap_rows = [], [], []
    for cname, ctrl in CONTROLS.items():
        a = load()
        a = a[a.state.isin((TG,) + ctrl)].copy()
        a["did"] = a.treated * a.post
        for o in DEFS:
            series = {"state": (None, state_gap(a, o))}
            for wtd, nm in ((True, "district W"), (False, "district U")):
                b, g = two_step(a, o, wtd, {"did": None})
                series[nm] = (b["did"], g)
            for model, (b_twfe, gap) in series.items():
                post = (gap.index >= "2017-07").astype(float)
                f = ols_nw(gap.values, sm.add_constant(post))
                b = f.params[1] if b_twfe is None else b_twfe
                did_rows.append({"controls": cname, "outcome": o, "model": model, "b": b, "b_series": f.params[1],
                                 "se_nw_UNRELIABLE": f.bse[1], "t_nw_UNRELIABLE": b / f.bse[1], "months": len(gap),
                                 "tg_pre_mean": None})
                for m, v in gap.items():
                    gap_rows.append({"controls": cname, "outcome": o, "model": model, "month": m, "gap": v})
            # event study (both bin schemes), state and district W
            for scheme, fn in (("quarterly", bin_q), ("merged", bin_merged)):
                a["k"] = a.month.map(fn)
                ks = sorted(set(a.k) - {0})
                regs = {}
                for k in ks:
                    a[f"D{k + 100}"] = ((a.treated == 1) & (a.k == k)).astype(float)
                    regs[f"D{k + 100}"] = None
                for model in ("state", "district W"):
                    if model == "state":
                        gap = state_gap(a, o)
                        b_twfe = None
                    else:
                        b_twfe, gap = two_step(a, o, True, regs)
                    kk = pd.Series([fn(m) for m in gap.index], index=gap.index)
                    X = pd.DataFrame({f"k{k}": (kk == k).astype(float) for k in ks}, index=gap.index)
                    X.insert(0, "const", 1.0)
                    f = ols_nw(gap.values, X.values)
                    beta, cov = f.params[1:], f.cov_params()[1:, 1:]
                    # identity check: series coefficients = bin mean differences
                    means = gap.groupby(kk).mean()
                    if np.max(np.abs(beta - np.array([means[k] - means[0] for k in ks]))) > 1e-8:
                        raise SystemExit("event-study identity failed")
                    for i, k in enumerate(ks):
                        es_rows.append({"controls": cname, "outcome": o, "model": model, "scheme": scheme, "k": k,
                                        "bin": label(k, scheme), "b": beta[i] if b_twfe is None else b_twfe[f"D{k + 100}"],
                                        "b_series": beta[i], "se_nw_UNRELIABLE": f.bse[i + 1], "months": int((kk == k).sum())})
                    es_rows.append({"controls": cname, "outcome": o, "model": model, "scheme": scheme, "k": 0,
                                    "bin": label(0, scheme), "b": 0.0, "b_series": 0.0, "se_nw_UNRELIABLE": np.nan,
                                    "months": int((kk == 0).sum())})
                    if cname == "AP" and o in ("public_share", "private_share", "public_cs_rate"):
                        pre = [k for k in ks if k < 0]
                        spec = f"{scheme}_{o}_{'state' if model == 'state' else 'districtW'}"
                        cov = (cov + cov.T) / 2
                        if np.min(np.linalg.eigvalsh(cov)) <= 0:
                            raise SystemExit(f"covariance not positive definite: {spec}")
                        json.dump({"spec": spec, "bins": ks, "bin_labels": [label(k, scheme) for k in ks],
                                   "numPrePeriods": len(pre), "numPostPeriods": len(ks) - len(pre),
                                   "betahat": [float(x) for x in beta], "sigma": cov.tolist(), "T": len(gap)},
                                  open(os.path.join(DATA, f"es_{spec}.json"), "w"), indent=1)
    did = pd.DataFrame(did_rows)
    pre = load()
    for i, r in did.iterrows():
        n, q = DEFS[r.outcome]
        x = pre[(pre.state == TG) & (pre.post == 0)]
        did.loc[i, "tg_pre_mean"] = 100 * x[n].sum() / x[q].sum()
    did.to_csv(os.path.join(RES, "r6_did.csv"), index=False)
    pd.DataFrame(es_rows).to_csv(os.path.join(RES, "r6_event_study.csv"), index=False)
    pd.DataFrame(gap_rows).to_csv(os.path.join(RES, "r6_gap_series.csv"), index=False)
    pd.set_option("display.width", 200)
    print(did[["controls", "outcome", "model", "b", "t_nw_UNRELIABLE", "tg_pre_mean"]].round(2).to_string(index=False))


if __name__ == "__main__":
    main()
