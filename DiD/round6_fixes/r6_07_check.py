"""
r6_07_check.py  (round 6; after r6_01 .. r6_06; `did` conda environment)
Independent checks of the round-6 results (same standard as DiD/final_check):
  F1 fill rule: every filled value = round-half-up mean of the same district's reported values in the
     same financial year and on the same side of June 2017 (>= 3 months); no reported value changed
  F2 DiD on the filled panel recomputed with own weighted least squares and own state aggregation
  F3 cross-round: filled-panel DiD = round-5 'fill_private_gaps' variant; public C-section rate
     (never filled) = round-2 baseline
  F4 event study: state coefficients = bin-mean gap differences (both bin schemes)
  F5 randomization p-values recomputed from the saved draws; the fast TWFE used for the draws
     re-checked against pyfixest on 5 fresh random pseudo-treated sets
  F6 HonestDiD (round 6): targets = l'beta, original CIs = estimate +/- 1.96 sd, no open-endpoint
     warning at or below any relative-magnitude breakdown
  F7 synthetic DiD (round 6) recomputed by hand from the package weights (R)
Output: results/r6_checks.csv / .md
"""

import glob
import importlib.util
import json
import os
import subprocess
from decimal import ROUND_HALF_UP, Decimal

import numpy as np
import pandas as pd
import pyfixest as pf

HERE = os.path.dirname(os.path.abspath(__file__))
DID = os.path.dirname(HERE)
ROOT = os.path.dirname(DID)
DATA, RES = os.path.join(HERE, "data"), os.path.join(HERE, "results")
out = []


def rec(cid, name, ok, detail):
    out.append({"id": cid, "check": name, "result": "PASS" if ok else "FAIL", "detail": detail})
    print(f"[{cid}] {'PASS' if ok else 'FAIL'}: {name} -- {detail}")


