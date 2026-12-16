"""
build_analysis_panel.py
Builds the analysis panel 2014-04..2020-03:
  * Telangana grouped into its 10 original (pre-October-2016) districts using
    mapping/telangana_parent_districts.csv (confirmed by the user);
  * Andhra Pradesh, Karnataka and Maharashtra copied unchanged from final/.
The main dataset in final/ is not modified.

Grouping rule for Telangana, per original district, variable and month
(count columns only; shares/rates are recalculated from the grouped counts):
  * the "anchor" piece is the district that carries the original name
    (Warangal: WARANGAL in 2014-15, WARANGAL URBAN afterwards). If the anchor
    is empty, the grouped value is empty.
  * another piece that has NO value for that variable in any month of the
    financial year, in 2015-16 or 2016-17 only, is "not separately reported"
    (its cases were recorded under the original-name district) and is skipped.
  * any other empty piece is a real gap: the grouped value is empty.
  * otherwise the grouped value is the sum of the anchor and the reporting pieces.
Home deliveries: final/ already fills missing home deliveries with the district
average (home_deliveries_imputed = 1). A grouped district-month is flagged 1 if
any piece added into its home deliveries was filled. For the skip rule above,
"has no value" means no REPORTED value (filled values do not count).
Missing values are empty cells, as in final/.

Outputs (analysis/):
  analysis_panel_2014_20.csv             all four states, one row per district-month
  analysis_panel_2014_20.xlsx            one sheet per state + "Missing summary"
  audit/telangana_grouping.csv           per original district, month and count column:
                                         pieces summed / skipped / missing
  audit/checks.md
Run:  python3 build_analysis_panel.py
"""

import collections
import csv
import os
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT)
import hmis_common as hc                                                  # noqa: E402
import build_final as bf                                                  # noqa: E402

FINAL_DIR = os.path.join(ROOT, "final")
OUT_DIR = os.path.join(ROOT, "analysis")
AUDIT_DIR = os.path.join(OUT_DIR, "audit")
MAP_PATH = os.path.join(ROOT, "mapping", "telangana_parent_districts.csv")
PANEL = "analysis_panel_2014_20"
TG = "Telangana"
SKIP_ALLOWED_FYS = ("2015-16", "2016-17")       # years before the new districts reported separately
FYS = ("2014-15", "2015-16", "2016-17", "2017-18", "2018-19", "2019-20")


