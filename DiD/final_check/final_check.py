"""
final_check.py  (`did` conda environment)
Final, independent statistical check of the whole project. Nothing is modified; every
earlier output is only read. Key numbers are recomputed with SEPARATELY WRITTEN code
(own aggregation, own weighted least squares with explicit dummy matrices, own Newey-West,
own event-study bin means) and compared with what rounds 1-5 saved. Identities that must
hold mathematically are tested too.

Checks
  D1  raw HMIS files unchanged (SHA-256 vs step1_audit/raw_files.csv), per-state copies identical
  D2  final/ and analysis/ files: row counts, no duplicate keys, no 'NA' text, filled home count
  D3  analysis panel: Telangana grouped counts = sums of their pieces (independent re-derivation)
  S1  round-2 baseline, state A and B: DiD point estimates recomputed from scratch
  S2  round-2 baseline, district TWFE (weighted, unweighted): own WLS with dummy matrices
  S3  Newey-West standard errors: own Bartlett-kernel implementation vs saved values
  S4  share identities: public + private + home share coefficients sum to 0 (same sample)
  S5  event study: coefficients = bin-mean gap minus reference-bin mean; DiD = weighted average
  S6  cross-round consistency (round 1 = round-2 Apr 2015 window; round 5 baseline = round 2)
  H1  HonestDiD: targets = l'beta; original CIs = estimate +/- 1.96 sd; first-quarter breakdown
      no larger than the identified-set bound |beta_1| / (largest pre-period change)
  P1  placebo permutation p-values recomputed from the saved jumps
  R1  synthetic DiD: estimates recomputed by hand from the package weights (final_check_sdid.R)
Outputs: final_check/results/final_checks.csv and final_checks.md
"""

import hashlib
import json
import os
import subprocess

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
DID = os.path.dirname(HERE)
ROOT = os.path.dirname(DID)
OUT = os.path.join(HERE, "results")
os.makedirs(OUT, exist_ok=True)
TG, AP = "Telangana", "Andhra Pradesh"
checks = []


def record(cid, name, ok, detail):
    checks.append({"id": cid, "check": name, "result": "PASS" if ok else "FAIL", "detail": detail})
    print(f"[{cid}] {'PASS' if ok else 'FAIL'}: {name} -- {detail}")


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as fh:
        for ch in iter(lambda: fh.read(1 << 20), b""):
            h.update(ch)
    return h.hexdigest()


