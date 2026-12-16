"""
build_last_block.py
Builds district-month CSVs for 2017-18, 2018-19 and 2019-20 (last block) for
Telangana, Andhra Pradesh, Karnataka and Maharashtra, plus audit files, in the
exact format of first_block/ so the two blocks can be stacked.

Shared rules come from hmis_common.py (unchanged): month conversion, NA rules,
district / district_key, constructed variables, column order, CSV writing and
the generic checks. What is specific to the revised HMIS layout used from
2017-18 (five measure columns per month) lives here: streaming readers for
HTML and xlsx, header detection, item mapping, block checks, and an
independent reader for the spot check.

Raw files are opened read-only and never modified.

Run:   python3 build_last_block.py
Options (both off by default):
  --allow-quoted-codes   treat an item code wrapped in one pair of apostrophes,
                         e.g. '2.2', as 2.2. Only with the user's approval.
  --out DIR              write to DIR instead of last_block/ (for dry runs)
"""

import argparse
import codecs
import os
import random
import re
import sys
import traceback
import zipfile
import xml.etree.ElementTree as ET
from html.parser import HTMLParser

ROOT = os.path.dirname(os.path.abspath(__file__))
FIRST_DIR = os.path.join(ROOT, "first_block")
FIRST_FILES = ("telangana_2014_17.csv", "andhra_pradesh_2014_17.csv",
               "karnataka_2014_17.csv", "maharashtra_2014_17.csv")

# ---- stop before importing anything if the shared inputs are missing
_missing = [p for p in [os.path.join(ROOT, "hmis_common.py"), os.path.join(FIRST_DIR, "audit", "schema.csv")]
            + [os.path.join(FIRST_DIR, f) for f in FIRST_FILES] if not os.path.isfile(p)]
if _missing:
    sys.exit("STOPPED: required file(s) missing: " + ", ".join(_missing))

sys.path.insert(0, ROOT)
import hmis_common as hc  # noqa: E402

BLOCK_FYS = ("2017-18", "2018-19", "2019-20")
BLOCK_FIRST_MONTH, BLOCK_LAST_MONTH = "2017-04", "2020-03"
FILE_SUFFIX = "2017_20"
EXPECTED_ROWS = {"Telangana": 1116, "Andhra Pradesh": 468, "Karnataka": 1080, "Maharashtra": 1260}
SPOT_CHECK_CELLS = 20
SPOT_CHECK_SEED = 20170401

MEASURES = ("Total [(A+B) or (C+D)]", "Public [A]", "Private [B]", "Urban [C]", "Rural [D]")
M_TOTAL, M_PUBLIC, M_PRIVATE, M_URBAN, M_RURAL = MEASURES
GROUPS = hc.FY_MONTH_NAMES + (hc.ANNUAL_TOTAL_HEADER,)       # April..March, Total

ITEMS = {   # code -> exact label
    "2.2": "Number of Institutional Deliveries conducted (Including C-Sections)",
    "3.1": "Total C -Section deliveries performed",
    "2.1.1.a": "Number of Home Deliveries attended by Skill Birth Attendant(SBA) (Doctor/Nurse/ANM)",
    "2.1.1.b": "Number of Home Deliveries attended by Non SBA (Trained Birth Attendant(TBA) /Relatives/etc.)",
}
# output column -> list of (code, measure); home_deliveries is the NA-aware sum of two
OUTPUT_MAP = {
    "public_deliveries": [("2.2", M_PUBLIC)],
    "private_deliveries": [("2.2", M_PRIVATE)],
    "public_cs": [("3.1", M_PUBLIC)],
    "private_cs": [("3.1", M_PRIVATE)],
    "home_deliveries": [("2.1.1.a", M_TOTAL), ("2.1.1.b", M_TOTAL)],
}
assert tuple(OUTPUT_MAP) == hc.COUNT_COLUMNS
ANNUAL_CHECK = [("2.2", M_PUBLIC), ("2.2", M_PRIVATE), ("3.1", M_PUBLIC), ("3.1", M_PRIVATE),
                ("2.1.1.a", M_TOTAL), ("2.1.1.b", M_TOTAL)]

# district_key aliases approved by the user (2026-11-06): the same district
# spelled differently across blocks gets one district_key. The district column
# keeps the file's own spelling. Keyed by (state, key from hc.district_key).
DISTRICT_KEY_ALIASES = {
    ("Maharashtra", "AHMADNAGAR"): "AHMEDNAGAR",   # first block spells it Ahmednagar
}


def block_district_key(state, district):
    k = hc.district_key(district)
    return DISTRICT_KEY_ALIASES.get((state, k), k)


XLSX_NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
REL_NS = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
PKG_REL_NS = "{http://schemas.openxmlformats.org/package/2006/relationships}"


def norm(s):
    return " ".join(str(s).split()).lower()


class NumericCell(str):
    """Text of an xlsx cell stored as a number (keeps the raw <v> text)."""


# ---------------------------------------------------------------------------
# Streaming readers. Each calls on_row(sheet_index, sheet_name, row_number, cells)
# for every row, in order, and returns diagnostics.
# ---------------------------------------------------------------------------

class _StreamHTML(HTMLParser):
    def __init__(self, on_row):
        super().__init__(convert_charrefs=True)
        self.on_row = on_row
        self.table = -1
        self.in_table = False
        self.row = None
        self.cell = None
        self.carry = {}
        self.row_no = 0
        self.tr_tags = 0
        self.tables_open = 0
        self.tables_close = 0
        self.rows_emitted = 0
        self._h1 = None
        self.titles = []
        self._xname = None
        self.sheet_names = []

    def _close_cell(self):
        if self.cell is not None and self.row is not None:
            text, rs, cs = self.cell
            self.row.append(("".join(text), rs, cs))
        self.cell = None

    def _expand(self, cells):
        out, col, k = [], 0, 0
        while k < len(cells) or col in self.carry:
            if col in self.carry:
                text, left = self.carry[col]
                out.append(text)
                if left > 1:
                    self.carry[col][1] = left - 1
                else:
                    del self.carry[col]
                col += 1
                continue
            text, rs, cs = cells[k]
            k += 1
            for _ in range(cs):
                out.append(text)
                if rs > 1:
                    self.carry[col] = [text, rs - 1]
                col += 1
        return out

    def _close_row(self):
        self._close_cell()
        if self.row is not None and self.in_table:
            name = (self.sheet_names[self.table] if self.table < len(self.sheet_names)
                    else f"table{self.table + 1}")
            self.on_row(self.table, name, self.row_no, self._expand(self.row))
            self.row_no += 1
            self.rows_emitted += 1
        self.row = None

    def handle_starttag(self, tag, attrs):
        if tag == "table":
            if self.in_table:
                raise hc.StopError("Nested <table> found; layout not supported")
            self.table += 1
            self.tables_open += 1
            self.in_table = True
            self.carry = {}
            self.row_no = 0
        elif tag == "tr":
            self._close_row()
            self.tr_tags += 1
            self.row = []
        elif tag in ("td", "th"):
            if self.row is None:
                self.row = []
            self._close_cell()
            a = {k: (v or "") for k, v in attrs}
            self.cell = ([], int(a.get("rowspan") or 1), int(a.get("colspan") or 1))
        elif tag == "br" and self.cell is not None:
            self.cell[0].append(" ")
        elif tag == "h1":
            self._h1 = []
        elif tag == "x:name":
            self._xname = []

    def handle_endtag(self, tag):
        if tag in ("td", "th"):
            self._close_cell()
        elif tag == "tr":
            self._close_row()
        elif tag == "table":
            self._close_row()
            self.tables_close += 1
            self.in_table = False
        elif tag == "h1" and self._h1 is not None:
            self.titles.append(" ".join("".join(self._h1).split()))
            self._h1 = None
        elif tag == "x:name" and self._xname is not None:
            self.sheet_names.append("".join(self._xname).strip())
            self._xname = None

    def handle_data(self, data):
        if self.cell is not None:
            self.cell[0].append(data)
        elif self._h1 is not None:
            self._h1.append(data)
        elif self._xname is not None:
            self._xname.append(data)


