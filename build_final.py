"""
build_final.py
Merges first_block/ (2014-04..2017-03) and last_block/ (2017-04..2020-03) into
one district-month file per state, 2014-04..2020-03, as CSV and Excel.

Missing values: in these final files a missing value is an EMPTY cell (CSV:
empty field; Excel: no cell). The block files keep the text NA as the audit
trail; only the representation changes here, never a value.

Home deliveries (user decision, 2026-11-06): a missing home_deliveries value
is filled with the average of the same district's REPORTED home deliveries in
the same financial year; if the district reported none that year, with the
average of all its reported months. The average is rounded to a whole number
(halves up, exact arithmetic). Rows with no value for any variable (the new
Telangana districts in 2015-16) are not filled. Filled values are marked in the
extra last column home_deliveries_imputed (1 = filled, 0 = not filled) and
logged in audit/home_imputation.csv; total_deliveries and the two delivery
shares are then calculated with the filled value. Nothing else changes: every
other cell equals its source cell (NA written as empty).

Outputs (final/):
  telangana_2014_20.csv / .xlsx, andhra_pradesh_2014_20.csv / .xlsx,
  karnataka_2014_20.csv / .xlsx, maharashtra_2014_20.csv / .xlsx,
  all_states_2014_20.xlsx (one sheet per state),
  each workbook has a "Missing summary" sheet with live COUNTBLANK formulas,
  audit/checks.md, audit/missing_summary.csv, audit/district_months.csv,
  audit/home_imputation.csv
Excel: same columns and order as the CSV; counts and time_index stored as
whole numbers, shares/rates as full-precision numbers, identifiers as text.
Header row bold and frozen.

Run:  python3 build_final.py
"""

import collections
import csv
import os
from fractions import Fraction
import sys
import zipfile
from xml.sax.saxutils import escape

ROOT = os.path.dirname(os.path.abspath(__file__))
FIRST_DIR = os.path.join(ROOT, "first_block")
LAST_DIR = os.path.join(ROOT, "last_block")
OUT_DIR = os.path.join(ROOT, "final")
AUDIT_DIR = os.path.join(OUT_DIR, "audit")

sys.path.insert(0, ROOT)
import hmis_common as hc                                   # noqa: E402
from build_last_block import DISTRICT_KEY_ALIASES, block_district_key, stream_xlsx, NumericCell  # noqa: E402

FIRST_SUFFIX, LAST_SUFFIX, FINAL_SUFFIX = "2014_17", "2017_20", "2014_20"
FIRST_CHECKS, LAST_CHECKS = 13, 15
FINAL_MISSING = ""                      # missing value in the final files: empty cell
IMPUTED_FLAG = "home_deliveries_imputed"
FINAL_COLUMNS = hc.COLUMNS + (IMPUTED_FLAG,)
FINAL_SCHEMA = dict(hc.SCHEMA, **{IMPUTED_FLAG: "integer"})
HOME = "home_deliveries"
HOME_DEPENDENT = ("total_deliveries", "public_delivery_share", "private_delivery_share")
SUMMARY_SHEET = "Missing summary"
IDENTIFIERS = ("state", "district", "district_key", "fy", "month", "treatment", "post", "time_index", IMPUTED_FLAG)
MISSING_NOTE = ("An empty cell means the value is missing: blank or -1 in the HMIS source file, or a share/rate "
                "that could not be calculated because an input was missing or its denominator was 0. "
                "Missing home_deliveries were filled with the district's average (see home_deliveries_imputed = 1). "
                "Counts below are live COUNTBLANK formulas over each data column.")


def src(dir_, state, suffix):
    return os.path.join(dir_, f"{hc.STATE_OUTPUT_STEM[state]}_{suffix}.csv")


def final_path(state, ext):
    return os.path.join(OUT_DIR, f"{hc.STATE_OUTPUT_STEM[state]}_{FINAL_SUFFIX}.{ext}")


def final_text(value, typ):
    t = hc.format_value(value, typ)
    return FINAL_MISSING if t == hc.NA_TEXT else t


