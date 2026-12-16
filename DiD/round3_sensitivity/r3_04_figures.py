"""
r3_04_figures.py  (round 3; after r3_02_honestdid.R and r3_03_placebo.py)
Charts in round3_sensitivity/figures/:
  honest_<spec>.png        robust 95% CIs as the allowed violation of parallel trends grows
                           (relative magnitudes Mbar, smoothness M), three targets
  placebo_jumps_<outcome>.png  distribution of placebo jumps vs the real June 2017 jump
  fake_dates_<outcome>.png     estimates at fake pre-period start dates vs the real estimate
"""

import glob
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
RES, FIG = os.path.join(HERE, "results"), os.path.join(HERE, "figures")
TARGET_LABEL = {"avg_all_post": "Average, all post quarters (Jul 2017 - Feb 2020)",
                "first_year": "First year (Jul 2017 - Jun 2018)", "first_quarter": "First quarter (Jul-Sep 2017)"}
SPEC_LABEL = {"A_balanced_districts": "State A", "B_complete_months": "State B", "district_weighted": "District weighted"}


def honest_plots():
    files = [f for f in glob.glob(os.path.join(RES, "honestdid_results_*.csv"))]
    if not files:
        return
    res = pd.concat([pd.read_csv(f) for f in files], ignore_index=True)
    for spec, g in res.groupby("spec"):
        fig, axes = plt.subplots(2, 3, figsize=(14, 7.5), sharey="col")
        for j, target in enumerate(["first_quarter", "first_year", "avg_all_post"]):
            t = g[g.target == target]
            if t.empty:
                continue
            orig = t[t.method == "Original"].iloc[0]
            for i, (delta, xl) in enumerate((("relative magnitudes", "Mbar (x largest pre-period change)"),
                                             ("smoothness", "M (pp change in slope per quarter)"))):
                ax = axes[i, j]
                x = t[t.Delta == delta].sort_values("M")
                ax.fill_between(x.M, x.lb, x.ub, color="#1f4e9c", alpha=0.25, label="robust 95% CI")
                ax.plot(x.M, x.lb, color="#1f4e9c", lw=1)
                ax.plot(x.M, x.ub, color="#1f4e9c", lw=1)
                ax.errorbar([-0.08], [orig.estimate], yerr=[[orig.estimate - orig.lb], [orig.ub - orig.estimate]],
                            fmt="o", color="#d1495b", capsize=3, label="original CI (parallel trends)")
                ax.axhline(0, color="#333", lw=0.9)
                ax.set_xlabel(xl, fontsize=8)
                if i == 0:
                    ax.set_title(TARGET_LABEL[target], fontsize=9)
                if j == 0:
                    ax.set_ylabel(f"{delta}\neffect (pp)", fontsize=8)
                ax.grid(alpha=0.3)
                if i == 0 and j == 0:
                    ax.legend(fontsize=7)
        fig.suptitle(f"HonestDiD sensitivity: {spec}", fontsize=11)
        fig.tight_layout()
        fig.savefig(os.path.join(FIG, f"honest_{spec}.png"), dpi=140)
        plt.close(fig)


def placebo_plots():
    jumps = pd.read_csv(os.path.join(RES, "placebo_jumps.csv"), dtype={"split": str})
    fake = pd.read_csv(os.path.join(RES, "placebo_fake_dates.csv"), dtype={"fake_start": str})
    for (window, o), g in jumps.groupby(["window", "outcome"]):
        specs = [s for s in ("A_balanced_districts", "district_weighted") if s in set(g.spec)]
        fig, axes = plt.subplots(len(specs), 2, figsize=(12, 3.6 * len(specs)), squeeze=False)
        for i, s in enumerate(specs):
            for j, L in enumerate((6, 12)):
                ax = axes[i, j]
                x = g[(g.spec == s) & (g.L == L)]
                pl, real = x[~x.kind.str.startswith("REAL")], x[x.kind.str.startswith("REAL")]
                if pl.empty or real.empty:
                    ax.set_visible(False)
                    continue
                ax.hist(pl[pl.kind == "placebo (post)"].jump, bins=15, color="#9fb7d9", label="placebo, post-period")
                ax.hist(pl[pl.kind == "placebo (pre)"].jump, bins=15, color="#e9c46a", alpha=0.9,
                        label="placebo, pre-period")
                ax.axvline(real.jump.iloc[0], color="#d1495b", lw=2.2, label=f"June 2017: {real.jump.iloc[0]:.2f} pp")
                ax.set_title(f"{SPEC_LABEL[s]}, windows of {L} months", fontsize=9)
                ax.set_xlabel("change in Telangana-Andhra gap (pp)", fontsize=8)
                ax.legend(fontsize=7)
        fig.suptitle(f"How unusual is the June 2017 jump? {o} ({window})", fontsize=10)
        fig.tight_layout()
        fig.savefig(os.path.join(FIG, f"placebo_jumps_{o}_{window}.png"), dpi=140)
        plt.close(fig)
    for (window, o), g in fake.groupby(["window", "outcome"]):
        fig, ax = plt.subplots(figsize=(10, 4.5))
        dates = sorted(g.fake_start.unique())
        where = {d: i for i, d in enumerate(dates)}
        for j, (s, col) in enumerate((("A_balanced_districts", "#d1495b"), ("district_weighted", "#2a9d8f"),
                                      ("B_complete_months", "#1f4e9c"))):
            x = g[g.spec == s].sort_values("fake_start")
            if x.empty:
                continue
            pos = x.fake_start.map(where).values + (j - 1) * 0.2
            ax.errorbar(pos, x.b, yerr=1.96 * x.se_hac, fmt="o", color=col, capsize=2.5, label=f"{SPEC_LABEL[s]} (fake)")
            if not pd.isna(x.real_b.iloc[0]):
                ax.axhline(x.real_b.iloc[0], color=col, ls="--", lw=1.2, label=f"{SPEC_LABEL[s]}: real estimate")
        ax.set_xticks(np.arange(len(dates)))
        ax.set_xticklabels(dates, rotation=45, fontsize=8)
        ax.set_xlabel("fake policy start month (pre-period data only; error bars = Newey-West 95% CI)", fontsize=8)
        ax.axhline(0, color="#333", lw=0.8)
        ax.set_ylabel("estimate (pp)")
        ax.set_title(f"Fake policy start dates inside the pre-period: {o} ({window})", fontsize=10)
        ax.legend(fontsize=7, ncol=2)
        ax.grid(alpha=0.3)
        fig.tight_layout()
        fig.savefig(os.path.join(FIG, f"fake_dates_{o}_{window}.png"), dpi=140)
        plt.close(fig)


if __name__ == "__main__":
    honest_plots()
    placebo_plots()
    print("\n".join(sorted(os.listdir(FIG))))