def stream_html(path, on_row, chunk_size=1 << 20):
    with open(path, "rb") as fh:
        head = fh.read(8192)
    enc = hc._html_encoding(head)
    dec = codecs.getincrementaldecoder(enc)(errors="strict")
    p = _StreamHTML(on_row)
    with open(path, "rb") as fh:
        head_big = fh.read(1 << 20)
    p.sheet_names = [n.decode(enc, "strict").strip()
                     for n in re.findall(rb"<x:Name>(.*?)</x:Name>", head_big, flags=re.I | re.S)]
    raw_tr = 0
    tail = b""
    last = b""
    nbytes = 0
    tr_re = re.compile(rb"<tr[\s>]", re.I)
    with open(path, "rb") as fh:
        while True:
            chunk = fh.read(chunk_size)
            if not chunk:
                break
            nbytes += len(chunk)
            buf = tail + chunk
            raw_tr += sum(1 for m in tr_re.finditer(buf) if m.end() > len(tail))
            tail = buf[-3:]
            last = (last + chunk)[-64:]
            try:
                p.feed(dec.decode(chunk))
            except UnicodeDecodeError as e:
                raise hc.StopError(f"{path}: cannot decode as {enc}: {e}")
        p.feed(dec.decode(b"", final=True))
        p.close()
    return {
        "format": "html", "encoding": enc, "bytes": nbytes,
        "raw_tr_tags": raw_tr, "parsed_tr_tags": p.tr_tags, "rows_emitted": p.rows_emitted,
        "tables_open": p.tables_open, "tables_close": p.tables_close,
        "ends_with_html_close": last.rstrip().lower().endswith(b"</html>"),
        "titles": p.titles, "sheet_names": p.sheet_names, "merges": {},
    }


def _col_index(ref):
    letters = re.match(r"[A-Z]+", ref).group()
    n = 0
    for ch in letters:
        n = n * 26 + ord(ch) - 64
    return n - 1


def stream_xlsx(path, on_row):
    try:
        z = zipfile.ZipFile(path)
    except zipfile.BadZipFile as e:
        raise hc.StopError(f"{path}: not a valid xlsx zip: {e}")
    with z:
        bad = z.testzip()
        if bad:
            raise hc.StopError(f"{path}: corrupt zip member {bad}")
        wb = ET.fromstring(z.read("xl/workbook.xml"))
        rels = ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))
        targets = {r.get("Id"): r.get("Target") for r in rels.iter(PKG_REL_NS + "Relationship")}
        sheets = []
        for s in wb.iter(XLSX_NS + "sheet"):
            t = targets[s.get(REL_NS + "id")]
            t = t.lstrip("/") if t.startswith("/") else "xl/" + t
            sheets.append((s.get("name"), t))
        shared = []
        if "xl/sharedStrings.xml" in z.namelist():
            with z.open("xl/sharedStrings.xml") as fh:
                for _, el in ET.iterparse(fh):
                    if el.tag == XLSX_NS + "si":
                        shared.append("".join(t.text or "" for t in el.iter(XLSX_NS + "t")))
                        el.clear()
        diag = {"format": "xlsx", "encoding": "xml", "bytes": os.path.getsize(path), "titles": [],
                "sheet_names": [n for n, _ in sheets], "merges": {}, "rows_emitted": 0,
                "cells": 0, "dimension": {}, "cell_types": {}}
        for si, (name, target) in enumerate(sheets):
            merges = []
            with z.open(target) as fh:
                for _, el in ET.iterparse(fh):
                    tag = el.tag
                    if tag == XLSX_NS + "row":
                        vals = {}
                        for c in el.iter(XLSX_NS + "c"):
                            t = c.get("t") or "n"
                            diag["cell_types"][t] = diag["cell_types"].get(t, 0) + 1
                            v = c.find(XLSX_NS + "v")
                            if t == "s":
                                val = shared[int(v.text)]
                            elif t == "inlineStr":
                                val = "".join(x.text or "" for x in c.iter(XLSX_NS + "t"))
                            elif t == "str":
                                val = v.text if v is not None else ""
                            elif t == "n":
                                val = NumericCell(v.text) if v is not None and v.text is not None else ""
                            else:   # b (boolean), e (error), d (date): not expected in this report
                                raise hc.StopError(f"{path} sheet {name} cell {c.get('r')}: unexpected cell type {t!r}")
                            vals[_col_index(c.get("r"))] = val
                            diag["cells"] += 1
                        width = max(vals) + 1 if vals else 0
                        cells = [vals.get(i, "") or "" for i in range(width)]
                        on_row(si, name, int(el.get("r")) - 1, cells)
                        diag["rows_emitted"] += 1
                        el.clear()
                    elif tag == XLSX_NS + "mergeCell":
                        merges.append(el.get("ref"))
                    elif tag == XLSX_NS + "dimension":
                        diag["dimension"][name] = el.get("ref")
            diag["merges"][si] = merges
        return diag


def stream_file(path, on_row):
    fmt = hc.sniff_format(path)
    if fmt == "html":
        return stream_html(path, on_row)
    if fmt == "zip_xlsx":
        return stream_xlsx(path, on_row)
    raise hc.StopError(f"{path}: detected format {fmt!r} has no reader")


# ---------------------------------------------------------------------------
# Row processor: header detection, district fill-down and item mapping
# ---------------------------------------------------------------------------

