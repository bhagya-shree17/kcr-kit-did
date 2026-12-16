"""
r2_03_event_study.py  (round 2; run after r2_01_build_panels.py, with the `did` conda environment)
Event study (quarterly bins), Telangana vs Andhra Pradesh. All outcomes in percentage points.

Bins (k = event time; June 2017 excluded):
  pre   k=-8..-5  Apr-Jun 2015 .. Jan-Mar 2016   (apr2015 window only)
        k=-4..-1  Apr-Jun 2016, Jul-Sep 2016, Oct-Dec 2016, Jan-Mar 2017
  ref   k=0       Apr-May 2017  (last pre-policy period; coefficient fixed at 0)
  post  k=1..11   Jul-Sep 2017 .. Jan-Feb 2020 (calendar quarters)

STATE LEVEL: Y_st = a_s + l_t + sum_{k!=0} b_k (Treated_s x 1[bin_t = k]) + e_st.
  With two states this equals the gap regression Gap_t = c + sum_{k!=0} b_k 1[bin_t = k] + u_t,
  so b_k = mean gap in bin k - mean gap in the reference bin. Newey-West SEs (lag
  floor(4 (T/100)^(2/9))), t distribution with T-K df. Equality with the TWFE regression
  is checked for every estimate.
DISTRICT LEVEL: Y_dt = a_d + l_t + sum_{k!=0} b_k (Treated_d x 1[bin_t = k]) + e_dt (pyfixest),
  unweighted and weighted by the window's pre-period mean denominator. As in the baseline,
  inference comes from the state-level two-step series (district FE removed, weighted
  state-month means, Telangana-minus-Andhra gap, same Newey-West bin regression).
  Reported b_k = TWFE coefficient; SE, t and CI from the two-step series.
JOINT PRE-TREND TEST: F test (Newey-West covariance) that all pre-period b_k = 0.
  Not rejecting is NOT evidence that trends are parallel; it is reported with the size of
  the pre-period coefficients.
A monthly event study is not estimated: with two states and one observation per month the
monthly regression is saturated (no residual variation, no standard errors). The monthly
gap series is plotted descriptively instead (r2_04_figures.py).
CHECK: the baseline DiD coefficient must equal the observation-weighted mean of the post
bin coefficients minus that of the pre bins (reference = 0); verified exactly on the
state series and on the two-step district series.

Outputs (round2_apr2016/results/): r2_event_study.csv / .xlsx, r2_pretrend_tests.csv,
r2_event_study_table.md
"""

import importlib.util
import os
import warnings

import numpy as np
import pandas as pd
import pyfixest as pf
import statsmodels.api as sm
from scipy import stats

warnings.filterwarnings("ignore")
HERE = os.path.dirname(os.path.abspath(__file__))
DID = os.path.dirname(HERE)
DATA, RES = os.path.join(HERE, "data"), os.path.join(HERE, "results")
spec = importlib.util.spec_from_file_location("r1did", os.path.join(DID, "02_baseline_did.py"))
r1 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(r1)

TG, AP = "Telangana", "Andhra Pradesh"
OUTCOMES = r1.RATIOS
CHART_OUTCOMES = ["public_share", "private_share", "public_share_of_institutional", "public_cs_rate"]
REF = 0


def event_bin(m):
    y, mo = int(m[:4]), int(m[5:7])
    if "2017-04" <= m <= "2017-05":
        return 0
    if m < "2017-04":                       # pre quarters counted back from Jan-Mar 2017 (= -1)
        fq = (y * 12 + mo - 1 - (2017 * 12 + 0)) // 3     # Jan-Mar 2017 -> 0
        return fq - 1
    q = (y * 12 + mo - 1 - (2017 * 12 + 6)) // 3          # Jul-Sep 2017 -> 0
    return q + 1


def bin_label(k):
    if k == 0:
        return "Apr-May 2017 (ref)"
    if k < 0:
        start = 2017 * 12 + 0 + 3 * (k + 1)               # month index of bin start (Jan 2017 = k -1)
    else:
        start = 2017 * 12 + 6 + 3 * (k - 1)
    y0, m0 = divmod(start, 12)
    y1, m1 = divmod(start + 2, 12)
    names = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()
    if k == 11:
        return "Jan-Feb 2020"
    return f"{names[m0]}-{names[m1]} {y1}"


