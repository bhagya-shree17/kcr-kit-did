"""
r6_01_build_filled.py  (round 6, fix 2; `did` conda environment)
Builds the round-6 district-month panel from analysis/analysis_panel_2014_20.csv (all four states;
Telangana as its 10 original districts). Nothing in earlier rounds is modified.

FILL RULE (fix 2, private deliveries only): a missing private_deliveries value is replaced by the
same district's mean of REPORTED private deliveries in the same financial year and on the same side
of June 2017 (pre: up to May 2017; post: from July 2017), provided at least 3 months were reported
in that group; rounded half up. It never uses data from the other side of the policy date. Filled
cells are flagged (private_deliveries_filled = 1) and listed in data/private_fills.csv. Private
C-sections are NOT filled (that outcome moves to the appendix, fix 12).

Window: April 2015 - February 2020 kept in the file (June 2017 and March 2020 excluded); the
baseline uses April 2016 onwards. Outcomes in percentage points:
  public_share, private_share, home_share, public_share_of_institutional, public_cs_rate,
  private_cs_rate (unfilled), plus counts.
Outputs (round6_fixes/data/): panel_filled.csv, private_fills.csv, fill_summary.md
"""

import os
from decimal import ROUND_HALF_UP, Decimal

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
OUT = os.path.join(HERE, "data")


def main():
    a = pd.read_csv(os.path.join(ROOT, "analysis", "analysis_panel_2014_20.csv"), dtype={"month": str, "fy": str})
    a = a[(a.month >= "2015-04") & (a.month <= "2020-02") & (a.month != "2017-06")].copy()
    a["side"] = np.where(a.month < "2017-06", "pre", "post")
    rep = a[a.private_deliveries.notna()].groupby(["district_key", "fy", "side"]).private_deliveries.agg(["sum", "count"])
    a["private_deliveries_filled"] = 0
    fills = []
    for i in a.index[a.private_deliveries.isna()]:
        r = a.loc[i]
        if all(r[c] is np.nan or pd.isna(r[c]) for c in ("public_deliveries", "home_deliveries")):
            continue                      # row with no data at all: not filled
        key = (r.district_key, r.fy, r.side)
        if key in rep.index and rep.loc[key, "count"] >= 3:
            s, n = rep.loc[key, "sum"], rep.loc[key, "count"]
            v = int((Decimal(str(s)) / Decimal(int(n))).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
            a.loc[i, "private_deliveries"] = v
            a.loc[i, "private_deliveries_filled"] = 1
            fills.append({"state": r.state, "district": r.district, "fy": r.fy, "month": r.month, "side": r.side,
                          "filled_value": v, "mean_of": int(n), "exact_mean": s / n})
    a["tot"] = a.public_deliveries + a.private_deliveries + a.home_deliveries
    a["inst"] = a.public_deliveries + a.private_deliveries
    defs = {"public_share": ("public_deliveries", "tot"), "private_share": ("private_deliveries", "tot"),
            "home_share": ("home_deliveries", "tot"), "public_share_of_institutional": ("public_deliveries", "inst"),
            "public_cs_rate": ("public_cs", "public_deliveries"), "private_cs_rate": ("private_cs", "private_deliveries")}
    for o, (n, d) in defs.items():
        a[o] = np.where(a[d] > 0, 100 * a[n] / a[d], np.nan)
        a.loc[a[n].isna() | a[d].isna(), o] = np.nan
    a["treated"] = (a.state == "Telangana").astype(int)
    a["post"] = (a.month >= "2017-07").astype(int)
    a.to_csv(os.path.join(OUT, "panel_filled.csv"), index=False)
    f = pd.DataFrame(fills)
    f.to_csv(os.path.join(OUT, "private_fills.csv"), index=False)
    base = a[a.month >= "2016-04"]
    lines = ["# Round-6 fill summary (private deliveries)\n",
             f"Cells filled, April 2015 - Feb 2020: {len(f)}; of which in the April 2016 baseline window: "
             f"{int((f.month >= '2016-04').sum()) if len(f) else 0}\n",
             "| state | district | fy | side | months filled | filled value | months averaged |", "|---|---|---|---|---|---|---|"]
    for (st, dist, fy, side), g in f.groupby(["state", "district", "fy", "side"]):
        lines.append(f"| {st} | {dist} | {fy} | {side} | {len(g)} | {g.filled_value.iloc[0]} | {g.mean_of.iloc[0]} |")
    miss = base.groupby("state")[["public_share", "private_share", "public_cs_rate", "private_cs_rate"]].apply(lambda x: x.isna().sum())
    lines += ["\nRemaining missing district-months in the April 2016 window:\n", miss.to_markdown()]
    with open(os.path.join(OUT, "fill_summary.md"), "w") as fh:
        fh.write("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