class Extractor:
    def __init__(self, path, rel, state, fy, allow_quoted):
        self.path, self.rel, self.state, self.fy = path, rel, state, fy
        self.allow_quoted = allow_quoted
        self.sheets = {}         # sheet index -> state dict
        self.items = {}          # district -> code -> {"label","raw_code","sheet","vals": {(group, measure): int|None}}
        self.districts = []
        self.errors = []         # mapping problems (stop-level)
        self.excluded = []
        self.counts = {"pre_header_rows": 0, "structural_rows": 0, "data_rows": 0,
                       "total_category_rows": 0, "bad_width_rows": 0, "non_integer_other_items": 0,
                       "quoted_codes_stripped": 0}
        self.structural_texts = set()
        self.pre_texts = []

    def _sheet(self, si, name):
        if si not in self.sheets:
            self.sheets[si] = {"name": name, "stage": "pre", "month_row": None, "month_row_no": None,
                               "colmap": None, "first_col": None, "header_rows": None, "current": None,
                               "header_text": "", "rows": 0}
        return self.sheets[si]

    def _err(self, sh, row_no, district, code, label, problem):
        self.errors.append({"file": self.rel, "sheet": sh["name"], "row": row_no + 1, "district": district,
                            "code": code, "label": label, "header": sh["header_text"], "problem": problem})

    def code_text(self, raw):
        if isinstance(raw, NumericCell):
            try:
                return hc.normalize_code(float(raw))
            except ValueError:
                return str(raw).strip()
        code = hc.normalize_code(raw)
        if self.allow_quoted and len(code) > 2 and code[0] == "'" and code[-1] == "'":
            self.counts["quoted_codes_stripped"] += 1
            return code[1:-1].strip()
        return code

    def on_row(self, si, name, row_no, cells):
        sh = self._sheet(si, name)
        sh["rows"] += 1
        if sh["stage"] == "pre":
            self._look_for_header(sh, row_no, cells)
        elif sh["stage"] == "data":
            self._data_row(sh, row_no, cells)

    def _look_for_header(self, sh, row_no, cells):
        if sh["month_row"] is not None:
            # this must be the measure row, directly below the month row
            if row_no != sh["month_row_no"] + 1:
                raise hc.StopError(f"{self.rel} sheet {sh['name']}: measure header row not directly below month row")
            self._build_colmap(sh, row_no, sh["month_row"], cells)
            return
        vals = [norm(c) for c in cells]
        want = [norm(g) for g in GROUPS]
        named = [(i, v) for i, v in enumerate(vals) if v]
        seq = [v for _, v in named]
        # month row: April..March, Total appear in order (each possibly merged)
        dedup = []
        for v in seq:
            if not dedup or dedup[-1] != v:
                dedup.append(v)
        if dedup == want:
            sh["month_row"] = list(cells)
            sh["month_row_no"] = row_no
        else:
            self.counts["pre_header_rows"] += 1
            self.pre_texts += [" ".join(str(c).split()) for c in cells if str(c).strip()]

    def _build_colmap(self, sh, row_no, month_cells, measure_cells):
        width = max(len(month_cells), len(measure_cells))
        mc = [norm(c) for c in month_cells] + [""] * (width - len(month_cells))
        ms = [" ".join(str(c).split()) for c in measure_cells] + [""] * (width - len(measure_cells))
        first = next(i for i, v in enumerate(mc) if v)
        if first < 4:
            raise hc.StopError(f"{self.rel} sheet {sh['name']}: fewer than 4 label columns before April")
        colmap = {}
        group = None
        problems = []
        group_cols = {}
        for i in range(first, width):
            if mc[i]:
                group = mc[i]
            if not ms[i]:
                if mc[i]:
                    problems.append(f"column {i + 1}: month '{month_cells[i]}' without measure header")
                continue
            gname = next((g for g in GROUPS if norm(g) == group), None)
            mname = next((m for m in MEASURES if norm(m) == norm(ms[i])), None)
            if gname is None or mname is None:
                problems.append(f"column {i + 1}: unexpected header '{month_cells[i] if i < len(month_cells) else ''}' / '{ms[i]}'")
                continue
            if (gname, mname) in colmap:
                problems.append(f"column {i + 1}: {gname} / {mname} repeated")
            colmap[(gname, mname)] = i
            group_cols.setdefault(gname, []).append(i)
        for g in GROUPS:
            for m in MEASURES:
                if (g, m) not in colmap:
                    problems.append(f"missing {g} / {m}")
        for g, cols in group_cols.items():
            if cols != list(range(cols[0], cols[0] + len(cols))):
                problems.append(f"{g} measure columns not adjacent: {cols}")
        sh["header_text"] = ("groups: " + ", ".join(GROUPS) + " | measures per group: "
                             + "; ".join(ms[i] for i in range(first, first + 5)))
        if problems:
            raise hc.StopError(f"HEADER MISMATCH\n  file: {self.rel}\n  sheet: {sh['name']}\n  header rows: "
                               f"{sh['month_row_no'] + 1}-{row_no + 1}\n  problems: " + "\n    ".join(problems))
        sh["colmap"] = colmap
        sh["first_col"] = first
        sh["header_rows"] = f"{sh['month_row_no'] + 1}-{row_no + 1}"
        sh["group_spans"] = {g: (min(c), max(c)) for g, c in group_cols.items()}
        sh["stage"] = "data"
        sh["width"] = width

    def _data_row(self, sh, row_no, cells):
        f = sh["first_col"]
        c_dist, c_code, c_label, c_cat = f - 4, f - 3, f - 2, f - 1
        cells = list(cells) + [""] * (sh["width"] - len(cells))
        if len(cells) > sh["width"] and any(str(c).strip() for c in cells[sh["width"]:]):
            self.counts["bad_width_rows"] += 1
            self._err(sh, row_no, "", "", "", f"values beyond header width {sh['width']}")
            return
        d_raw, code_raw, label_raw, cat_raw = cells[c_dist], cells[c_code], cells[c_label], cells[c_cat]
        code = self.code_text(code_raw)
        cat = str(cat_raw).replace("\xa0", " ").strip()
        value_cells = [cells[i] for i in sh["colmap"].values()]
        if code == "" and cat == "":
            if all(str(v).replace("\xa0", " ").strip() == "" for v in value_cells):
                self.counts["structural_rows"] += 1
                if str(d_raw).strip():
                    self.structural_texts.add(str(d_raw).strip()[:80])
                return
            self._err(sh, row_no, str(d_raw).strip(), "", str(label_raw).strip(), "values without item code/category")
            return
        d = hc.clean_district(d_raw)
        if d == "":
            if sh["current"] is None:
                self._err(sh, row_no, "", code, str(label_raw).strip(), "data row before any district")
                return
            d = sh["current"]          # fill down
        sh["current"] = d
        if hc.is_non_district_name(d, self.state):
            self.excluded.append({"sheet": sh["name"], "row": row_no + 1, "district": d, "code": code})
            return
        self.counts["data_rows"] += 1
        if d not in self.items:
            self.items[d] = {}
            self.districts.append(d)
        if cat.upper() != hc.TOTAL_CATEGORY:
            return
        self.counts["total_category_rows"] += 1
        nlab = hc.normalize_label(label_raw)
        label_txt = str(label_raw).strip()
        if code in ITEMS:
            if nlab != hc.normalize_label(ITEMS[code]):
                self._err(sh, row_no, d, code, label_txt, f"LABEL MISMATCH (expected {ITEMS[code]!r})")
                return
            if code in self.items[d]:
                self._err(sh, row_no, d, code, label_txt, "REPEATED ITEM")
                return
            vals = {}
            for (g, m), col in sh["colmap"].items():
                try:
                    vals[(g, m)] = hc.parse_count(cells[col])
                except hc.StopError as e:
                    self._err(sh, row_no, d, code, label_txt, f"{g} / {m}: {e}")
                    return
            self.items[d][code] = {"label": label_txt, "raw_code": str(code_raw).strip(),
                                   "sheet": sh["name"], "vals": vals}
        else:
            hit = [c for c, l in ITEMS.items() if hc.normalize_label(l) == nlab]
            if hit:
                self._err(sh, row_no, d, code, label_txt, f"CODE MISMATCH (label belongs to {hit[0]!r})")
                return
            for v in value_cells:
                try:
                    hc.parse_count(v)
                except hc.StopError:
                    self.counts["non_integer_other_items"] += 1

    def finish(self, diag):
        data_sheets = [s for s in self.sheets.values() if s["stage"] == "data"]
        if not data_sheets:
            self.errors.append({"file": self.rel, "sheet": "", "row": "", "district": "", "code": "", "label": "",
                                "header": "", "problem": "no sheet with April..March,Total and the five measures"})
        for s in self.sheets.values():
            if s["stage"] != "data" and s["rows"]:
                self.errors.append({"file": self.rel, "sheet": s["name"], "row": "", "district": "", "code": "",
                                    "label": "", "header": "", "problem": "sheet has rows but no HMIS header"})
        # xlsx: month names must be merged exactly across their five measure columns
        for si, merges in diag.get("merges", {}).items():
            s = self.sheets.get(si)
            if not s or s["stage"] != "data":
                continue
            r = s["month_row_no"] + 1
            spans = set()
            for ref in merges:
                m = re.fullmatch(r"([A-Z]+)(\d+):([A-Z]+)(\d+)", ref)
                if m and int(m.group(2)) == r and int(m.group(4)) == r:
                    spans.add((_col_index(m.group(1)), _col_index(m.group(3))))
            for g, span in s["group_spans"].items():
                if span not in spans:
                    self.errors.append({"file": self.rel, "sheet": s["name"], "row": r, "district": "", "code": "",
                                        "label": "", "header": s["header_text"],
                                        "problem": f"month header {g} not merged over columns {span[0] + 1}-{span[1] + 1}"})
        for d in self.districts:
            for code, label in ITEMS.items():
                if code not in self.items[d] and not any(
                        e["district"] == d and (e["code"] == code or hc.normalize_label(e["label"]) == hc.normalize_label(label))
                        for e in self.errors):
                    self.errors.append({"file": self.rel, "sheet": ", ".join(s["name"] for s in data_sheets),
                                        "row": "", "district": d, "code": code, "label": label,
                                        "header": data_sheets[0]["header_text"] if data_sheets else "",
                                        "problem": "MISSING ITEM"})


def extract_file(path, rel, state, fy, allow_quoted):
    ex = Extractor(path, rel, state, fy, allow_quoted)
    diag = stream_file(path, ex.on_row)
    ex.finish(diag)
    return ex, diag


def rows_from(ex, state, fy):
    out = []
    for d in ex.districts:
        it = ex.items[d]
        if any(code not in it for code in ITEMS):
            continue
        for name, month in zip(hc.FY_MONTH_NAMES, hc.fy_months(fy)):
            counts = {}
            for col, parts in OUTPUT_MAP.items():
                vals = [it[code]["vals"][(name, meas)] for code, meas in parts]
                counts[col] = vals[0] if len(vals) == 1 else hc.na_sum(*vals)
            row = hc.build_row(state, d, fy, month, counts)
            row["district_key"] = block_district_key(state, d)
            out.append(row)
    return out


