"""
02_baseline_did.py  (run with the `did` conda environment, after 01_build_panels.py)
Baseline difference-in-differences: Telangana (treated) vs Andhra Pradesh (control),
2015-04 .. 2020-02, June 2017 excluded, post = July 2017 onwards.
All shares and rates are in PERCENTAGE POINTS (0-100), so coefficients are pp.

A. STATE LEVEL (primary estimand: effect on Telangana's delivery distribution)
   Y_st = a_s + l_t + b (Treated_s x Post_t) + e_st,  s in {TG, AP}
   With two states this is numerically identical to the time-series regression
   Gap_t = c + b Post_t + u_t,  Gap_t = Y_TG,t - Y_AP,t
   (verified below with pyfixest). b = (mean post gap) - (mean pre gap).
   Inference: Newey-West (HAC) standard errors on the gap regression, i.e. using the
   time dimension (58 months); lag L = floor(4 (T/100)^(2/9)); small-sample t
   distribution with T-2 df. Lags 6 and 12 are also reported. Clustering by state
   is impossible with two states.
   Two aggregations, no filling of missing data (see 01_build_panels.py):
     A_balanced_districts and B_complete_months.
   Counts are estimated in levels (deliveries per month) and in logs (approx. % change).

B. DISTRICT LEVEL (supplementary)
   Y_dt = a_d + l_t + b (Treated_d x Post_t) + e_dt   (pyfixest, district and month FE)
   Unweighted (average-district effect) and weighted by each district's PRE-period mean
   denominator (approximates the state-level, delivery-weighted effect).
   Treatment is assigned at state level, so districts are NOT independent treatment
   assignments. Inference therefore comes from the state-level time series: remove the
   estimated district fixed effects, average within state-month (with the same weights),
   form the Telangana-minus-Andhra gap and apply the same Newey-West regression
   (two-step aggregation in the spirit of Donald and Lang, 2007).
   District-clustered standard errors are saved ONLY for reference, labelled as not valid
   for state-level treatment assignment.

   The table shows the district regression coefficient b (TWFE); its standard error and
   t come from the two-step series (t = b / SE). The two-step point estimate differs
   slightly because some district-months are missing; both are saved.

DIAGNOSTIC (not the baseline): the same models with the pre-period starting April 2016.
   Reason documented in Step 1 before estimation: Telangana's public deliveries are
   under-reported in 2015-16 (the later new districts are empty that year), which lowers
   Telangana's 2015-16 public share artificially.

Outputs (DiD/results/): baseline_results.csv / .xlsx, baseline_table.md, gap_series.csv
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
DATA = os.path.join(HERE, "data")
RES = os.path.join(HERE, "results")
TG, AP = "Telangana", "Andhra Pradesh"
MIN_MONTHS = 6          # minimum pre and post months with both states present

RATIOS = ["public_share", "private_share", "home_share", "institutional_share",
          "public_share_of_institutional", "public_cs_rate", "private_cs_rate"]
LABELS = {
    "public_share": "Public delivery share (primary)",
    "private_share": "Private delivery share",
    "home_share": "Home delivery share",
    "institutional_share": "Institutional delivery share",
    "public_share_of_institutional": "Public share of institutional deliveries",
    "public_cs_rate": "Public C-section rate",
    "private_cs_rate": "Private C-section rate",
    "count_public_deliveries": "Public deliveries per month",
    "count_private_deliveries": "Private deliveries per month",
    "count_home_deliveries": "Home deliveries per month",
    "count_inst": "Institutional deliveries per month",
    "count_total": "Total deliveries per month",
}
COUNTS = ["count_public_deliveries", "count_private_deliveries", "count_home_deliveries", "count_inst", "count_total"]


def nw_lag(T):
    return int(math.floor(4 * (T / 100) ** (2 / 9)))


def gap_regression(gap, post):
    """OLS of gap on constant + post. Returns dict with b, iid and HAC inference."""
    X = sm.add_constant(post.astype(float).values)
    y = gap.values
    T = len(y)
    out = {"T": T, "pre_months": int((post == 0).sum()), "post_months": int((post == 1).sum())}
    ols = sm.OLS(y, X).fit()
    out.update(b=ols.params[1], se_iid=ols.bse[1], t_iid=ols.tvalues[1], p_iid=ols.pvalues[1])
    L = nw_lag(T)
    for tag, lag in (("hac", L), ("hac6", 6), ("hac12", 12)):
        h = sm.OLS(y, X).fit(cov_type="HAC", cov_kwds={"maxlags": lag}, use_t=True)
        out.update({f"se_{tag}": h.bse[1], f"t_{tag}": h.tvalues[1], f"p_{tag}": h.pvalues[1]})
    out["hac_lag"] = L
    return out


def state_level(sp, sample):
    rows, gaps = [], []
    for approach in sorted(sp.approach.unique()):
        for outcome in RATIOS + COUNTS:
            for scale in (["level", "log"] if outcome in COUNTS else ["pp"]):
                s = sp[(sp.approach == approach) & (sp.outcome == outcome)].copy()
                if scale == "log":
                    s["value"] = np.log(s["value"])
                w = s.pivot(index="month", columns="state", values="value")
                both = w.dropna(subset=[TG, AP]) if TG in w and AP in w else pd.DataFrame()
                rec = {"sample": sample, "level": "state", "approach": approach, "outcome": outcome,
                       "label": LABELS[outcome], "scale": scale}
                if both.empty:
                    rec["note"] = "no months with both states"
                    rows.append(rec)
                    continue
                post = (both.index >= "2017-07").astype(int)
                post = pd.Series(post, index=both.index)
                gap = both[TG] - both[AP]
                pre_tg, pre_ap = both.loc[post == 0, TG].mean(), both.loc[post == 0, AP].mean()
                rec.update(tg_pre_mean=pre_tg, ap_pre_mean=pre_ap,
                           tg_post_mean=both.loc[post == 1, TG].mean(), ap_post_mean=both.loc[post == 1, AP].mean())
                if (post == 0).sum() < MIN_MONTHS or (post == 1).sum() < MIN_MONTHS:
                    rec["note"] = f"not estimated: only {(post == 0).sum()} pre / {(post == 1).sum()} post months with both states"
                    rows.append(rec)
                    continue
                rec.update(gap_regression(gap, post))
                # verify equivalence with the two-way fixed-effects regression
                long = both[[TG, AP]].stack().rename("y").reset_index()
                long["did"] = ((long["state"] == TG) & (long["month"] >= "2017-07")).astype(int)
                fe = pf.feols("y ~ did | state + month", data=long)
                rec["b_twfe_check"] = float(fe.coef()["did"])
                if abs(rec["b_twfe_check"] - rec["b"]) > 1e-8 * max(1, abs(rec["b"])):
                    raise SystemExit(f"TWFE and gap regression differ for {outcome} {approach}")
                rows.append(rec)
                g = gap.rename("gap").reset_index()
                g["approach"], g["outcome"], g["scale"], g["sample"] = approach, outcome, scale, sample
                gaps.append(g)
    return rows, pd.concat(gaps, ignore_index=True)


def district_level(dp, sample):
    rows = []
    for outcome in RATIOS:
        for weighted in (False, True):
            d = dp.dropna(subset=[outcome]).copy()
            wcol = f"w_{outcome}"
            if weighted:
                d = d[d[wcol] > 0]
            kw = {"weights": wcol} if weighted else {}
            fit = pf.feols(f"{outcome} ~ did | district_key + month", data=d, vcov={"CRV1": "district_key"}, **kw)
            b = float(fit.coef()["did"])
            # district and month fixed effects given b, solved exactly by alternating projections
            # (weighted least squares; weights are constant within a district)
            wv = d[wcol].values if weighted else np.ones(len(d))
            r = d[outcome].values - b * d["did"].values
            dk, mo = d["district_key"].values, d["month"].values
            lam = pd.Series(0.0, index=pd.unique(mo))
            for _ in range(10000):
                a_d = pd.Series(r - lam[mo].values).groupby(dk).mean()
                lam_new = (pd.Series((r - a_d[dk].values) * wv).groupby(mo).sum()
                           / pd.Series(wv).groupby(mo).sum())
                done = np.max(np.abs(lam_new.values - lam[lam_new.index].values)) < 1e-12
                lam = lam_new
                if done:
                    break
            else:
                raise SystemExit(f"fixed effects did not converge for {outcome}")
            a_d = pd.Series(r - lam[mo].values).groupby(dk).mean()
            recon = a_d[dk].values + lam[mo].values + b * d["did"].values
            if not np.allclose(recon, np.asarray(fit.predict()), atol=1e-4):     # 0.0001 pp
                raise SystemExit(f"fixed-effect reconstruction disagrees with pyfixest for {outcome}")
            d["z"] = d[outcome] - d["district_key"].map(a_d)
            d["wt"] = d[wcol] if weighted else 1.0
            sm_ = d.groupby(["state", "month"]).apply(lambda g: np.average(g["z"], weights=g["wt"])).unstack("state")
            both = sm_.dropna(subset=[TG, AP])
            post = pd.Series((both.index >= "2017-07").astype(int), index=both.index)
            rec = {"sample": sample, "level": "district", "approach": "weighted" if weighted else "unweighted",
                   "outcome": outcome,
                   "label": LABELS[outcome], "scale": "pp", "b_twfe": b,
                   "se_district_cluster_NOT_VALID": float(fit.se()["did"]),
                   "t_district_cluster_NOT_VALID": float(fit.tstat()["did"]),
                   "n_obs": int(fit._N), "n_districts_tg": d[d.treated == 1].district_key.nunique(),
                   "n_districts_ap": d[d.treated == 0].district_key.nunique()}
            g = gap_regression(both[TG] - both[AP], post)
            g["b_two_step"] = g.pop("b")
            rec.update(g)
            # table convention: b = regression (TWFE) coefficient; t uses the two-step Newey-West SE
            rec["b"] = b
            for tag in ("hac", "hac6", "hac12", "iid"):
                rec[f"t_{tag}"] = b / rec[f"se_{tag}"]
            from scipy import stats as _st
            for tag in ("hac", "hac6", "hac12", "iid"):
                rec[f"p_{tag}"] = 2 * _st.t.sf(abs(rec[f"t_{tag}"]), df=rec["T"] - 2)
            pre = d[d.post_jul == 0]
            rec["tg_pre_mean"] = np.average(pre[pre.treated == 1][outcome], weights=pre[pre.treated == 1]["wt"])
            rec["ap_pre_mean"] = np.average(pre[pre.treated == 0][outcome], weights=pre[pre.treated == 0]["wt"])
            rows.append(rec)
    return rows


def stars(p):
    if p is None or (isinstance(p, float) and np.isnan(p)):
        return ""
    return "***" if p < 0.01 else "**" if p < 0.05 else "*" if p < 0.10 else ""


def main():
    sp = pd.read_csv(os.path.join(DATA, "state_panel.csv"), dtype={"month": str})
    dp = pd.read_csv(os.path.join(DATA, "district_panel.csv"), dtype={"month": str})
    srows, gaps = state_level(sp, "baseline Apr2015")
    drows = district_level(dp, "baseline Apr2015")
    s2, g2 = state_level(sp[sp.month >= "2016-04"], "diagnostic Apr2016")
    d2 = district_level(dp[dp.month >= "2016-04"], "diagnostic Apr2016")
    res = pd.DataFrame(srows + drows + s2 + d2)
    gaps = pd.concat([gaps, g2], ignore_index=True)
    res.to_csv(os.path.join(RES, "baseline_results.csv"), index=False)
    gaps.to_csv(os.path.join(RES, "gap_series.csv"), index=False)
    try:
        res.to_excel(os.path.join(RES, "baseline_results.xlsx"), index=False)
    except Exception as e:  # openpyxl missing would only skip the Excel copy
        print("Excel copy skipped:", e)

    def cell(r):
        if pd.isna(r.get("b")):
            return "n.e."
        return f"{r['b']:.2f}{stars(r['p_hac'])} ({r['se_hac']:.2f}) [t={r['t_hac']:.2f}]"

    md = []
    for sample, title in (("baseline Apr2015", "Baseline DiD: Telangana vs Andhra Pradesh, Apr 2015 - Feb 2020"),
                          ("diagnostic Apr2016", "DIAGNOSTIC (not baseline): pre-period starts Apr 2016")):
        R = res[res["sample"] == sample]
        md += [f"# {title} (June 2017 excluded)\n",
               "Coefficient on Treated x Post in percentage points; (Newey-West SE) [t]; stars from the Newey-West "
               "t-test (* p<0.10, ** p<0.05, *** p<0.01). District columns: regression coefficient, with SE and t "
               "from the state-level two-step series. n.e. = not estimated (fewer than 6 pre or post months with "
               "both states).\n",
               "| Outcome | TG pre mean | State A: same districts every month | State B: complete months only | "
               "District, weighted | District, unweighted |", "|---|---|---|---|---|---|"]
        for o in RATIOS:
            r = {k: R[(R.outcome == o) & (R.level == lv) & (R.approach == ap)].iloc[0]
                 for k, (lv, ap) in {"A": ("state", "A_balanced_districts"), "B": ("state", "B_complete_months"),
                                     "W": ("district", "weighted"), "U": ("district", "unweighted")}.items()}
            md.append(f"| {LABELS[o]} | {r['A']['tg_pre_mean']:.2f} | {cell(r['A'])} | {cell(r['B'])} | "
                      f"{cell(r['W'])} | {cell(r['U'])} |")
        md += ["\n## Delivery counts (state level)\n",
               "| Outcome | Scale | TG pre mean | State A | State B |", "|---|---|---|---|---|"]
        for o in COUNTS:
            for sc in ("level", "log"):
                a = R[(R.outcome == o) & (R.level == "state") & (R.approach == "A_balanced_districts") & (R.scale == sc)].iloc[0]
                b = R[(R.outcome == o) & (R.level == "state") & (R.approach == "B_complete_months") & (R.scale == sc)].iloc[0]
                fmt = (lambda r: cell(r)) if sc == "level" else (lambda r: "n.e." if pd.isna(r.get("b")) else
                                                                 f"{r['b']:.3f}{stars(r['p_hac'])} ({r['se_hac']:.3f}) [t={r['t_hac']:.2f}]")
                pm = a["tg_pre_mean"] if sc == "level" else np.exp(a["tg_pre_mean"])
                md.append(f"| {LABELS[o]} | {sc} | {pm:,.0f} | {fmt(a)} | {fmt(b)} |")
        md.append("")
    with open(os.path.join(RES, "baseline_table.md"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(md) + "\n")
    print("\n".join(md))


if __name__ == "__main__":
    main()