# ---------------------------------------------------------------- data checks
def data_checks():
    raw = pd.read_csv(os.path.join(ROOT, "step1_audit", "raw_files.csv"))
    bad = sum(sha(os.path.join(ROOT, r.original_file)) != r.sha256 or
              sha(os.path.join(ROOT, r.copy_in_state_folder)) != r.sha256 for r in raw.itertuples())
    record("D1", "raw files unchanged and state copies identical", bad == 0, f"{len(raw)} files, {bad} differ")

    expect = {"telangana": 1980, "andhra_pradesh": 936, "karnataka": 2160, "maharashtra": 2520}
    problems, filled = [], 0
    for k, n in expect.items():
        f = pd.read_csv(os.path.join(ROOT, "final", f"{k}_2014_20.csv"), dtype=str, keep_default_na=False)
        if len(f) != n or f.duplicated(["district_key", "month"]).any() or (f == "NA").any().any():
            problems.append(k)
        filled += (f.home_deliveries_imputed == "1").sum()
    a = pd.read_csv(os.path.join(ROOT, "analysis", "analysis_panel_2014_20.csv"), dtype=str, keep_default_na=False)
    ok = (not problems and filled == 183 and len(a) == 6336 and (a.state == TG).sum() == 720
          and not a.duplicated(["state", "district_key", "month"]).any())
    record("D2", "final/ and analysis/ structure", ok,
           f"final rows {sum(expect.values())}, filled home {filled}, analysis rows {len(a)} (Telangana {(a.state == TG).sum()}); problems {problems}")

    fin = pd.read_csv(os.path.join(ROOT, "final", "telangana_2014_20.csv"), dtype={"month": str})
    mp = pd.read_csv(os.path.join(ROOT, "mapping", "telangana_parent_districts.csv")).set_index("district_key").parent_district
    an = pd.read_csv(os.path.join(ROOT, "analysis", "analysis_panel_2014_20.csv"), dtype={"month": str})
    an = an[an.state == TG].set_index(["district", "month"])
    fin["parent"] = fin.district_key.map(mp)
    V = ["public_deliveries", "private_deliveries", "public_cs", "private_cs", "home_deliveries"]
    rep = {}
    for r in fin.itertuples():
        for v in V:
            val = getattr(r, v)
            if not pd.isna(val) and not (v == "home_deliveries" and r.home_deliveries_imputed == 1):
                rep[(r.district_key, r.fy, v)] = True

    def anchor(p, fy):
        return ("WARANGAL" if fy == "2014-15" else "WARANGAL URBAN") if p == "Warangal" else p.upper()

    mism = cells = 0
    for (p, m), g in fin.groupby(["parent", "month"]):
        fy = g.fy.iloc[0]
        for v in V:
            tot, ok_, has_anchor = 0, True, False
            for r in g.itertuples():
                x = getattr(r, v)
                if not pd.isna(x):
                    tot += x
                    has_anchor |= r.district_key == anchor(p, fy)
                elif not (r.district_key != anchor(p, fy) and fy in ("2015-16", "2016-17") and not rep.get((r.district_key, fy, v))):
                    ok_ = False
            want = tot if (ok_ and has_anchor) else np.nan
            got = an.loc[(p, m), v]
            cells += 1
            mism += not ((pd.isna(want) and pd.isna(got)) or (not pd.isna(want) and abs(want - got) < 1e-9))
    record("D3", "Telangana 10-district grouping re-derived independently", mism == 0, f"{cells} cells, {mism} mismatches")


# ---------------------------------------------------------------- own estimators
def own_nw(y, x, lag):
    """OLS of y on [1, x]; Newey-West (Bartlett) variance of the slope, no small-sample factor."""
    X = np.column_stack([np.ones(len(y)), x]).astype(float)
    y = np.asarray(y, float)
    XtX_inv = np.linalg.inv(X.T @ X)
    b = XtX_inv @ X.T @ y
    u = y - X @ b
    g = X * u[:, None]
    S = g.T @ g
    for l in range(1, lag + 1):
        w = 1 - l / (lag + 1)
        G = g[l:].T @ g[:-l]
        S += w * (G + G.T)
    V = XtX_inv @ S @ XtX_inv
    return b[1], np.sqrt(V[1, 1])


def lag_rule(T):
    return int(np.floor(4 * (T / 100) ** (2 / 9)))


def build_window(start="2016-04"):
    a = pd.read_csv(os.path.join(ROOT, "analysis", "analysis_panel_2014_20.csv"), dtype={"month": str})
    a = a[a.state.isin([TG, AP]) & (a.month >= start) & (a.month <= "2020-02") & (a.month != "2017-06")].copy()
    a["tr"] = (a.state == TG).astype(int)
    a["post"] = (a.month >= "2017-07").astype(int)
    a["tot"] = a.public_deliveries + a.private_deliveries + a.home_deliveries
    return a


DEFS = {"public_share": ("public_deliveries", "tot", ["public_deliveries", "private_deliveries", "home_deliveries"]),
        "private_share": ("private_deliveries", "tot", ["public_deliveries", "private_deliveries", "home_deliveries"]),
        "home_share": ("home_deliveries", "tot", ["public_deliveries", "private_deliveries", "home_deliveries"]),
        "public_cs_rate": ("public_cs", "public_deliveries", ["public_cs", "public_deliveries"])}


