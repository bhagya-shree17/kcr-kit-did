"""
build_first_block.py
Builds district-month CSVs for 2014-15, 2015-16 and 2016-17 (first block)
for Telangana, Andhra Pradesh, Karnataka and Maharashtra, plus audit files.

All rules (months, NA, district_key, constructed variables, column order,
CSV writing, parsing, generic checks) come from hmis_common.py. This file
only holds what is specific to this block: which years, the expected row
counts, and the Telangana reference values of check 8.

Raw files are opened read-only and never modified.
Run:  python3 build_first_block.py
"""

import os
import random
import sys
import traceback

import hmis_common as hc

ROOT = os.path.dirname(os.path.abspath(__file__))
OUT_DIR = os.path.join(ROOT, "first_block")
AUDIT_DIR = os.path.join(OUT_DIR, "audit")
BLOCK_FYS = ("2014-15", "2015-16", "2016-17")
BLOCK_FIRST_MONTH, BLOCK_LAST_MONTH = "2014-04", "2017-03"
FILE_SUFFIX = "2014_17"
EXPECTED_ROWS = {"Telangana": 864, "Andhra Pradesh": 468, "Karnataka": 1080, "Maharashtra": 1260}
SPOT_CHECK_CELLS = 20
SPOT_CHECK_SEED = 20140401


def out_path(state):
    return os.path.join(OUT_DIR, f"{hc.STATE_OUTPUT_STEM[state]}_{FILE_SUFFIX}.csv")


class Report:
    def __init__(self):
        self.lines = []          # (number, title, status, detail)

    def add(self, num, title, status, detail):
        self.lines.append((num, title, status, detail))
        print(f"[check {num}] {status}: {title}")

    def write(self, path, stopped=None, extra=""):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write("# First block (2014-15 to 2016-17) checks\n\n")
            if stopped:
                fh.write("## STOPPED\n\nProcessing stopped before all checks ran:\n\n```\n"
                         f"{stopped}\n```\n\n")
            fh.write("| # | Check | Status |\n|---|---|---|\n")
            self.lines.sort(key=lambda x: x[0])
            for num, title, status, _ in self.lines:
                fh.write(f"| {num} | {title} | {status} |\n")
            fh.write("\n## Details\n\n")
            for num, title, status, detail in self.lines:
                fh.write(f"### {num}. {title}\n\n**{status}**\n\n{detail}\n\n")
            if extra:
                fh.write(extra)


def verify_titles(path, state, fy, titles):
    """The SAS report titles name the state and the year; they must agree with the folder."""
    st = [t for t in titles if "report for -" in t.lower()]
    yr = [t for t in titles if "figures for -" in t.lower()]
    notes = []
    if st:
        got = st[0].split("-", 1)[1].strip()
        if got.lower() != state.lower():
            raise hc.StopError(f"{path}: title names state {got!r}, expected {state!r}")
        notes.append(f"title state={got}")
    else:
        notes.append("no state title")
    if yr:
        got = yr[0].split("-", 1)[1].strip()
        if got != hc.fy_folder(fy):
            raise hc.StopError(f"{path}: title names year {got!r}, expected {hc.fy_folder(fy)!r}")
        notes.append(f"title year={got}")
    else:
        notes.append("no year title")
    return "; ".join(notes)


