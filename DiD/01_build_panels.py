"""
01_build_panels.py  (run with the `did` conda environment)
Builds the estimation panels for the baseline DiD and verifies treatment
groups, timing and panel structure. No regressions here.

Input : ../analysis/analysis_panel_2014_20.csv (Telangana as 10 original districts)
Design: treated = Telangana; control = Andhra Pradesh (baseline)
        sample  = 2015-04 .. 2020-02, June 2017 excluded (transition month)
        pre     = 2015-04 .. 2017-05 ; post = 2017-07 .. 2020-02
        March 2020 is outside the sample (COVID-19 lockdown).
Missing data: NOTHING is filled except home deliveries, which were already
        filled in final/ with the district average (flag home_deliveries_imputed).
        State-level totals are built two ways, both without filling:
          A  "balanced districts": per outcome, only districts that report all
             inputs of that outcome in every sample month (fixed composition);
          B  "complete months": all districts, but only state-months in which
             every district reports the inputs (other state-months dropped).
        District-level data keep every district-month whose inputs are present.

Outputs (DiD/data/):
  state_panel.csv     approach x outcome x state x month: numerator, denominator, value, districts used
  district_panel.csv  district x month: inputs, outcomes, pre-period weights
  checks_build.md     verification of groups, timing and structure
"""

import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SRC = os.path.join(ROOT, "analysis", "analysis_panel_2014_20.csv")
OUT = os.path.join(HERE, "data")

TREATED = "Telangana"
CONTROLS = ["Andhra Pradesh"]
START, END = "2015-04", "2020-02"
TRANSITION = ["2017-06"]
POST_START = "2017-07"

INPUTS = ["public_deliveries", "private_deliveries", "home_deliveries", "public_cs", "private_cs"]
# outcome -> (numerator, denominator); 'inst' = public + private, 'total' = public + private + home
RATIOS = {
    "public_share": ("public_deliveries", "total"),
    "private_share": ("private_deliveries", "total"),
    "home_share": ("home_deliveries", "total"),
    "institutional_share": ("inst", "total"),
    "public_share_of_institutional": ("public_deliveries", "inst"),
    "public_cs_rate": ("public_cs", "public_deliveries"),
    "private_cs_rate": ("private_cs", "private_deliveries"),
}
COUNTS = ["public_deliveries", "private_deliveries", "home_deliveries", "inst", "total"]
NEEDS = {"inst": ["public_deliveries", "private_deliveries"],
         "total": ["public_deliveries", "private_deliveries", "home_deliveries"]}


def needs(var):
    return NEEDS.get(var, [var])


def outcome_inputs(name):
    if name in RATIOS:
        num, den = RATIOS[name]
        return sorted(set(needs(num) + needs(den)))
    return needs(name)


def compute(df, var):
    if var == "inst":
        return df["public_deliveries"] + df["private_deliveries"]
    if var == "total":
        return df["public_deliveries"] + df["private_deliveries"] + df["home_deliveries"]
    return df[var]