def load_mapping():
    with open(MAP_PATH, encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    child_parent = {}
    for r in rows:
        k = r["district_key"].strip()
        if k in child_parent:
            raise hc.StopError(f"mapping: {k} listed twice")
        child_parent[k] = r["parent_district"].strip()
    return child_parent


def anchor_key(parent, fy):
    if parent == "Warangal":
        return "WARANGAL" if fy == "2014-15" else "WARANGAL URBAN"
    return hc.district_key(parent)


def main():
    results = []

    def record(num, title, ok, detail, hard=True):
        status = "PASS" if ok else ("FAIL" if hard else "REPORTED")
        results.append((num, title, status, detail))
        print(f"[check {num}] {status}: {title}", flush=True)
        if not ok and hard:
            raise hc.StopError(f"Check {num} failed: {title}\n{detail}")

    os.makedirs(AUDIT_DIR, exist_ok=True)
    child_parent = load_mapping()
    parents = sorted(set(child_parent.values()))

    # Telangana from final/ (empty -> None)
    _, tg_txt, tg = bf.read_final_typed(bf.final_path(TG, "csv"))
    keys_in_data = {r["district_key"] for r in tg}
    anchors_ok = all(anchor_key(p, fy) in keys_in_data and child_parent.get(anchor_key(p, fy)) == p
                     for p in parents for fy in FYS)
    record(1, "Mapping covers every Telangana district_key exactly once; 10 original districts; anchors present",
           set(child_parent) == keys_in_data and len(parents) == 10 and anchors_ok,
           f"{len(child_parent)} district_keys mapped to {len(parents)} original districts: {', '.join(parents)}. "
           f"Unmapped keys in data: {sorted(keys_in_data - set(child_parent)) or 'none'}; "
           f"mapped keys not in data: {sorted(set(child_parent) - keys_in_data) or 'none'}.")

    by_key_month = {(r["district_key"], r["month"]): r for r in tg}
    has_value_in_fy = collections.defaultdict(bool)        # (key, fy, column) -> any non-missing
    for r in tg:
        for c in hc.COUNT_COLUMNS:
            reported = r[c] is not None and not (c == bf.HOME and r[bf.IMPUTED_FLAG] == 1)
            if reported:
                has_value_in_fy[(r["district_key"], r["fy"], c)] = True
    children = collections.defaultdict(list)
    for k, p in child_parent.items():
        children[p].append(k)

    months = [hc.fy_month(fy, m) for fy in FYS for m in hc.FY_MONTH_NAMES]
    grouped, audit_rows = [], []
    for p in parents:
        for month in months:
            fy = hc.fy_of_month(month)
            anchor = anchor_key(p, fy)
            present = [k for k in children[p] if (k, month) in by_key_month]
            counts = {}
            home_imputed_pieces = []
            for c in hc.COUNT_COLUMNS:
                summed, skipped, missing = [], [], []
                for k in present:
                    v = by_key_month[(k, month)][c]
                    if v is not None:
                        summed.append((k, v))
                    elif k != anchor and fy in SKIP_ALLOWED_FYS and not has_value_in_fy[(k, fy, c)]:
                        skipped.append(k)
                    else:
                        missing.append(k)
                anchor_has = any(k == anchor for k, _ in summed)
                value = sum(v for _, v in summed) if (anchor_has and not missing) else None
                counts[c] = value
                if c == bf.HOME:
                    home_imputed_pieces = [k for k, _ in summed if by_key_month[(k, month)][bf.IMPUTED_FLAG] == 1]
                audit_rows.append({"original_district": p, "month": month, "column": c,
                                   "value": value, "pieces_summed": "; ".join(k for k, _ in summed),
                                   "pieces_skipped_not_reported": "; ".join(skipped),
                                   "pieces_missing": "; ".join(missing),
                                   "pieces_with_filled_home": "; ".join(home_imputed_pieces) if c == bf.HOME else "",
                                   "reason_if_empty": "" if value is not None else
                                   ("anchor empty" if not anchor_has else "piece(s) with a real gap")})
            row = hc.build_row(TG, p, fy, month, counts)
            row[bf.IMPUTED_FLAG] = 1 if (counts[bf.HOME] is not None and home_imputed_pieces) else 0
            grouped.append(row)
    grouped = hc.sort_rows(grouped)

    # controls unchanged
    panel_typed, panel_txt_src = {TG: grouped}, {}
    for s in hc.STATES:
        if s == TG:
            continue
        _, txt, typed = bf.read_final_typed(bf.final_path(s, "csv"))
        panel_typed[s] = typed
        panel_txt_src[s] = txt

    rows_all = [r for s in hc.STATES for r in panel_typed[s]]
    csv_path = os.path.join(OUT_DIR, PANEL + ".csv")
    bf.write_final_csv(rows_all, csv_path)
    hc.write_plain_csv(audit_rows, os.path.join(AUDIT_DIR, "telangana_grouping.csv"),
                       ("original_district", "month", "column", "value", "pieces_summed",
                        "pieces_skipped_not_reported", "pieces_missing", "pieces_with_filled_home", "reason_if_empty"))
    print("Wrote analysis panel CSV.", flush=True)

    header, out_txt, out_typed = bf.read_final_typed(csv_path)
    by_state_txt = collections.defaultdict(list)
    by_state_typed = collections.defaultdict(list)
    for t, r in zip(out_txt, out_typed):
        by_state_txt[t["state"]].append(t)
        by_state_typed[t["state"]].append(r)

    # 2 control states identical to final/
    ok2 = all([tuple(t[c] for c in bf.FINAL_COLUMNS) for t in by_state_txt[s]] ==
              [tuple(t[c] for c in bf.FINAL_COLUMNS) for t in panel_txt_src[s]] for s in panel_txt_src)
    record(2, "Andhra Pradesh, Karnataka, Maharashtra rows identical to final/", ok2,
           ", ".join(f"{s}: {len(by_state_txt[s])} rows" for s in panel_txt_src) + ", cell for cell.")

    # 3 Telangana shape
    tgr = by_state_typed[TG]
    dk = [(r["district_key"], r["month"]) for r in tgr]
    ok3 = (len(tgr) == 10 * 72 and len(set(dk)) == len(dk) and dk == sorted(dk)
           and not hc.check_months_complete({TG: tgr}))
    record(3, "Telangana: 10 original districts x 72 months, no duplicates, sorted, 12 months per fy", ok3,
           f"{len(tgr)} rows; districts: {', '.join(sorted({r['district'] for r in tgr}))}.")

    # 4 conservation: grouped values equal the sum of their pieces in the source
    bad4, n4 = [], 0
    for a in audit_rows:
        n4 += 1
        if a["value"] is None:
            continue
        src_sum = sum(by_key_month[(k, a["month"])][a["column"]] for k in a["pieces_summed"].split("; "))
        if src_sum != a["value"]:
            bad4.append(a)
    parent_of_row = {(r["district_key"], r["month"]): r for r in tgr}
    for a in audit_rows:
        got = parent_of_row[(hc.district_key(a["original_district"]), a["month"])][a["column"]]
        if got != a["value"]:
            bad4.append(("panel differs from audit", a))
    # 2014-15: one piece per original district, values must be identical
    for r in tgr:
        if r["fy"] == "2014-15":
            src_r = by_key_month[(anchor_key(r["district"], "2014-15"), r["month"])]
            if any(src_r[c] != r[c] for c in hc.COUNT_COLUMNS):
                bad4.append(("2014-15 differs", r["district"], r["month"]))
    record(4, "Every grouped count equals the sum of its pieces; 2014-15 equals the original district values", not bad4,
           f"{n4} district-month-column cells checked against the final/ Telangana file."
           + (f"\n\nProblems: {bad4[:10]}" if bad4 else ""))

    # 5 skip rule only used where allowed
    bad5, skips = [], collections.Counter()
    for a in audit_rows:
        for k in filter(None, a["pieces_skipped_not_reported"].split("; ")):
            fy = hc.fy_of_month(a["month"])
            skips[(fy, a["column"])] += 1
            if fy not in SKIP_ALLOWED_FYS or has_value_in_fy[(k, fy, a["column"])] or k == anchor_key(a["original_district"], fy):
                bad5.append((k, a["month"], a["column"]))
    record(5, "Pieces skipped only in 2015-16/2016-17, only when they never report that variable in the year, never the anchor",
           not bad5, "Skipped piece-months by year and column:\n\n| fy | column | skipped |\n|---|---|---|\n"
           + "".join(f"| {fy} | {c} | {n} |\n" for (fy, c), n in sorted(skips.items()))
           + (f"\n\nProblems: {bad5[:10]}" if bad5 else ""))

    # 6 constructed columns / identifiers / types on the saved CSV
    bad6 = []
    for i, (t, r) in enumerate(zip(out_txt, out_typed)):
        for c in bf.IDENTIFIERS:
            if t[c] == bf.FINAL_MISSING:
                bad6.append((i + 2, c, "empty"))
        exp = hc.constructed_values(r, r["state"], r["month"])
        for c in hc.CONSTRUCTED_COLUMNS:
            if bf.final_text(exp[c], hc.SCHEMA[c]) != t[c]:
                bad6.append((i + 2, c, t[c]))
        if r["fy"] != hc.fy_of_month(r["month"]) or r["time_index"] != hc.time_index(r["month"]) \
                or r["post"] != hc.post_of_month(r["month"]) or r["treatment"] != hc.treatment_of_state(r["state"]):
            bad6.append((i + 2, "identifiers"))
    keys = [(r["state"], r["district_key"], r["month"]) for r in out_typed]
    if len(keys) != len(set(keys)) or tuple(header) != bf.FINAL_COLUMNS:
        bad6.append(("duplicates or header",))
    record(6, "Constructed columns, identifiers and types re-verified on the saved panel", not bad6,
           f"{len(out_typed)} rows: shares and rates recalculated from the (grouped) counts match exactly, "
           "including empty cells; treatment, post, fy and time_index follow their rules; no duplicate keys."
           + (f"\n\nProblems: {bad6[:10]}" if bad6 else ""))

    # Excel: one sheet per state + Missing summary
    blocks, sheets = [], []
    for s in hc.STATES:
        rr = by_state_txt[s]
        miss = {c: sum(t[c] == bf.FINAL_MISSING for t in rr) for c in header}
        blocks.append((s, list(header), len(rr), miss))
        sheets.append((s, bf.data_sheet_xml(list(header), rr)))
    xlsx_path = os.path.join(OUT_DIR, PANEL + ".xlsx")
    bf.write_xlsx(xlsx_path, sheets + [(bf.SUMMARY_SHEET, bf.summary_sheet_xml(blocks))])
    book = bf.read_back_xlsx(xlsx_path)
    bad7, cells = [], 0
    if list(book) != list(hc.STATES) + [bf.SUMMARY_SHEET]:
        bad7.append(("sheets", list(book)))
    else:
        for s in hc.STATES:
            xr, rr = book[s], by_state_txt[s]
            if [str(x) for x in xr[0][1]] != list(header) or len(xr) != len(rr) + 1:
                bad7.append((s, "shape"))
                continue
            for (_, x), t in zip(xr[1:], rr):
                x = x + [""] * (len(header) - len(x))
                for j, c in enumerate(header):
                    cells += 1
                    if not bf.same_cell(x[j], t[c], bf.FINAL_SCHEMA[c]):
                        bad7.append((s, c, x[j], t[c]))
        got = [(r[0], r[1], int(r[2]), int(r[3])) for _, r in book[bf.SUMMARY_SHEET][2:]]
        if got != [(b[0], c, b[2], b[3][c]) for b in blocks for c in b[1]]:
            bad7.append(("summary",))
    record(7, "Excel read back: every cell equals the CSV; Missing summary matches", not bad7,
           f"{cells} cells compared." + (f"\n\nProblems: {bad7[:10]}" if bad7 else ""))

    # checks.md
    tg_miss = collections.defaultdict(lambda: collections.Counter())
    for r in tgr:
        for c in hc.COUNT_COLUMNS + ("total_deliveries",) + hc.SHARE_RATE_COLUMNS:
            tg_miss[r["fy"]][c] += r[c] is None
    cols = hc.COUNT_COLUMNS + ("total_deliveries",) + hc.SHARE_RATE_COLUMNS
    with open(os.path.join(AUDIT_DIR, "checks.md"), "w", encoding="utf-8") as fh:
        fh.write("# Analysis panel (Telangana as 10 original districts) checks\n\n"
                 "Source: final/ (unchanged). Mapping: mapping/telangana_parent_districts.csv. "
                 "Missing values are empty cells.\n\n## Grouping rule\n\n" + __doc__.split("Grouping rule for Telangana,")[1]
                 .split("Outputs")[0].strip() + "\n\n| # | Check | Status |\n|---|---|---|\n")
        for num, title, st, _ in results:
            fh.write(f"| {num} | {title} | {st} |\n")
        fh.write("\n## Details\n\n")
        for num, title, st, det in results:
            fh.write(f"### {num}. {title}\n\n**{st}**\n\n{det}\n\n")
        fh.write("## Telangana (10 districts) missing values by year (of 120 district-months)\n\n| fy | "
                 + " | ".join(cols) + " |\n|---|" + "---|" * len(cols) + "\n")
        for fy in FYS:
            fh.write(f"| {fy} | " + " | ".join(str(tg_miss[fy][c]) for c in cols) + " |\n")
    print("\nALL 7 CHECKS RAN.")
    return tg_miss


if __name__ == "__main__":
    try:
        main()
    except hc.StopError as e:
        print("\nSTOPPED:\n" + str(e), file=sys.stderr)
        sys.exit(1)