def es_regression(gap, months):
    """Gap regression on bin dummies (ref omitted). Returns per-bin table + joint pre test."""
    k = pd.Series([event_bin(m) for m in months], index=months)
    if (k == REF).sum() == 0:
        return None, None
    ks = sorted(set(k) - {REF})
    X = pd.DataFrame({f"k{b}": (k == b).astype(float) for b in ks}, index=months)
    X.insert(0, "const", 1.0)
    T, K = len(gap), X.shape[1]
    lag = r1.nw_lag(T)
    fit = sm.OLS(gap.values, X.values).fit(cov_type="HAC", cov_kwds={"maxlags": lag}, use_t=True)
    crit = stats.t.ppf(0.975, T - K)
    rows = []
    for i, b in enumerate(ks, start=1):
        rows.append({"k": b, "bin": bin_label(b), "months": int((k == b).sum()), "b": fit.params[i],
                     "se": fit.bse[i], "t": fit.tvalues[i], "p": fit.pvalues[i],
                     "ci_lo": fit.params[i] - crit * fit.bse[i], "ci_hi": fit.params[i] + crit * fit.bse[i]})
    rows.append({"k": REF, "bin": bin_label(REF), "months": int((k == REF).sum()), "b": 0.0, "se": np.nan,
                 "t": np.nan, "p": np.nan, "ci_lo": np.nan, "ci_hi": np.nan})
    tab = pd.DataFrame(rows).sort_values("k").reset_index(drop=True)
    pre_idx = [i for i, b in enumerate(ks, start=1) if b < 0]
    pre = {"T": T, "K": K, "hac_lag": lag, "pre_bins": len(pre_idx)}
    if pre_idx:
        R = np.zeros((len(pre_idx), K))
        for j, i in enumerate(pre_idx):
            R[j, i] = 1
        ft = fit.f_test(R)
        pre.update(F=float(np.squeeze(ft.fvalue)), p_F=float(ft.pvalue), df_num=len(pre_idx), df_den=T - K,
                   max_abs_pre_b=float(np.max(np.abs(fit.params[pre_idx]))),
                   mean_pre_b=float(np.mean(fit.params[pre_idx])))
    # identity: DiD = weighted mean post b - weighted mean pre b (ref = 0)
    post = (k >= 1).astype(float)
    did = sm.OLS(gap.values, sm.add_constant(post.values)).fit().params[1]
    bmap = dict(zip(tab.k, tab.b))
    n = k.value_counts()
    implied = (sum(n[b] * bmap[b] for b in n.index if b >= 1) / n[n.index >= 1].sum()
               - sum(n[b] * bmap[b] for b in n.index if b <= 0) / n[n.index <= 0].sum())
    if abs(implied - did) > 1e-8 * max(1, abs(did)):
        raise SystemExit("event-study / DiD identity failed")
    pre["did_from_same_series"] = did
    return tab, pre


def state_es(sp, window):
    out, tests = [], []
    for approach in ("A_balanced_districts", "B_complete_months"):
        for o in OUTCOMES:
            s = sp[(sp.approach == approach) & (sp.outcome == o)]
            w = s.pivot(index="month", columns="state", values="value").dropna(subset=[TG, AP])
            meta = {"window": window, "level": "state", "approach": approach, "outcome": o}
            if w.empty or (pd.Series([event_bin(m) for m in w.index]) == REF).sum() == 0 \
                    or (w.index < "2017-06").sum() < 6 or (w.index >= "2017-07").sum() < 6:
                tests.append({**meta, "note": "not estimated: reference bin empty or fewer than 6 pre/post months"})
                continue
            gap = w[TG] - w[AP]
            tab, pre = es_regression(gap, list(w.index))
            # TWFE check with explicit Treated x bin dummies
            long = w[[TG, AP]].stack().rename("y").reset_index()
            long["k"] = long["month"].map(event_bin)
            ks = sorted(set(long["k"]) - {REF})
            for b in ks:
                long[f"D{b + 100}"] = ((long["state"] == TG) & (long["k"] == b)).astype(float)
            fe = pf.feols("y ~ " + " + ".join(f"D{b + 100}" for b in ks) + " | state + month", data=long)
            for b in ks:
                tb = float(tab.loc[tab.k == b, "b"].iloc[0])
                if abs(float(fe.coef()[f"D{b + 100}"]) - tb) > 1e-7 * max(1, abs(tb)):
                    raise SystemExit(f"state ES TWFE mismatch {o} {approach} k={b}")
            tab = tab.assign(**meta, estimate="state gap = TWFE")
            out.append(tab)
            tests.append({**meta, **pre})
    return out, tests


