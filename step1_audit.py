"""
step1_audit.py
Step 1: data inventory and preliminary audit. No regressions, no treatment
effects, no values changed or filled.

1. Organises the raw files: copies each into data_by_state/<State>/ as
   "<fy>_<original name>", verifies the copy byte-for-byte (SHA-256) and makes
   it read-only. The original year folders are not touched.
2. Audits the main dataset final/<state>_2014_20.csv (districts exactly as
   reported in the HMIS files; missing = empty cell).

Outputs (step1_audit/):
  step1_audit.xlsx        all tables below, one sheet each
  inventory.csv           one row per state x financial year
  raw_files.csv           every raw file: original path, copy path, format, size, SHA-256
  district_names.csv      every district name per state, years present, notes
  month_coverage.csv      state x month: districts in data / reporting each variable
  missing_report.csv      state x variable: missing as reported, filled (home deliveries), missing after
                          filling, zero, positive (all years and by year); total_deliveries before/after filling
  home_imputation.csv     copy of final/audit/home_imputation.csv (every filled home-delivery value)
  missing_june2017.csv    state x variable x month, 2016-10 .. 2018-03
  zeros.csv               every zero value, with the district's typical level
  unusual_observations.csv  district-months and state-months needing investigation
  flag_clusters.csv       state x month x variable with many districts flagged at once
  reporting_changes.csv   district x variable episodes of starting/stopping/gaps in reporting
The written findings are in step1_audit/step1_report.md (prepared from these tables).
Run:  python3 step1_audit.py
"""

import collections
import hashlib
import os
import shutil
import stat
import statistics
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT)
import hmis_common as hc                                   # noqa: E402
import build_final as bf                                   # noqa: E402

OUT = os.path.join(ROOT, "step1_audit")
BY_STATE = os.path.join(ROOT, "data_by_state")
FYS = ("2014-15", "2015-16", "2016-17", "2017-18", "2018-19", "2019-20")
VARS = hc.COUNT_COLUMNS            # the five variables
ROLE = {"Telangana": "treated", "Andhra Pradesh": "control", "Karnataka": "control", "Maharashtra": "control"}

# unusual-value rule (district level): compare each value with the median of the
# same district's non-missing values in the 6 months before and 6 months after.
WINDOW = 6
MIN_NEIGHBOURS = 6
RATIO = 2.0                        # flag if value >= 2 x reference or <= 0.5 x reference
FLOOR = {"public_deliveries": 100, "private_deliveries": 100, "public_cs": 50, "private_cs": 50,
         "home_deliveries": 30}    # ...and the absolute gap is at least this many cases
ZERO_REF = 20                      # a zero is suspicious if the district's reference level is >= 20
STATE_DEV = 0.25                   # state total differs from its +/-6 month median by >= 25%
SPLIT_MONTHS = ("2016-04", "2017-04")   # Telangana reporting-structure changes (district reorganisation)


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


# ---------------------------------------------------------------------------
# generic xlsx sheet (numbers stay numbers, None -> blank)
# ---------------------------------------------------------------------------

def table_sheet_xml(columns, rows):
    widths = [min(60, max(10, len(c) + 2, *(len(str(r.get(c, ""))) + 2 for r in rows[:500]))) for c in columns]
    cols = "".join(f'<col min="{i + 1}" max="{i + 1}" width="{w}" customWidth="1"/>' for i, w in enumerate(widths))
    out = [bf._sheet_open(f"A1:{bf._col_letter(len(columns) - 1)}{len(rows) + 1}", cols, True)]
    out.append('<row r="1">' + "".join(bf._str_cell(f"{bf._col_letter(j)}1", c, 1) for j, c in enumerate(columns)) + "</row>")
    for i, r in enumerate(rows, start=2):
        cells = []
        for j, c in enumerate(columns):
            v = r.get(c)
            ref = f"{bf._col_letter(j)}{i}"
            if v is None or v == "":
                continue
            if isinstance(v, bool):
                v = str(v)
            if isinstance(v, (int, float)):
                cells.append(f'<c r="{ref}"><v>{repr(float(v)) if isinstance(v, float) else v}</v></c>')
            else:
                cells.append(bf._str_cell(ref, str(v)))
        out.append(f'<row r="{i}">' + "".join(cells) + "</row>")
    out.append("</sheetData></worksheet>")
    return "".join(out)