def main():
    p = pd.read_csv(os.path.join(DATA, "panel_filled.csv"), dtype={"month": str, "fy": str})
    a = pd.read_csv(os.path.join(ROOT, "analysis", "analysis_panel_2014_20.csv"), dtype={"month": str, "fy": str})
    m = p.merge(a[["state", "district_key", "month", "private_deliveries"]], on=["state", "district_key", "month"],
                suffixes=("", "_orig"))
    changed = m[(m.private_deliveries_filled == 0) & ~((m.private_deliveries == m.private_deliveries_orig) |
                                                        (m.private_deliveries.isna() & m.private_deliveries_orig.isna()))]
    bad = 0
    for r in m[m.private_deliveries_filled == 1].itertuples():
        side = "pre" if r.month < "2017-06" else "post"
        g = m[(m.district_key == r.district_key) & (m.fy == r.fy) & (m.private_deliveries_filled == 0)
              & m.private_deliveries_orig.notna() & ((m.month < "2017-06") == (side == "pre"))]
        want = int((Decimal(str(g.private_deliveries_orig.sum())) / Decimal(len(g))).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
        bad += (len(g) < 3) or (want != r.private_deliveries) or not pd.isna(r.private_deliveries_orig)
    rec("F1", "fill rule re-derived; reported values untouched", bad == 0 and changed.empty,
        f"{int(m.private_deliveries_filled.sum())} filled cells, {bad} wrong; {len(changed)} reported values changed")

    spec = importlib.util.spec_from_file_location("fc", os.path.join(DID, "final_check", "final_check.py"))
    fc = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(fc)
    did = pd.read_csv(os.path.join(RES, "r6_did.csv"))
    worst = 0.0
    q = p[p.month >= "2016-04"].copy()
    q["tot"] = q.public_deliveries + q.private_deliveries + q.home_deliveries
    defs = {"public_share": ("public_deliveries", "tot"), "private_share": ("private_deliveries", "tot"),
            "public_cs_rate": ("public_cs", "public_deliveries")}
    for ctrl, states in (("AP", ["Andhra Pradesh"]), ("all3", ["Andhra Pradesh", "Karnataka", "Maharashtra"])):
        d = q[q.state.isin(["Telangana"] + states)].copy()
        d["tr"] = (d.state == "Telangana").astype(int)
        for o, (n, den) in defs.items():
            s = d.groupby(["tr", "month"])[[n, den]].sum()
            v = (100 * s[n] / s[den]).unstack("tr")
            gap = v[1] - v[0]
            b_state = gap[gap.index >= "2017-07"].mean() - gap[gap.index < "2017-06"].mean()
            dd = d[d[o].notna()].copy()
            dd["w"] = dd[den].where(dd.post == 0).groupby(dd.district_key).transform("mean")
            D = pd.get_dummies(dd.district_key, dtype=float)
            M = pd.get_dummies(dd.month, dtype=float).iloc[:, 1:]
            X = np.column_stack([(dd.tr * dd.post).values, D.values, M.values])
            sw = np.sqrt(dd.w.values)
            b_dist = np.linalg.lstsq(X * sw[:, None], dd[o].values * sw, rcond=None)[0][0]
            for model, b in (("state", b_state), ("district W", b_dist)):
                saved = did[(did.controls == ctrl) & (did.outcome == o) & (did.model == model)].b.iloc[0]
                worst = max(worst, abs(saved - b))
    rec("F2", "filled-panel DiD recomputed (own aggregation and own WLS)", worst < 1e-8, f"12 estimates, largest difference {worst:.1e} pp")

    r5 = pd.read_csv(os.path.join(DID, "round5_robustness", "results", "robustness_results.csv"))
    r2 = pd.read_csv(os.path.join(DID, "round2_apr2016", "results", "r2_baseline_results.csv"))
    r2 = r2[r2["sample"] == "apr2016"]
    # round 5 rounded filled means half-to-even (pandas .round()); round 6 rounds half up. Recompute the
    # round-6 estimates with round-5 rounding and require an exact match.
    fills = pd.read_csv(os.path.join(DATA, "private_fills.csv"))
    q5 = q.copy()
    n_half = 0
    for r in fills.itertuples():
        if abs(r.exact_mean - np.floor(r.exact_mean) - 0.5) < 1e-9:
            n_half += 1
            q5.loc[(q5.district == r.district) & (q5.month == r.month), "private_deliveries"] = round(r.exact_mean)
    q5["tot"] = q5.public_deliveries + q5.private_deliveries + q5.home_deliveries
    d1 = d2 = 0.0
    for o in ("public_share", "private_share"):
        dd0 = q5[q5.state.isin(["Telangana", "Andhra Pradesh"])].copy()
        dd0["tr"] = (dd0.state == "Telangana").astype(int)
        n, den = defs[o]
        s = dd0.groupby(["tr", "month"])[[n, den]].sum()
        v = (100 * s[n] / s[den]).unstack("tr")
        gap = v[1] - v[0]
        b_state = gap[gap.index >= "2017-07"].mean() - gap[gap.index < "2017-06"].mean()
        dd = dd0.copy()
        dd[o] = 100 * dd[n] / dd[den]
        dd["w"] = dd[den].where(dd.post == 0).groupby(dd.district_key).transform("mean")
        D = pd.get_dummies(dd.district_key, dtype=float)
        M = pd.get_dummies(dd.month, dtype=float).iloc[:, 1:]
        X = np.column_stack([(dd.tr * dd.post).values, D.values, M.values])
        sw = np.sqrt(dd.w.values)
        b_dist = np.linalg.lstsq(X * sw[:, None], dd[o].values * sw, rcond=None)[0][0]
        for b_, m5 in ((b_state, "state B"), (b_dist, "district W")):
            x5 = r5[(r5.variant == "fill_private_gaps") & (r5.outcome == o) & (r5.model == m5)].b.iloc[0]
            d1 = max(d1, abs(b_ - x5))
    for model, lv, ap in (("state", "state", "B_complete_months"), ("district W", "district", "weighted")):
        x6 = did[(did.controls == "AP") & (did.outcome == "public_cs_rate") & (did.model == model)].b.iloc[0]
        x2 = r2[(r2.level == lv) & (r2.approach == ap) & (r2.outcome == "public_cs_rate")].b.iloc[0]
        d2 = max(d2, abs(x6 - x2))
    rec("F3", "cross-round consistency (round 5 fill variant, after applying its half-to-even rounding; round-2 public C-section rate)",
        d1 < 1e-8 and d2 < 1e-6,
        f"{n_half} filled mean ends in .5 (Nellore 2017-18: 2730.5 -> 2731 here, 2730 in round 5); with round-5 rounding the "
        f"largest difference is {d1:.1e} pp; public C-section rate difference {d2:.1e} pp")

    es = pd.read_csv(os.path.join(RES, "r6_event_study.csv"))
    spec = importlib.util.spec_from_file_location("r6", os.path.join(HERE, "r6_02_did_es.py"))
    r6 = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(r6)
    g = pd.read_csv(os.path.join(RES, "r6_gap_series.csv"), dtype={"month": str})
    worst, n = 0.0, 0
    for (ctrl, o), x in es[es.model == "state"].groupby(["controls", "outcome"]):
        s = g[(g.controls == ctrl) & (g.outcome == o) & (g.model == "state")].set_index("month").gap
        for scheme, fn in (("quarterly", r6.bin_q), ("merged", r6.bin_merged)):
            k = pd.Series([fn(mm) for mm in s.index], index=s.index)
            means = s.groupby(k).mean()
            for r in x[x.scheme == scheme].itertuples():
                worst = max(worst, abs((means[r.k] - means[0]) - r.b))
                n += 1
    rec("F4", "event-study coefficients = bin-mean gap differences (both schemes)", worst < 1e-8, f"{n} coefficients, largest difference {worst:.1e}")

    ri = pd.read_csv(os.path.join(RES, "ri_results.csv"))
    dr = pd.read_csv(os.path.join(RES, "ri_draws.csv"))
    worst = 0.0
    for r in ri[ri.design.str.startswith("RI-B")].itertuples():
        x = dr[(dr.outcome == r.outcome) & (dr.design == r.design[3:5])]["b_state" if r.model == "state" else "b_district_W"]
        pv = ((x.abs() >= abs(r.estimate)).sum() + 1) / (len(x) + 1)
        worst = max(worst, abs(pv - r.p_value))
    spec = importlib.util.spec_from_file_location("ri", os.path.join(HERE, "r6_04_randomization.py"))
    rim = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(rim)
    rng = np.random.default_rng(7)
    a6 = rim.prep("public_share")
    diff = 0.0
    for _ in range(5):
        st = ["Karnataka", "Maharashtra"][rng.integers(2)]
        pick = set(rng.choice(a6[a6.state == st].district_key.unique(), 10, replace=False))
        d = a6[(a6.state == "Andhra Pradesh") | a6.district_key.isin(pick)].copy()
        d["did"] = (d.district_key.isin(pick) & (d.post == 1)).astype(int)
        fast = rim.twfe_w(d.public_share.values.astype(float), d.w.values, d.district_key.values, d.month.values, d.did.values)
        slow = float(pf.feols("public_share ~ did | district_key + month", data=d, weights="w").coef()["did"])
        diff = max(diff, abs(fast - slow))
    rec("F5", "randomization p-values recomputed; fast TWFE = pyfixest on fresh draws", worst < 1e-12 and diff < 1e-6,
        f"{len(ri[ri.design.str.startswith('RI-B')])} p-values, largest difference {worst:.1e}; fast vs pyfixest {diff:.1e}")

    files = [f for f in glob.glob(os.path.join(RES, "honestdid_breakdown_*.csv"))]
    if files:
        bd = pd.concat([pd.read_csv(f) for f in files], ignore_index=True)
        res = pd.concat([pd.read_csv(f) for f in glob.glob(os.path.join(RES, "honestdid_results_*.csv"))], ignore_index=True)
        res["warnings"] = res.warnings.fillna("")
        we = wc = 0.0
        openbad = 0
        for spec_, gg in bd.groupby("spec"):
            js = json.load(open(os.path.join(DATA, f"es_{spec_}.json")))
            b, S = np.array(js["betahat"]), np.array(js["sigma"])
            npre, npost = js["numPrePeriods"], js["numPostPeriods"]
            L = {"avg_all_post": np.r_[np.zeros(npre), np.full(npost, 1 / npost)],
                 "first_year": np.r_[np.zeros(npre), np.full(4, .25), np.zeros(npost - 4)],
                 "first_quarter": np.r_[np.zeros(npre), 1.0, np.zeros(npost - 1)]}
            for r in gg.itertuples():
                l = L[r.target]
                est, sd = l @ b, np.sqrt(l @ S @ l)
                we = max(we, abs(est - r.estimate))
                wc = max(wc, abs(est - 1.959964 * sd - r.original_lb), abs(est + 1.959964 * sd - r.original_ub))
                x = res[(res.spec == spec_) & (res.target == r.target) & (res.Delta == "relative magnitudes")]
                bdv = r.breakdown_Mbar_relative_magnitudes if not pd.isna(r.breakdown_Mbar_relative_magnitudes) else 99
                openbad += int((x.warnings.str.contains("open at one") & (x.M <= bdv)).sum())
        rec("F6", "HonestDiD (round 6) targets, original CIs, open endpoints above breakdowns",
            we < 1e-9 and wc < 1e-3 and openbad == 0, f"{len(bd)} targets; estimate diff {we:.1e}, CI diff {wc:.1e}; open-endpoint rows at/below breakdown {openbad}")
    else:
        rec("F6", "HonestDiD (round 6)", False, "no HonestDiD outputs found")

    if os.path.exists(os.path.join(RES, "r6_sdid_results.csv")):
        r = subprocess.run(["Rscript", "r6_07_check_sdid.R"], cwd=HERE, capture_output=True, text=True)
        line = [l for l in r.stdout.splitlines() if l.startswith("RESULT")]
        if line:
            _, nn, ww = line[-1].split()
            rec("F7", "synthetic DiD (round 6) recomputed by hand from weights", float(ww) < 1e-9, f"{nn} estimates, largest difference {float(ww):.1e}")
        else:
            rec("F7", "synthetic DiD (round 6)", False, (r.stderr or "no output")[-300:])
    else:
        rec("F7", "synthetic DiD (round 6)", False, "no SDID outputs found")
    df = pd.DataFrame(out)
    df.to_csv(os.path.join(RES, "r6_checks.csv"), index=False)
    with open(os.path.join(RES, "r6_checks.md"), "w") as fh:
        fh.write(f"# Round-6 checks: {(df.result == 'PASS').sum()} of {len(df)} passed\n\n| ID | Check | Result | Detail |\n|---|---|---|---|\n")
        fh.write("\n".join(f"| {r.id} | {r.check} | {r.result} | {r.detail} |" for r in df.itertuples()) + "\n")
    print(f"{(df.result == 'PASS').sum()} of {len(df)} passed")


if __name__ == "__main__":
    main()
