"""
r6_04_randomization.py  (round 6, fix 1; `did` conda environment; after r6_02_did_es.py)
Randomization inference for the headline estimates on the FILLED panel (April 2016 window).
Nothing here relies on Newey-West.

RI-A  TIME. Jump(tau, L) = mean gap over the L months from tau minus the mean gap over the L months
      before tau; real split = July 2017 (pre window ends May 2017). Placebo splits: every date whose
      two windows lie entirely before or entirely after June 2017. L = 6 and 12 months.
      p = (placebo jumps with |jump| >= |real| + 1) / (placebos + 1).
RI-B1 UNITS, Andhra Pradesh baseline. 1,000 draws: pick a control state (Karnataka or Maharashtra)
      at random, then 10 of its districts (Telangana has 10); give them Telangana's treatment and
      compare with the 13 Andhra districts using the same estimators. Pseudo-treated districts
      share a state, as Telangana's do, so state-wide shocks are partly reflected.
RI-B2 UNITS, pooled controls (Telangana vs all three states). 1,000 draws: pick a control state
      (AP, KA or MH), 10 of its districts as pseudo-treated, the other two states' districts as
      controls.
      p = (draws with |b_placebo| >= |b_Telangana| + 1) / (draws + 1).
Estimators: state (pseudo-treated total vs control total; DiD of mean gap) and district W (TWFE,
weighted by pre-period mean denominator; implemented by exact within-transformation so 1,000s of
draws are fast; checked against pyfixest for the real estimate).
Outputs: results/ri_results.csv, results/ri_draws.csv, figures/ri_<outcome>.png
"""

import os
import warnings

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import pyfixest as pf

warnings.filterwarnings("ignore")
HERE = os.path.dirname(os.path.abspath(__file__))
DATA, RES, FIG = (os.path.join(HERE, x) for x in ("data", "results", "figures"))
DEFS = {"public_share": ("public_deliveries", "tot"), "private_share": ("private_deliveries", "tot"),
        "public_cs_rate": ("public_cs", "public_deliveries")}
N_DRAWS = 1000
SEED = 20170601


def twfe_w(y, w, unit, time, did):
    """Weighted TWFE coefficient on did with unit and time FE (weights constant within unit)."""
    yv, dv = y.copy(), did.astype(float).copy()
    uc, tc = pd.factorize(unit)[0], pd.factorize(time)[0]
    for _ in range(500):
        for arr in (yv, dv):
            pass
        y_old, d_old = yv.copy(), dv.copy()
        for g in (uc, tc):
            sw = np.bincount(g, weights=w)
            yv -= (np.bincount(g, weights=w * yv) / sw)[g]
            dv -= (np.bincount(g, weights=w * dv) / sw)[g]
        if max(np.max(np.abs(yv - y_old)), np.max(np.abs(dv - d_old))) < 1e-11:
            break
    return np.sum(w * dv * yv) / np.sum(w * dv * dv)


def prep(o):
    a = pd.read_csv(os.path.join(DATA, "panel_filled.csv"), dtype={"month": str})
    a = a[a.month >= "2016-04"].copy()
    n, q = DEFS[o]
    a = a[a[o].notna()].copy()
    a["w"] = a[q].where(a.post == 0).groupby(a.district_key).transform("mean")
    return a


def estimates(d, o, treated_mask):
    n, q = DEFS[o]
    tr = treated_mask.astype(int)
    s = d.assign(tr=tr).groupby(["tr", "month"])[[n, q]].sum()
    v = (100 * s[n] / s[q]).unstack("tr")
    gap = v[1] - v[0]
    post = gap.index >= "2017-07"
    b_state = gap[post].mean() - gap[~post].mean()
    did = (tr.values * d.post.values).astype(float)
    b_dist = twfe_w(d[o].values.astype(float), d.w.values, d.district_key.values, d.month.values, did)
    return b_state, b_dist


def ri_units(o, design, rng):
    a = prep(o)
    if design == "B1":
        base = a[a.state.isin(["Telangana", "Andhra Pradesh"])]
        real = estimates(base, o, base.state == "Telangana")
        pools = ["Karnataka", "Maharashtra"]
    else:
        base = a
        real = estimates(base, o, base.state == "Telangana")
        pools = ["Andhra Pradesh", "Karnataka", "Maharashtra"]
    # check the fast TWFE against pyfixest on the real estimate
    chk = base.assign(did=((base.state == "Telangana") & (base.post == 1)).astype(int))
    b_pf = float(pf.feols(f"{o} ~ did | district_key + month", data=chk, weights="w").coef()["did"])
    if abs(b_pf - real[1]) > 1e-6:
        raise SystemExit(f"fast TWFE disagrees with pyfixest: {o} {design} {b_pf} vs {real[1]}")
    draws = []
    for i in range(N_DRAWS):
        st = pools[rng.integers(len(pools))]
        dists = a[a.state == st].district_key.unique()
        pick = set(rng.choice(dists, size=10, replace=False))
        if design == "B1":
            d = a[(a.state == "Andhra Pradesh") | a.district_key.isin(pick)]
        else:
            d = a[(a.state != "Telangana") & ((a.state != st) | a.district_key.isin(pick))]
        b_s, b_d = estimates(d, o, d.district_key.isin(pick))
        draws.append({"outcome": o, "design": design, "draw": i, "pseudo_state": st, "b_state": b_s, "b_district_W": b_d})
    return real, pd.DataFrame(draws)