def write_final_csv(rows, path):
    with open(path, "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(FINAL_COLUMNS)
        for r in rows:
            w.writerow([final_text(r[c], FINAL_SCHEMA[c]) for c in FINAL_COLUMNS])


def read_final_typed(path):
    """Final CSV -> (header, text rows, typed rows); empty -> None."""
    header, rr = hc.read_csv_text(path)
    typed = []
    for t in rr:
        typed.append({c: (None if t[c] == FINAL_MISSING else hc.parse_typed(t[c], FINAL_SCHEMA[c])) for c in header})
    return header, rr, typed


# ---------------------------------------------------------------------------
# Minimal xlsx writer (standard library only)
# ---------------------------------------------------------------------------

def _col_letter(i):
    s = ""
    i += 1
    while i:
        i, r = divmod(i - 1, 26)
        s = chr(65 + r) + s
    return s


def _str_cell(ref, text, style=0):
    st = f' s="{style}"' if style else ""
    return f'<c r="{ref}" t="inlineStr"{st}><is><t xml:space="preserve">{escape(text)}</t></is></c>'


def _cell(ref, text, typ, style=0):
    if text == FINAL_MISSING:
        return ""                                       # missing: no cell at all (truly blank)
    if typ == "string":
        return _str_cell(ref, text, style)
    st = f' s="{style}"' if style else ""
    return f'<c r="{ref}"{st}><v>{text}</v></c>'       # integer / float text exactly as in the CSV


def _formula_cell(ref, formula, cached, style=0):
    st = f' s="{style}"' if style else ""
    return f'<c r="{ref}"{st}><f>{escape(formula)}</f><v>{cached}</v></c>'


def _quoted(sheet):
    return "'" + sheet.replace("'", "''") + "'"


def _sheet_open(dim, cols, frozen):
    pane = ('<sheetViews><sheetView workbookViewId="0"><pane ySplit="1" topLeftCell="A2" activePane="bottomLeft" '
            'state="frozen"/></sheetView></sheetViews>') if frozen else '<sheetViews><sheetView workbookViewId="0"/></sheetViews>'
    return ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
            '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
            'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
            f'<dimension ref="{dim}"/>{pane}<sheetFormatPr defaultRowHeight="15"/><cols>{cols}</cols><sheetData>')


def data_sheet_xml(header, rows):
    widths = {"state": 16, "district": 26, "district_key": 26, "fy": 9, "month": 9}
    cols = "".join(f'<col min="{i + 1}" max="{i + 1}" width="{widths.get(c, 13)}" customWidth="1"/>'
                   for i, c in enumerate(header))
    out = [_sheet_open(f"A1:{_col_letter(len(header) - 1)}{len(rows) + 1}", cols, True)]
    out.append('<row r="1">' + "".join(_str_cell(f"{_col_letter(j)}1", h, 1) for j, h in enumerate(header)) + "</row>")
    for i, r in enumerate(rows, start=2):
        out.append(f'<row r="{i}">' + "".join(_cell(f"{_col_letter(j)}{i}", r[h], FINAL_SCHEMA[h])
                                             for j, h in enumerate(header)) + "</row>")
    out.append("</sheetData></worksheet>")
    return "".join(out)


def summary_sheet_xml(blocks):
    """blocks: list of (state sheet name, header, n_rows, {column: missing count}).
    One row per state x column: state, column, rows, missing (COUNTBLANK), missing % (formula)."""
    cols = ('<col min="1" max="1" width="16" customWidth="1"/><col min="2" max="2" width="24" customWidth="1"/>'
            '<col min="3" max="5" width="12" customWidth="1"/>')
    n = sum(len(h) for _, h, _, _ in blocks)
    out = [_sheet_open(f"A1:E{n + 3}", cols, False)]
    out.append('<row r="1">' + _str_cell("A1", MISSING_NOTE) + "</row>")
    out.append('<row r="3">' + "".join(_str_cell(f"{c}3", t, 1) for c, t in
                                       zip("ABCDE", ("state", "column", "rows", "missing", "missing %"))) + "</row>")
    r = 4
    for sheet, header, n_rows, miss in blocks:
        for j, col in enumerate(header):
            letter = _col_letter(j)
            rng = f"{_quoted(sheet)}!{letter}2:{letter}{n_rows + 1}"
            pct = miss[col] / n_rows
            out.append(f'<row r="{r}">' + _str_cell(f"A{r}", sheet) + _str_cell(f"B{r}", col)
                       + _formula_cell(f"C{r}", f"ROWS({rng})", n_rows)
                       + _formula_cell(f"D{r}", f"COUNTBLANK({rng})", miss[col])
                       + _formula_cell(f"E{r}", f"IF(C{r}=0,0,D{r}/C{r})", repr(pct), 2) + "</row>")
            r += 1
    out.append("</sheetData></worksheet>")
    return "".join(out)


