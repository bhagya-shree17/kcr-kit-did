"""
r5_01_robustness.py  (round 5; `did` conda environment)
Robustness checks for the baseline DiD (Telangana vs Andhra Pradesh, pre April 2016 - May 2017,
post July 2017 - February 2020, June 2017 excluded). Reads ../../analysis/analysis_panel_2014_20.csv;
nothing in earlier rounds is modified.

Estimators (same as rounds 1-2, re-implemented with the treatment start as a parameter):
  state A  : same districts every month (per outcome, districts reporting all inputs in all months)
  state B  : all districts, complete months only
             -> Gap_t = TG_t - Control_t (control = pooled control districts); Gap_t = c + b Post_t + u_t,
                Newey-West SE, lag floor(4 (T/100)^(2/9)), t distribution with T-2 df
  district W : TWFE with district and month FE, weighted by the pre-period mean denominator; SE and t
               from the state-level two-step series (district FE removed, weighted state-month means,
               Telangana-minus-control gap, same Newey-West regression)
Reminder from round 3: Newey-West t-statistics in this design are too optimistic (30-70% of fake
pre-period dates came out significant), so the checks are read mainly through the size and sign
of the coefficients, compared with the baseline.

Variants:
  baseline                         must reproduce round 2 exactly (checked)
  R1  june_in_post                 June 2017 included, post from June 2017
  R2a start_jan2017                treatment from January 2017 (anticipation check; June 2017 excluded)
  R2b drop_octdec2016              October-December 2016 (district reorganisation) excluded
  R3  controls_KA / controls_MH / controls_all3
  R4a drop_filled_home             district-months with filled home deliveries set to missing
  R4b fill_private_gaps            short private-data gaps filled with the same district's mean in the
                                   same financial year on the same side of June 2017 (>= 3 reported months)
  R4c drop_hyderabad
  R4d leave_one_out_<district>     each Telangana district dropped in turn (district W and state A)
  R6  post_to_mar2019              post-period ends March 2019
  R7  window_apr2015               pre-period from April 2015 (contains the 2015-16 under-reporting)
Alternative outcome definitions (baseline sample):
  public_cs_per_100_deliveries     public C-sections per 100 total deliveries
  log_public_to_private            100 x ln(public / private deliveries) (approx. % change in the ratio)

Outputs (round5_robustness/results/): robustness_results.csv / .xlsx, robustness_table.md
"""

import math
import os
import warnings

import numpy as np
import pandas as pd
import pyfixest as pf
import statsmodels.api as sm

warnings.filterwarnings("ignore")
HERE = os.path.dirname(os.path.abspath(__file__))
DID = os.path.dirname(HERE)
ROOT = os.path.dirname(DID)
RES = os.path.join(HERE, "results")
TG = "Telangana"
INPUTS = ["public_deliveries", "private_deliveries", "home_deliveries", "public_cs", "private_cs"]


def comp(df, v):
    if v == "inst":
        return df["public_deliveries"] + df["private_deliveries"]
    if v == "total":
        return df["public_deliveries"] + df["private_deliveries"] + df["home_deliveries"]
    return df[v]


NEEDS = {"inst": ["public_deliveries", "private_deliveries"],
         "total": ["public_deliveries", "private_deliveries", "home_deliveries"]}
OUTCOMES = {  # name: (numerator, denominator, transform)
    "public_share": ("public_deliveries", "total", "ratio"),
    "private_share": ("private_deliveries", "total", "ratio"),
    "public_share_of_institutional": ("public_deliveries", "inst", "ratio"),
    "public_cs_rate": ("public_cs", "public_deliveries", "ratio"),
    "public_cs_per_100_deliveries": ("public_cs", "total", "ratio"),
    "log_public_to_private": ("public_deliveries", "private_deliveries", "log"),
}
MAIN = ["public_share", "private_share", "public_cs_rate"]


def inputs_of(o):
    num, den, _ = OUTCOMES[o]
    return sorted(set(NEEDS.get(num, [num]) + NEEDS.get(den, [den])))


def value(num, den, kind):
    if kind == "log":
        num, den = np.asarray(num, dtype=float), np.asarray(den, dtype=float)
        with np.errstate(divide="ignore", invalid="ignore"):
            return np.where((num > 0) & (den > 0), 100 * np.log(np.maximum(num, 1e-12) / np.maximum(den, 1e-12)), np.nan)
    return np.where(den > 0, 100 * num / den, np.nan)


def nw(y, post):
    X = sm.add_constant(np.asarray(post, dtype=float))
    T = len(y)
    lag = int(math.floor(4 * (T / 100) ** (2 / 9)))
    f = sm.OLS(np.asarray(y, dtype=float), X).fit(cov_type="HAC", cov_kwds={"maxlags": lag}, use_t=True)
    return f.params[1], f.bse[1], f.tvalues[1], f.pvalues[1], T