def state_series(a, o, approach):
    num, den, inp = DEFS[o]
    ok = a[inp].notna().all(axis=1)
    if approach == "A_balanced_districts":
        keep = ok.groupby(a.district_key).transform("all")
    else:
        keep = ok.groupby([a.state, a.month]).transform("all")
    s = a[keep].groupby(["tr", "month"])[[num, den]].sum()
    v = (100 * s[num] / s[den]).unstack("tr").dropna()
    return (v[1] - v[0]).sort_index()


def own_twfe(a, o, weighted):
    num, den, inp = DEFS[o]
    d = a[a[inp].notna().all(axis=1)].copy()
    d["y"] = 100 * d[num] / d[den]
    d = d[np.isfinite(d.y)]
    d["w"] = d[den].where(d.post == 0).groupby(d.district_key).transform("mean") if weighted else 1.0
    d = d[d.w > 0]
    D = pd.get_dummies(d.district_key, dtype=float)
    M = pd.get_dummies(d.month, dtype=float).iloc[:, 1:]
    X = np.column_stack([(d.tr * d.post).values, D.values, M.values])
    sw = np.sqrt(d.w.values)
    coef, *_ = np.linalg.lstsq(X * sw[:, None], d.y.values * sw, rcond=None)
    b = coef[0]
    alpha = pd.Series(coef[1:1 + D.shape[1]], index=D.columns)
    d["z"] = d.y - d.district_key.map(alpha)
    s = d.groupby(["tr", "month"]).apply(lambda g: np.average(g.z, weights=g.w)).unstack("tr").dropna()
    gap = (s[1] - s[0]).sort_index()
    _, se = own_nw(gap.values, (gap.index >= "2017-07").astype(float), lag_rule(len(gap)))
    return b, se