STYLES = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
          '<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
          '<fonts count="2"><font><sz val="11"/><name val="Calibri"/><family val="2"/></font>'
          '<font><b/><sz val="11"/><name val="Calibri"/><family val="2"/></font></fonts>'
          '<fills count="2"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill></fills>'
          '<borders count="1"><border><left/><right/><top/><bottom/><diagonal/></border></borders>'
          '<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>'
          '<cellXfs count="3"><xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/>'
          '<xf numFmtId="0" fontId="1" fillId="0" borderId="0" xfId="0" applyFont="1"/>'
          '<xf numFmtId="10" fontId="0" fillId="0" borderId="0" xfId="0" applyNumberFormat="1"/></cellXfs>'
          '<cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles>'
          '</styleSheet>')


def write_xlsx(path, sheets):
    """sheets: list of (sheet name, worksheet xml)."""
    n = len(sheets)
    ct = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
          '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
          '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
          '<Default Extension="xml" ContentType="application/xml"/>'
          '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
          '<Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>'
          + "".join(f'<Override PartName="/xl/worksheets/sheet{i + 1}.xml" '
                    'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>' for i in range(n))
          + '</Types>')
    rels = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" '
            'Target="xl/workbook.xml"/></Relationships>')
    wb = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
          '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
          'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets>'
          + "".join(f'<sheet name="{escape(name)}" sheetId="{i + 1}" r:id="rId{i + 1}"/>' for i, (name, _) in enumerate(sheets))
          + '</sheets><calcPr calcId="191029" fullCalcOnLoad="1"/></workbook>')
    wbrels = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
              '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
              + "".join(f'<Relationship Id="rId{i + 1}" Type="http://schemas.openxmlformats.org/officeDocument/2006/'
                        f'relationships/worksheet" Target="worksheets/sheet{i + 1}.xml"/>' for i in range(n))
              + f'<Relationship Id="rId{n + 1}" Type="http://schemas.openxmlformats.org/officeDocument/2006/'
                'relationships/styles" Target="styles.xml"/></Relationships>')
    tmp = path + ".tmp"
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", ct)
        z.writestr("_rels/.rels", rels)
        z.writestr("xl/workbook.xml", wb)
        z.writestr("xl/_rels/workbook.xml.rels", wbrels)
        z.writestr("xl/styles.xml", STYLES)
        for i, (_, xml) in enumerate(sheets):
            z.writestr(f"xl/worksheets/sheet{i + 1}.xml", xml)
    os.replace(tmp, path)


def read_back_xlsx(path):
    """Read an xlsx with the streaming reader from build_last_block: {sheet: [rows]}."""
    out = collections.defaultdict(list)
    stream_xlsx(path, lambda si, name, r, cells: out[name].append((r, list(cells))))
    return out


def same_cell(xl, csv_text, typ):
    if csv_text == FINAL_MISSING:
        return xl == "" and not isinstance(xl, NumericCell)
    if typ == "string":
        return not isinstance(xl, NumericCell) and xl == csv_text
    if not isinstance(xl, NumericCell):
        return False
    if typ == "integer":
        return xl == csv_text
    return float(xl) == float(csv_text) and hc.format_value(float(xl), "float") == csv_text


# ---------------------------------------------------------------------------
# Home-delivery imputation
# ---------------------------------------------------------------------------

def round_half_up(q):
    """Fraction >= 0 -> nearest int, halves up (exact)."""
    return int(q + Fraction(1, 2)) if q >= 0 else -int(-q + Fraction(1, 2))


