"""
r2_02_baseline.py  (round 2; run after r2_01_build_panels.py, with the `did` conda environment)
Baseline DiD, Telangana vs Andhra Pradesh, using the round-1 estimation functions
(imported read-only from ../02_baseline_did.py, unchanged):
  * state level: gap regression with Newey-West SEs, identical to TWFE with state and
    month fixed effects (checked inside the function);
  * district level: TWFE with district and month fixed effects (pyfixest), unweighted and
    weighted by the pre-period mean denominator; SE and t from the state-level two-step
    series (district-clustered SEs saved only as NOT_VALID references).

Baseline window: apr2016 (pre April 2016 - May 2017). Headline columns: state approach B
and the delivery-weighted district model; approach A and the unweighted district model
are shown alongside.
Robustness window: apr2015 (pre April 2015 - May 2017). It is the MAIN estimate only for
outcomes the 2015-16 public under-reporting does not affect: public C-section rate,
private C-section rate, private delivery counts.

Outputs (round2_apr2016/results/): r2_baseline_results.csv / .xlsx, r2_baseline_table.md,
r2_gap_series.csv
"""

import importlib.util
import os
import warnings

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")
HERE = os.path.dirname(os.path.abspath(__file__))
DID = os.path.dirname(HERE)
DATA, RES = os.path.join(HERE, "data"), os.path.join(HERE, "results")

spec = importlib.util.spec_from_file_location("r1did", os.path.join(DID, "02_baseline_did.py"))
r1 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(r1)

UNAFFECTED_BY_2015_16 = {"public_cs_rate", "private_cs_rate", "count_private_deliveries"}


def run(window):
    sp = pd.read_csv(os.path.join(DATA, f"state_panel_{window}.csv"), dtype={"month": str})
    dp = pd.read_csv(os.path.join(DATA, f"district_panel_{window}.csv"), dtype={"month": str})
    srows, gaps = r1.state_level(sp, window)
    drows = r1.district_level(dp, window)
    return pd.DataFrame(srows + drows), gaps


def cell(r):
    if r is None or pd.isna(r.get("b")):
        return "n.e."
    return f"{r['b']:.2f}{r1.stars(r['p_hac'])} ({r['se_hac']:.2f}) [t={r['t_hac']:.2f}]"


def cell_log(r):
    if r is None or pd.isna(r.get("b")):
        return "n.e."
    return f"{r['b']:.3f}{r1.stars(r['p_hac'])} ({r['se_hac']:.3f}) [t={r['t_hac']:.2f}]"


def pick(R, o, lv, ap, scale=None):
    x = R[(R.outcome == o) & (R.level == lv) & (R.approach == ap)]
    if scale:
        x = x[x.scale == scale]
    return x.iloc[0] if len(x) else None


def table(R, title, note, role=False):
    md = [f"# {title}\n", note + "\n",
          "| Outcome |" + (" Role |" if role else "") + " TG pre mean | State B: complete months (headline) | "
          "District, weighted (headline) | State A: same districts every month | District, unweighted | "
          "TG pre months (State B) |",
          "|---|" + ("---|" if role else "") + "---|---|---|---|---|---|"]
    for o in r1.RATIOS:
        a, b = pick(R, o, "state", "A_balanced_districts"), pick(R, o, "state", "B_complete_months")
        w, u = pick(R, o, "district", "weighted"), pick(R, o, "district", "unweighted")
        rl = (" main |" if o in UNAFFECTED_BY_2015_16 else " robustness |") if role else ""
        pm = a["tg_pre_mean"]
        pre_b = "" if b is None or pd.isna(b.get("pre_months")) else int(b["pre_months"])
        md.append(f"| {r1.LABELS[o]} |{rl} {pm:.2f} | {cell(b)} | {cell(w)} | {cell(a)} | {cell(u)} | {pre_b} |")
    md += ["\n## Delivery counts (state level)\n",
           "| Outcome | Scale |" + (" Role |" if role else "") + " TG pre mean | State B (headline) | State A |",
           "|---|---|" + ("---|" if role else "") + "---|---|---|"]
    for o in r1.COUNTS:
        for sc in ("level", "log"):
            a, b = pick(R, o, "state", "A_balanced_districts", sc), pick(R, o, "state", "B_complete_months", sc)
            f = cell if sc == "level" else cell_log
            rl = (" main |" if o in UNAFFECTED_BY_2015_16 else " robustness |") if role else ""
            pm = a["tg_pre_mean"] if sc == "level" else np.exp(a["tg_pre_mean"])
            md.append(f"| {r1.LABELS[o]} | {sc} |{rl} {pm:,.0f} | {f(b)} | {f(a)} |")
    return md + [""]


def main():
    res16, g16 = run("apr2016")
    res15, g15 = run("apr2015")
    res = pd.concat([res16, res15], ignore_index=True)
    res["role"] = np.where(res["sample"] == "apr2016", "baseline",
                           np.where(res["outcome"].isin(UNAFFECTED_BY_2015_16), "main (unaffected by 2015-16)",
                                    "robustness"))
    res.to_csv(os.path.join(RES, "r2_baseline_results.csv"), index=False)
    res.to_excel(os.path.join(RES, "r2_baseline_results.xlsx"), index=False)
    pd.concat([g16, g15], ignore_index=True).to_csv(os.path.join(RES, "r2_gap_series.csv"), index=False)
    note = ("Coefficient on Treated x Post in percentage points; (Newey-West SE) [t]; stars from the Newey-West "
            "t-test (* p<0.10, ** p<0.05, *** p<0.01). District columns: regression coefficient, SE and t from "
            "the state-level two-step series. n.e. = fewer than 6 pre or post months with both states.")
    md = table(res16, "Round-2 BASELINE: Telangana vs Andhra Pradesh, pre Apr 2016 - May 2017, post Jul 2017 - "
                      "Feb 2020 (June 2017 excluded)", note)
    md += table(res15, "Round-2 ROBUSTNESS window: pre Apr 2015 - May 2017", note +
                " Role: 'main' = outcome not affected by the 2015-16 public under-reporting, so this longer window "
                "is its main estimate; 'robustness' = affected, use the April 2016 baseline.", role=True)
    with open(os.path.join(RES, "r2_baseline_table.md"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(md))
    print("\n".join(md))


if __name__ == "__main__":
    main()