def build(controls=("Andhra Pradesh",), start="2016-04", end="2020-02", drop_months=("2017-06",),
          exclude=(), drop_filled_home=False, fill_private=False):
    raw = pd.read_csv(os.path.join(ROOT, "analysis", "analysis_panel_2014_20.csv"), dtype={"month": str, "fy": str})
    d = raw[raw.state.isin((TG,) + tuple(controls)) & (raw.month >= start) & (raw.month <= end)
            & ~raw.month.isin(drop_months) & ~raw.district_key.isin(exclude)].copy()
    if drop_filled_home:
        d.loc[d.home_deliveries_imputed == 1, "home_deliveries"] = np.nan
    if fill_private:
        d["side"] = np.where(d.month < "2017-06", "pre", "post")
        for v in ("private_deliveries", "private_cs"):
            g = d.groupby(["district_key", "fy", "side"])[v]
            mean, cnt = g.transform("mean"), g.transform("count")
            fill = d[v].isna() & (cnt >= 3)
            d.loc[fill, v] = mean[fill].round()
            d[f"{v}_filled"] = fill.astype(int)
    d["treated"] = (d.state == TG).astype(int)
    return d.reset_index(drop=True)


def estimate(d, o, post_start="2017-07", pre_end="2017-05"):
    num, den, kind = OUTCOMES[o]
    d = d.copy()
    n, q = comp(d, num), comp(d, den)
    d["y"] = value(n, q, kind)
    d.loc[n.isna() | q.isna(), "y"] = np.nan
    d["post"] = (d.month >= post_start).astype(int)
    d["did"] = d.treated * d.post
    d["w"] = q.where(d.month <= pre_end).groupby(d.district_key).transform("mean")
    out = []
    inp = inputs_of(o)
    complete = d[inp].notna().all(axis=1) & d["y"].notna()
    for name, use in (("state A", d[complete.groupby(d.district_key).transform("all")]),
                      ("state B", d[complete.groupby([d.state.eq(TG), d.month]).transform("all")])):
        rows = []
        for (tr, m), g in use.groupby(["treated", "month"]):
            rows.append({"treated": tr, "month": m, "v": float(value(comp(g, num).sum(), comp(g, den).sum(), kind))})
        p = pd.DataFrame(rows).pivot(index="month", columns="treated", values="v").dropna()
        if p.shape[1] < 2:
            continue
        post = (p.index >= post_start)
        if post.sum() < 6 or (~post).sum() < 6:
            out.append({"model": name, "note": f"not estimated ({(~post).sum()} pre / {post.sum()} post months)"})
            continue
        b, se, t, pv, T = nw((p[1] - p[0]).values, post)
        out.append({"model": name, "b": b, "se": se, "t": t, "p": pv, "months": T,
                    "tg_units": use[use.treated == 1].district_key.nunique(),
                    "control_units": use[use.treated == 0].district_key.nunique()})
    dd = d[d.y.notna() & (d.w > 0)].copy()
    fit = pf.feols("y ~ did | district_key + month", data=dd, weights="w")
    b = float(fit.coef()["did"])
    wv, r = dd.w.values, dd.y.values - b * dd.did.values
    dk, mo = dd.district_key.values, dd.month.values
    lam = pd.Series(0.0, index=pd.unique(mo))
    for _ in range(10000):
        a = pd.Series(r - lam[mo].values).groupby(dk).mean()
        new = pd.Series((r - a[dk].values) * wv).groupby(mo).sum() / pd.Series(wv).groupby(mo).sum()
        done = np.max(np.abs(new.values - lam[new.index].values)) < 1e-12
        lam = new
        if done:
            break
    a = pd.Series(r - lam[mo].values).groupby(dk).mean()
    dd["z"] = dd.y - dd.district_key.map(a)
    s = dd.groupby(["treated", "month"]).apply(lambda g: np.average(g.z, weights=g.w)).unstack("treated").dropna()
    post = s.index >= post_start
    _, se, _, _, T = nw((s[1] - s[0]).values, post)
    from scipy import stats
    t = b / se
    out.append({"model": "district W", "b": b, "se": se, "t": t, "p": 2 * stats.t.sf(abs(t), T - 2), "months": T,
                "tg_units": dd[dd.treated == 1].district_key.nunique(),
                "control_units": dd[dd.treated == 0].district_key.nunique()})
    return out


def run(variant, group, outcomes, build_kw=None, est_kw=None, note=""):
    d = build(**(build_kw or {}))
    rows = []
    for o in outcomes:
        for r in estimate(d, o, **(est_kw or {})):
            rows.append({"group": group, "variant": variant, "outcome": o, "note": note, **r})
    print(f"{variant:<32} done")
    return rows