def impute_home(state, rows):
    """Fill missing home_deliveries in place; returns the log. Means use reported values only."""
    rep_fy, rep_all = collections.defaultdict(list), collections.defaultdict(list)
    for r in rows:
        if r[HOME] is not None:
            rep_fy[(r["district_key"], r["fy"])].append((r["month"], r[HOME]))
            rep_all[r["district_key"]].append((r["month"], r[HOME]))
    log = []
    for r in rows:
        r[IMPUTED_FLAG] = 0
        if r[HOME] is not None:
            continue
        if all(r[v] is None for v in hc.COUNT_COLUMNS):
            continue                                   # district not reporting at all this month
        basis, vals = "same district, same financial year", rep_fy[(r["district_key"], r["fy"])]
        if not vals:
            basis, vals = "same district, all reported months (none reported in this financial year)", \
                rep_all[r["district_key"]]
        if not vals:
            continue                                   # nothing to average: stays missing
        mean = Fraction(sum(v for _, v in vals), len(vals))
        r[HOME] = round_half_up(mean)
        r[IMPUTED_FLAG] = 1
        r.update(hc.constructed_values(r, r["state"], r["month"]))
        log.append({"state": state, "district": r["district"], "district_key": r["district_key"], "fy": r["fy"],
                    "month": r["month"], "imputed_home_deliveries": r[HOME], "exact_mean": f"{float(mean):.4f}",
                    "months_averaged": len(vals), "basis": basis,
                    "months_used": " ".join(m for m, _ in vals)})
    return log


