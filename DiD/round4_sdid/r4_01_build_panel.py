"""
r4_01_build_panel.py  (round 4; `did` conda environment)
Balanced district-month panels for synthetic DiD. Reads ../../analysis/analysis_panel_2014_20.csv
(Telangana as its 10 original districts; Andhra Pradesh, Karnataka, Maharashtra districts as in
final/). Nothing in earlier rounds is modified.

Windows (June 2017 always excluded; post = July 2017 .. February 2020):
  apr2016  baseline, pre April 2016 - May 2017 (14 months)
  apr2015  longer pre-period, used only for outcomes unaffected by the 2015-16 Telangana
           public under-reporting (public and private C-section rates)
Outcomes (percentage points), same definitions as rounds 1-3:
  public_share, private_share, home_share, public_share_of_institutional, public_cs_rate,
  private_cs_rate
Balanced panel rule (synthetic DiD needs one): for each outcome and window, a district is
kept only if the outcome is available in EVERY month of the window. No values are filled.
Two treated representations:
  districts : each complete Telangana district is a treated unit (SDID averages them equally
              = the unweighted district estimand)
  aggregate : one treated unit "TELANGANA (aggregate)" = sum of the complete Telangana
              districts' numerators over the sum of their denominators (delivery-weighted,
              close to the state-level estimand)

Outputs (round4_sdid/data/): panel_<window>_<outcome>.csv (unit, state, month, t, y, treated,
post, treat), coverage.csv
"""

import importlib.util
import os

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
DID = os.path.dirname(HERE)
ROOT = os.path.dirname(DID)
OUT = os.path.join(HERE, "data")
spec = importlib.util.spec_from_file_location("r1build", os.path.join(DID, "01_build_panels.py"))
r1 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(r1)

WINDOWS = {"apr2016": "2016-04", "apr2015": "2015-04"}
OUTCOMES = {"apr2016": ["public_share", "private_share", "home_share", "public_share_of_institutional",
                        "public_cs_rate", "private_cs_rate"],
            "apr2015": ["public_cs_rate", "private_cs_rate"]}
END, TRANSITION, POST = "2020-02", "2017-06", "2017-07"
TG = "Telangana"


def main():
    raw = pd.read_csv(os.path.join(ROOT, "analysis", "analysis_panel_2014_20.csv"), dtype={"month": str})
    cov = []
    for w, start in WINDOWS.items():
        df = raw[(raw.month >= start) & (raw.month <= END) & (raw.month != TRANSITION)].copy()
        months = sorted(df.month.unique())
        tindex = {m: i + 1 for i, m in enumerate(months)}
        for o in OUTCOMES[w]:
            num, den = r1.RATIOS[o]
            n, q = r1.compute(df, num), r1.compute(df, den)
            df["_num"], df["_den"] = n, q
            df["_y"] = np.where((q > 0) & n.notna() & q.notna(), 100 * n / q, np.nan)
            ok = df.groupby("district_key")["_y"].apply(lambda s: s.notna().all())
            keep = df[df.district_key.map(ok)].copy()
            unit = keep[["state", "district_key", "month", "_y", "_num", "_den"]].rename(
                columns={"district_key": "unit", "_y": "y"})
            tg = unit[unit.state == TG]
            agg = tg.groupby("month")[["_num", "_den"]].sum()
            agg_rows = pd.DataFrame({"state": TG, "unit": "TELANGANA (aggregate)", "month": agg.index,
                                     "y": 100 * agg._num / agg._den})
            for rep, frame in (("districts", unit), ("aggregate", pd.concat([unit[unit.state != TG], agg_rows]))):
                p = frame[["state", "unit", "month", "y"]].copy()
                p["t"] = p.month.map(tindex)
                p["treated"] = (p.state == TG).astype(int)
                p["post"] = (p.month >= POST).astype(int)
                p["treat"] = p.treated * p.post
                if p.groupby("unit").month.nunique().min() != len(months) or p.y.isna().any():
                    raise SystemExit(f"panel not balanced: {w} {o} {rep}")
                p.sort_values(["treated", "unit", "t"]).to_csv(os.path.join(OUT, f"panel_{w}_{o}_{rep}.csv"),
                                                              index=False)
            for st in ("Telangana", "Andhra Pradesh", "Karnataka", "Maharashtra"):
                allu = df[df.state == st].district_key.nunique()
                kept = unit[unit.state == st].unit.nunique()
                dropped = sorted(set(df[df.state == st].district_key) - set(unit[unit.state == st].unit))
                cov.append({"window": w, "outcome": o, "state": st, "districts": allu, "kept": kept,
                            "dropped": "; ".join(dropped), "pre_months": sum(m < TRANSITION for m in months),
                            "post_months": sum(m >= POST for m in months)})
    cov = pd.DataFrame(cov)
    cov.to_csv(os.path.join(OUT, "coverage.csv"), index=False)
    print(cov.to_string(index=False))


if __name__ == "__main__":
    main()
