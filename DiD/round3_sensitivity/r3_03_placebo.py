"""
r3_03_placebo.py  (round 3; `did` conda environment)
Placebo-date tests, Telangana vs Andhra Pradesh. Read-only use of round-2 panels.

PLACEBO A - fake policy dates inside the pre-period (pre-period data only).
  For every fake start date tau with at least 4 pre-period months on each side, re-run the
  baseline estimator on pre-period data only (April 2016 - May 2017; for the public
  C-section rate also April 2015 - May 2017):
    state A / state B : Gap_t = c + b 1[t >= tau] + u_t, Newey-West SE (t distribution)
    district weighted : TWFE with district and month FE and a fake Treated x 1[t >= tau];
                        SE and t from the state-level two-step series (as in the baseline)
  Nothing happened at tau, so the share of fake dates with |t| > critical value shows how
  far the Newey-West t-statistics can be trusted.

PLACEBO B - how unusual is the June 2017 jump? (no reliance on Newey-West)
  Jump(tau, L) = mean gap over the L calendar months starting at tau minus the mean gap over
  the L calendar months before tau. Real jump: post window starts July 2017, pre window
  ends May 2017 (June 2017 excluded). Placebo jumps: every tau whose two windows lie
  entirely in the pre-period or entirely in the post-period. Empirical p-value = share of
  placebo jumps at least as large in absolute value as the real one. Permutation p-value =
  (number as large + 1) / (placebos + 1); its smallest possible value is 1 / (placebos + 1)
  (0.10 with 9 placebos). L = 6 and 12 months.
  Windows need at least L/2 months with data on each side (state B has gaps).
  Post-period placebo windows can contain real dynamics (e.g. the 2019 fall), so they are a
  conservative yardstick for "how big do swings in the gap get without a policy start".

Outputs (round3_sensitivity/results/): placebo_fake_dates.csv, placebo_jumps.csv,
placebo_jump_summary.csv, placebo_summary.md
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
R2 = os.path.join(DID, "round2_apr2016")
RES = os.path.join(HERE, "results")
spec = importlib.util.spec_from_file_location("r1did", os.path.join(DID, "02_baseline_did.py"))
r1 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(r1)
TG, AP = "Telangana", "Andhra Pradesh"
OUTCOMES = ["public_share", "private_share", "public_share_of_institutional", "public_cs_rate"]
CASES = [("apr2016", o) for o in OUTCOMES] + [("apr2015", "public_cs_rate")]
MIN_SIDE = 4


def months_between(a, b):
    return pd.period_range(a, b, freq="M").strftime("%Y-%m").tolist()


def hac(y, x):
    X = sm.add_constant(np.asarray(x, dtype=float))
    T = len(y)
    fit = sm.OLS(np.asarray(y, dtype=float), X).fit(cov_type="HAC", cov_kwds={"maxlags": r1.nw_lag(T)}, use_t=True)
    return fit.params[1], fit.bse[1], fit.tvalues[1], fit.pvalues[1], T


def state_gap(sp, approach, o):
    s = sp[(sp.approach == approach) & (sp.outcome == o)]
    w = s.pivot(index="month", columns="state", values="value").dropna(subset=[TG, AP])
    return (w[TG] - w[AP]).sort_index()


def two_step(d, o, did_col):
    """TWFE (weighted) coefficient on did_col and the two-step Telangana-minus-Andhra series."""
    wcol = f"w_{o}"
    fit = pf.feols(f"{o} ~ {did_col} | district_key + month", data=d, weights=wcol)
    b = float(fit.coef()[did_col])
    wv = d[wcol].values
    r = d[o].values - b * d[did_col].values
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
    recon = a_d[dk].values + lam[mo].values + b * d[did_col].values
    if not np.allclose(recon, np.asarray(fit.predict()), atol=1e-4):
        raise SystemExit(f"two-step reconstruction failed for {o}")
    z = d[o] - d["district_key"].map(a_d)
    agg = pd.DataFrame({"state": d["state"], "month": d["month"], "z": z, "w": wv}) \
        .groupby(["state", "month"]).apply(lambda g: np.average(g["z"], weights=g["w"])).unstack("state")
    agg = agg.dropna(subset=[TG, AP])
    return b, (agg[TG] - agg[AP]).sort_index()


def district_frame(dp, o):
    d = dp.dropna(subset=[o]).copy()
    return d[d[f"w_{o}"] > 0]


def placebo_a():
    rows = []
    for window, o in CASES:
        sp = pd.read_csv(os.path.join(R2, "data", f"state_panel_{window}.csv"), dtype={"month": str})
        dp = pd.read_csv(os.path.join(R2, "data", f"district_panel_{window}.csv"), dtype={"month": str})
        start = "2016-04" if window == "apr2016" else "2015-04"
        pre_months = months_between(start, "2017-05")
        fakes = pre_months[MIN_SIDE: len(pre_months) - MIN_SIDE + 1]
        real = {}
        for approach in ("A_balanced_districts", "B_complete_months"):
            g = state_gap(sp, approach, o)
            if (g.index < "2017-06").sum() >= 6 and (g.index >= "2017-07").sum() >= 6:
                real[approach] = hac(g.values, (g.index >= "2017-07"))
        dd = district_frame(dp, o)
        b_real, g_real = two_step(dd, o, "did")
        real["district_weighted"] = (b_real,) + hac(g_real.values, (g_real.index >= "2017-07"))[1:]
        for tau in fakes:
            for approach in ("A_balanced_districts", "B_complete_months", "district_weighted"):
                if approach == "district_weighted":
                    d = dd[dd.month < "2017-06"].copy()
                    d["fake_did"] = ((d.treated == 1) & (d.month >= tau)).astype(float)
                    if (d.loc[d.treated == 1, "month"] < tau).sum() == 0:
                        continue
                    b, g = two_step(d, o, "fake_did")
                    post = g.index >= tau
                    if post.sum() < 3 or (~post).sum() < 3:
                        continue
                    _, se, _, _, T = hac(g.values, post)
                    t = b / se
                    p = 2 * stats.t.sf(abs(t), T - 2)
                else:
                    g = state_gap(sp, approach, o)
                    g = g[g.index < "2017-06"]
                    post = g.index >= tau
                    if post.sum() < 3 or (~post).sum() < 3:
                        continue
                    b, se, t, p, T = hac(g.values, post)
                rr = real.get(approach)
                rows.append({"window": window, "outcome": o, "spec": approach, "fake_start": tau,
                             "pre_months_used": int((~post).sum()), "post_months_used": int(post.sum()),
                             "b": b, "se_hac": se, "t_hac": t, "p_hac": p,
                             "real_b": rr[0] if rr else np.nan, "real_t": rr[2] if rr else np.nan})
    return pd.DataFrame(rows)


def jump(series, tau, L):
    idx = pd.Period(tau, freq="M")
    before = [(idx - i).strftime("%Y-%m") for i in range(1, L + 1)]
    after = [(idx + i).strftime("%Y-%m") for i in range(0, L)]
    return before, after


def window_mean(series, months):
    v = series.reindex(months).dropna()
    return v.mean(), len(v)


def placebo_b():
    rows = []
    for window, o in CASES:
        sp = pd.read_csv(os.path.join(R2, "data", f"state_panel_{window}.csv"), dtype={"month": str})
        dp = pd.read_csv(os.path.join(R2, "data", f"district_panel_{window}.csv"), dtype={"month": str})
        start = "2016-04" if window == "apr2016" else "2015-04"
        series = {a: state_gap(sp, a, o) for a in ("A_balanced_districts", "B_complete_months")}
        series["district_weighted"] = two_step(district_frame(dp, o), o, "did")[1]
        pre_months = months_between(start, "2017-05")
        post_months = months_between("2017-07", "2020-02")
        for spec_name, s in series.items():
            for L in (6, 12):
                real_before = pre_months[-L:] if len(pre_months) >= L else None
                real_after = post_months[:L]
                if real_before is None:
                    continue
                mb, nb = window_mean(s, real_before)
                ma, na = window_mean(s, real_after)
                if nb < L / 2 or na < L / 2:
                    continue
                real_jump = ma - mb
                rows.append({"window": window, "outcome": o, "spec": spec_name, "L": L, "kind": "REAL (June 2017)",
                             "split": "2017-07", "jump": real_jump, "months_before": nb, "months_after": na})
                for months in (pre_months, post_months):
                    for i in range(L, len(months) - L + 1):
                        before, after = months[i - L:i], months[i:i + L]
                        mb, nb = window_mean(s, before)
                        ma, na = window_mean(s, after)
                        if nb < L / 2 or na < L / 2:
                            continue
                        rows.append({"window": window, "outcome": o, "spec": spec_name, "L": L,
                                     "kind": "placebo (pre)" if months is pre_months else "placebo (post)",
                                     "split": months[i], "jump": ma - mb, "months_before": nb, "months_after": na})
    jumps = pd.DataFrame(rows)
    summ = []
    for (w, o, s, L), g in jumps.groupby(["window", "outcome", "spec", "L"]):
        real = g[g.kind.str.startswith("REAL")]
        pl = g[~g.kind.str.startswith("REAL")]
        if real.empty or pl.empty:
            continue
        rj = float(real.jump.iloc[0])
        summ.append({"window": w, "outcome": o, "spec": s, "L": L, "real_jump": rj, "n_placebos": len(pl),
                     "n_pre_placebos": int((pl.kind == "placebo (pre)").sum()),
                     "placebos_as_large": int((pl.jump.abs() >= abs(rj)).sum()),
                     "empirical_p": float((pl.jump.abs() >= abs(rj)).mean()),
                     # permutation p-value counting the real jump itself: (as large + 1) / (placebos + 1);
                     # its smallest possible value is 1 / (placebos + 1)
                     "permutation_p": float(((pl.jump.abs() >= abs(rj)).sum() + 1) / (len(pl) + 1)),
                     "smallest_possible_p": float(1 / (len(pl) + 1)),
                     "largest_placebo_abs": float(pl.jump.abs().max()),
                     "placebo_abs_90th_pct": float(pl.jump.abs().quantile(0.9))})
    return jumps, pd.DataFrame(summ)


def main():
    fa = placebo_a()
    fa.to_csv(os.path.join(RES, "placebo_fake_dates.csv"), index=False)
    jumps, summ = placebo_b()
    jumps.to_csv(os.path.join(RES, "placebo_jumps.csv"), index=False)
    summ.to_csv(os.path.join(RES, "placebo_jump_summary.csv"), index=False)

    md = ["# Placebo-date tests (Telangana vs Andhra Pradesh)\n",
          "## A. Fake policy dates inside the pre-period (pre-period data only)\n",
          "| window | outcome | spec | fake dates | significant at 5% (Newey-West) | largest |fake b| (pp) | real b (pp) [t] |",
          "|---|---|---|---|---|---|---|"]
    for (w, o, s), g in fa.groupby(["window", "outcome", "spec"], sort=False):
        sig = int((g.p_hac < 0.05).sum())
        rb = g.real_b.iloc[0]
        rt = g.real_t.iloc[0]
        md.append(f"| {w} | {o} | {s} | {len(g)} | {sig} of {len(g)} | {g.b.abs().max():.2f} | "
                  + ("n.e." if pd.isna(rb) else f"{rb:.2f} [{rt:.2f}]") + " |")
    md += ["\n## B. How unusual is the June 2017 jump? (equal windows before/after; no Newey-West)\n",
           "| window | outcome | spec | L (months) | real jump (pp) | placebo jumps | as large or larger | permutation p (smallest possible) | largest placebo |",
           "|---|---|---|---|---|---|---|---|---|"]
    for _, r in summ.iterrows():
        md.append(f"| {r.window} | {r.outcome} | {r.spec} | {r.L} | {r.real_jump:.2f} | {r.n_placebos} "
                  f"({r.n_pre_placebos} pre) | {r.placebos_as_large} | {r.permutation_p:.3f} ({r.smallest_possible_p:.3f}) | {r.largest_placebo_abs:.2f} |")
    with open(os.path.join(RES, "placebo_summary.md"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(md) + "\n")
    print("\n".join(md))


if __name__ == "__main__":
    main()
