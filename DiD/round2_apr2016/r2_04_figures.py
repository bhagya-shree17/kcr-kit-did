"""
r2_04_figures.py  (round 2; run after r2_02_baseline.py and r2_03_event_study.py)
Charts (PNG) in round2_apr2016/figures/:
  es_<outcome>_<window>.png   quarterly event-study coefficients with 95% CIs
                              (State B, State A, District weighted; ref = Apr-May 2017)
  gap_<outcome>.png           monthly Telangana-minus-Andhra gap, Apr 2015 - Feb 2020
                              (descriptive; marks 2015-16 under-reporting, Oct 2016
                              district reorganisation, June 2017 start, and the pre/post
                              means behind the two DiD windows)
  levels_<outcome>.png        Telangana and Andhra Pradesh state series (approach B)
CIs use the Newey-West SEs from r2_03_event_study.py, which with one treated and one
control state are likely too narrow (see README).
"""

import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
RES, FIG, DATA = (os.path.join(HERE, x) for x in ("results", "figures", "data"))
LABELS = {"public_share": "Public delivery share", "private_share": "Private delivery share",
          "public_share_of_institutional": "Public share of institutional deliveries",
          "public_cs_rate": "Public C-section rate", "home_share": "Home delivery share",
          "institutional_share": "Institutional delivery share", "private_cs_rate": "Private C-section rate"}
SPECS = [("state", "B_complete_months", "State B (complete months)", "#1f4e9c", "o"),
         ("state", "A_balanced_districts", "State A (same districts)", "#d1495b", "s"),
         ("district", "weighted", "District, weighted", "#2a9d8f", "^")]


def es_plot(es, outcome, window):
    sub = es[(es.outcome == outcome) & (es.window == window)]
    if sub.empty:
        return
    fig, ax = plt.subplots(figsize=(11, 5.2))
    ks = sorted(sub.k.unique())
    for j, (lv, ap, name, col, mk) in enumerate(SPECS):
        x = sub[(sub.level == lv) & (sub.approach == ap)].sort_values("k")
        if x.empty:
            continue
        off = (j - 1) * 0.22
        err = np.vstack([x.b - x.ci_lo, x.ci_hi - x.b])
        ax.errorbar(x.k + off, x.b, yerr=np.nan_to_num(err), fmt=mk, color=col, ms=5, capsize=2.5, lw=1.1,
                    label=name)
    ax.axhline(0, color="#555", lw=0.8)
    ax.axvline(0.5, color="#555", ls="--", lw=1)
    ax.text(0.55, ax.get_ylim()[1], " KCR Kit (Jun 2017, excluded)", va="top", fontsize=8, color="#444")
    labels = dict(zip(sub.k, sub.bin))
    ax.set_xticks(ks)
    ax.set_xticklabels([labels[k] for k in ks], rotation=60, ha="right", fontsize=8)
    ax.set_ylabel("Telangana - Andhra, relative to Apr-May 2017 (pp)")
    win = "pre Apr 2016 - May 2017 (baseline)" if window == "apr2016" else "pre Apr 2015 - May 2017"
    ax.set_title(f"Event study: {LABELS[outcome]} - {win}", fontsize=11)
    ax.legend(fontsize=8, loc="best")
    ax.grid(axis="y", alpha=0.3)
    fig.tight_layout()
    fig.savefig(os.path.join(FIG, f"es_{outcome}_{window}.png"), dpi=150)
    plt.close(fig)


def gap_plot(gaps, outcome):
    g = gaps[(gaps["sample"] == "apr2015") & (gaps.outcome == outcome) & (gaps.scale == "pp")]
    if g.empty:
        return
    fig, ax = plt.subplots(figsize=(11, 5))
    for ap, name, col in (("B_complete_months", "State B (complete months)", "#1f4e9c"),
                          ("A_balanced_districts", "State A (same districts)", "#d1495b")):
        x = g[g.approach == ap].copy()
        x["date"] = pd.to_datetime(x.month + "-01")
        full = pd.DataFrame({"date": pd.date_range("2015-04-01", "2020-02-01", freq="MS")})
        x = full.merge(x, on="date", how="left")
        ax.plot(x.date, x.gap, marker=".", lw=1.2, color=col, label=name)
        for lo, hi, ls in (("2015-04", "2017-05", ":"), ("2016-04", "2017-05", "-"), ("2017-07", "2020-02", "-")):
            m = x[(x.month >= lo) & (x.month <= hi)].gap.mean()
            ax.hlines(m, pd.Timestamp(lo + "-01"), pd.Timestamp(hi + "-01"), colors=col, linestyles=ls, lw=2.2,
                      alpha=0.55)
    ax.axvspan(pd.Timestamp("2015-04-01"), pd.Timestamp("2016-03-31"), color="#f4a261", alpha=0.18,
               label="2015-16: Telangana public deliveries under-reported")
    ax.axvspan(pd.Timestamp("2016-10-01"), pd.Timestamp("2016-12-31"), color="#e9c46a", alpha=0.25,
               label="Oct-Dec 2016: district reorganisation")
    ax.axvline(pd.Timestamp("2017-06-01"), color="#333", ls="--", lw=1)
    ax.text(pd.Timestamp("2017-06-15"), ax.get_ylim()[1], " June 2017", va="top", fontsize=8)
    ax.set_ylabel("Telangana minus Andhra Pradesh (pp)")
    ax.set_title(f"Monthly gap: {LABELS[outcome]} (dotted = Apr 2015 pre-mean, solid = Apr 2016 pre-mean and "
                 "post-mean)", fontsize=10)
    ax.legend(fontsize=8, loc="best")
    ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(os.path.join(FIG, f"gap_{outcome}.png"), dpi=150)
    plt.close(fig)


def levels_plot(sp, outcome):
    s = sp[(sp.approach == "B_complete_months") & (sp.outcome == outcome)].copy()
    if s.empty:
        return
    fig, ax = plt.subplots(figsize=(11, 4.6))
    full = pd.DataFrame({"date": pd.date_range("2015-04-01", "2020-02-01", freq="MS")})
    for st, col in (("Telangana", "#1f4e9c"), ("Andhra Pradesh", "#e76f51")):
        x = s[s.state == st].copy()
        x["date"] = pd.to_datetime(x.month + "-01")
        x = full.merge(x, on="date", how="left")
        ax.plot(x.date, x.value, marker=".", lw=1.2, color=col, label=st)
    ax.axvspan(pd.Timestamp("2015-04-01"), pd.Timestamp("2016-03-31"), color="#f4a261", alpha=0.18)
    ax.axvline(pd.Timestamp("2017-06-01"), color="#333", ls="--", lw=1)
    ax.set_ylabel("percent")
    ax.set_title(f"{LABELS[outcome]}: state series (approach B; gaps = months not complete)", fontsize=10)
    ax.legend(fontsize=8)
    ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(os.path.join(FIG, f"levels_{outcome}.png"), dpi=150)
    plt.close(fig)


def main():
    es = pd.read_csv(os.path.join(RES, "r2_event_study.csv"))
    gaps = pd.read_csv(os.path.join(RES, "r2_gap_series.csv"), dtype={"month": str})
    sp = pd.read_csv(os.path.join(DATA, "state_panel_apr2015.csv"), dtype={"month": str})
    for o in ["public_share", "private_share", "public_share_of_institutional", "public_cs_rate"]:
        for w in ("apr2016", "apr2015"):
            es_plot(es, o, w)
        gap_plot(gaps, o)
        levels_plot(sp, o)
    print("\n".join(sorted(os.listdir(FIG))))


if __name__ == "__main__":
    main()