def district_es(dp, window):
    out, tests = [], []
    for o in OUTCOMES:
        for weighted in (True, False):
            d = dp.dropna(subset=[o]).copy()
            wcol = f"w_{o}"
            if weighted:
                d = d[d[wcol] > 0]
            d["k"] = d["month"].map(event_bin)
            ks = sorted(set(d.loc[d.treated == 1, "k"]) - {REF})
            if (d.loc[d.treated == 1, "k"] == REF).sum() == 0:
                continue
            names = []
            for b in ks:
                nm = f"D{b + 100}"
                d[nm] = ((d["treated"] == 1) & (d["k"] == b)).astype(float)
                names.append(nm)
            kw = {"weights": wcol} if weighted else {}
            fit = pf.feols(f"{o} ~ " + " + ".join(names) + " | district_key + month", data=d, **kw)
            coefs = {b: float(fit.coef()[f"D{b + 100}"]) for b in ks}
            # exact fixed effects given the coefficients (alternating projections)
            wv = d[wcol].values if weighted else np.ones(len(d))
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
            else:
                raise SystemExit("fixed effects did not converge")
            a_d = pd.Series(r - lam[mo].values).groupby(dk).mean()
            recon = a_d[dk].values + lam[mo].values + (d[o].values - r)
            if not np.allclose(recon, np.asarray(fit.predict()), atol=1e-4):
                raise SystemExit(f"district ES reconstruction failed {o}")
            d["z"] = d[o] - d["district_key"].map(a_d)
            d["wt"] = wv
            agg = d.groupby(["state", "month"]).apply(lambda g: np.average(g["z"], weights=g["wt"])).unstack("state")
            agg = agg.dropna(subset=[TG, AP])
            tab, pre = es_regression(agg[TG] - agg[AP], list(agg.index))
            tab = tab.rename(columns={"b": "b_two_step"})
            tab["b"] = tab["k"].map(lambda b: 0.0 if b == REF else coefs.get(b, np.nan))
            tab["t"] = tab["b"] / tab["se"]
            tab["p"] = 2 * stats.t.sf(np.abs(tab["t"]), pre["T"] - pre["K"])
            crit = stats.t.ppf(0.975, pre["T"] - pre["K"])
            tab["ci_lo"], tab["ci_hi"] = tab["b"] - crit * tab["se"], tab["b"] + crit * tab["se"]
            meta = {"window": window, "level": "district", "approach": "weighted" if weighted else "unweighted",
                    "outcome": o}
            out.append(tab.assign(**meta, estimate="TWFE b; SE from two-step series"))
            tests.append({**meta, **pre})
    return out, tests


def main():
    es, tests = [], []
    for window in ("apr2016", "apr2015"):
        sp = pd.read_csv(os.path.join(DATA, f"state_panel_{window}.csv"), dtype={"month": str})
        dp = pd.read_csv(os.path.join(DATA, f"district_panel_{window}.csv"), dtype={"month": str})
        a, b = state_es(sp, window)
        c, e = district_es(dp, window)
        es += a + c
        tests += b + e
    es = pd.concat(es, ignore_index=True)
    cols = ["window", "level", "approach", "outcome", "k", "bin", "months", "b", "se", "t", "p", "ci_lo", "ci_hi",
            "b_two_step", "estimate"]
    es = es[[c for c in cols if c in es.columns]]
    tests = pd.DataFrame(tests)
    es.to_csv(os.path.join(RES, "r2_event_study.csv"), index=False)
    es.to_excel(os.path.join(RES, "r2_event_study.xlsx"), index=False)
    tests.to_csv(os.path.join(RES, "r2_pretrend_tests.csv"), index=False)

    md = ["# Round-2 event study: Telangana vs Andhra Pradesh (quarterly bins)\n",
          "Coefficient = Telangana-minus-Andhra difference relative to Apr-May 2017 (pp), with [t] from Newey-West "
          "SEs. District columns: TWFE coefficient, t from the state-level two-step series. Blank = no data in that "
          "bin for that approach.\n"]
    for window, title in (("apr2016", "BASELINE window (pre Apr 2016 - May 2017)"),
                          ("apr2015", "Longer window (pre Apr 2015 - May 2017): shows the 2015-16 artifact")):
        md.append(f"## {title}\n")
        specs = [("state", "B_complete_months", "State B"), ("state", "A_balanced_districts", "State A"),
                 ("district", "weighted", "District weighted")]
        for o in CHART_OUTCOMES:
            md.append(f"### {r1.LABELS[o]}\n")
            md.append("| Bin | " + " | ".join(s[2] for s in specs) + " |")
            md.append("|---|" + "---|" * len(specs))
            sub = es[(es.window == window) & (es.outcome == o)]
            for k in sorted(sub.k.unique()):
                cells = []
                for lv, ap, _ in specs:
                    x = sub[(sub.level == lv) & (sub.approach == ap) & (sub.k == k)]
                    if x.empty:
                        cells.append("")
                    elif k == REF:
                        cells.append("0 (ref)")
                    else:
                        r = x.iloc[0]
                        cells.append(f"{r['b']:.2f}{r1.stars(r['p'])} [{r['t']:.2f}]")
                md.append(f"| {bin_label(k)} | " + " | ".join(cells) + " |")
            md.append("\nJoint pre-trend test (all pre-period coefficients = 0):\n")
            for lv, ap, nm in specs:
                t = tests[(tests.window == window) & (tests.outcome == o) & (tests.level == lv) & (tests.approach == ap)]
                if t.empty or pd.isna(t.iloc[0].get("F")):
                    md.append(f"- {nm}: not estimated")
                else:
                    t = t.iloc[0]
                    md.append(f"- {nm}: F({int(t.df_num)}, {int(t.df_den)}) = {t.F:.2f}, p = {t.p_F:.3f}; "
                              f"largest |pre coefficient| = {t.max_abs_pre_b:.2f} pp; {int(t.pre_bins)} pre bins")
            md.append("")
    with open(os.path.join(RES, "r2_event_study_table.md"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(md))
    print("\n".join(md))


if __name__ == "__main__":
    main()
