"""
r3_01_export_es.py  (round 3; `did` conda environment)
Re-estimates the round-2 quarterly event study and exports, for each specification,
the coefficient vector and its FULL Newey-West covariance matrix, which HonestDiD needs.
Nothing in earlier rounds is modified; round-2 functions and panels are read only.

Specifications exported (HonestDiD needs consecutive pre-period bins, so state approach B,
which has no Oct 2016 - Mar 2017 data for share outcomes, cannot be used):
  window apr2016 (baseline): state A and district weighted (two-step series), outcomes
      public_share, private_share, public_share_of_institutional, public_cs_rate
  window apr2015 (longer; main window for the public C-section rate): public_cs_rate,
      state A and district weighted
Coefficients are ordered pre bins (earliest first, reference Apr-May 2017 omitted) then
post bins, exactly as HonestDiD expects. For district models the two-step coefficients
are used together with their own covariance (internally consistent); they are checked
against round 2.

Outputs (round3_sensitivity/data/): es_<spec>.json with betahat, sigma, bins, counts.
"""

import importlib.util
import json
import os
import warnings

import numpy as np
import pandas as pd
import statsmodels.api as sm

warnings.filterwarnings("ignore")
HERE = os.path.dirname(os.path.abspath(__file__))
DID = os.path.dirname(HERE)
R2 = os.path.join(DID, "round2_apr2016")
OUT = os.path.join(HERE, "data")


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


es2 = load("r2es", os.path.join(R2, "r2_03_event_study.py"))
r1 = es2.r1
TG, AP = "Telangana", "Andhra Pradesh"
SPECS = [("apr2016", o) for o in ["public_share", "private_share", "public_share_of_institutional", "public_cs_rate"]] \
    + [("apr2015", "public_cs_rate")]


def fit_full(gap):
    months = list(gap.index)
    k = pd.Series([es2.event_bin(m) for m in months], index=months)
    ks = sorted(set(k) - {0})
    X = pd.DataFrame({f"k{b}": (k == b).astype(float) for b in ks}, index=months)
    X.insert(0, "const", 1.0)
    T = len(gap)
    lag = r1.nw_lag(T)
    fit = sm.OLS(gap.values, X.values).fit(cov_type="HAC", cov_kwds={"maxlags": lag}, use_t=True)
    beta = fit.params[1:]
    sigma = fit.cov_params()[1:, 1:]
    counts = [int((k == b).sum()) for b in ks]
    return ks, beta, sigma, T, X.shape[1], lag, counts


def district_gap(dp, o):
    """Two-step series for the weighted district model, as in round 2."""
    d = dp.dropna(subset=[o]).copy()
    wcol = f"w_{o}"
    d = d[d[wcol] > 0]
    d["k"] = d["month"].map(es2.event_bin)
    ks = sorted(set(d.loc[d.treated == 1, "k"]) - {0})
    for b in ks:
        d[f"D{b + 100}"] = ((d["treated"] == 1) & (d["k"] == b)).astype(float)
    fit = es2.pf.feols(f"{o} ~ " + " + ".join(f"D{b + 100}" for b in ks) + " | district_key + month",
                       data=d, weights=wcol)
    coefs = {b: float(fit.coef()[f"D{b + 100}"]) for b in ks}
    wv = d[wcol].values
    r = d[o].values - sum(coefs[b] * d[f"D{b + 100}"].values for b in ks)
    dk, mo = d["district_key"].values, d["month"].values
    lam = pd.Series(0.0, index=pd.unique(mo))
    for _ in range(10000):
        a_d = pd.Series(r - lam[mo].values).groupby(dk).mean()
        lam_new = pd.Series((r - a_d[dk].values) * wv).groupby(mo).sum() / pd.Series(wv).groupby(mo).sum()
        done = np.max(np.abs(lam_new.values - lam[lam_new.index].values)) < 1e-12
        lam = lam_new
        if done:
            break
    a_d = pd.Series(r - lam[mo].values).groupby(dk).mean()
    d["z"] = d[o] - d["district_key"].map(a_d)
    agg = d.groupby(["state", "month"]).apply(lambda g: np.average(g["z"], weights=g[wcol])).unstack("state")
    agg = agg.dropna(subset=[TG, AP])
    return agg[TG] - agg[AP]


def main():
    r2es = pd.read_csv(os.path.join(R2, "results", "r2_event_study.csv"))
    index = []
    for window, o in SPECS:
        sp = pd.read_csv(os.path.join(R2, "data", f"state_panel_{window}.csv"), dtype={"month": str})
        dp = pd.read_csv(os.path.join(R2, "data", f"district_panel_{window}.csv"), dtype={"month": str})
        for level, name in (("state", "stateA"), ("district", "districtW")):
            if level == "state":
                s = sp[(sp.approach == "A_balanced_districts") & (sp.outcome == o)]
                w = s.pivot(index="month", columns="state", values="value").dropna(subset=[TG, AP])
                gap = w[TG] - w[AP]
                ref = r2es[(r2es.window == window) & (r2es.level == "state") &
                           (r2es.approach == "A_balanced_districts") & (r2es.outcome == o)].set_index("k")["b"]
            else:
                gap = district_gap(dp, o)
                ref = r2es[(r2es.window == window) & (r2es.level == "district") &
                           (r2es.approach == "weighted") & (r2es.outcome == o)].set_index("k")["b_two_step"]
            ks, beta, sigma, T, K, lag, counts = fit_full(gap)
            pre = [b for b in ks if b < 0]
            post = [b for b in ks if b > 0]
            if pre != list(range(min(pre), 0)) or post != list(range(1, max(post) + 1)):
                raise SystemExit(f"non-consecutive bins for {window} {o} {name}: {ks}")
            diff = max(abs(beta[i] - ref[b]) for i, b in enumerate(ks))
            if diff > 1e-8:
                raise SystemExit(f"coefficients differ from round 2 for {window} {o} {name}: {diff}")
            if not np.allclose(sigma, sigma.T) or np.min(np.linalg.eigvalsh(sigma)) <= 0:
                raise SystemExit(f"covariance not symmetric positive definite: {window} {o} {name}")
            spec_id = f"{window}_{o}_{name}"
            payload = {"spec": spec_id, "window": window, "outcome": o, "model": name, "bins": ks,
                       "bin_labels": [es2.bin_label(b) for b in ks], "months_per_bin": counts,
                       "numPrePeriods": len(pre), "numPostPeriods": len(post),
                       "betahat": [float(x) for x in beta], "sigma": [[float(x) for x in row] for row in sigma],
                       "T": T, "K": K, "hac_lag": lag}
            with open(os.path.join(OUT, f"es_{spec_id}.json"), "w") as fh:
                json.dump(payload, fh, indent=1)
            index.append({"spec": spec_id, "pre": len(pre), "post": len(post), "T": T,
                          "max_diff_vs_round2": diff})
            print(f"{spec_id}: {len(pre)} pre + {len(post)} post bins, T={T}, matches round 2 (max diff {diff:.1e})")
    pd.DataFrame(index).to_csv(os.path.join(OUT, "es_index.csv"), index=False)


if __name__ == "__main__":
    main()