def main():
    raw = pd.read_csv(SRC, dtype={"month": str, "fy": str})
    lines = ["# Build checks (DiD baseline panels)\n"]

    def check(name, ok, detail=""):
        lines.append(f"- [{'PASS' if ok else 'FAIL'}] {name}{': ' + detail if detail else ''}")
        print(("PASS " if ok else "FAIL ") + name, detail)
        if not ok:
            raise SystemExit(f"check failed: {name}")

    # ---- step 1: groups and timing
    states = sorted(raw["state"].unique())
    check("all four states present in source", states == sorted([TREATED, "Andhra Pradesh", "Karnataka", "Maharashtra"]),
          ", ".join(states))
    df = raw[raw["state"].isin([TREATED] + CONTROLS)].copy()
    df = df[(df["month"] >= START) & (df["month"] <= END) & (~df["month"].isin(TRANSITION))].copy()
    df["treated"] = (df["state"] == TREATED).astype(int)
    df["post_jul"] = (df["month"] >= POST_START).astype(int)
    df["did"] = df["treated"] * df["post_jul"]
    check("treated = 1 only for Telangana", set(df.loc[df.treated == 1, "state"]) == {TREATED}
          and set(df.loc[df.treated == 0, "state"]) == set(CONTROLS))
    check("source treatment column agrees", (df["treatment"] == df["treated"]).all())
    months = sorted(df["month"].unique())
    pre = [m for m in months if m < "2017-06"]
    post = [m for m in months if m >= POST_START]
    check("sample months", len(months) == 58 and months[0] == START and months[-1] == END,
          f"{len(months)} months, {months[0]}..{months[-1]}")
    check("June 2017 excluded, March 2020 excluded", "2017-06" not in months and "2020-03" not in months)
    check("pre-period 2015-04..2017-05 (26 months)", len(pre) == 26 and pre[-1] == "2017-05")
    check("post-period 2017-07..2020-02 (32 months)", len(post) == 32 and post[0] == "2017-07")
    check("post_jul differs from source post only in excluded June 2017",
          ((df["post_jul"] == df["post"]) | (df["month"] == "2017-06")).all())

    # ---- step 2: panel structure
    keys = df[["state", "district_key", "month"]]
    check("no duplicate district-months", not keys.duplicated().any())
    nd = df.groupby("state")["district_key"].nunique().to_dict()
    check("district counts", nd == {TREATED: 10, "Andhra Pradesh": 13}, str(nd))
    bal = df.groupby("district_key")["month"].nunique()
    check("every district has all 58 months", (bal == 58).all())
    for v in INPUTS:
        s = df[v]
        check(f"{v}: non-negative where present", (s.dropna() >= 0).all(),
              f"missing {int(s.isna().sum())} of {len(s)} (TG {int(s[df.treated == 1].isna().sum())}, AP {int(s[df.treated == 0].isna().sum())})")

    # ---- district panel
    d = df[["state", "district", "district_key", "fy", "month", "treated", "post_jul", "did", "home_deliveries_imputed"] + INPUTS].copy()
    for name, (num, den) in RATIOS.items():
        n, q = compute(d, num), compute(d, den)
        d[name] = np.where(q > 0, 100 * n / q, np.nan)          # percentage points
        d.loc[n.isna() | q.isna(), name] = np.nan
        # pre-period weight: district's mean denominator in the pre-period (fixed, not affected by treatment)
        prew = q.where(d["post_jul"] == 0).groupby(d["district_key"]).transform("mean")
        d[f"w_{name}"] = prew
    for c in COUNTS:
        d[f"count_{c}"] = compute(d, c)
    d.to_csv(os.path.join(OUT, "district_panel.csv"), index=False)

    # ---- state panel, two aggregation approaches
    rows = []
    for name in list(RATIOS) + [f"count_{c}" for c in COUNTS]:
        base = name.replace("count_", "")
        inp = outcome_inputs(base)
        complete = d[inp].notna().all(axis=1)
        for approach in ("A_balanced_districts", "B_complete_months"):
            if approach.startswith("A"):
                ok_d = complete.groupby(d["district_key"]).transform("all")
                use = d[ok_d]
            else:
                ok_m = complete.groupby([d["state"], d["month"]]).transform("all")
                use = d[ok_m]
            g = use.groupby(["state", "month"])
            for (st, m), grp in g:
                if base in RATIOS:
                    num, den = RATIOS[base]
                    nsum, dsum = compute(grp, num).sum(), compute(grp, den).sum()
                    val = 100 * nsum / dsum if dsum > 0 else np.nan
                else:
                    nsum, dsum = compute(grp, base).sum(), np.nan
                    val = nsum
                rows.append({"approach": approach, "outcome": name, "state": st, "month": m,
                             "treated": int(st == TREATED), "post_jul": int(m >= POST_START),
                             "numerator": nsum, "denominator": dsum, "value": val,
                             "districts_used": grp["district_key"].nunique(),
                             "districts_in_state": nd[st]})
    sp = pd.DataFrame(rows)
    sp.to_csv(os.path.join(OUT, "state_panel.csv"), index=False)

    # coverage summary
    lines.append("\n## State-level coverage by outcome and approach (Telangana / Andhra Pradesh)\n")
    lines.append("| outcome | approach | months TG | months AP | districts used TG | districts used AP | share of pre-period deliveries covered TG | AP |")
    lines.append("|---|---|---|---|---|---|---|---|")
    pre_tot = d[d.post_jul == 0].groupby("district_key")[["public_deliveries", "private_deliveries"]].sum().sum(axis=1)
    st_of = d.drop_duplicates("district_key").set_index("district_key")["state"]
    for name in list(RATIOS) + [f"count_{c}" for c in COUNTS]:
        for approach in ("A_balanced_districts", "B_complete_months"):
            s = sp[(sp.outcome == name) & (sp.approach == approach)]
            cov = {}
            for st in (TREATED, "Andhra Pradesh"):
                ss = s[s.state == st]
                if approach.startswith("A"):
                    used = d[d.state == st]
                    inp = outcome_inputs(name.replace("count_", ""))
                    okd = used[inp].notna().all(axis=1).groupby(used["district_key"]).all()
                    keep = okd[okd].index
                    cov[st] = 100 * pre_tot[keep].sum() / pre_tot[st_of[st_of == st].index].sum()
                else:
                    cov[st] = 100.0
            lines.append(f"| {name} | {approach} | {len(s[s.state == TREATED])} | {len(s[s.state == 'Andhra Pradesh'])} | "
                         f"{int(s[s.state == TREATED].districts_used.min()) if len(s[s.state == TREATED]) else 0} | "
                         f"{int(s[s.state == 'Andhra Pradesh'].districts_used.min()) if len(s[s.state == 'Andhra Pradesh']) else 0} | "
                         f"{cov[TREATED]:.1f}% | {cov['Andhra Pradesh']:.1f}% |")
    with open(os.path.join(OUT, "checks_build.md"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    print("\n".join(lines[-(2 + 2 * (len(RATIOS) + len(COUNTS))):]))


if __name__ == "__main__":
    main()
