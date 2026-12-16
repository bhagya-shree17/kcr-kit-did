"""
make_excel_copies.py
Writes an Excel copy (.xlsx, same name, same folder) of every CSV in the
project that does not already have one. The CSVs are not changed.

Not converted:
  * final/<state>_2014_20.csv and analysis/analysis_panel_2014_20.csv already have
    Excel versions made by their build scripts;
  * step1_audit/*.csv are already together in step1_audit/step1_audit.xlsx.

In every copy: one sheet named after the file, bold frozen header row, numbers
stored as numbers (same values as the CSV), text stored as text, and missing
values (empty or the text NA in the CSV) as blank cells. Identifier-like
columns (codes, months, years, hashes) are always text, so "2.2" or "2014-04"
are never turned into numbers or dates. Every copy is read back and compared
with its CSV cell by cell.

Run:  python3 make_excel_copies.py
"""

import csv
import glob
import os
import re
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT)
import hmis_common as hc                    # noqa: E402
import build_final as bf                    # noqa: E402
from step1_audit import table_sheet_xml     # noqa: E402

FOLDERS = ["first_block", "first_block/audit", "last_block", "last_block/audit",
           "final", "final/audit", "analysis", "analysis/audit", "mapping"]
SKIP_DIRS = {"step1_audit"}
FORCE_TEXT = {"code", "raw_code", "fy", "month", "first_month", "last_month", "months_used", "header_rows",
              "sha256", "fys", "years_present", "from_month", "to_month", "first_month_with_value",
              "last_month_with_value", "period", "district_key", "district", "state"}
INT_RE = re.compile(r"-?(0|[1-9]\d*)")
FLOAT_RE = re.compile(r"-?\d+\.\d+")
MISSING = ("", hc.NA_TEXT)


def column_types(header, rows):
    types = {}
    for c in header:
        if c in bf.FINAL_SCHEMA:                       # data columns: shared schema
            types[c] = bf.FINAL_SCHEMA[c] if c not in FORCE_TEXT else "string"
            continue
        if c in FORCE_TEXT:
            types[c] = "string"
            continue
        vals = [r[c] for r in rows if r[c] not in MISSING]
        if vals and all(INT_RE.fullmatch(v) for v in vals):
            types[c] = "integer"
        elif vals and all(INT_RE.fullmatch(v) or FLOAT_RE.fullmatch(v) for v in vals):
            types[c] = "number"
        else:
            types[c] = "string"
    return types


def to_value(text, typ):
    if text in MISSING:
        return None
    if typ == "integer":
        return int(text)
    if typ in ("float", "number"):
        return int(text) if INT_RE.fullmatch(text) else float(text)
    return text


def same(xl_cell, text, typ):
    if text in MISSING:
        return xl_cell == "" and not isinstance(xl_cell, bf.NumericCell)
    if typ == "string":
        return not isinstance(xl_cell, bf.NumericCell) and xl_cell == text
    if not isinstance(xl_cell, bf.NumericCell):
        return False
    return float(xl_cell) == float(text) and (INT_RE.fullmatch(text) is None) == ("." in xl_cell or "e" in xl_cell.lower())


def targets():
    out = []
    for folder in FOLDERS:
        for p in sorted(glob.glob(os.path.join(ROOT, folder, "*.csv"))):
            if not os.path.exists(os.path.splitext(p)[0] + ".xlsx"):
                out.append(p)
    return out


def main():
    made, problems = [], []
    for p in targets():
        with open(p, encoding="utf-8", newline="") as fh:
            rd = csv.reader(fh)
            header = next(rd)
            rows = [dict(zip(header, rec)) for rec in rd]
        types = column_types(header, rows)
        values = [{c: to_value(r[c], types[c]) for c in header} for r in rows]
        sheet = os.path.splitext(os.path.basename(p))[0][:31]
        xlsx = os.path.splitext(p)[0] + ".xlsx"
        bf.write_xlsx(xlsx, [(sheet, table_sheet_xml(header, values))])
        # read back and compare every cell
        book = bf.read_back_xlsx(xlsx)
        got = book.get(sheet, [])
        if [str(x) for x in got[0][1]] != header or len(got) != len(rows) + 1:
            problems.append((os.path.relpath(p, ROOT), "header/rows"))
        else:
            for (_, x), r in zip(got[1:], rows):
                x = x + [""] * (len(header) - len(x))
                for j, c in enumerate(header):
                    if not same(x[j], r[c], types[c]):
                        problems.append((os.path.relpath(p, ROOT), c, x[j], r[c]))
        made.append((os.path.relpath(xlsx, ROOT), len(rows), len(header)))
        print(f"{os.path.relpath(xlsx, ROOT)}: {len(rows)} rows x {len(header)} columns", flush=True)
    if problems:
        print("PROBLEMS:", problems[:20])
        sys.exit(1)
    print(f"\n{len(made)} Excel copies written; every cell matches its CSV.")


if __name__ == "__main__":
    main()