def statistical_checks():
    r2 = pd.read_csv(os.path.join(DID, "round2_apr2016", "results", "r2_baseline_results.csv"))
    r2 = r2[r2["sample"] == "apr2016"]
    a = build_window()
    worst_b, worst_se, n = 0.0, 0.0, 0
    for o in DEFS:
        for ap in ("A_balanced_districts", "B_complete_months"):
            row = r2[(r2.level == "state") & (r2.approach == ap) & (r2.outcome == o)]
            if row.empty or pd.isna(row.b.iloc[0]):
                continue
            gap = state_series(a, o, ap)
            post = (gap.index >= "2017-07").astype(float)
            b_mean = gap[post == 1].mean() - gap[post == 0].mean()
            b, se = own_nw(gap.values, post, lag_rule(len(gap)))
            worst_b = max(worst_b, abs(b_mean - row.b.iloc[0]), abs(b - row.b.iloc[0]))
            worst_se = max(worst_se, abs(se - row.se_hac.iloc[0]))
            n += 1
    record("S1", "state-level DiD point estimates recomputed from scratch (round-2 baseline)", worst_b < 1e-8,
           f"{n} estimates, largest difference {worst_b:.2e} pp")
    record("S3", "Newey-West SEs, own implementation vs saved (state level)", worst_se < 1e-6,
           f"{n} SEs, largest difference {worst_se:.2e}")
    worst, worst_se2, n = 0.0, 0.0, 0
    for o in DEFS:
        for wtd, lab in ((True, "weighted"), (False, "unweighted")):
            row = r2[(r2.level == "district") & (r2.approach == lab) & (r2.outcome == o)].iloc[0]
            b, se = own_twfe(a, o, wtd)
            worst = max(worst, abs(b - row.b))
            worst_se2 = max(worst_se2, abs(se - row.se_hac))
            n += 1
    record("S2", "district TWFE recomputed with own weighted least squares (dummy matrices)", worst < 1e-6,
           f"{n} coefficients, largest difference {worst:.2e} pp; two-step NW SE largest difference {worst_se2:.2e}")

    # S4 share identities
    worst = 0.0
    for lv, aps in (("state", ("A_balanced_districts", "B_complete_months")), ("district", ("weighted", "unweighted"))):
        for ap in aps:
            g = r2[(r2.level == lv) & (r2.approach == ap)].set_index("outcome").b
            worst = max(worst, abs(g["public_share"] + g["private_share"] + g["home_share"]))
            worst = max(worst, abs(g["institutional_share"] + g["home_share"]))
    record("S4", "share identities: public + private + home = 0; institutional = -home", worst < 1e-8,
           f"largest violation {worst:.2e} pp (round-2 baseline, all four models)")

    # S5 event study
    es = pd.read_csv(os.path.join(DID, "round2_apr2016", "results", "r2_event_study.csv"))
    spec = __import__("importlib.util").util.spec_from_file_location("es", os.path.join(DID, "round2_apr2016", "r2_03_event_study.py"))
    m = __import__("importlib.util").util.module_from_spec(spec)
    spec.loader.exec_module(m)
    worst, n, worst_id = 0.0, 0, 0.0
    for o in ("public_share", "private_share", "public_cs_rate"):
        for ap in ("A_balanced_districts", "B_complete_months"):
            gap = state_series(a, o, ap)
            k = pd.Series([m.event_bin(x) for x in gap.index], index=gap.index)
            if (k == 0).sum() == 0:
                continue
            means = gap.groupby(k).mean()
            sub = es[(es.window == "apr2016") & (es.level == "state") & (es.approach == ap) & (es.outcome == o)].set_index("k").b
            for kk, v in sub.items():
                worst = max(worst, abs((means[kk] - means[0]) - v))
                n += 1
            cnt = k.value_counts()
            implied = (sum(cnt[b] * sub[b] for b in cnt.index if b >= 1) / cnt[cnt.index >= 1].sum()
                       - sum(cnt[b] * sub[b] for b in cnt.index if b <= 0) / cnt[cnt.index <= 0].sum())
            did = gap[gap.index >= "2017-07"].mean() - gap[gap.index < "2017-06"].mean()
            worst_id = max(worst_id, abs(implied - did))
    record("S5", "event-study coefficients and DiD identity recomputed", worst < 1e-8 and worst_id < 1e-8,
           f"{n} coefficients, largest difference {worst:.2e}; identity gap {worst_id:.2e}")

    # S6 cross-round consistency
    r1 = pd.read_csv(os.path.join(DID, "results", "baseline_results.csv"))
    r1 = r1[r1["sample"] == "baseline Apr2015"]
    r2b = pd.read_csv(os.path.join(DID, "round2_apr2016", "results", "r2_baseline_results.csv"))
    r2b = r2b[r2b["sample"] == "apr2015"]
    key = ["level", "approach", "outcome", "scale"]
    mrg = r1.merge(r2b, on=key, suffixes=("_1", "_2"))
    d1 = (mrg.b_1 - mrg.b_2).abs().max()
    r5 = pd.read_csv(os.path.join(DID, "round5_robustness", "results", "robustness_results.csv"))
    r5 = r5[r5.variant == "baseline"]
    mapm = {"state A": ("state", "A_balanced_districts"), "state B": ("state", "B_complete_months"),
            "district W": ("district", "weighted")}
    d2 = 0.0
    r2a = pd.read_csv(os.path.join(DID, "round2_apr2016", "results", "r2_baseline_results.csv"))
    r2a = r2a[r2a["sample"] == "apr2016"]
    for row in r5.itertuples():
        lv, ap = mapm[row.model]
        ref = r2a[(r2a.level == lv) & (r2a.approach == ap) & (r2a.outcome == row.outcome) & (r2a.scale == "pp")]
        if len(ref):
            d2 = max(d2, abs(row.b - ref.b.iloc[0]))
    record("S6", "cross-round consistency (round 1 = round-2 Apr 2015 window; round-5 baseline = round 2)",
           d1 < 1e-8 and d2 < 1e-6, f"{len(mrg)} round-1 estimates, largest difference {d1:.2e}; round-5 baseline largest difference {d2:.2e}")