# ---------------------------------------------------------------------------
# Independent reader for check 15: regular expressions on the raw bytes,
# no HTMLParser / ElementTree, no hc.parse_count, no Extractor.
# ---------------------------------------------------------------------------

def _indep_value(raw):
    s = re.sub(r"[\s,\xa0]", "", raw)
    if s == "":
        return None
    if re.fullmatch(r"-?\d+", s):
        v = int(s)
    elif re.fullmatch(r"-?\d+\.0+", s):
        v = int(s.split(".")[0])
    else:
        raise hc.StopError(f"independent reader: not a whole number {raw!r}")
    return None if v == -1 else v


def _indep_code(raw, allow_quoted):
    s = raw.strip()
    if re.fullmatch(r"-?\d+\.\d+(E-?\d+)?", s):
        s = repr(float(s))
    if allow_quoted and re.fullmatch(r"'.+'", s):
        s = s[1:-1]
    return s


def _indep_index_rows(rows_iter, wanted, allow_quoted):
    """rows_iter yields lists of cell texts (spans already placed). Returns
    {(district, code): {(group, measure): text}} for wanted (district, code)."""
    found = {}
    month_row = None
    colmap = None
    district = None
    for cells in rows_iter:
        cells = [c.strip() for c in cells]
        if colmap is None:
            if month_row is None:
                if "April" in cells and "March" in cells and "Total" in cells:
                    month_row = cells
                continue
            colmap = {}
            g = None
            for i, m in enumerate(cells):
                if i < len(month_row) and month_row[i]:
                    g = month_row[i]
                if m and g:
                    colmap[(g, " ".join(m.split()))] = i
            first = min(colmap.values())
            cd, cc, ck = first - 4, first - 3, first - 1
            continue
        cells = cells + [""] * (max(colmap.values()) + 1 - len(cells))
        if cells[cd]:
            district = cells[cd]
        code = _indep_code(cells[cc], allow_quoted)
        if cells[ck].upper() == "TOTAL" and (district, code) in wanted:
            if (district, code) in found:
                raise hc.StopError(f"independent reader: repeated {district} {code}")
            found[(district, code)] = {k: cells[i] for k, i in colmap.items()}
    return found


def indep_html_rows(path):
    with open(path, "rb") as fh:
        m = re.search(rb"charset=([\w\-]+)", fh.read(8192))
    enc = m.group(1).decode() if m else "utf-8"
    tr = re.compile(r"<tr\b[^>]*>(.*?)</tr\s*>", re.I | re.S)
    td = re.compile(r"<t[dh]\b([^>]*)>(.*?)(?=<t[dh]\b|$)", re.I | re.S)
    span = re.compile(r"(rowspan|colspan)\s*=\s*\"?(\d+)", re.I)
    pending = {}      # col -> [text, rows left]
    dec = codecs.getincrementaldecoder(enc)(errors="strict")
    buf = ""
    with open(path, "rb") as fh:
        while True:
            chunk = fh.read(4 << 20)
            buf += dec.decode(chunk, final=not chunk)
            cut = buf.lower().rfind("</tr>") if chunk else len(buf)
            if cut < 0:
                continue
            if chunk:
                cut += 5
            for row in tr.findall(buf[:cut]):
                out = {}
                for col, (text, left) in list(pending.items()):
                    out[col] = text
                    if left > 1:
                        pending[col][1] -= 1
                    else:
                        del pending[col]
                c = 0
                for attrs, content in td.findall(row):
                    while c in out:
                        c += 1
                    sp = {k.lower(): int(v) for k, v in span.findall(attrs)}
                    txt = __import__("html").unescape(re.sub(r"<[^>]+>", "", content)).replace("\xa0", " ")
                    for j in range(sp.get("colspan", 1)):
                        out[c + j] = txt
                        if sp.get("rowspan", 1) > 1:
                            pending[c + j] = [txt, sp["rowspan"] - 1]
                    c += sp.get("colspan", 1)
                yield [out.get(i, "") for i in range(max(out) + 1 if out else 0)]
            buf = buf[cut:]
            if not chunk:
                break


def indep_xlsx_rows(path):
    z = zipfile.ZipFile(path)
    sst = z.read("xl/sharedStrings.xml").decode("utf-8")
    strings = [html_unescape("".join(re.findall(r"<t[^>]*>(.*?)</t>", si, re.S)))
               for si in re.findall(r"<si>(.*?)</si>", sst, re.S)]
    wbx = z.read("xl/workbook.xml").decode("utf-8")
    if len(re.findall(r"<sheet\b", wbx)) != 1:
        raise hc.StopError("independent xlsx reader supports one sheet")
    cell = re.compile(r'<c r="([A-Z]+)\d+"([^>]*?)(?:/>|>(.*?)</c>)', re.S)
    buf = ""
    with z.open("xl/worksheets/sheet1.xml") as fh:
        while True:
            chunk = fh.read(4 << 20)
            buf += chunk.decode("utf-8") if chunk else ""
            cut = buf.rfind("</row>") if chunk else len(buf)
            if cut < 0:
                continue
            if chunk:
                cut += 6
            for row in re.findall(r"<row\b[^>]*(?<!/)>(.*?)</row>", buf[:cut], re.S):
                out = {}
                for letters, attrs, inner in cell.findall(row):
                    n = 0
                    for ch in letters:
                        n = n * 26 + ord(ch) - 64
                    v = re.search(r"<v>(.*?)</v>", inner or "", re.S)
                    if v is None:
                        txt = ""
                    elif 't="s"' in attrs:
                        txt = strings[int(v.group(1))]
                    else:
                        txt = html_unescape(v.group(1))
                    out[n - 1] = txt
                yield [out.get(i, "") for i in range(max(out) + 1 if out else 0)]
            buf = buf[cut:]
            if not chunk:
                break


def html_unescape(s):
    import html as _h
    return _h.unescape(s)


# ---------------------------------------------------------------------------
# Report
# ---------------------------------------------------------------------------

class Report:
    def __init__(self):
        self.lines = []

    def add(self, num, title, status, detail):
        self.lines.append((num, title, status, detail))
        print(f"[check {num}] {status}: {title}", flush=True)

    def write(self, path, stopped=None, extra=""):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        self.lines.sort(key=lambda x: x[0])
        with open(path, "w", encoding="utf-8") as fh:
            fh.write("# Last block (2017-18 to 2019-20) checks\n\n")
            if stopped:
                fh.write("## STOPPED\n\nProcessing stopped before all checks ran:\n\n```\n" + stopped + "\n```\n\n")
            fh.write("| # | Check | Status |\n|---|---|---|\n")
            for num, title, status, _ in self.lines:
                fh.write(f"| {num} | {title} | {status} |\n")
            fh.write("\n## Details\n\n")
            for num, title, status, detail in self.lines:
                fh.write(f"### {num}. {title}\n\n**{status}**\n\n{detail}\n\n")
            fh.write(extra)


def verify_titles(rel, state, fy, titles):
    st = [t for t in titles if "report for -" in t.lower()]
    yr = [t for t in titles if "figures for -" in t.lower()]
    notes = []
    if st:
        got = st[0].split("-", 1)[1].strip()
        if got.lower() != state.lower():
            raise hc.StopError(f"{rel}: title names state {got!r}, expected {state!r}")
        notes.append(f"state={got}")
    if yr:
        got = yr[0].split("-", 1)[1].strip()
        if got != hc.fy_folder(fy):
            raise hc.StopError(f"{rel}: title names year {got!r}, expected {hc.fy_folder(fy)!r}")
        notes.append(f"year={got}")
    return "; ".join(notes) or "no title"


