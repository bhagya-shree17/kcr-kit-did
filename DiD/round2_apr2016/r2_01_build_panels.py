"""
r2_01_build_panels.py  (round 2; run with the `did` conda environment)
Builds the round-2 estimation panels for two sample windows. Nothing in the
round-1 folders (DiD/data, DiD/results, DiD/*.py) is modified; the round-1 helper
functions are imported read-only.

Windows (June 2017 always excluded; post = July 2017 .. February 2020):
  apr2016  BASELINE   pre-period April 2016 - May 2017 (14 months). From April 2016
                      every Telangana district reports public deliveries.
  apr2015  ROBUSTNESS pre-period April 2015 - May 2017 (26 months). Contains the
                      2015-16 under-reporting of Telangana public deliveries (9 of 10
                      original districts 31-44% low); kept as the main estimate only
                      for outcomes it does not affect (public C-section rate, private
                      C-section rate, private delivery counts).

Differences from round 1 (by design, not corrections):
  * District weights = each district's mean outcome denominator in the PRE-period of
    the window being estimated (round 1 always used April 2015 - May 2017).
  * State approach A (same districts every month) re-selects its districts within
    each window.

Outputs (round2_apr2016/data/): district_panel_<window>.csv, state_panel_<window>.csv,
checks_build.md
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
spec.loader.exec_module(r1)          # defines helpers only; its main() is not called

TREATED, CONTROL = "Telangana", "Andhra Pradesh"
WINDOWS = {"apr2016": "2016-04", "apr2015": "2015-04"}
END, TRANSITION, POST_START = "2020-02", "2017-06", "2017-07"


def build(start):
    raw = pd.read_csv(r1.SRC, dtype={"month": str, "fy": str})
    df = raw[raw["state"].isin([TREATED, CONTROL])
             & (raw["month"] >= start) & (raw["month"] <= END) & (raw["month"] != TRANSITION)].copy()
    df["treated"] = (df["state"] == TREATED).astype(int)
    df["post_jul"] = (df["month"] >= POST_START).astype(int)
    df["did"] = df["treated"] * df["post_jul"]
    d = df[["state", "district", "district_key", "fy", "month", "treated", "post_jul", "did",
            "home_deliveries_imputed"] + r1.INPUTS].copy()
    for name, (num, den) in r1.RATIOS.items():
        n, q = r1.compute(d, num), r1.compute(d, den)
        d[name] = np.where(q > 0, 100 * n / q, np.nan)
        d.loc[n.isna() | q.isna(), name] = np.nan
        d[f"w_{name}"] = q.where(d["post_jul"] == 0).groupby(d["district_key"]).transform("mean")
    for c in r1.COUNTS:
        d[f"count_{c}"] = r1.compute(d, c)

    nd = d.groupby("state")["district_key"].nunique().to_dict()
    rows = []
    for name in list(r1.RATIOS) + [f"count_{c}" for c in r1.COUNTS]:
        base = name.replace("count_", "")
        inp = r1.outcome_inputs(base)
        complete = d[inp].notna().all(axis=1)
        for approach in ("A_balanced_districts", "B_complete_months"):
            if approach.startswith("A"):
                use = d[complete.groupby(d["district_key"]).transform("all")]
            else:
                use = d[complete.groupby([d["state"], d["month"]]).transform("all")]
            for (st, m), grp in use.groupby(["state", "month"]):
                if base in r1.RATIOS:
                    num, den = r1.RATIOS[base]
                    nsum, dsum = r1.compute(grp, num).sum(), r1.compute(grp, den).sum()
                    val = 100 * nsum / dsum if dsum > 0 else np.nan
                else:
                    nsum, dsum, val = r1.compute(grp, base).sum(), np.nan, r1.compute(grp, base).sum()
                rows.append({"approach": approach, "outcome": name, "state": st, "month": m,
                             "treated": int(st == TREATED), "post_jul": int(m >= POST_START),
                             "numerator": nsum, "denominator": dsum, "value": val,
                             "districts_used": grp["district_key"].nunique(), "districts_in_state": nd[st]})
    return d, pd.DataFrame(rows)


def main():
    lines = ["# Round-2 build checks\n"]
    for w, start in WINDOWS.items():
        d, sp = build(start)
        months = sorted(d.month.unique())
        pre = [m for m in months if m < TRANSITION]
        post = [m for m in months if m >= POST_START]
        ok = {
            "treated only Telangana": set(d.loc[d.treated == 1, "state"]) == {TREATED},
            "June 2017 and March 2020 excluded": TRANSITION not in months and "2020-03" not in months,
            f"window starts {start}, ends {END}": months[0] == start and months[-1] == END,
            "post starts July 2017 (32 months)": post[0] == POST_START and len(post) == 32,
            "no duplicate district-months": not d.duplicated(["state", "district_key", "month"]).any(),
            "10 Telangana + 13 Andhra districts, every month": (d.groupby("state").district_key.nunique().to_dict()
                                                             == {TREATED: 10, CONTROL: 13})
                                                            and (d.groupby("district_key").month.nunique() == len(months)).all(),
        }
        lines.append(f"## Window {w}: {months[0]}..{months[-1]}, pre {len(pre)} months ({pre[0]}..{pre[-1]}), "
                     f"post {len(post)} months\n")
        for k, v in ok.items():
            lines.append(f"- [{'PASS' if v else 'FAIL'}] {k}")
            if not v:
                raise SystemExit(f"{w}: check failed: {k}")
        lines.append("\n| outcome | approach | TG months | AP months | TG districts | AP districts | TG pre months |")
        lines.append("|---|---|---|---|---|---|---|")
        for (o, a), s in sp.groupby(["outcome", "approach"], sort=False):
            tg, apx = s[s.state == TREATED], s[s.state == CONTROL]
            lines.append(f"| {o} | {a} | {len(tg)} | {len(apx)} | {tg.districts_used.min() if len(tg) else 0} | "
                         f"{apx.districts_used.min() if len(apx) else 0} | {int((tg.month < TRANSITION).sum())} |")
        lines.append("")
        d.to_csv(os.path.join(OUT, f"district_panel_{w}.csv"), index=False)
        sp.to_csv(os.path.join(OUT, f"state_panel_{w}.csv"), index=False)
        print(f"{w}: {len(d)} district-months, state panel {len(sp)} rows, pre {len(pre)} / post {len(post)} months")
    with open(os.path.join(OUT, "checks_build.md"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