def write_table(name, columns, rows, sheets):
    hc.write_plain_csv([{c: ("" if r.get(c) is None else r.get(c)) for c in columns} for r in rows],
                       os.path.join(OUT, name + ".csv"), columns)
    sheets.append((name, columns, rows))


# ---------------------------------------------------------------------------

def organise_raw():
    rows = []
    for fy in FYS:
        folder = os.path.join(ROOT, hc.fy_folder(fy))
        for state in hc.STATES:
            src = hc.find_state_file(folder, state)
            dst_dir = os.path.join(BY_STATE, state)
            os.makedirs(dst_dir, exist_ok=True)
            dst = os.path.join(dst_dir, f"{fy}_{os.path.basename(src)}")
            h_src = sha256(src)
            if not (os.path.exists(dst) and sha256(dst) == h_src):
                if os.path.exists(dst):
                    os.chmod(dst, stat.S_IRUSR | stat.S_IWUSR)
                shutil.copy2(src, dst)
            h_dst = sha256(dst)
            if h_dst != h_src:
                raise hc.StopError(f"copy differs from original: {src}")
            os.chmod(dst, stat.S_IRUSR | stat.S_IRGRP | stat.S_IROTH)       # read-only copy
            rows.append({"state": state, "role": ROLE[state], "fy": fy,
                         "original_file": os.path.relpath(src, ROOT), "copy_in_state_folder": os.path.relpath(dst, ROOT),
                         "detected_format": hc.sniff_format(src), "extension": os.path.splitext(src)[1],
                         "bytes": os.path.getsize(src), "sha256": h_src, "copy_identical": "yes"})
    return rows


def load_final():
    """Audit uses REPORTED values: home deliveries filled by imputation in final/ are treated as
    missing here (they are not HMIS reports). The filled rows are returned separately."""
    data, filled = {}, {}
    for s in hc.STATES:
        header, txt, typed = bf.read_final_typed(bf.final_path(s, "csv"))
        filled[s] = typed
        reported = []
        for r in typed:
            q = dict(r)
            if q.get(bf.IMPUTED_FLAG) == 1:
                q[bf.HOME] = None
            reported.append(q)
        data[s] = (header, txt, reported)
    return data, filled


def series_flags(state, rows):
    """District-level unusual values for the five variables."""
    flags = []
    by = collections.defaultdict(dict)
    for r in rows:
        by[r["district_key"]][r["time_index"]] = r
    for dk, ser in by.items():
        for v in VARS:
            for t, r in ser.items():
                x = r[v]
                if x is None:
                    continue
                neigh = [ser[u][v] for u in range(t - WINDOW, t + WINDOW + 1)
                         if u != t and u in ser and ser[u][v] is not None]
                if len(neigh) < MIN_NEIGHBOURS:
                    continue
                ref = statistics.median(neigh)
                kind = None
                if x == 0 and ref >= ZERO_REF:
                    kind = "zero in an active series"
                elif ref > 0 and x >= RATIO * ref and x - ref >= FLOOR[v]:
                    kind = "spike"
                elif x <= ref / RATIO and ref - x >= FLOOR[v]:
                    kind = "drop"
                if kind:
                    flags.append({"level": "district", "state": state, "district": r["district"], "district_key": dk,
                                  "month": r["month"], "variable": v, "value": x, "reference_median": ref,
                                  "ratio": round(x / ref, 3) if ref else None, "type": kind})
    return flags


