"""
r5_02_figures.py  (round 5; after r5_01_robustness.py)
Forest charts of robustness coefficients (point estimates with Newey-West 95% CIs, which round 3
showed are too narrow) for each main outcome: figures/forest_<outcome>.png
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
       "public_cs_rate": "Public C-section rate"}


def main():
    r = pd.read_csv(os.path.join(RES, "robustness_results.csv"))
    for o in LAB:
        x = r[(r.outcome == o) & r.b.notna()].copy()
        variants = list(dict.fromkeys(x.variant))
        fig, ax = plt.subplots(figsize=(9, 0.32 * len(variants) + 1.8))
        for j, (m, col) in enumerate((("state B", "#1f4e9c"), ("district W", "#2a9d8f"), ("state A", "#d1495b"))):
            y = x[x.model == m].set_index("variant").reindex(variants)
            pos = np.arange(len(variants))[::-1] + (j - 1) * 0.25
            ax.errorbar(y.b, pos, xerr=1.96 * y.se, fmt="o", ms=3.5, color=col, capsize=2, lw=0.9, label=m)
        base = x[(x.variant == "baseline") & (x.model == "state B")].b.iloc[0]
        ax.axvline(base, color="#1f4e9c", ls="--", lw=0.9, alpha=0.6)
        ax.axvline(0, color="#333", lw=0.9)
        ax.set_yticks(np.arange(len(variants))[::-1])
        ax.set_yticklabels([v.replace("leave_one_out_", "without ") for v in variants], fontsize=7)
        ax.set_xlabel("DiD coefficient (pp); bars = Newey-West 95% CI (too narrow, see round 3)", fontsize=8)
        ax.set_title(f"Robustness: {LAB[o]} (Telangana vs control; dashed = baseline state B)", fontsize=10)
        ax.legend(fontsize=8, loc="lower right")
        ax.grid(axis="x", alpha=0.3)
        fig.tight_layout()
        fig.savefig(os.path.join(FIG, f"forest_{o}.png"), dpi=140)
        plt.close(fig)
    print("\n".join(sorted(os.listdir(FIG))))


if __name__ == "__main__":
    main()