def honest_placebo_checks():
    bd = pd.read_csv(os.path.join(DID, "round3_sensitivity", "results", "honestdid_breakdown_ALL.csv"))
    worst_est = worst_ci = 0.0
    viol = []
    for spec, g in bd.groupby("spec"):
        js = json.load(open(os.path.join(DID, "round3_sensitivity", "data", f"es_{spec}.json")))
        b, S = np.array(js["betahat"]), np.array(js["sigma"])
        npre, npost = js["numPrePeriods"], js["numPostPeriods"]
        L = {"avg_all_post": np.r_[np.zeros(npre), np.full(npost, 1 / npost)],
             "first_year": np.r_[np.zeros(npre), np.full(4, 0.25), np.zeros(npost - 4)],
             "first_quarter": np.r_[np.zeros(npre), 1.0, np.zeros(npost - 1)]}
        pre = np.r_[b[:npre], 0.0]
        dmax = np.max(np.abs(np.diff(pre)))
        for r in g.itertuples():
            l = L[r.target]
            est, sd = l @ b, np.sqrt(l @ S @ l)
            worst_est = max(worst_est, abs(est - r.estimate))
            worst_ci = max(worst_ci, abs(est - 1.959964 * sd - r.original_lb), abs(est + 1.959964 * sd - r.original_ub))
            if r.target == "first_quarter" and r.rm_breakdown_first > abs(b[npre]) / dmax + 0.1 + 1e-9:
                viol.append(spec)
    record("H1", "HonestDiD targets, original CIs and identified-set bound", worst_est < 1e-9 and worst_ci < 1e-3 and not viol,
           f"{len(bd)} targets; largest estimate diff {worst_est:.1e}, CI diff {worst_ci:.1e}; bound violations {viol or 'none'}")

    j = pd.read_csv(os.path.join(DID, "round3_sensitivity", "results", "placebo_jumps.csv"))
    s = pd.read_csv(os.path.join(DID, "round3_sensitivity", "results", "placebo_jump_summary.csv"))
    worst = 0.0
    for r in s.itertuples():
        g = j[(j.window == r.window) & (j.outcome == r.outcome) & (j.spec == r.spec) & (j.L == r.L)]
        real = g[g.kind.str.startswith("REAL")].jump.iloc[0]
        pl = g[~g.kind.str.startswith("REAL")].jump
        p = ((pl.abs() >= abs(real)).sum() + 1) / (len(pl) + 1)
        worst = max(worst, abs(p - r.permutation_p))
    record("P1", "placebo permutation p-values recomputed", worst < 1e-12, f"{len(s)} p-values, largest difference {worst:.1e}")


def sdid_check():
    rs = os.path.join(HERE, "final_check_sdid.R")
    out = subprocess.run(["Rscript", rs], cwd=os.path.join(DID, "round4_sdid"), capture_output=True, text=True)
    lines = [l for l in out.stdout.splitlines() if l.startswith("RESULT")]
    if not lines:
        record("R1", "synthetic DiD recomputed by hand from weights", False, (out.stderr or "no output")[-300:])
        return
    _, n, worst, curve = lines[-1].split()
    record("R1", "synthetic DiD recomputed by hand from package weights (all specs)", float(worst) < 1e-9 and float(curve) < 1e-9,
           f"{n} estimates; largest difference vs saved {float(worst):.1e}; effect-curve mean difference {float(curve):.1e}")


def main():
    data_checks()
    statistical_checks()
    honest_placebo_checks()
    sdid_check()
    df = pd.DataFrame(checks)
    df.to_csv(os.path.join(OUT, "final_checks.csv"), index=False)
    md = ["# Final statistical check\n", f"{(df.result == 'PASS').sum()} of {len(df)} checks passed.\n",
          "| ID | Check | Result | Detail |", "|---|---|---|---|"]
    md += [f"| {r.id} | {r.check} | {r.result} | {r.detail} |" for r in df.itertuples()]
    with open(os.path.join(OUT, "final_checks.md"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(md) + "\n")
    print(f"\n{(df.result == 'PASS').sum()} of {len(df)} checks passed")


if __name__ == "__main__":
    main()