def split_related(f):
    """Telangana changes caused by the 2016 district reorganisation (excluded from investigation by instruction)."""
    if f["state"] != "Telangana" or f["district_key"] == "HYDERABAD":
        return False                    # state-level rows have district_key "" and are covered below
    y, m = hc.parse_month(f["month"])
    t = hc.time_index(f["month"])
    near = any(abs(t - hc.time_index(s)) <= 1 for s in SPLIT_MONTHS)
    return near


def main():
    os.makedirs(OUT, exist_ok=True)
    sheets = []
    print("Organising raw files by state ...", flush=True)
    raw = organise_raw()
    data, filled = load_final()

    # ---------------- inventory -----------------
    import csv as _csv
    labels = {}
    for d in ("first_block", "last_block"):
        with open(os.path.join(ROOT, d, "audit", "label_map.csv"), encoding="utf-8") as fh:
            for r in _csv.DictReader(fh):
                labels.setdefault((r["state"], r["fy"]), set()).add(r["output_column"])
    inv = []
    for s in hc.STATES:
        _, txt, typed = data[s]
        for fy in FYS:
            rs = [r for r in typed if r["fy"] == fy]
            f = next(x for x in raw if x["state"] == s and x["fy"] == fy)
            ds = {r["district_key"] for r in rs}
            with_data = {r["district_key"] for r in rs if any(r[v] is not None for v in VARS)}
            inv.append({"state": s, "role": ROLE[s], "fy": fy, "raw_file": f["original_file"],
                        "detected_format": f["detected_format"],
                        "hmis_format": "pre-2017 (one value per month)" if fy < "2017-18" else
                        "revised 2017 (Total/Public/Private/Urban/Rural per month)",
                        "districts_in_data": len(ds), "districts_with_any_value": len(with_data),
                        "district_months": len(rs), "first_month": min(r["month"] for r in rs),
                        "last_month": max(r["month"] for r in rs),
                        "variables_available": len(labels.get((s, fy), set())),
                        **{f"{v}_reported_%": round(100 * sum(r[v] is not None for r in rs) / len(rs), 1) for v in VARS}})
    write_table("inventory", list(inv[0]), inv, sheets)
    write_table("raw_files", list(raw[0]), raw, sheets)

    # ---------------- structure checks -----------------
    struct = {}
    for s in hc.STATES:
        header, txt, typed = data[s]
        keys = [(r["district_key"], r["month"]) for r in typed]
        struct[s] = {
            "rows": len(typed),
            "duplicates": len(keys) - len(set(keys)),
            "month_format_ok": all(len(r["month"]) == 7 and r["month"][4] == "-" for r in txt),
            "fy_matches_month": all(r["fy"] == hc.fy_of_month(r["month"]) for r in typed),
            "months": len({r["month"] for r in typed}),
            "variables_present": all(v in header for v in VARS),
            "rows_no_values": sum(all(r[v] is None for v in VARS) for r in typed),
        }

    # ---------------- district names -----------------
    names = []
    for s in hc.STATES:
        _, _, typed = data[s]
        by = collections.defaultdict(list)
        for r in typed:
            by[r["district_key"]].append(r)
        all_fy = set(FYS)
        for k, rs in sorted(by.items()):
            fys = sorted({r["fy"] for r in rs})
            spell = sorted({r["district"] for r in rs})
            with_data = [r for r in rs if any(r[v] is not None for v in VARS)]
            note = []
            if len(spell) > 1:
                note.append("spelled differently across years: " + " / ".join(spell))
            if set(fys) != all_fy:
                note.append("not present in every year")
            if len(with_data) < len(rs):
                note.append(f"{len(rs) - len(with_data)} months with no value for any variable")
            names.append({"state": s, "district_key": k, "district_as_in_files": "; ".join(spell),
                          "years_present": " ".join(fys), "months_in_data": len(rs),
                          "months_with_any_value": len(with_data),
                          "first_month_with_value": with_data[0]["month"] if with_data else "",
                          "last_month_with_value": with_data[-1]["month"] if with_data else "",
                          "note": "; ".join(note)})
    write_table("district_names", list(names[0]), names, sheets)

    # ---------------- month coverage -----------------
    cov = []
    for s in hc.STATES:
        _, _, typed = data[s]
        by = collections.defaultdict(list)
        for r in typed:
            by[r["month"]].append(r)
        prev = None
        for m in sorted(by):
            rs = by[m]
            row = {"state": s, "month": m, "fy": rs[0]["fy"], "districts_in_data": len(rs),
                   "districts_with_any_value": sum(any(r[v] is not None for v in VARS) for r in rs)}
            for v in VARS:
                row[f"reporting_{v}"] = sum(r[v] is not None for r in rs)
            row["change_vs_previous_month"] = "" if prev is None else "; ".join(
                f"{v} {row[f'reporting_{v}'] - prev[f'reporting_{v}']:+d}" for v in VARS
                if row[f"reporting_{v}"] != prev[f"reporting_{v}"])
            cov.append(row)
            prev = row
    write_table("month_coverage", list(cov[0]), cov, sheets)

    # ---------------- missing / zero report -----------------
    miss = []
    for s in hc.STATES:
        _, _, typed = data[s]
        for period in ("all years",) + FYS:
            rs = typed if period == "all years" else [r for r in typed if r["fy"] == period]
            fs = filled[s] if period == "all years" else [r for r in filled[s] if r["fy"] == period]
            for v in VARS + ("total_deliveries",):
                n = len(rs)
                if v == "total_deliveries":     # as reported = without filled home deliveries
                    nm = sum(r["public_deliveries"] is None or r["private_deliveries"] is None or r[bf.HOME] is None
                             for r in rs)
                    nz = sum(r[v] == 0 for r in fs if r.get(bf.IMPUTED_FLAG) != 1)
                else:
                    nm = sum(r[v] is None for r in rs)
                    nz = sum(r[v] == 0 for r in rs)
                n_after = sum(r[v] is None for r in fs)
                miss.append({"state": s, "period": period, "variable": v, "district_months": n,
                             "missing_as_reported": nm, "missing_as_reported_%": round(100 * nm / n, 1),
                             "filled_by_home_imputation": nm - n_after,
                             "missing_after_filling": n_after, "missing_after_filling_%": round(100 * n_after / n, 1),
                             "zero_reported": nz, "zero_%": round(100 * nz / n, 1), "positive_reported": n - nm - nz})
    write_table("missing_report", list(miss[0]), miss, sheets)
    with open(os.path.join(ROOT, "final", "audit", "home_imputation.csv"), encoding="utf-8") as fh:
        imp = list(_csv.DictReader(fh))
    for r in imp:
        for c in ("imputed_home_deliveries", "months_averaged"):
            r[c] = int(r[c])
        r["exact_mean"] = float(r["exact_mean"])
    write_table("home_imputation", list(imp[0]), imp, sheets)

    jun = []
    window = [m for m in sorted({r["month"] for r in data["Telangana"][2]}) if "2016-10" <= m <= "2018-03"]
    jun_summary = []
    for s in hc.STATES:
        _, _, typed = data[s]
        for v in VARS:
            row = {"state": s, "variable": v}
            for m in window:
                row[m] = sum(r[v] is None for r in typed if r["month"] == m)
            jun.append(row)
            inside = [r for r in typed if "2017-04" <= r["month"] <= "2017-09"]
            outside = [r for r in typed if not "2017-04" <= r["month"] <= "2017-09"]
            jun_summary.append({"state": s, "variable": v,
                                "missing_%_Apr-Sep_2017": round(100 * sum(r[v] is None for r in inside) / len(inside), 1),
                                "missing_%_other_months": round(100 * sum(r[v] is None for r in outside) / len(outside), 1),
                                "missing_%_Apr-May_2017": round(100 * sum(r[v] is None for r in typed if r["month"] in ("2017-04", "2017-05")) /
                                                               sum(1 for r in typed if r["month"] in ("2017-04", "2017-05")), 1),
                                "missing_%_Jun-Jul_2017": round(100 * sum(r[v] is None for r in typed if r["month"] in ("2017-06", "2017-07")) /
                                                               sum(1 for r in typed if r["month"] in ("2017-06", "2017-07")), 1)})
    write_table("missing_june2017", ["state", "variable"] + window, jun, sheets)
    write_table("missing_june2017_summary", list(jun_summary[0]), jun_summary, sheets)

    # ---------------- zeros -----------------
    zeros = []
    for s in hc.STATES:
        _, _, typed = data[s]
        by = collections.defaultdict(list)
        for r in typed:
            by[r["district_key"]].append(r)
        for k, rs in by.items():
            for v in VARS:
                vals = [r[v] for r in rs if r[v] is not None]
                med = statistics.median(vals) if vals else None
                for r in rs:
                    if r[v] == 0:
                        zeros.append({"state": s, "district": r["district"], "district_key": k, "month": r["month"],
                                      "variable": v, "district_median_all_months": med,
                                      "assessment": "plausible true zero (district usually low)" if med is not None and med < ZERO_REF
                                      else "suspicious (district usually reports >= 20)"})
    zeros.sort(key=lambda z: (z["state"], z["variable"], z["district_key"], z["month"]))
    write_table("zeros", ["state", "district", "district_key", "month", "variable", "district_median_all_months", "assessment"],
                zeros, sheets)

    # ---------------- unusual observations -----------------
    unusual = []
    for s in hc.STATES:
        unusual += series_flags(s, data[s][2])
    # logical inconsistency: C-sections exceed deliveries
    for s in hc.STATES:
        for r in data[s][2]:
            for cs, dl in (("public_cs", "public_deliveries"), ("private_cs", "private_deliveries")):
                if r[cs] is not None and r[dl] is not None and r[cs] > r[dl]:
                    unusual.append({"level": "district", "state": s, "district": r["district"], "district_key": r["district_key"],
                                    "month": r["month"], "variable": cs, "value": r[cs], "reference_median": r[dl],
                                    "ratio": round(r[cs] / r[dl], 3) if r[dl] else None,
                                    "type": f"C-sections exceed deliveries ({dl} = {r[dl]})"})
    # state-month totals over a balanced set: districts reporting the variable in this month and in
    # every month of the +/-6 window, so changes in how many districts report cannot create a flag
    for s in hc.STATES:
        typed = data[s][2]
        months = sorted({r["month"] for r in typed})
        val = {(r["district_key"], r["month"]): r for r in typed}
        dks = sorted({r["district_key"] for r in typed})
        for v in VARS:
            for i, m in enumerate(months):
                win = [months[j] for j in range(max(0, i - WINDOW), min(len(months), i + WINDOW + 1))]
                bal = [k for k in dks if all((k, w) in val and val[(k, w)][v] is not None for w in win)]
                if len(bal) < 3:
                    continue
                tot = {w: sum(val[(k, w)][v] for k in bal) for w in win}
                ref = statistics.median([tot[w] for w in win if w != m])
                if ref and abs(tot[m] - ref) / ref >= STATE_DEV and abs(tot[m] - ref) >= 5 * FLOOR[v]:
                    unusual.append({"level": "state total", "state": s, "district": "", "district_key": "", "month": m,
                                    "variable": v, "value": tot[m], "reference_median": ref,
                                    "ratio": round(tot[m] / ref, 3),
                                    "type": f"state total {'high' if tot[m] > ref else 'low'} "
                                            f"(same {len(bal)} districts in all {len(win)} months compared)"})
    for u in unusual:
        near_split = any(abs(hc.time_index(u["month"]) - hc.time_index(m)) <= 1 for m in SPLIT_MONTHS)
        u["split_related"] = "yes (ignored per instruction)" if (
            (u["level"] == "district" and split_related(u))
            or (u["level"] == "state total" and u["state"] == "Telangana" and near_split)) else ""
        u["investigate"] = "no" if u["split_related"] else "yes"
    unusual.sort(key=lambda u: (u["investigate"] != "yes", u["state"], u["level"], u["variable"], u["district_key"], u["month"]))
    ucols = ["investigate", "level", "state", "district", "district_key", "month", "variable", "value",
             "reference_median", "ratio", "type", "split_related"]
    write_table("unusual_observations", ucols, unusual, sheets)

    # clusters: months where many districts of a state are flagged for the same variable
    rep_n = {(c["state"], c["month"]): c for c in cov}
    clus = collections.Counter((u["state"], u["month"], u["variable"]) for u in unusual
                               if u["investigate"] == "yes" and u["level"] == "district"
                               and u["type"] in ("spike", "drop", "zero in an active series"))
    clusters = []
    for (s, m, v), n in sorted(clus.items()):
        n_rep = rep_n[(s, m)][f"reporting_{v}"]
        if n >= 3 and n / max(n_rep, 1) >= 0.10:
            kinds = collections.Counter(u["type"] for u in unusual if u["state"] == s and u["month"] == m
                                        and u["variable"] == v and u["level"] == "district")
            clusters.append({"state": s, "month": m, "variable": v, "districts_flagged": n,
                             "districts_reporting": n_rep, "flagged_%": round(100 * n / n_rep, 1),
                             "types": "; ".join(f"{k} {c}" for k, c in kinds.most_common())})
    write_table("flag_clusters", ["state", "month", "variable", "districts_flagged", "districts_reporting", "flagged_%", "types"],
                clusters, sheets)

    # ---------------- reporting changes -----------------
    changes = []
    for s in hc.STATES:
        _, _, typed = data[s]
        by = collections.defaultdict(list)
        for r in typed:
            by[r["district_key"]].append(r)
        for k, rs in by.items():
            for v in VARS:
                flags = [r[v] is not None for r in rs]
                if all(flags):
                    continue
                if not any(flags):
                    changes.append({"state": s, "district": rs[0]["district"], "district_key": k, "variable": v,
                                    "pattern": "never reported", "from_month": rs[0]["month"], "to_month": rs[-1]["month"],
                                    "months_missing": len(rs)})
                    continue
                i = 0
                while i < len(rs):
                    if flags[i]:
                        i += 1
                        continue
                    j = i
                    while j < len(rs) and not flags[j]:
                        j += 1
                    pat = "not yet reporting" if i == 0 else ("stops reporting" if j == len(rs) else "gap")
                    changes.append({"state": s, "district": rs[i]["district"], "district_key": k, "variable": v,
                                    "pattern": pat, "from_month": rs[i]["month"], "to_month": rs[j - 1]["month"],
                                    "months_missing": j - i})
                    i = j
    for c in changes:
        c["split_related"] = ("yes (ignored per instruction)" if c["state"] == "Telangana" and c["district_key"] != "HYDERABAD"
                              and c["from_month"] >= "2015-04" and c["to_month"] <= "2017-03"
                              and c["months_missing"] >= 12 else "")
    write_table("reporting_changes", ["state", "district", "district_key", "variable", "pattern", "from_month", "to_month",
                                      "months_missing", "split_related"], changes, sheets)

    # ---------------- workbook -----------------
    bf.write_xlsx(os.path.join(OUT, "step1_audit.xlsx"),
                  [(n[:31], table_sheet_xml(c, r)) for n, c, r in sheets])
    return raw, inv, struct, names, cov, miss, jun_summary, zeros, unusual, changes


if __name__ == "__main__":
    try:
        res = main()
    except hc.StopError as e:
        print("\nSTOPPED:\n" + str(e), file=sys.stderr)
        sys.exit(1)
    raw, inv, struct, names, cov, miss, jun_summary, zeros, unusual, changes = res
    print("raw copies:", len(raw), "| structure:", struct)
    print("unusual:", collections.Counter((u["investigate"], u["level"], u["type"].split(" (")[0]) for u in unusual))
    print("zeros:", collections.Counter((z["state"], z["variable"], z["assessment"][:10]) for z in zeros))
    print("reporting changes:", collections.Counter((c["state"], c["pattern"], c["split_related"][:3]) for c in changes))
