"""
r6_06_figures.py  (round 6; after r6_02, r6_04, r6_05)
figures/r6_es_<outcome>.png    event study on the filled panel, Telangana vs Andhra Pradesh: quarterly
                               bins and merged Oct 2016 - Mar 2017 bin; state and district W
                               (Newey-West 95% CIs drawn faint: too narrow, see round 3)
figures/r6_gap_<outcome>.png   monthly Telangana-minus-Andhra gap (state), Apr 2016 - Feb 2020, with
                               pre and post means
figures/r6_sdid_paths_public_share.png   Telangana vs synthetic (districts, all donors and Andhra donors)
"""

import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
RES, FIG = os.path.join(HERE, "results"), os.path.join(HERE, "figures")
LAB = {"public_share": "Public delivery share", "private_share": "Private delivery share",
       "public_cs_rate": "Public C-section rate", "public_share_of_institutional": "Public share of institutional"}


def es_plots():
    es = pd.read_csv(os.path.join(RES, "r6_event_study.csv"))
    for o in ("public_share", "private_share", "public_cs_rate"):
        fig, axes = plt.subplots(1, 2, figsize=(13, 4.6), sharey=True)
        for ax, scheme in zip(axes, ("quarterly", "merged")):
            for j, (model, col, mk) in enumerate((("state", "#1f4e9c", "o"), ("district W", "#2a9d8f", "^"))):
                x = es[(es.controls == "AP") & (es.outcome == o) & (es.model == model) & (es.scheme == scheme)].sort_values("k")
                ax.errorbar(x.k + (j - 0.5) * 0.25, x.b, yerr=1.96 * x.se_nw_UNRELIABLE.fillna(0), fmt=mk, color=col,
                            ecolor=col, elinewidth=0.7, capsize=2, alpha=0.95, label=model)
            ax.axhline(0, color="#333", lw=0.8)
            ax.axvline(0.5, color="#555", ls="--", lw=1)
            ax.set_xticks(x.k)
            ax.set_xticklabels([b.replace(" (ref)", "\n(ref)") for b in x.bin], rotation=60, ha="right", fontsize=7)
            ax.set_title(f"{scheme} bins", fontsize=9)
            ax.grid(axis="y", alpha=0.3)
        axes[0].set_ylabel("Telangana - Andhra, rel. to Apr-May 2017 (pp)")
        axes[0].legend(fontsize=8)
        fig.suptitle(f"Event study (filled panel): {LAB[o]}  -  bars: Newey-West 95% CI (too narrow)", fontsize=10)
        fig.tight_layout()
        fig.savefig(os.path.join(FIG, f"r6_es_{o}.png"), dpi=140)
        plt.close(fig)


def gap_plots():
    g = pd.read_csv(os.path.join(RES, "r6_gap_series.csv"), dtype={"month": str})
    for o in ("public_share", "public_cs_rate"):
        fig, ax = plt.subplots(figsize=(11, 4.2))
        for model, col in (("state", "#1f4e9c"), ("district W", "#2a9d8f")):
            x = g[(g.controls == "AP") & (g.outcome == o) & (g.model == model)].copy()
            x["date"] = pd.to_datetime(x.month + "-01")
            if model == "district W":
                x["gap"] = x.gap - x.gap[x.month < "2017-06"].mean() + g[(g.controls == "AP") & (g.outcome == o) & (g.model == "state") & (g.month < "2017-06")].gap.mean()
            ax.plot(x.date, x.gap, marker=".", lw=1.2, color=col,
                    label=model + (" (shifted to state pre-mean)" if model == "district W" else ""))
        s = g[(g.controls == "AP") & (g.outcome == o) & (g.model == "state")]
        for lo, hi in (("2016-04", "2017-05"), ("2017-07", "2020-02")):
            m = s[(s.month >= lo) & (s.month <= hi)].gap.mean()
            ax.hlines(m, pd.Timestamp(lo + "-01"), pd.Timestamp(hi + "-01"), colors="#1f4e9c", lw=2.5, alpha=0.4)
        ax.axvspan(pd.Timestamp("2016-10-01"), pd.Timestamp("2016-12-31"), color="#e9c46a", alpha=0.25,
                   label="Oct-Dec 2016: district reorganisation")
        ax.axvline(pd.Timestamp("2017-06-01"), color="#333", ls="--", lw=1)
        ax.set_ylabel("Telangana minus Andhra (pp)")
        ax.set_title(f"Monthly gap, filled panel: {LAB[o]} (thick lines = pre and post means, state)", fontsize=10)
        ax.legend(fontsize=8)
        ax.grid(alpha=0.3)
        fig.tight_layout()
        fig.savefig(os.path.join(FIG, f"r6_gap_{o}.png"), dpi=140)
        plt.close(fig)


def sdid_paths():
    p = os.path.join(RES, "r6_sdid_paths.csv")
    if not os.path.exists(p):
        return
    paths = pd.read_csv(p, dtype={"month": str})
    res = pd.read_csv(os.path.join(RES, "r6_sdid_results.csv"))
    fig, axes = plt.subplots(1, 2, figsize=(13, 4.4), sharey=True)
    for ax, dn, nm in zip(axes, ("all3", "AP"), ("all 3 control states", "Andhra Pradesh")):
        x = paths[(paths.outcome == "public_share") & (paths.treated_as == "districts") & (paths.donors == dn)].copy()
        x["date"] = pd.to_datetime(x.month + "-01")
        shift = (x.treated - x.synthetic)[x.pre].mean()
        ax.plot(x.date, x.treated, color="#1f4e9c", lw=1.6, label="Telangana (10 districts)")
        ax.plot(x.date, x.synthetic + shift, color="#d1495b", ls="--", lw=1.4, label="synthetic (level-adjusted)")
        ax.axvline(pd.Timestamp("2017-06-01"), color="#333", ls=":", lw=1)
        r = res[(res.outcome == "public_share") & (res.treated_as == "districts") & (res.donors == dn)].iloc[0]
        ax.set_title(f"donors: {nm} | SDID {r.sdid:+.2f} pp, first year {r.sdid_first_year:+.2f}", fontsize=9)
        ax.grid(alpha=0.3)
        ax.legend(fontsize=8)
    axes[0].set_ylabel("public delivery share (%)")
    fig.suptitle("Synthetic DiD on the filled panel: public delivery share", fontsize=10)
    fig.tight_layout()
    fig.savefig(os.path.join(FIG, "r6_sdid_paths_public_share.png"), dpi=140)
    plt.close(fig)


if __name__ == "__main__":
    es_plots()
    gap_plots()
    sdid_paths()
    print("\n".join(sorted(os.listdir(FIG))))