def main(rep):
    os.makedirs(AUDIT_DIR, exist_ok=True)

    # ---- locate all 12 inputs before parsing anything (stop if any missing)
    files = {}
    for fy in BLOCK_FYS:
        for state in hc.STATES:
            files[(state, fy)] = hc.find_state_file(os.path.join(ROOT, hc.fy_folder(fy)), state)
    print("All 12 input files found.")

    rows_by_state = {}
    exceptions = []
    label_map, district_list, file_diag = [], [], []
    for state in hc.STATES:
        state_rows = []
        for fy in BLOCK_FYS:
            path = files[(state, fy)]
            rel = os.path.relpath(path, ROOT)
            fmt = hc.sniff_format(path)
            print(f"Parsing {rel} (detected format: {fmt}) ...", flush=True)
            ext = hc.extract_items(path, state, fy)
            title_note = verify_titles(rel, state, fy, ext["diag"]["titles"])
            rows = hc.rows_from_extraction(state, fy, ext)
            state_rows += rows

            # per-file raw checks (need the annual Total and component items)
            exceptions += hc.check_annual_totals(state, fy, ext)
            exceptions += hc.check_component_sums(state, fy, ext)
            exceptions += hc.check_negative([], state, [(fy, ext)])
            for e in ext["excluded"]:
                exceptions.append({"check": "excluded_non_district_row", "state": state, "fy": fy,
                                   "district": e["district"], "district_key": hc.district_key(e["district"]),
                                   "month": "", "column": "", "code": e["code"], "value": "", "expected": "",
                                   "detail": f"sheet {e['sheet']} row {e['row']} excluded"})

            for col, code, _ in hc.OUTPUT_ITEMS:
                seen = {}
                for d in ext["districts"]:
                    info = ext["items"][d][code]
                    k = (info["raw_label"], info["sheet"])
                    seen[k] = seen.get(k, 0) + 1
                for (lab, sheet), n in seen.items():
                    label_map.append({"state": state, "fy": fy, "output_column": col, "code": code,
                                      "raw_label": lab, "sheet": sheet, "n_districts": n})
            for d in ext["districts"]:
                district_list.append({"state": state, "fy": fy, "district": d,
                                      "district_key": hc.district_key(d)})
            dg = ext["diag"]
            file_diag.append({
                "file": rel, "state": state, "fy": fy, "format": fmt, "encoding": dg["encoding"],
                "bytes": dg["bytes"], "sheets": "; ".join(f"{n}: {s}" for n, s in ext["sheets_seen"]),
                "raw_tr": dg["raw_tr_tags"], "parsed_rows": dg["parsed_rows"],
                "tables_open": dg["raw_table_open"], "tables_close": dg["raw_table_close"],
                "ends_html": dg["ends_with_html_close"], "bad_width": dg["bad_width_rows"],
                "data_rows": dg["data_rows"], "structural_rows": dg["structural_rows"],
                "districts": len(ext["districts"]), "excluded_rows": len(ext["excluded"]),
                "non_integer_other": dg["non_integer_values_other_items"], "titles": title_note,
                "out_rows": len(rows),
            })
            del ext   # one file at a time
        rows_by_state[state] = hc.sort_rows(state_rows)

    # ---- check 1: files parsed fully
    bad = [f for f in file_diag if not (
        f["format"] == "html" and f["raw_tr"] == f["parsed_rows"]
        and f["tables_open"] == f["tables_close"] and f["ends_html"] and f["bad_width"] == 0
        and f["data_rows"] > 0 and f["out_rows"] == 12 * f["districts"])]
    tbl = "| file | format | enc | sheets | `<tr>` in raw | rows parsed | data rows | caption rows | districts | excluded | non-integer cells (other items) | titles |\n|---|---|---|---|---|---|---|---|---|---|---|---|\n"
    for f in file_diag:
        tbl += (f"| {f['file']} | {f['format']} | {f['encoding']} | {f['sheets']} | {f['raw_tr']} | "
                f"{f['parsed_rows']} | {f['data_rows']} | {f['structural_rows']} | {f['districts']} | "
                f"{f['excluded_rows']} | {f['non_integer_other']} | {f['titles']} |\n")
    detail = ("Every file: format detected from first bytes, decoded strictly with its declared charset, "
              "every `<tr>` in the raw text parsed into a row, every `<table>` closed, file ends with `</html>`, "
              "no row of unexpected width, every row after the header is either a data row or a blank caption row, "
              "every district has each of the 11 items (5 output + 6 check items) exactly once with matching code "
              "and label, and the SAS title names the expected state and year.\n\n" + tbl)
    if bad:
        rep.add(1, "All 12 files parsed fully", "FAIL", detail + f"\nFailed: {[b['file'] for b in bad]}")
        raise hc.StopError(f"Check 1 failed for {[b['file'] for b in bad]}")
    rep.add(1, "All 12 files parsed fully", "PASS", detail)

    # ---- write outputs
    for state in hc.STATES:
        hc.write_csv(rows_by_state[state], out_path(state))
    print("Wrote 4 CSVs.")

    # ---- check 2: duplicates
    dups = hc.check_no_duplicates(rows_by_state)
    if dups:
        rep.add(2, "No duplicate state-district_key-month rows", "FAIL", f"{len(dups)} duplicates: {dups[:20]}")
        raise hc.StopError(f"Duplicate rows: {dups[:20]}")
    rep.add(2, "No duplicate state-district_key-month rows", "PASS",
            "0 duplicate (state, district_key, month) keys across all four files.")

    # ---- check 3: 12 months per district-fy and expected row counts
    bad_m = hc.check_months_complete(rows_by_state)
    out_of_range = [(s, r["month"]) for s, rs in rows_by_state.items() for r in rs
                    if not BLOCK_FIRST_MONTH <= r["month"] <= BLOCK_LAST_MONTH]
    lines = ["| state | rows | expected | difference | districts 2014-15 | 2015-16 | 2016-17 |",
             "|---|---|---|---|---|---|---|"]
    row_diff = False
    for s in hc.STATES:
        n = len(rows_by_state[s])
        per = [sum(1 for d in district_list if d["state"] == s and d["fy"] == fy) for fy in BLOCK_FYS]
        diff = n - EXPECTED_ROWS[s]
        row_diff |= diff != 0
        lines.append(f"| {s} | {n} | {EXPECTED_ROWS[s]} | {diff:+d} | {per[0]} | {per[1]} | {per[2]} |")
        if diff:
            exceptions.append({"check": "3_row_count", "state": s, "fy": "", "district": "", "district_key": "",
                               "month": "", "column": "", "code": "", "value": n,
                               "expected": EXPECTED_ROWS[s], "detail": "row count differs from expected"})
    detail = ("\n".join(lines) + f"\n\nDistrict-fy groups without exactly the 12 months: {len(bad_m)}. "
              f"Rows outside {BLOCK_FIRST_MONTH}..{BLOCK_LAST_MONTH}: {len(out_of_range)}.\n\n"
              "Note: Telangana's 2014-15 file has 10 districts; its 2015-16 and 2016-17 files have 31. "
              "Districts are not mapped or merged, so district_keys are unbalanced across years "
              "(e.g. WARANGAL appears only in 2014-15, WARANGAL URBAN / WARANGAL RURAL only in 2015-16 and 2016-17).")
    if bad_m or out_of_range:
        rep.add(3, "12 months per district per fy; expected row counts", "FAIL", detail)
        raise hc.StopError(f"Incomplete months: {bad_m[:20]} / out of range: {out_of_range[:5]}")
    rep.add(3, "12 months per district per fy; expected row counts",
            "PASS (row-count differences reported)" if row_diff else "PASS", detail)

    # ---- check 4 and 5 (computed per file above)
    for num, key, title in ((4, "4_annual_total", "12 months sum to the file's annual Total (NA treated as missing)"),
                            (5, "5_component_sum", "3.1.5 = 3.1.1+...+3.1.4 and 2.1.1.c = 2.1.1.a + 2.1.1.b")):
        ex = [e for e in exceptions if e["check"] == key]
        by = {}
        for e in ex:
            k = (e["state"], e["fy"], e["code"])
            by[k] = by.get(k, 0) + 1
        det = (f"{len(ex)} mismatches (listed in exceptions.csv; values not changed)." +
               ("\n\n| state | fy | code | mismatches |\n|---|---|---|---|\n" +
                "".join(f"| {k[0]} | {k[1]} | {k[2]} | {n} |\n" for k, n in sorted(by.items())) if by else ""))
        rep.add(num, title, f"EXCEPTIONS REPORTED ({len(ex)})" if ex else "PASS", det)

    # ---- checks 6, 7, 9 on output rows
    all_rows = [r for s in hc.STATES for r in rows_by_state[s]]
    ex6 = hc.check_cs_le_deliveries(all_rows)
    exceptions += ex6
    by6 = {}
    for e in ex6:
        by6[(e["state"], e["column"])] = by6.get((e["state"], e["column"]), 0) + 1
    rep.add(6, "public_cs <= public_deliveries and private_cs <= private_deliveries",
            f"EXCEPTIONS REPORTED ({len(ex6)})" if ex6 else "PASS",
            f"{len(ex6)} district-months where C-sections exceed deliveries (values not changed). "
            + ", ".join(f"{k[0]} {k[1]}: {n}" for k, n in sorted(by6.items())))

    ex7 = hc.check_negative(all_rows, "", [])
    exceptions += ex7
    raw7 = [e for e in exceptions if e["check"] == "7_negative_raw_item"]
    n7 = len(ex7) + len(raw7)
    rep.add(7, "No negative values", f"EXCEPTIONS REPORTED ({n7})" if n7 else "PASS",
            f"Negative values in output count columns: {len(ex7)}. Negative raw values in the 11 items "
            f"(months and annual Total, after -1 -> NA): {len(raw7)}.")

    ex9 = hc.check_shares(all_rows)
    exceptions += ex9
    nf, worst = hc.check_float_share_sum(all_rows)
    c9 = {}
    for e in ex9:
        c9[e["check"]] = c9.get(e["check"], 0) + 1
    rate_above = {}
    for e in ex9:
        if e["check"] == "9_cs_rate_above_1":
            rate_above[(e["state"], e["column"])] = rate_above.get((e["state"], e["column"]), 0) + 1
    hard9 = sum(n for k, n in c9.items() if k in ("9_share_range", "9_share_sum"))
    det9 = (f"Shares outside 0..1: {c9.get('9_share_range', 0)}. "
            f"public+private > total (exact integer test, equivalent to share sum > 1): {c9.get('9_share_sum', 0)}. "
            f"Rows where the two stored floating-point shares add to more than 1.0 only through binary rounding: "
            f"{nf} (largest excess {worst:.3g}); not an error, reported for transparency.\n\n"
            f"C-section rates above 1 (reported, not changed): {c9.get('9_cs_rate_above_1', 0)} — "
            + (", ".join(f"{k[0]} {k[1]}: {n}" for k, n in sorted(rate_above.items())) or "none") + ".")
    rep.add(9, "Shares in 0..1, share sum <= 1, cs rates above 1 reported",
            "FAIL" if hard9 else (f"PASS (cs rates above 1 reported: {c9.get('9_cs_rate_above_1', 0)})"
                                  if c9.get('9_cs_rate_above_1') else "PASS"), det9)

    # ---- check 8: Telangana reference values (read back from the saved CSV)
    _, tg = hc.read_csv_text(out_path("Telangana"))
    adi = {t["month"]: t for t in tg if t["district"] == "Adilabad"}
    expect = {
        "2014-04": {"public_deliveries": "2424", "public_cs": "335", "home_deliveries": "436",
                    "private_deliveries": "NA", "total_deliveries": "NA", "public_delivery_share": "NA",
                    "private_delivery_share": "NA", "private_cs_rate": "NA", "treatment": "1", "post": "0",
                    "time_index": "1",
                    "public_cs_rate": hc.format_value(335 / 2424, "float")},
        "2014-09": {"public_deliveries": "2824", "public_cs": "388", "home_deliveries": "710",
                    "private_deliveries": "NA", "private_cs": "NA", "total_deliveries": "NA", "time_index": "6",
                    "public_cs_rate": hc.format_value(388 / 2824, "float")},
    }
    fails = []
    for m, kv in expect.items():
        if m not in adi:
            fails.append(f"Adilabad {m} row missing")
            continue
        for c, v in kv.items():
            if adi[m][c] != v:
                fails.append(f"Adilabad {m} {c}: got {adi[m][c]!r}, expected {v!r}")
    fy1 = [adi[m] for m in hc.fy_months("2014-15") if m in adi]
    for c, want in (("public_deliveries", 27724), ("public_cs", 4505), ("home_deliveries", 6595)):
        vals = [t[c] for t in fy1]
        if len(vals) != 12 or "NA" in vals or sum(int(v) for v in vals) != want:
            fails.append(f"Adilabad 2014-04..2015-03 sum {c}: got {vals}, expected total {want}")
    for m, num, den in (("2014-04", 335, 2424), ("2014-09", 388, 2824)):
        if m in adi and float(adi[m]["public_cs_rate"]) != num / den:
            fails.append(f"Adilabad {m} public_cs_rate {adi[m]['public_cs_rate']} != {num}/{den}")
    det8 = ("Read back from telangana_2014_17.csv. Adilabad 2014-04 public_cs_rate = "
            f"{adi.get('2014-04', {}).get('public_cs_rate')} (= 335/2424); 2014-09 = "
            f"{adi.get('2014-09', {}).get('public_cs_rate')} (= 388/2824). 2014-15 sums: public_deliveries "
            f"{sum(int(t['public_deliveries']) for t in fy1)}, public_cs {sum(int(t['public_cs']) for t in fy1)}, "
            f"home_deliveries {sum(int(t['home_deliveries']) for t in fy1)}.")
    if fails:
        rep.add(8, "Telangana reference values", "FAIL", det8 + "\n\n" + "\n".join(fails))
        raise hc.StopError("Check 8 failed:\n" + "\n".join(fails))
    rep.add(8, "Telangana reference values", "PASS", det8 + " All listed values match exactly.")

    # ---- check 10: recompute constructed columns from saved CSVs
    bad10 = []
    for s in hc.STATES:
        bad10 += hc.recompute_from_csv(out_path(s))
    if bad10:
        rep.add(10, "Constructed columns recomputed from saved CSVs", "FAIL", f"{len(bad10)} mismatches: {bad10[:20]}")
        raise hc.StopError(f"Check 10 failed: {bad10[:20]}")
    rep.add(10, "Constructed columns recomputed from saved CSVs", "PASS",
            f"All {len(hc.CONSTRUCTED_COLUMNS)} constructed columns in all {len(all_rows)} rows match the "
            "recalculation exactly as text, including NA positions.")

    # ---- check 11: treatment / post / fy / time_index
    bad11 = []
    for s in hc.STATES:
        bad11 += [(s,) + b for b in hc.check_identifiers(out_path(s))]
        _, rr = hc.read_csv_text(out_path(s))
        bad11 += [(s, i + 2, "post not 0 in this block", t["post"]) for i, t in enumerate(rr) if t["post"] != "0"]
        bad11 += [(s, i + 2, "treatment", t["treatment"]) for i, t in enumerate(rr)
                  if t["treatment"] != ("1" if s == "Telangana" else "0")]
        bad11 += [(s, i + 2, "state text", t["state"]) for i, t in enumerate(rr) if t["state"] != s]
    tests = [("2014-04", 1), ("2015-01", 10), ("2017-03", 36), ("2017-04", 37), ("2017-06", 39), ("2020-03", 72)]
    for m, want in tests:
        if hc.time_index(m) != want:
            bad11.append(("formula", m, hc.time_index(m), want))
    for m, want in (("2017-05", 0), ("2017-06", 1), ("2020-03", 1), ("2014-04", 0)):
        if hc.post_of_month(m) != want:
            bad11.append(("post rule", m, hc.post_of_month(m), want))
    if bad11:
        rep.add(11, "treatment, post, fy, time_index", "FAIL", f"{len(bad11)} problems: {bad11[:20]}")
        raise hc.StopError(f"Check 11 failed: {bad11[:20]}")
    rep.add(11, "treatment, post, fy, time_index", "PASS",
            "treatment is 1 only for Telangana; post is 0 in every row and equals the general rule "
            f"(1 from {hc.POLICY_START_MONTH}); fy matches month; time_index matches month. Formula test: "
            + ", ".join(f"{m}->{hc.time_index(m)}" for m, _ in tests)
            + "; post rule test: 2017-05->0, 2017-06->1.")

    # ---- check 12: identical columns, order, types
    bad12 = hc.check_schema([out_path(s) for s in hc.STATES])
    if bad12:
        rep.add(12, "Identical column names, order and types", "FAIL", f"{bad12[:20]}")
        raise hc.StopError(f"Check 12 failed: {bad12[:20]}")
    rep.add(12, "Identical column names, order and types", "PASS",
            "All four headers equal the shared column list; every cell parses as its schema type "
            "(integer: digits only; float: decimal with a point; NA allowed).")

    # ---- check 13: 20 random cells re-read through an independent code path
    rng = random.Random(SPOT_CHECK_SEED)
    col_code = {c: code for c, code, _ in hc.OUTPUT_ITEMS}
    picks = []
    per_state = SPOT_CHECK_CELLS // len(hc.STATES)
    for s in hc.STATES:
        _, rr = hc.read_csv_text(out_path(s))
        for _ in range(per_state):
            t = rr[rng.randrange(len(rr))]
            picks.append((s, t, rng.choice(hc.COUNT_COLUMNS)))
    idx_cache = {}
    res13, bad13 = [], []
    for s, t, c in sorted(picks, key=lambda p: (p[0], p[1]["fy"])):
        path = files[(s, t["fy"])]
        if path not in idx_cache:
            idx_cache.clear()          # one file in memory at a time
            idx_cache[path] = hc.IndependentHTMLIndex(path)
        y, mo = hc.parse_month(t["month"])
        month_name = hc.FY_MONTH_NAMES[(mo - 4) % 12]
        raw_val = idx_cache[path].cell(t["district"], col_code[c], month_name)
        ok = raw_val == t[c]
        res13.append((s, t["district"], t["month"], c, col_code[c], t[c], raw_val, ok))
        if not ok:
            bad13.append(res13[-1])
    tbl13 = ("| state | district | month | column | code | CSV | raw (independent) | match |\n|---|---|---|---|---|---|---|---|\n"
             + "".join(f"| {a} | {b} | {m} | {c} | {k} | {v} | {w} | {'yes' if ok else 'NO'} |\n"
                       for a, b, m, c, k, v, w, ok in res13))
    if bad13:
        rep.add(13, "20 random cells re-read from raw files independently", "FAIL", tbl13)
        raise hc.StopError(f"Check 13 mismatches: {bad13}")
    rep.add(13, "20 random cells re-read from raw files independently", "PASS",
            f"Seed {SPOT_CHECK_SEED}, {per_state} cells per state. The independent reader uses regular "
            "expressions and its own span grid instead of the HTML parser, span expander, value parser and "
            "item extractor used to build the files.\n\n" + tbl13)

    # ---- audit files
    hc.write_plain_csv(exceptions, os.path.join(AUDIT_DIR, "exceptions.csv"), hc.EXCEPTION_COLUMNS)
    hc.write_plain_csv([{"column_order": i + 1, "column_name": c, "type": hc.SCHEMA[c],
                         "missing_value_text": hc.NA_TEXT} for i, c in enumerate(hc.COLUMNS)],
                       os.path.join(AUDIT_DIR, "schema.csv"),
                       ("column_order", "column_name", "type", "missing_value_text"))
    hc.write_plain_csv(label_map, os.path.join(AUDIT_DIR, "label_map.csv"),
                       ("state", "fy", "output_column", "code", "raw_label", "sheet", "n_districts"))
    na_rows = []
    for s in hc.STATES:
        for fy in BLOCK_FYS:
            rs = [r for r in rows_by_state[s] if r["fy"] == fy]
            for c in hc.COLUMNS:
                n_na = sum(1 for r in rs if r[c] is None)
                na_rows.append({"state": s, "fy": fy, "column": c, "na_count": n_na, "non_na_count": len(rs) - n_na})
    hc.write_plain_csv(na_rows, os.path.join(AUDIT_DIR, "na_counts.csv"),
                       ("state", "fy", "column", "na_count", "non_na_count"))
    hc.write_plain_csv(sorted(district_list, key=lambda d: (d["state"], d["fy"], d["district_key"])),
                       os.path.join(AUDIT_DIR, "district_list.csv"), ("state", "fy", "district", "district_key"))

    extra = ("## Notes on rules applied\n\n"
             "* Raw label text in label_map.csv is the cell text with surrounding whitespace removed "
             "(SAS pads cells with trailing spaces); the text itself is unchanged.\n"
             "* Category match: rows whose category cell, trimmed, is TOTAL.\n"
             "* Check items 3.1.1-3.1.4, 2.1.1.a and 2.1.1.b are matched with the same strict code+label rule "
             "as the output items; they are only used for check 5 and never used to compute output values.\n"
             "* Floats are written as the shortest decimal that round-trips exactly (no rounding, no scientific notation).\n"
             "* Non-district rows: none found in these 12 files (no state-total rows).\n")
    rep.write(os.path.join(AUDIT_DIR, "checks.md"), extra=extra)
    print("\nALL 13 CHECKS RAN.")
    return rows_by_state, na_rows, exceptions


if __name__ == "__main__":
    report = Report()
    try:
        main(report)
    except hc.StopError as e:
        msg = str(e)
        print("\nSTOPPED:\n" + msg, file=sys.stderr)
        try:
            report.write(os.path.join(AUDIT_DIR, "checks.md"), stopped=msg + "\n\nNot all checks ran.")
        except OSError:
            traceback.print_exc()
        sys.exit(1)
