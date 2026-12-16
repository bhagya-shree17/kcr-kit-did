"""
r3_05_summary.py  (round 3; after r3_02_honestdid.R for all specs and r3_03_placebo.py)
Combines the HonestDiD outputs and writes the summary tables.

Breakdown values (on the grid 0, 0.1, ..., 2 plus 0.25 and 0.75):
  relative magnitudes: smallest Mbar at which the robust 95% CI includes 0
     (the C-LF intervals are nested up to the 0.08 pp search-grid step, checked below);
  smoothness: reported twice, because FLCIs for different M are centred on different
     estimators and need not be nested: 'first' = smallest M whose CI includes 0;
     'stable' = smallest M from which every larger M's CI includes 0.
Solver warnings ("Solution may be inaccurate") on smoothness rows were tested by
rescaling estimates x10 and x100 (variances x100, x10^4): warnings fell from 28 to 3 and
every interval was unchanged, so they do not affect results.

Outputs (round3_sensitivity/results/): honestdid_results_ALL.csv, honestdid_breakdown_ALL.csv,
honestdid_summary.md
"""

import glob
import os

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
RES = os.path.join(HERE, "results")
GRID_STEP = 80 / 999
OUT_LABEL = {"public_share": "Public delivery share", "private_share": "Private delivery share",
             "public_share_of_institutional": "Public share of institutional",
             "public_cs_rate": "Public C-section rate"}
TARGETS = [("first_quarter", "Jul-Sep 2017"), ("first_year", "Jul 2017 - Jun 2018"),
           ("avg_all_post", "Jul 2017 - Feb 2020")]


def main():
    files = [f for f in glob.glob(os.path.join(RES, "honestdid_results_*.csv")) if not f.endswith("_ALL.csv")]
    res = pd.concat([pd.read_csv(f) for f in files], ignore_index=True)
    res["warnings"] = res["warnings"].fillna("")
    res.to_csv(os.path.join(RES, "honestdid_results_ALL.csv"), index=False)
    rows = []
    for (spec, target), g in res.groupby(["spec", "target"]):
        orig = g[g.method == "Original"].iloc[0]
        rec = {"spec": spec, "target": target, "estimate": orig.estimate,
               "original_lb": orig.lb, "original_ub": orig.ub}
        for delta, key in (("relative magnitudes", "rm"), ("smoothness", "sd")):
            x = g[g.Delta == delta].sort_values("M").reset_index(drop=True)
            inc = (x.lb <= 0) & (x.ub >= 0)
            first = x.M[inc].min() if inc.any() else None
            stable = None
            for i in range(len(x)):
                if inc[i:].all():
                    stable = x.M[i]
                    break
            rec[f"{key}_breakdown_first"] = first
            rec[f"{key}_breakdown_stable"] = stable
            shrink = ((x.lb.diff() > 1e-6) | (x.ub.diff() < -1e-6))
            rec[f"{key}_largest_shrink"] = float(max((x.lb.diff().clip(lower=0)).max(),
                                                     (-x.ub.diff()).clip(lower=0).max()))
            rec[f"{key}_open_endpoint_rows"] = int(x.warnings.str.contains("open at one").sum())
            if key == "rm":
                bd = first if first is not None else 99
                rec["rm_open_endpoint_at_or_below_breakdown"] = int(
                    (x.warnings.str.contains("open at one") & (x.M <= bd)).sum())
        rows.append(rec)
    bd = pd.DataFrame(rows)
    if (bd.rm_largest_shrink > GRID_STEP + 1e-9).any():
        raise SystemExit("relative-magnitude intervals not nested beyond the search-grid step")
    if (bd.rm_open_endpoint_at_or_below_breakdown > 0).any():
        raise SystemExit("open-endpoint warning at or below a relative-magnitude breakdown value")
    bd.to_csv(os.path.join(RES, "honestdid_breakdown_ALL.csv"), index=False)

    def fmt(v):
        return "> 2 (none on grid)" if pd.isna(v) else f"{v:g}"

    md = ["# HonestDiD sensitivity summary (Telangana vs Andhra Pradesh)\n",
          "Estimate = average of the event-study coefficients over the target period, relative to Apr-May 2017 "
          "(pp). Original CI assumes parallel trends. Breakdown = how large a violation of parallel trends is "
          "needed before the robust 95% CI includes zero:",
          "- **Relative magnitudes (Mbar):** post-period violations up to Mbar x the largest quarter-to-quarter "
          "change in the pre-period gap. Mbar = 1 means 'as bad as the worst pre-period quarter'.",
          "- **Smoothness (M):** the trend in the gap may bend by up to M pp per quarter; M = 0 = the pre-period "
          "linear trend continues. 'first / stable' (see r3_05_summary.py).\n",
          "| Outcome | Model | Window | Target period | Estimate | Original 95% CI | Breakdown Mbar (rel. magnitudes) "
          "| Breakdown M, smoothness (first / stable) |",
          "|---|---|---|---|---|---|---|---|"]
    order = ["public_share", "private_share", "public_share_of_institutional", "public_cs_rate"]
    for o in order:
        for window in ("apr2016", "apr2015"):
            for model, mname in (("stateA", "State A"), ("districtW", "District weighted")):
                spec = f"{window}_{o}_{model}"
                for t, tl in TARGETS:
                    r = bd[(bd.spec == spec) & (bd.target == t)]
                    if r.empty:
                        continue
                    r = r.iloc[0]
                    md.append(f"| {OUT_LABEL[o]} | {mname} | {'Apr 2016' if window == 'apr2016' else 'Apr 2015'} | "
                              f"{tl} | {r.estimate:.2f} | [{r.original_lb:.2f}, {r.original_ub:.2f}] | "
                              f"{fmt(r.rm_breakdown_first)} | {fmt(r.sd_breakdown_first)} / {fmt(r.sd_breakdown_stable)} |")
    with open(os.path.join(RES, "honestdid_summary.md"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(md) + "\n")
    print("\n".join(md))


if __name__ == "__main__":
    main()
