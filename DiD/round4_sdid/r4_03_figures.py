"""
r4_03_figures.py  (round 4; after r4_02_sdid.R)
Charts in round4_sdid/figures/:
  sdid_paths_<window>_<outcome>.png  Telangana (treated average) vs its synthetic comparison
                                     (unit-weighted donors), all donors and Andhra-only donors,
                                     for both treated representations. SDID allows a constant
                                     level difference, so the synthetic line is shifted by the
                                     pre-period mean gap to make the pre-period fit visible.
  sdid_effects_<window>_<outcome>.png  month-by-month SDID effect curve (post-period) for each
                                       donor pool (treated = districts)
"""

import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
RES, FIG = os.path.join(HERE, "results"), os.path.join(HERE, "figures")
LAB = {"public_share": "Public delivery share", "private_share": "Private delivery share",
       "home_share": "Home delivery share", "public_share_of_institutional": "Public share of institutional",
       "public_cs_rate": "Public C-section rate", "private_cs_rate": "Private C-section rate"}
DON = {"all3": "all 3 control states", "AP": "Andhra Pradesh", "KA": "Karnataka", "MH": "Maharashtra"}


def main():
    paths = pd.read_csv(os.path.join(RES, "sdid_paths.csv"), dtype={"month": str})
    curves = pd.read_csv(os.path.join(RES, "sdid_effect_curves.csv"), dtype={"month": str})
    res = pd.read_csv(os.path.join(RES, "sdid_results.csv"))
    for (w, o), g in paths.groupby(["window", "outcome"]):
        fig, axes = plt.subplots(2, 2, figsize=(13, 7.5), sharex=True)
        for i, rep in enumerate(("districts", "aggregate")):
            for j, dn in enumerate(("all3", "AP")):
                ax = axes[i, j]
                x = g[(g.treated_as == rep) & (g.donors == dn)].copy()
                if x.empty:
                    ax.set_visible(False)
                    continue
                x["date"] = pd.to_datetime(x.month + "-01")
                shift = (x.treated - x.synthetic)[x.pre].mean()
                ax.plot(x.date, x.treated, color="#1f4e9c", lw=1.6, label="Telangana")
                ax.plot(x.date, x.synthetic + shift, color="#d1495b", lw=1.4, ls="--",
                        label="synthetic (level-adjusted)")
                ax.axvline(pd.Timestamp("2017-06-01"), color="#333", ls=":", lw=1)
                r = res[(res.window == w) & (res.outcome == o) & (res.treated_as == rep) & (res.donors == dn)].iloc[0]
                ax.set_title(f"{rep}, donors: {DON[dn]} | SDID {r.sdid:.2f} pp (placebo SE {r.se_placebo:.2f}); "
                             f"pre-fit RMSE {r.pre_fit_rmse:.2f}", fontsize=8.5)
                ax.grid(alpha=0.3)
                ax.legend(fontsize=7)
        fig.suptitle(f"Synthetic DiD: {LAB[o]} ({'pre Apr 2016' if w == 'apr2016' else 'pre Apr 2015'})", fontsize=11)
        fig.tight_layout()
        fig.savefig(os.path.join(FIG, f"sdid_paths_{w}_{o}.png"), dpi=140)
        plt.close(fig)
    for (w, o), g in curves[curves.treated_as == "districts"].groupby(["window", "outcome"]):
        fig, ax = plt.subplots(figsize=(11, 4.5))
        for dn, col in (("all3", "#1f4e9c"), ("AP", "#d1495b"), ("KA", "#2a9d8f"), ("MH", "#e9c46a")):
            x = g[g.donors == dn]
            if x.empty:
                continue
            ax.plot(pd.to_datetime(x.month + "-01"), x.effect, marker=".", lw=1.2, color=col, label=f"donors: {DON[dn]}")
        ax.axhline(0, color="#333", lw=0.8)
        ax.set_ylabel("effect (pp)")
        ax.set_title(f"SDID effect by month: {LAB[o]} (treated = Telangana districts)", fontsize=10)
        ax.grid(alpha=0.3)
        ax.legend(fontsize=8)
        fig.tight_layout()
        fig.savefig(os.path.join(FIG, f"sdid_effects_{w}_{o}.png"), dpi=140)
        plt.close(fig)
    print("\n".join(sorted(os.listdir(FIG))))


if __name__ == "__main__":
    main()