def main():
    results = []

    def record(num, title, ok, detail):
        results.append((num, title, "PASS" if ok else "FAIL", detail))
        print(f"[check {num}] {'PASS' if ok else 'FAIL'}: {title}", flush=True)
        if not ok:
            raise hc.StopError(f"Check {num} failed: {title}\n{detail}")

    # 1 inputs present and both blocks finished all their checks
    missing = [p for s in hc.STATES for p in (src(FIRST_DIR, s, FIRST_SUFFIX), src(LAST_DIR, s, LAST_SUFFIX))
               if not os.path.isfile(p)]
    status = {}
    for d, n in ((FIRST_DIR, FIRST_CHECKS), (LAST_DIR, LAST_CHECKS)):
        p = os.path.join(d, "audit", "checks.md")
        txt = open(p, encoding="utf-8").read() if os.path.isfile(p) else ""
        rows = [l for l in txt.splitlines() if l.startswith("| ") and l.split("|")[1].strip().isdigit()]
        status[os.path.basename(d)] = (len(rows), "STOPPED" in txt, sum("FAIL" in l for l in rows))
    ok1 = not missing and status["first_block"] == (FIRST_CHECKS, False, 0) and status["last_block"] == (LAST_CHECKS, False, 0)
    record(1, "All 8 block CSVs present; both blocks ran all checks with none failed", ok1,
           f"missing: {missing or 'none'}; first_block checks listed/stopped/failed: {status['first_block']}; "
           f"last_block: {status['last_block']}")

    os.makedirs(AUDIT_DIR, exist_ok=True)
    merged, src_rows, src_na, imp_log = {}, {}, {}, []
    hdr_ok = True
    for s in hc.STATES:
        rows_txt = []
        for p in (src(FIRST_DIR, s, FIRST_SUFFIX), src(LAST_DIR, s, LAST_SUFFIX)):
            header, rr = hc.read_csv_text(p)
            hdr_ok &= tuple(header) == hc.COLUMNS
            rows_txt += rr
        typed = [{c: hc.parse_typed(t[c], hc.SCHEMA[c]) for c in hc.COLUMNS} for t in rows_txt]
        merged[s] = sorted(typed, key=lambda r: (r["district_key"], r["month"]))
        imp_log += impute_home(s, merged[s])
        src_rows[s] = rows_txt
        src_na[s] = {c: sum(t[c] == hc.NA_TEXT for t in rows_txt) for c in hc.COLUMNS}
    record(2, "Both blocks have the shared column list, in order", hdr_ok, "Headers equal hmis_common.COLUMNS.")

    for s in hc.STATES:
        write_final_csv(merged[s], final_path(s, "csv"))
    print("Wrote 4 CSVs.", flush=True)

    # 3 row counts; every cell equals its source cell (NA -> empty), except the filled home deliveries
    #   and the three columns calculated from them; filled cells were empty in the source
    lines_det, ok3, bad3 = [], True, []
    for s in hc.STATES:
        header, out_rows = hc.read_csv_text(final_path(s, "csv"))
        n1 = len(hc.read_csv_text(src(FIRST_DIR, s, FIRST_SUFFIX))[1])
        n2 = len(hc.read_csv_text(src(LAST_DIR, s, LAST_SUFFIX))[1])
        src_by = {(t["district_key"], t["month"]): t for t in src_rows[s]}
        n_imp = 0
        for t in out_rows:
            o = src_by.get((t["district_key"], t["month"]))
            if o is None:
                bad3.append((s, t["district_key"], t["month"], "row not in source"))
                continue
            imputed = t[IMPUTED_FLAG] == "1"
            n_imp += imputed
            if t[IMPUTED_FLAG] not in ("0", "1"):
                bad3.append((s, t["district_key"], t["month"], "flag"))
            if imputed and o[HOME] != hc.NA_TEXT:
                bad3.append((s, t["district_key"], t["month"], "filled a reported value"))
            for c in hc.COLUMNS:
                if imputed and c in (HOME,) + HOME_DEPENDENT:
                    continue
                want = FINAL_MISSING if o[c] == hc.NA_TEXT else o[c]
                if t[c] != want:
                    bad3.append((s, t["district_key"], t["month"], c, t[c], want))
            if any(t[c] == hc.NA_TEXT for c in FINAL_COLUMNS):
                bad3.append((s, t["district_key"], t["month"], "NA text"))
        ok_s = len(out_rows) == n1 + n2 == len(src_by) and tuple(header) == FINAL_COLUMNS
        ok3 &= ok_s
        lines_det.append(f"| {s} | {n1} | {n2} | {len(out_rows)} | {n_imp} | {'yes' if ok_s else 'NO'} |")
    ok3 &= not bad3
    record(3, "Rows = first block + last block; every cell equals its source (NA as empty) except filled home deliveries "
              "and the totals/shares calculated from them", ok3,
           "| state | 2014-17 rows | 2017-20 rows | final rows | home deliveries filled | rows/header ok |\n"
           "|---|---|---|---|---|---|\n" + "\n".join(lines_det)
           + "\n\nEvery filled cell was empty in the source; no cell contains the text NA."
           + (f"\n\nProblems: {bad3[:20]}" if bad3 else ""))

    # 3b imputation re-derived independently from the block files (reported values only)
    bad3b, n3b = [], 0
    for s in hc.STATES:
        rep_fy, rep_all = collections.defaultdict(list), collections.defaultdict(list)
        for t in src_rows[s]:
            if t[HOME] != hc.NA_TEXT:
                rep_fy[(t["district_key"], t["fy"])].append(int(t[HOME]))
                rep_all[t["district_key"]].append(int(t[HOME]))
        _, out_rows = hc.read_csv_text(final_path(s, "csv"))
        for t in out_rows:
            src_t_home_missing = t[IMPUTED_FLAG] == "1"
            if not src_t_home_missing:
                continue
            n3b += 1
            vals = rep_fy[(t["district_key"], t["fy"])] or rep_all[t["district_key"]]
            num, den = sum(vals), len(vals)
            want = (2 * num + den) // (2 * den)            # round half up for non-negative values
            if t[HOME] != str(want):
                bad3b.append((s, t["district_key"], t["month"], t[HOME], want))
        # every still-missing home value is in a row with no data at all
        for t in out_rows:
            if t[HOME] == FINAL_MISSING and any(t[c] != FINAL_MISSING for c in hc.COUNT_COLUMNS if c != HOME):
                bad3b.append((s, t["district_key"], t["month"], "home still missing in a reporting row"))
    record("3b", "Filled home deliveries re-derived independently from the block files", not bad3b,
           f"{n3b} filled values recomputed as round-half-up(sum / count) of the same district's reported home "
           "deliveries in the same financial year (all reported months if none that year): all match. Every home value "
           "still empty is in a row with no value for any variable." + (f"\n\nProblems: {bad3b[:20]}" if bad3b else ""))
    hc.write_plain_csv(imp_log, os.path.join(AUDIT_DIR, "home_imputation.csv"),
                       ("state", "district", "district_key", "fy", "month", "imputed_home_deliveries", "exact_mean",
                        "months_averaged", "basis", "months_used"))

    # 4 keys, order, coverage
    dups = hc.check_no_duplicates(merged)
    bad_m = hc.check_months_complete(merged)
    unsorted = [s for s in hc.STATES if [(r["district_key"], r["month"]) for r in merged[s]]
                != sorted((r["district_key"], r["month"]) for r in merged[s])]
    all_months = [hc.fy_month(fy, m) for fy in ("2014-15", "2015-16", "2016-17", "2017-18", "2018-19", "2019-20")
                  for m in hc.FY_MONTH_NAMES]
    cover = {s: sorted({r["month"] for r in merged[s]}) == all_months for s in hc.STATES}
    ti = {s: sorted({r["time_index"] for r in merged[s]}) == list(range(1, 73)) for s in hc.STATES}
    record(4, "No duplicate keys; sorted by district_key and month; 2014-04..2020-03 complete; 12 months per district-fy",
           not dups and not bad_m and not unsorted and all(cover.values()) and all(ti.values()),
           f"duplicates {len(dups)}; district-fy groups without 12 months {len(bad_m)}; unsorted files {unsorted}; "
           f"all 72 months and time_index 1..72 present in every state: {all(cover.values()) and all(ti.values())}.")

    # 5 constructed columns, identifiers, types (re-read from the final CSVs)
    bad5 = []
    for s in hc.STATES:
        p = final_path(s, "csv")
        header, rr, typed = read_final_typed(p)
        if tuple(header) != FINAL_COLUMNS:
            bad5.append((s, "header"))
        for i, (t, r) in enumerate(zip(rr, typed)):
            for c in IDENTIFIERS:
                if t[c] == FINAL_MISSING:
                    bad5.append((s, i + 2, c, "empty identifier"))
            exp = hc.constructed_values(r, r["state"], r["month"])
            for c in hc.CONSTRUCTED_COLUMNS:
                if final_text(exp[c], hc.SCHEMA[c]) != t[c]:
                    bad5.append((s, i + 2, c, t[c], final_text(exp[c], hc.SCHEMA[c])))
        for b in hc.check_identifiers(p):
            t = rr[b[0] - 2]
            if b[1] == "district_key" and (s, hc.district_key(t["district"])) in DISTRICT_KEY_ALIASES \
                    and b[2] == block_district_key(s, t["district"]):
                continue
            bad5.append((s,) + b)
    record(5, "Constructed columns, treatment, post, fy, time_index and types re-verified on the final CSVs", not bad5,
           "Constructed columns recalculated from the saved counts match exactly, including which cells are empty; "
           "identifier columns are never empty; treatment, post (0 before 2017-06, 1 from 2017-06), fy and time_index "
           "follow their rules; every non-empty cell parses as its type. The only district_key not equal to the plain "
           "rule is the approved alias " + "; ".join(f"{st} {a} -> {b}" for (st, a), b in DISTRICT_KEY_ALIASES.items())
           + "." + (f"\n\nProblems: {bad5[:20]}" if bad5 else ""))

    # missing summary (from the final CSVs)
    miss_rows, blocks = [], []
    for s in hc.STATES:
        header, rr = hc.read_csv_text(final_path(s, "csv"))
        miss = {c: sum(t[c] == FINAL_MISSING for t in rr) for c in header}
        blocks.append((s, header, len(rr), miss))
        for c in header:
            miss_rows.append({"state": s, "column": c, "rows": len(rr), "missing": miss[c],
                              "missing_pct": f"{100 * miss[c] / len(rr):.1f}"})
    hc.write_plain_csv(miss_rows, os.path.join(AUDIT_DIR, "missing_summary.csv"),
                       ("state", "column", "rows", "missing", "missing_pct"))

    # Excel
    data_xml = {}
    for s, header, n, miss in blocks:
        _, rr = hc.read_csv_text(final_path(s, "csv"))
        data_xml[s] = data_sheet_xml(header, rr)
        write_xlsx(final_path(s, "xlsx"), [(s, data_xml[s]), (SUMMARY_SHEET, summary_sheet_xml([(s, header, n, miss)]))])
    write_xlsx(os.path.join(OUT_DIR, f"all_states_{FINAL_SUFFIX}.xlsx"),
               [(s, data_xml[s]) for s in hc.STATES] + [(SUMMARY_SHEET, summary_sheet_xml(blocks))])
    print("Wrote 5 Excel files.", flush=True)

    # 6 Excel read back, every cell compared with the CSV; summary sheet checked
    bad6, cells = [], 0
    targets = [(final_path(s, "xlsx"), [s]) for s in hc.STATES] + \
              [(os.path.join(OUT_DIR, f"all_states_{FINAL_SUFFIX}.xlsx"), list(hc.STATES))]
    for path, states in targets:
        book = read_back_xlsx(path)
        if list(book) != states + [SUMMARY_SHEET]:
            bad6.append((os.path.basename(path), "sheets", list(book)))
            continue
        for s in states:
            header, rr = hc.read_csv_text(final_path(s, "csv"))
            xr = book[s]
            if [str(x) for x in xr[0][1]] != header or len(xr) != len(rr) + 1 \
                    or [r for r, _ in xr] != list(range(len(rr) + 1)):
                bad6.append((os.path.basename(path), s, "header/row count"))
                continue
            for i, ((_, x), t) in enumerate(zip(xr[1:], rr)):
                x = x + [""] * (len(header) - len(x))
                for j, c in enumerate(header):
                    cells += 1
                    if not same_cell(x[j], t[c], FINAL_SCHEMA[c]):
                        bad6.append((os.path.basename(path), s, i + 2, c, x[j], t[c]))
        summ = [cells_ for _, cells_ in book[SUMMARY_SHEET]][2:]          # after note and header rows
        want = [(b[0], c, b[2], b[3][c]) for b in blocks if b[0] in states for c in b[1]]
        got = [(r[0], r[1], int(r[2]), int(r[3])) for r in summ]
        if got != want:
            bad6.append((os.path.basename(path), SUMMARY_SHEET, "cached counts differ"))
    record(6, "Excel files read back: every cell equals the CSV; Missing summary matches", not bad6,
           f"{cells} data cells compared across 4 state workbooks and all_states_{FINAL_SUFFIX}.xlsx: text identical, "
           "numbers stored as numbers with identical values, missing values are absent cells (truly blank). "
           f"The '{SUMMARY_SHEET}' sheet holds ROWS / COUNTBLANK / percentage formulas for every column; their stored "
           "results equal the counts from the CSVs, and the workbook is set to recalculate on opening."
           + (f"\n\nProblems: {bad6[:20]}" if bad6 else ""))

    # audit: district coverage across years
    dm = []
    for s in hc.STATES:
        by = collections.defaultdict(list)
        for r in merged[s]:
            by[r["district_key"]].append(r)
        for k, rs in sorted(by.items()):
            dm.append({"state": s, "district_key": k, "district_spellings": "; ".join(sorted({r["district"] for r in rs})),
                       "first_month": rs[0]["month"], "last_month": rs[-1]["month"], "months": len(rs),
                       "fys": " ".join(sorted({r["fy"] for r in rs}))})
    hc.write_plain_csv(dm, os.path.join(AUDIT_DIR, "district_months.csv"),
                       ("state", "district_key", "district_spellings", "first_month", "last_month", "months", "fys"))
    with open(os.path.join(AUDIT_DIR, "checks.md"), "w", encoding="utf-8") as fh:
        fh.write("# Final merge (2014-04 to 2020-03) checks\n\n"
                 "Missing values in the final files are empty cells (CSV: empty field; Excel: blank cell). "
                 "The block files keep the text NA.\n\nMissing home_deliveries are filled with the same district's "
                 "average of reported months in the same financial year (all reported months if none that year), "
                 "rounded half up; rows with no value for any variable are not filled. Filled cells have "
                 "home_deliveries_imputed = 1 and are listed in home_imputation.csv.\n\n| # | Check | Status |\n|---|---|---|\n")
        for num, title, st, _ in results:
            fh.write(f"| {num} | {title} | {st} |\n")
        fh.write("\n## Details\n\n")
        for num, title, st, det in results:
            fh.write(f"### {num}. {title}\n\n**{st}**\n\n{det}\n\n")
        fh.write("## Missing values per column (% of rows)\n\n| column | " + " | ".join(hc.STATES) + " |\n|---|"
                 + "---|" * len(hc.STATES) + "\n")
        for c in FINAL_COLUMNS:
            fh.write(f"| {c} | " + " | ".join(f"{b[3][c]} ({100 * b[3][c] / b[2]:.1f}%)" for b in blocks) + " |\n")
        partial = [d for d in dm if d["months"] != 72]
        fh.write("\n## District coverage\n\n"
                 f"{len(dm)} district_keys; {len(dm) - len(partial)} cover all 72 months, {len(partial)} cover fewer "
                 "(no districts were mapped except the approved alias):\n\n| state | district_key | months | first | last |\n"
                 "|---|---|---|---|---|\n" + "".join(f"| {d['state']} | {d['district_key']} | {d['months']} | "
                                                     f"{d['first_month']} | {d['last_month']} |\n" for d in partial))
    print("\nALL 6 CHECKS RAN.")


if __name__ == "__main__":
    try:
        main()
    except hc.StopError as e:
        print("\nSTOPPED:\n" + str(e), file=sys.stderr)
        sys.exit(1)