def xlsx_titles(ex):
    return sorted(ex.structural_texts)


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main(rep, args):
    out_dir = os.path.abspath(args.out)
    audit = os.path.join(out_dir, "audit")
    os.makedirs(audit, exist_ok=True)

    def out_path(state):
        return os.path.join(out_dir, f"{hc.STATE_OUTPUT_STEM[state]}_{FILE_SUFFIX}.csv")

    files = {}
    for fy in BLOCK_FYS:
        for state in hc.STATES:
            files[(state, fy)] = hc.find_state_file(os.path.join(ROOT, hc.fy_folder(fy)), state)
    print("All 12 input files found. Shared inputs present.", flush=True)
    if args.allow_quoted_codes:
        print("NOTE: --allow-quoted-codes is ON", flush=True)

    rows_by_state = {s: [] for s in hc.STATES}
    exceptions, label_map, district_list, fmt_rows, file_diag, all_errors = [], [], [], [], [], []
    for fy in BLOCK_FYS:                       # one file at a time
        for state in hc.STATES:
            path = files[(state, fy)]
            rel = os.path.relpath(path, ROOT)
            fmt = hc.sniff_format(path)
            print(f"Parsing {rel} (detected format: {fmt}) ...", flush=True)
            ex, diag = extract_file(path, rel, state, fy, args.allow_quoted_codes)
            titles = diag["titles"] or ex.pre_texts
            title_note = verify_titles(rel, state, fy, titles)
            all_errors += ex.errors
            rows = rows_from(ex, state, fy)
            rows_by_state[state] += rows

            # raw checks 5, 6, 8 (need all measures and the annual Total)
            for d in ex.districts:
                it = ex.items[d]
                for code in ("2.2", "3.1"):
                    if code not in it:
                        continue
                    v = it[code]["vals"]
                    for g in GROUPS:
                        tot = v[(g, M_TOTAL)]
                        for a, b, nm in ((M_PUBLIC, M_PRIVATE, "Total = Public + Private"),
                                         (M_URBAN, M_RURAL, "Total = Urban + Rural")):
                            parts = [v[(g, a)], v[(g, b)]]
                            pres = [p for p in parts if p is not None]
                            s = sum(pres) if pres else None
                            if s != tot:
                                month = hc.fy_month(fy, g) if g != hc.ANNUAL_TOTAL_HEADER else "annual"
                                exceptions.append({"check": "5_measure_sum", "state": state, "fy": fy, "district": d,
                                                   "district_key": block_district_key(state, d), "month": month, "column": nm,
                                                   "code": code, "value": tot, "expected": s,
                                                   "detail": f"{code} {g}: Total={tot}; {a}={parts[0]}; {b}={parts[1]}"})
                for code, meas in ANNUAL_CHECK:
                    if code not in it:
                        continue
                    v = it[code]["vals"]
                    months = [v[(g, meas)] for g in hc.FY_MONTH_NAMES]
                    pres = [x for x in months if x is not None]
                    s = sum(pres) if pres else None
                    ann = v[(hc.ANNUAL_TOTAL_HEADER, meas)]
                    if s != ann:
                        exceptions.append({"check": "6_annual_total", "state": state, "fy": fy, "district": d,
                                           "district_key": block_district_key(state, d), "month": "", "column": meas,
                                           "code": code, "value": s, "expected": ann,
                                           "detail": f"sum of {len(pres)} non-NA months = {s}; annual Total = {ann}"})
                for code, info in it.items():
                    for (g, m), x in info["vals"].items():
                        if x is not None and x < 0:
                            exceptions.append({"check": "8_negative_raw_item", "state": state, "fy": fy, "district": d,
                                               "district_key": block_district_key(state, d), "month": g, "column": m,
                                               "code": code, "value": x, "expected": "", "detail": "negative raw value"})
            for e in ex.excluded:
                exceptions.append({"check": "excluded_non_district_row", "state": state, "fy": fy,
                                   "district": e["district"], "district_key": block_district_key(state, e["district"]),
                                   "month": "", "column": "", "code": e["code"], "value": "", "expected": "",
                                   "detail": f"sheet {e['sheet']} row {e['row']} excluded"})

            for col, parts in OUTPUT_MAP.items():
                for code, meas in parts:
                    seen = {}
                    for d in ex.districts:
                        if code in ex.items[d]:
                            info = ex.items[d][code]
                            k = (info["label"], info["sheet"], info["raw_code"])
                            seen[k] = seen.get(k, 0) + 1
                    for (lab, sheet, raw_code), n in seen.items():
                        label_map.append({"state": state, "fy": fy, "output_column": col, "code": code,
                                          "raw_label": lab, "measure_column": meas, "sheet": sheet,
                                          "raw_code": raw_code, "n_districts": n})
            for d in ex.districts:
                district_list.append({"state": state, "fy": fy, "district": d, "district_key": block_district_key(state, d)})
            data_sheets = [s for s in ex.sheets.values() if s["stage"] == "data"]
            for s in ex.sheets.values():
                fmt_rows.append({"state": state, "fy": fy, "detected_format": fmt, "sheet": s["name"],
                                 "header_rows": s["header_rows"] or "none",
                                 "district_count": len(ex.districts) if s["stage"] == "data" else 0,
                                 "item_count": sum(len(ex.items[d]) for d in ex.districts) if s["stage"] == "data" else 0,
                                 "data_rows": ex.counts["data_rows"] if s["stage"] == "data" else 0,
                                 "measure_groups": len(GROUPS) if s["stage"] == "data" else 0,
                                 "measures_per_group": len(MEASURES) if s["stage"] == "data" else 0})
            file_diag.append({"file": rel, "state": state, "fy": fy, "format": fmt, "diag": diag,
                              "counts": dict(ex.counts), "districts": len(ex.districts), "out_rows": len(rows),
                              "data_sheets": len(data_sheets), "titles": title_note,
                              "structural_texts": sorted(ex.structural_texts)})
            del ex

    # ---- mapping problems: stop and show every one
    if all_errors:
        hc.write_plain_csv(all_errors, os.path.join(audit, "stop_details.csv"),
                           ("file", "sheet", "row", "district", "code", "label", "header", "problem"))
        summary = {}
        for e in all_errors:
            k = (e["file"], e["problem"].split(" (")[0], e["code"])
            summary[k] = summary.get(k, 0) + 1
        lines = [f"{n:4d} x {f} | {p} | code in file: {c!r}" for (f, p, c), n in sorted(summary.items())]
        first = []
        for f in sorted({e["file"] for e in all_errors}):
            for e in [x for x in all_errors if x["file"] == f][:4]:
                first.append(f"file: {e['file']}\n    sheet: {e['sheet']}  row: {e['row']}\n    district: {e['district']}\n"
                             f"    code: {e['code']!r}\n    label: {e['label']!r}\n    header: {e['header']}\n"
                             f"    problem: {e['problem']}")
        raise hc.StopError(f"{len(all_errors)} item-mapping problems (all listed in audit/stop_details.csv).\n\n"
                           "Summary:\n" + "\n".join(lines) + "\n\nFirst cases per file:\n  " + "\n  ".join(first))

    for s in hc.STATES:
        rows_by_state[s] = hc.sort_rows(rows_by_state[s])

    # ---- check 1: parsed fully
    bad1 = []
    tbl = ("| file | format | sheets | rows read | `<tr>` raw / parsed | tables open/close | ends `</html>` | "
           "data rows | caption/footnote rows | districts | non-integer cells (other items) | titles |\n"
           "|---|---|---|---|---|---|---|---|---|---|---|---|\n")
    for f in file_diag:
        d, c = f["diag"], f["counts"]
        ok = f["data_sheets"] >= 1 and c["bad_width_rows"] == 0 and c["data_rows"] > 0 and f["out_rows"] == 12 * f["districts"]
        if f["format"] == "html":
            ok &= d["raw_tr_tags"] == d["parsed_tr_tags"] == d["rows_emitted"] and \
                  d["tables_open"] == d["tables_close"] and d["ends_with_html_close"]
            trs = f"{d['raw_tr_tags']} / {d['parsed_tr_tags']}"
            tabs = f"{d['tables_open']}/{d['tables_close']}"
            ends = d["ends_with_html_close"]
        else:
            m = re.fullmatch(r"A1:([A-Z]+)(\d+)", next(iter(d["dimension"].values()), ""))
            ok &= bool(m)
            trs, tabs, ends = "n/a (xlsx, zip CRC tested)", f"dimension {next(iter(d['dimension'].values()), '')}", "n/a"
        if not ok:
            bad1.append(f["file"])
        tbl += (f"| {f['file']} | {f['format']} | {', '.join(d['sheet_names']) or 'n/a'} | {d['rows_emitted']} | {trs} | "
                f"{tabs} | {ends} | {c['data_rows']} | {c['structural_rows']} | {f['districts']} | "
                f"{c['non_integer_other_items']} | {f['titles']} |\n")
    detail = ("Each file streamed once: format from first bytes; HTML decoded strictly with its declared charset, "
              "every `<tr>` in the raw bytes parsed into a row, every `<table>` closed, file ends with `</html>`; "
              "xlsx zip CRCs tested and every `<row>` read. Every row after the header is a data row or a blank "
              "caption/footnote row; every district has 2.2, 3.1, 2.1.1.a and 2.1.1.b exactly once with matching code "
              "and label; the report title names the expected state and year.\n\n" + tbl)
    quoted = sum(f["counts"]["quoted_codes_stripped"] for f in file_diag)
    if quoted:
        detail += f"\nItem codes with surrounding apostrophes stripped (--allow-quoted-codes): {quoted}.\n"
    if bad1:
        rep.add(1, "All 12 files parsed fully", "FAIL", detail + f"\nFailed: {bad1}")
        raise hc.StopError(f"Check 1 failed: {bad1}")
    rep.add(1, "All 12 files parsed fully", "PASS", detail)

    # ---- check 2: header layout
    rep.add(2, "April..March plus Total, each with the five measure columns", "PASS",
            "In every file the month row holds April..March and Total in order and the row below holds, for each "
            "of the 13 groups, exactly: " + ", ".join(MEASURES) + ". Columns were located from header text. "
            "For the xlsx file each month name is merged across exactly its five measure columns. "
            "Header rows per file are in format_report.csv.")

    for s in hc.STATES:
        hc.write_csv(rows_by_state[s], out_path(s))
    print("Wrote 4 CSVs.", flush=True)

    # ---- check 3: duplicates
    dups = hc.check_no_duplicates(rows_by_state)
    if dups:
        rep.add(3, "No duplicate state-district_key-month rows", "FAIL", str(dups[:20]))
        raise hc.StopError(f"Duplicate rows: {dups[:20]}")
    rep.add(3, "No duplicate state-district_key-month rows", "PASS", "0 duplicate keys across the four files.")

    # ---- check 4: months complete, row counts
    bad_m = hc.check_months_complete(rows_by_state)
    out_rng = [(s, r["month"]) for s, rs in rows_by_state.items() for r in rs
               if not BLOCK_FIRST_MONTH <= r["month"] <= BLOCK_LAST_MONTH]
    lines = ["| state | rows | expected | difference | districts 2017-18 | 2018-19 | 2019-20 |", "|---|---|---|---|---|---|---|"]
    diff_any = False
    for s in hc.STATES:
        n = len(rows_by_state[s])
        per = [sum(1 for d in district_list if d["state"] == s and d["fy"] == fy) for fy in BLOCK_FYS]
        diff = n - EXPECTED_ROWS[s]
        diff_any |= diff != 0
        lines.append(f"| {s} | {n} | {EXPECTED_ROWS[s]} | {diff:+d} | {per[0]} | {per[1]} | {per[2]} |")
        if diff:
            exceptions.append({"check": "4_row_count", "state": s, "fy": "", "district": "", "district_key": "",
                               "month": "", "column": "", "code": "", "value": n, "expected": EXPECTED_ROWS[s],
                               "detail": "row count differs from expected"})
    det4 = "\n".join(lines) + (f"\n\nDistrict-fy groups without exactly 12 months: {len(bad_m)}. Rows outside "
                               f"{BLOCK_FIRST_MONTH}..{BLOCK_LAST_MONTH}: {len(out_rng)}. March 2020 kept.")
    if bad_m or out_rng:
        rep.add(4, "12 months per district per fy; expected row counts", "FAIL", det4)
        raise hc.StopError(f"Check 4 failed: {bad_m[:10]} {out_rng[:5]}")
    rep.add(4, "12 months per district per fy; expected row counts",
            "PASS (row-count differences reported)" if diff_any else "PASS", det4)

    def summarise(key):
        ex = [e for e in exceptions if e["check"] == key]
        by = {}
        for e in ex:
            k = (e["state"], e["fy"], e["code"], e["column"])
            by[k] = by.get(k, 0) + 1
        tab = ("\n\n| state | fy | code | test / measure | mismatches |\n|---|---|---|---|---|\n"
               + "".join(f"| {a} | {b} | {c} | {d} | {n} |\n" for (a, b, c, d), n in sorted(by.items()))) if by else ""
        return ex, tab

    ex5, tab5 = summarise("5_measure_sum")
    rep.add(5, "2.2 and 3.1: Total = Public + Private and Total = Urban + Rural",
            f"EXCEPTIONS REPORTED ({len(ex5)})" if ex5 else "PASS",
            f"Tested for all 12 months and the annual Total group, NA treated as missing. {len(ex5)} mismatches "
            "(in exceptions.csv; values not changed)." + tab5)
    ex6, tab6 = summarise("6_annual_total")
    rep.add(6, "12 months sum to the annual Total (2.2/3.1 Public and Private; 2.1.1.a/b Total)",
            f"EXCEPTIONS REPORTED ({len(ex6)})" if ex6 else "PASS",
            f"NA treated as missing. {len(ex6)} mismatches (in exceptions.csv; values not changed)." + tab6)

    all_rows = [r for s in hc.STATES for r in rows_by_state[s]]
    ex7 = hc.check_cs_le_deliveries(all_rows)
    for e in ex7:
        e["check"] = "7_cs_le_deliveries"
    exceptions += ex7
    by7 = {}
    for e in ex7:
        by7[(e["state"], e["column"])] = by7.get((e["state"], e["column"]), 0) + 1
    rep.add(7, "public_cs <= public_deliveries and private_cs <= private_deliveries",
            f"EXCEPTIONS REPORTED ({len(ex7)})" if ex7 else "PASS",
            f"{len(ex7)} district-months where C-sections exceed deliveries (values not changed). "
            + ", ".join(f"{k[0]} {k[1]}: {n}" for k, n in sorted(by7.items())))

    ex8 = hc.check_negative(all_rows, "", [])
    for e in ex8:
        e["check"] = "8_negative"
    exceptions += ex8
    raw8 = [e for e in exceptions if e["check"] == "8_negative_raw_item"]
    n8 = len(ex8) + len(raw8)
    rep.add(8, "No negative values", f"EXCEPTIONS REPORTED ({n8})" if n8 else "PASS",
            f"Negative values in output count columns: {len(ex8)}. Negative raw values in the four items "
            f"(all 13 groups x 5 measures, after -1 -> NA): {len(raw8)}.")

    # ---- check 9: Telangana reference values (from the saved CSV)
    _, tg = hc.read_csv_text(out_path("Telangana"))
    by_d = {}
    for t in tg:
        by_d.setdefault(t["district"], {})[t["month"]] = t
    adi, hyd = by_d.get("Adilabad", {}), by_d.get("Hyderabad", {})
    expect = {
        "2017-04": dict(public_deliveries="753", private_deliveries="152", public_cs="193", private_cs="69",
                        home_deliveries="5", total_deliveries="910", treatment="1", post="0", time_index="37",
                        public_delivery_share=hc.format_value(753 / 910, "float"),
                        private_delivery_share=hc.format_value(152 / 910, "float"),
                        public_cs_rate=hc.format_value(193 / 753, "float"),
                        private_cs_rate=hc.format_value(69 / 152, "float")),
        "2017-05": dict(public_deliveries="849", private_deliveries="196", public_cs="221", private_cs="195",
                        home_deliveries="7", total_deliveries="1052", post="0", time_index="38"),
        "2017-06": dict(public_deliveries="846", private_deliveries="124", public_cs="198", private_cs="71",
                        home_deliveries="27", total_deliveries="997", post="1", time_index="39"),
    }
    fails = []
    for m, kv in expect.items():
        if m not in adi:
            fails.append(f"Adilabad {m} row missing")
            continue
        for c, v in kv.items():
            if adi[m][c] != v:
                fails.append(f"Adilabad {m} {c}: got {adi[m][c]!r}, expected {v!r}")
    sums_txt = []
    for name, rows_d, want in (("Adilabad", adi, (11415, 2018, 3033, 1269)), ("Hyderabad", hyd, (60990, 52982, 24437, 35551))):
        fy_rows = [rows_d[m] for m in hc.fy_months("2017-18") if m in rows_d]
        for c, w in zip(("public_deliveries", "private_deliveries", "public_cs", "private_cs"), want):
            vals = [t[c] for t in fy_rows]
            got = sum(int(v) for v in vals if v != "NA")
            sums_txt.append(f"{name} {c} {got}")
            if len(vals) != 12 or "NA" in vals or got != w:
                fails.append(f"{name} 2017-04..2018-03 sum {c}: got {got} from {vals}, expected {w}")
    for c, (n, d) in (("public_delivery_share", (753, 910)), ("private_delivery_share", (152, 910)),
                      ("public_cs_rate", (193, 753)), ("private_cs_rate", (69, 152))):
        if "2017-04" in adi and adi["2017-04"][c] != "NA" and float(adi["2017-04"][c]) != n / d:
            fails.append(f"Adilabad 2017-04 {c} {adi['2017-04'][c]} != {n}/{d}")
    det9 = ("Read back from telangana_2017_20.csv. Sums 2017-04..2018-03: " + "; ".join(sums_txt) + ". Adilabad 2017-04 "
            + ", ".join(f"{c}={adi.get('2017-04', {}).get(c)}" for c in hc.SHARE_RATE_COLUMNS) + ".")
    if fails:
        rep.add(9, "Telangana reference values", "FAIL", det9 + "\n\n" + "\n".join(fails))
        raise hc.StopError("Check 9 failed:\n" + "\n".join(fails))
    rep.add(9, "Telangana reference values", "PASS", det9 + " All listed values match exactly.")

    # ---- check 10: shares and rates
    ex10 = hc.check_shares(all_rows)
    exceptions += ex10
    nf, worst = hc.check_float_share_sum(all_rows)
    c10, above = {}, {}
    for e in ex10:
        c10[e["check"]] = c10.get(e["check"], 0) + 1
        if e["check"] == "9_cs_rate_above_1":
            above[(e["state"], e["column"])] = above.get((e["state"], e["column"]), 0) + 1
    for e in ex10:   # renumber to this block's check number
        e["check"] = e["check"].replace("9_", "10_", 1)
    hard = c10.get("9_share_range", 0) + c10.get("9_share_sum", 0)
    det10 = (f"Shares outside 0..1: {c10.get('9_share_range', 0)}. public+private > total (exact integer test): "
             f"{c10.get('9_share_sum', 0)}. Rows where the two stored floating-point shares add to more than 1.0 only "
             f"through binary rounding: {nf} (largest excess {worst:.3g}); not an error.\n\nC-section rates above 1 "
             f"(reported, not changed): {c10.get('9_cs_rate_above_1', 0)} — "
             + (", ".join(f"{k[0]} {k[1]}: {n}" for k, n in sorted(above.items())) or "none") + ".")
    rep.add(10, "Shares in 0..1, share sum <= 1, cs rates above 1 reported",
            "FAIL" if hard else (f"PASS (cs rates above 1 reported: {c10.get('9_cs_rate_above_1', 0)})"
                                 if c10.get("9_cs_rate_above_1") else "PASS"), det10)

    # ---- check 11: recompute from saved CSVs
    bad11 = []
    for s in hc.STATES:
        bad11 += hc.recompute_from_csv(out_path(s))
    if bad11:
        rep.add(11, "Constructed columns recomputed from saved CSVs", "FAIL", str(bad11[:20]))
        raise hc.StopError(f"Check 11 failed: {bad11[:20]}")
    rep.add(11, "Constructed columns recomputed from saved CSVs", "PASS",
            f"All constructed columns in all {len(all_rows)} rows match the recalculation exactly as text, "
            "including NA positions (NA input or zero denominator gives NA).")

    # ---- check 12: identifiers
    bad12 = []
    tis = []
    for s in hc.STATES:
        _, rr = hc.read_csv_text(out_path(s))
        for b in hc.check_identifiers(out_path(s)):
            if b[1] == "district_key" and b[2] == block_district_key(s, rr[b[0] - 2]["district"]) \
                    and (s, hc.district_key(rr[b[0] - 2]["district"])) in DISTRICT_KEY_ALIASES:
                continue          # approved alias, checked below
            bad12.append((s,) + b)
        bad12 += [(s, i + 2, "district_key", t["district_key"]) for i, t in enumerate(rr)
                  if t["district_key"] != block_district_key(s, t["district"])]
        for i, t in enumerate(rr):
            want_post = "0" if t["month"] in ("2017-04", "2017-05") else "1"
            if t["post"] != want_post:
                bad12.append((s, i + 2, "post", t["month"], t["post"]))
            if t["treatment"] != ("1" if s == "Telangana" else "0") or t["state"] != s:
                bad12.append((s, i + 2, "treatment/state", t["treatment"], t["state"]))
            tis.append(int(t["time_index"]))
    if min(tis) != 37 or max(tis) != 72 or set(tis) != set(range(37, 73)):
        bad12.append(("time_index range", min(tis), max(tis)))
    if bad12:
        rep.add(12, "treatment, post, time_index, fy", "FAIL", str(bad12[:20]))
        raise hc.StopError(f"Check 12 failed: {bad12[:20]}")
    rep.add(12, "treatment, post, time_index, fy", "PASS",
            "treatment is 1 only for Telangana; post is 0 for 2017-04 and 2017-05 and 1 from 2017-06; "
            f"time_index runs {min(tis)}..{max(tis)} with every value present and matches month; every fy matches its month.")

    # ---- check 13: schema identical to first_block/audit/schema.csv
    _, first_schema = hc.read_csv_text(os.path.join(FIRST_DIR, "audit", "schema.csv"))
    bad13 = []
    names = [r["column_name"] for r in sorted(first_schema, key=lambda r: int(r["column_order"]))]
    if names != list(hc.COLUMNS):
        bad13.append(("shared column list differs from first_block schema", names))
    for r in first_schema:
        if hc.SCHEMA.get(r["column_name"]) != r["type"] or r["missing_value_text"] != hc.NA_TEXT:
            bad13.append(("schema row differs", r))
    for s in hc.STATES:
        header, rr = hc.read_csv_text(out_path(s))
        if header != names:
            bad13.append((s, "header", header))
        for i, t in enumerate(rr):
            for r in first_schema:
                try:
                    hc.parse_typed(t[r["column_name"]], r["type"])
                except ValueError as e:
                    bad13.append((s, i + 2, r["column_name"], str(e)))
    for f in FIRST_FILES:
        h, _ = hc.read_csv_text(os.path.join(FIRST_DIR, f))
        if h != names:
            bad13.append((f, "first_block header differs"))
    bad13 += hc.check_schema([out_path(s) for s in hc.STATES])
    if bad13:
        rep.add(13, "Columns, order, types and missing text match first_block schema", "FAIL", str(bad13[:20]))
        raise hc.StopError(f"Check 13 failed: {bad13[:20]}")
    rep.add(13, "Columns, order, types and missing text match first_block schema", "PASS",
            "Headers of all four last-block and all four first-block CSVs equal the 18 names in "
            "first_block/audit/schema.csv in order; every value parses as the type listed there; missing text is NA.")

    # ---- check 14: merge readiness
    first_months, first_ti, first_keys = set(), [], {}
    for f in FIRST_FILES:
        _, rr = hc.read_csv_text(os.path.join(FIRST_DIR, f))
        for t in rr:
            first_months.add(t["month"])
            first_ti.append(int(t["time_index"]))
            if t["fy"] == "2016-17":
                first_keys.setdefault(t["state"], {})[t["district_key"]] = t["district"]
    last_months = {r["month"] for r in all_rows}
    overlap = sorted(first_months & last_months)
    last_keys = {}
    for r in all_rows:
        if r["fy"] == "2017-18":
            last_keys.setdefault(r["state"], {})[r["district_key"]] = r["district"]
    match_rows = []
    for s in hc.STATES:
        a, b = first_keys.get(s, {}), last_keys.get(s, {})
        for k in sorted(set(a) - set(b)):
            match_rows.append({"state": s, "district_key": k, "district": a[k], "in_2016_17": 1, "in_2017_18": 0})
        for k in sorted(set(b) - set(a)):
            match_rows.append({"state": s, "district_key": k, "district": b[k], "in_2016_17": 0, "in_2017_18": 1})
    hc.write_plain_csv(match_rows, os.path.join(audit, "district_match.csv"),
                       ("state", "district_key", "district", "in_2016_17", "in_2017_18"))
    det14 = (f"Months in both blocks: {len(overlap)}. first block time_index {min(first_ti)}..{max(first_ti)}, "
             f"last block {min(tis)}..{max(tis)}. Unmatched district_keys between 2016-17 and 2017-18 "
             f"(district_match.csv, not fixed): {len(match_rows)}"
             + ("\n\n| state | district_key | in 2016-17 | in 2017-18 |\n|---|---|---|---|\n"
                + "".join(f"| {r['state']} | {r['district_key']} | {r['in_2016_17']} | {r['in_2017_18']} |\n" for r in match_rows)
                if match_rows else ""))
    if overlap or max(first_ti) != 36 or min(tis) != 37:
        rep.add(14, "Merge readiness", "FAIL", det14)
        raise hc.StopError(f"Check 14 failed: overlap {overlap[:5]}, time_index {max(first_ti)} -> {min(tis)}")
    rep.add(14, "Merge readiness", "PASS (unmatched districts listed)" if match_rows else "PASS", det14)

    # ---- check 15: 20 random cells through the independent reader
    rng = random.Random(SPOT_CHECK_SEED)
    picks = []
    per_state = SPOT_CHECK_CELLS // len(hc.STATES)
    for s in hc.STATES:
        _, rr = hc.read_csv_text(out_path(s))
        for _ in range(per_state):
            picks.append((s, rr[rng.randrange(len(rr))], rng.choice(hc.COUNT_COLUMNS)))
    res, bad15 = [], []
    by_file = {}
    for s, t, c in picks:
        by_file.setdefault(files[(s, t["fy"])], []).append((s, t, c))
    for path, ps in sorted(by_file.items()):
        wanted = {(t["district"], code) for _, t, c in ps for code, _ in OUTPUT_MAP[c]}
        rows_iter = indep_xlsx_rows(path) if hc.sniff_format(path) == "zip_xlsx" else indep_html_rows(path)
        found = _indep_index_rows(rows_iter, wanted, args.allow_quoted_codes)
        for s, t, c in ps:
            y, mo = hc.parse_month(t["month"])
            month_name = hc.FY_MONTH_NAMES[(mo - 4) % 12]
            vals = []
            for code, meas in OUTPUT_MAP[c]:
                cells = found.get((t["district"], code))
                if cells is None:
                    raise hc.StopError(f"independent reader did not find {t['district']} {code} in {path}")
                vals.append(_indep_value(cells[(month_name, meas)]))
            v = None if any(x is None for x in vals) else sum(vals)
            got = "NA" if v is None else str(v)
            ok = got == t[c]
            res.append((s, t["district"], t["month"], c, " + ".join(f"{a} {b}" for a, b in OUTPUT_MAP[c]), t[c], got, ok))
            if not ok:
                bad15.append(res[-1])
    tbl15 = ("| state | district | month | column | source | CSV | raw (independent) | match |\n|---|---|---|---|---|---|---|---|\n"
             + "".join(f"| {a} | {b} | {m} | {c} | {src} | {v} | {w} | {'yes' if ok else 'NO'} |\n"
                       for a, b, m, c, src, v, w, ok in sorted(res)))
    if bad15:
        rep.add(15, "20 random cells re-read independently", "FAIL", tbl15)
        raise hc.StopError(f"Check 15 mismatches: {bad15}")
    rep.add(15, "20 random cells re-read independently", "PASS",
            f"Seed {SPOT_CHECK_SEED}, {per_state} cells per state. The independent reader tokenises the raw HTML / "
            "xlsx XML with regular expressions, places spans itself and parses values itself; it shares no reader, "
            "header, mapping or value code with the build.\n\n" + tbl15)

    # ---- audit files
    hc.write_plain_csv(exceptions, os.path.join(audit, "exceptions.csv"), hc.EXCEPTION_COLUMNS)
    hc.write_plain_csv(fmt_rows, os.path.join(audit, "format_report.csv"),
                       ("state", "fy", "detected_format", "sheet", "header_rows", "district_count", "item_count",
                        "data_rows", "measure_groups", "measures_per_group"))
    hc.write_plain_csv(label_map, os.path.join(audit, "label_map.csv"),
                       ("state", "fy", "output_column", "code", "raw_label", "measure_column", "sheet",
                        "raw_code", "n_districts"))
    na_rows = []
    for s in hc.STATES:
        for fy in BLOCK_FYS:
            rs = [r for r in rows_by_state[s] if r["fy"] == fy]
            for c in hc.COLUMNS:
                n = sum(1 for r in rs if r[c] is None)
                na_rows.append({"state": s, "fy": fy, "column": c, "na_count": n, "non_na_count": len(rs) - n})
    hc.write_plain_csv(na_rows, os.path.join(audit, "na_counts.csv"), ("state", "fy", "column", "na_count", "non_na_count"))
    hc.write_plain_csv(sorted(district_list, key=lambda d: (d["state"], d["fy"], d["district_key"])),
                       os.path.join(audit, "district_list.csv"), ("state", "fy", "district", "district_key"))
    alias_rows = []
    for (st, raw_key), key in DISTRICT_KEY_ALIASES.items():
        hits = [r for r in rows_by_state.get(st, []) if hc.district_key(r["district"]) == raw_key]
        alias_rows.append({"state": st, "district": "; ".join(sorted({r["district"] for r in hits})) or "none",
                           "key_from_rule": raw_key, "district_key_used": key, "rows": len(hits)})
    hc.write_plain_csv(alias_rows, os.path.join(audit, "district_key_aliases.csv"),
                       ("state", "district", "key_from_rule", "district_key_used", "rows"))
    stale = os.path.join(audit, "stop_details.csv")
    if os.path.exists(stale):
        os.remove(stale)    # left from an earlier stopped run of this script; this run had no mapping problems

    extra = ("## Notes on rules applied\n\n"
             "* Shared rules (months, NA, district_key, constructed variables, column order, CSV writing) come from "
             "hmis_common.py, unchanged.\n"
             "* district_key aliases (approved by the user): "
             + "; ".join(f"{st} {a} -> {b}" for (st, a), b in DISTRICT_KEY_ALIASES.items())
             + ". The district column keeps the file's spelling; see district_key_aliases.csv.\n"
             "* home_deliveries = 2.1.1.a + 2.1.1.b from the Total [(A+B) or (C+D)] column; NA if either is NA.\n"
             "* Urban [C] and Rural [D] are read only for check 5; never output.\n"
             "* Codes stored as xlsx numbers (e.g. 2.2000000000000002) are read as their shortest text (2.2).\n"
             + ("* --allow-quoted-codes was ON: codes written as '2.2' (2019-20 files) were matched as 2.2.\n"
                if args.allow_quoted_codes else "")
             + "* raw_label in label_map.csv is the cell text with surrounding whitespace removed.\n"
             "* Caption/footnote rows (no code, no category, no values) skipped: "
             + "; ".join(sorted({t for f in file_diag for t in f["structural_texts"]})) + "\n")
    rep.write(os.path.join(audit, "checks.md"), extra=extra)
    print("\nALL 15 CHECKS RAN.", flush=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--allow-quoted-codes", action="store_true")
    ap.add_argument("--out", default=os.path.join(ROOT, "last_block"))
    args = ap.parse_args()
    report = Report()
    try:
        main(report, args)
    except hc.StopError as e:
        msg = str(e)
        print("\nSTOPPED:\n" + msg, file=sys.stderr)
        try:
            report.write(os.path.join(os.path.abspath(args.out), "audit", "checks.md"),
                         stopped=msg + "\n\nNot all checks ran.")
        except OSError:
            traceback.print_exc()
        sys.exit(1)