def ri_time(o):
    g = pd.read_csv(os.path.join(RES, "r6_gap_series.csv"), dtype={"month": str})
    out = []
    for model in ("state", "district W"):
        s = g[(g.controls == "AP") & (g.outcome == o) & (g.model == model)].set_index("month").gap
        pre_m = [str(p) for p in pd.period_range("2016-04", "2017-05", freq="M")]
        post_m = [str(p) for p in pd.period_range("2017-07", "2020-02", freq="M")]
        for L in (6, 12):
            real = s.reindex(post_m[:L]).mean() - s.reindex(pre_m[-L:]).mean()
            pl = []
            for months in (pre_m, post_m):
                for i in range(L, len(months) - L + 1):
                    pl.append(s.reindex(months[i:i + L]).mean() - s.reindex(months[i - L:i]).mean())
            pl = np.array(pl)
            out.append({"outcome": o, "design": f"RI-A time, L={L}", "model": model, "estimate": real,
                        "n_placebos": len(pl), "as_large": int((np.abs(pl) >= abs(real)).sum()),
                        "p_value": ((np.abs(pl) >= abs(real)).sum() + 1) / (len(pl) + 1),
                        "smallest_possible_p": 1 / (len(pl) + 1)})
    return out


def main():
    rng = np.random.default_rng(SEED)
    rows, alld = [], []
    for o in DEFS:
        rows += ri_time(o)
        for design, lab in (("B1", "RI-B1 units, vs Andhra (pseudo-treated: 10 KA/MH districts)"),
                            ("B2", "RI-B2 units, vs all 3 states (pseudo-treated: 10 districts of one control state)")):
            real, dr = ri_units(o, design, rng)
            alld.append(dr)
            for model, col, rv in (("state", "b_state", real[0]), ("district W", "b_district_W", real[1])):
                x = dr[col].values
                rows.append({"outcome": o, "design": lab, "model": model, "estimate": rv, "n_placebos": len(x),
                             "as_large": int((np.abs(x) >= abs(rv)).sum()),
                             "p_value": ((np.abs(x) >= abs(rv)).sum() + 1) / (len(x) + 1),
                             "smallest_possible_p": 1 / (len(x) + 1),
                             "placebo_sd": float(np.std(x)), "placebo_p95_abs": float(np.quantile(np.abs(x), 0.95))})
            print(f"{o:<15} {design} done")
    res = pd.DataFrame(rows)
    res.to_csv(os.path.join(RES, "ri_results.csv"), index=False)
    draws = pd.concat(alld, ignore_index=True)
    draws.to_csv(os.path.join(RES, "ri_draws.csv"), index=False)
    for o in DEFS:
        fig, axes = plt.subplots(2, 2, figsize=(11, 6.5))
        for i, design in enumerate(("B1", "B2")):
            for j, (model, col) in enumerate((("state", "b_state"), ("district W", "b_district_W"))):
                ax = axes[i, j]
                x = draws[(draws.outcome == o) & (draws.design == design)][col]
                r = res[(res.outcome == o) & res.design.str.startswith(f"RI-{design}") & (res.model == model)].iloc[0]
                ax.hist(x, bins=40, color="#9fb7d9")
                ax.axvline(r.estimate, color="#d1495b", lw=2.2, label=f"Telangana {r.estimate:+.2f} (p = {r.p_value:.3f})")
                ax.set_title(f"{'vs Andhra' if design == 'B1' else 'vs all 3 states'}, {model}", fontsize=9)
                ax.legend(fontsize=8)
        fig.suptitle(f"Randomization inference: {o} (pseudo-treated: 10 districts of one control state, 1,000 draws)",
                     fontsize=10)
        fig.tight_layout()
        fig.savefig(os.path.join(FIG, f"ri_{o}.png"), dpi=140)
        plt.close(fig)
    pd.set_option("display.width", 220)
    print(res[["outcome", "design", "model", "estimate", "n_placebos", "as_large", "p_value"]].round(3).to_string(index=False))


if __name__ == "__main__":
    main()