def main():
    rows = []
    rows += run("baseline", "0 baseline", MAIN + ["public_share_of_institutional"])
    rows += run("june_in_post", "R1 June 2017 in post", MAIN, {"drop_months": ()}, {"post_start": "2017-06"})
    rows += run("start_jan2017", "R2 alternative dates", MAIN, {}, {"post_start": "2017-01", "pre_end": "2016-12"},
                "treatment from January 2017; June 2017 still excluded")
    rows += run("drop_octdec2016", "R2 alternative dates", MAIN,
                {"drop_months": ("2017-06", "2016-10", "2016-11", "2016-12")})
    for c, lab in ((("Karnataka",), "controls_KA"), (("Maharashtra",), "controls_MH"),
                   (("Andhra Pradesh", "Karnataka", "Maharashtra"), "controls_all3")):
        rows += run(lab, "R3 control group", MAIN, {"controls": c})
    rows += run("drop_filled_home", "R4 missing data / districts", MAIN, {"drop_filled_home": True})
    rows += run("fill_private_gaps", "R4 missing data / districts", MAIN, {"fill_private": True})
    rows += run("drop_hyderabad", "R4 missing data / districts", MAIN, {"exclude": ("HYDERABAD",)})
    raw = pd.read_csv(os.path.join(ROOT, "analysis", "analysis_panel_2014_20.csv"), dtype={"month": str})
    for k in sorted(raw[raw.state == TG].district_key.unique()):
        rows += run(f"leave_one_out_{k}", "R4 leave one Telangana district out", ["public_share", "public_cs_rate"],
                    {"exclude": (k,)})
    rows += run("post_to_mar2019", "R6 shorter post-period", MAIN, {"end": "2019-03"})
    rows += run("window_apr2015", "R7 longer pre-period", MAIN, {"start": "2015-04"})
    rows += run("alt_outcomes", "R5 outcome definitions", ["public_cs_per_100_deliveries", "log_public_to_private"])
    res = pd.DataFrame(rows)

    base = res[res.variant == "baseline"].set_index(["outcome", "model"]).b
    expected = {("public_share", "state A"): 3.831563, ("public_share", "state B"): 5.403725,
                ("public_share", "district W"): 6.54}
    for k, v in expected.items():
        tol = 1e-5 if k[1] != "district W" else 0.005
        if abs(base[k] - v) > tol:
            raise SystemExit(f"baseline does not reproduce round 2 for {k}: {base[k]} vs {v}")
    res["baseline_b"] = [base.get((o, m), np.nan) for o, m in zip(res.outcome, res.model)]
    res["diff_from_baseline"] = res.b - res.baseline_b
    res.to_csv(os.path.join(RES, "robustness_results.csv"), index=False)
    res.to_excel(os.path.join(RES, "robustness_results.xlsx"), index=False)

    md = ["# Robustness checks: Telangana vs Andhra Pradesh (baseline: pre Apr 2016 - May 2017, post Jul 2017 - Feb 2020)\n",
          "Coefficient in percentage points, with [Newey-West t]. Baseline reproduces round 2 exactly. "
          "Round 3 showed these t-statistics are too optimistic; compare coefficients with the baseline row.\n"]
    for o in MAIN:
        md += [f"## {o}\n", "| Check | Variant | State B | District weighted | State A |", "|---|---|---|---|---|"]
        for (grp, var), g in res[(res.outcome == o) & ~res.variant.str.startswith("leave_one_out")].groupby(
                ["group", "variant"], sort=False):
            cells = []
            for m in ("state B", "district W", "state A"):
                x = g[g.model == m]
                cells.append("n.e." if x.empty or pd.isna(x.b.iloc[0]) else f"{x.b.iloc[0]:.2f} [{x.t.iloc[0]:.2f}]")
            md.append(f"| {grp} | {var} | " + " | ".join(cells) + " |")
        loo = res[(res.outcome == o) & res.variant.str.startswith("leave_one_out")]
        if len(loo):
            for m in ("district W", "state A"):
                x = loo[loo.model == m]
                lo, hi = x.loc[x.b.idxmin()], x.loc[x.b.idxmax()]
                md.append(f"| R4 leave one Telangana district out | {m}: range over 10 districts | "
                          f"{x.b.min():.2f} (without {lo.variant.replace('leave_one_out_', '')}) to "
                          f"{x.b.max():.2f} (without {hi.variant.replace('leave_one_out_', '')}) | | |")
        md.append("")
    md += ["## Alternative outcome definitions (baseline sample)\n", "| Outcome | State B | District weighted | State A |",
           "|---|---|---|---|"]
    for o in ("public_share_of_institutional", "public_cs_per_100_deliveries", "log_public_to_private"):
        g = res[(res.outcome == o)]
        cells = []
        for m in ("state B", "district W", "state A"):
            x = g[g.model == m]
            cells.append("n.e." if x.empty or pd.isna(x.b.iloc[0]) else f"{x.b.iloc[0]:.2f} [{x.t.iloc[0]:.2f}]")
        md.append(f"| {o} | " + " | ".join(cells) + " |")
    with open(os.path.join(RES, "robustness_table.md"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(md) + "\n")
    print("\n".join(md))


if __name__ == "__main__":
    main()
